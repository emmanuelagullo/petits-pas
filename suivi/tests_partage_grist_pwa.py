import json

from django.test import override_settings
from django.urls import reverse

from pwa.partage_grist import empreinte
from .models import PartageGristClasse, VersionReferentiel
from . import tests_mises_a_jour_referentiels as fixtures
from .tests import Base


@override_settings(ROOT_URLCONF="pwa.urls", MODE_LOCAL=True)
class PartageGristPWA(Base):
    adopter = fixtures.MisesAJour.adopter

    def setUp(self):
        # Préparer la même source versionnée que les recettes d’adoption.
        super().setUp()
        from .tests_import_sources_referentiels import document, importer
        from .services.choix_bases_referentiels import publier_choix_application
        self.a = importer(document())[0]
        publier_choix_application(annee=self.classe.annee_scolaire, versions_ids=[self.a.pk],
                                 proposee_id=self.a.pk, revision_attendue=0)
        self.entrer()

    def test_premier_raccordement_reutilise_identite_de_classe(self):
        self.adopter()
        identifiant = self.classe.identifiant_publication
        self.assertIsNotNone(identifiant)
        self.assertFalse(PartageGristClasse.objects.filter(classe=self.classe).exists())
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        self.client.post(espace, {"grist": "https://grist.numerique.gouv.fr/o/docs/espace-fictif", "confirmer": "oui"})
        self.assertEqual(PartageGristClasse.objects.get(classe=self.classe).identifiant, identifiant)

    def test_reception_reutilise_un_referentiel_courant_deja_importe_pour_la_classe(self):
        from uuid import uuid4
        from pwa.partage_grist import recevoir_projection
        from .tests_import_sources_referentiels import document, importer

        identifiant = str(uuid4())
        brut = document()
        contenu = json.dumps(brut)
        reference = f"classe-grist-{identifiant}"
        edition = {**brut, "version": empreinte(contenu), "source": {
            **brut["source"], "identifiant": reference, "provenance": "Espace de partage Petits Pas",
        }}
        version, _, _ = importer(edition, ecole=self.ecole, classe=self.classe)
        partage = PartageGristClasse.objects.create(
            classe=self.classe, url="https://grist.numerique.gouv.fr/o/docs/espace-fictif", licence="CC-BY-SA-4.0",
        )
        recevoir_projection(partage, {"Identifiant": identifiant, "Contenu": contenu}, set())
        self.assertEqual(VersionReferentiel.objects.filter(source__identifiant_diffusion=reference).count(), 1)
        self.assertTrue(version.source.receptions_grist.filter(document_grist="espace-fictif").exists())

    def test_synchronisation_decouvre_les_editions_et_les_rattache_a_la_classe(self):
        from uuid import uuid4
        from .tests_import_sources_referentiels import document

        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        self.client.post(espace, {"grist": "https://grist.numerique.gouv.fr/o/docs/catalogue-fictif", "confirmer": "oui"})
        synchro = reverse("synchroniser_grist")
        travail = self.client.get(synchro).json()["partages"][0]
        identifiant = str(uuid4())
        projection = document()
        projection["source"]["titre"] = "Référentiel courant du collègue"
        reponse = self.client.post(synchro, {
            "id": travail["id"], "api": travail["api"],
            "lignes": [{"Identifiant": identifiant, "Contenu": json.dumps(projection)}],
            "editions": [{"Referentiel": "edition-fictive", "Titre": "Édition publiée du collègue", "Numero": 1,
                          "Contenu": json.dumps({"origine_classe_grist": f"classe-grist-{identifiant}"})}],
        }, content_type="application/json")
        self.assertTrue(reponse.json()["catalogue_modifie"])
        page = self.client.get(reverse("suivis_referentiels_classe", args=[self.classe.pk]), {"espace": 1})
        self.assertContains(page, "Référentiel courant du collègue")
        self.assertContains(page, "Éditions publiées")
        self.assertContains(page, "Édition publiée du collègue")
        self.assertContains(page, "1 référentiel reçu")

    def test_propre_identifiant_ignore_et_confirmation_idempotente(self):
        from io import BytesIO
        from uuid import uuid4

        from PIL import Image

        from .icones_partagees import decoder_icone, encoder_icone, empreinte_png
        from .identites_referentiels import competences_document
        from .models import IconePartagee

        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        grist = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        self.assertContains(self.client.get(espace, {"grist": grist}), grist)
        self.assertFalse(PartageGristClasse.objects.exists())
        suivis = reverse("suivis_referentiels_classe", args=[self.classe.pk])
        self.assertRedirects(self.client.post(espace, {"grist": grist, "confirmer": "oui"}),
                             suivis + "?espace=1#espace-partage")
        espace_ouvert = self.client.get(espace)
        self.assertContains(espace_ouvert, "?espace=1#espace-partage")
        vide = self.client.get(suivis, {"decouvrir": "1", "groupe": "document-fictif"})
        self.assertContains(vide, 'id="referentiels-espace-document-fictif" open')
        self.assertContains(vide, "Aucun référentiel reçu d’une autre installation.")
        self.assertNotContains(vide, "Retrouvez les référentiels des classes de cette installation")
        url = reverse("synchroniser_grist")
        données = self.client.get(url).json()
        travail = données["partages"][0]
        self.assertEqual(données["propres"], [travail["id"]])
        self.assertEqual(travail["empreinte"], empreinte(travail["contenu"]))
        distant = str(uuid4())
        reçu = json.loads(travail["contenu"])
        reçu["source"]["titre"] = "Référentiel du collègue"
        image = BytesIO()
        Image.new("RGBA", (1, 1)).save(image, format="PNG")
        png = encoder_icone(image.getvalue())
        cle = empreinte_png(decoder_icone(png))
        next(competences_document(reçu))["icone_png"] = "sha256:" + cle
        lignes = [{"Identifiant": travail["id"], "Contenu": "ne doit jamais être importé"},
                  {"Identifiant": distant, "Contenu": json.dumps(reçu)}]
        confirmation = {"id": travail["id"], "api": travail["api"], "lignes": lignes,
                        "nom": "Mon École partagée", "confirme": travail["empreinte"]}
        self.assertEqual(self.client.post(url, confirmation, content_type="application/json").json()["erreurs"], 1)
        self.assertFalse(IconePartagee.objects.filter(empreinte=cle).exists())
        lignes[1]["icones"] = {cle: png}
        for _ in range(2):
            self.assertEqual(self.client.post(url, confirmation, content_type="application/json").json(),
                             {"erreurs": 0, "nom": "Mon École partagée", "partage_confirme": True})
        self.assertEqual(VersionReferentiel.objects.filter(source__titre="Référentiel du collègue").count(), 1)
        self.assertEqual(IconePartagee.objects.filter(empreinte=cle).count(), 1)
        page = self.client.get(suivis)
        self.assertContains(page, "Référentiel du collègue", count=1)
        self.assertContains(page, "Référentiel de la classe partagé")
        self.assertNotContains(page, "Voir les référentiels de cet espace")
        self.assertNotContains(page, 'id="referentiels-espace-document-fictif" open')
        self.assertIsNone(self.client.get(url).json()["partages"][0]["contenu"])
        self.client.post(espace, {"action": "suspendre"})
        self.assertEqual(self.client.get(url).json()["partages"], [])
        self.client.post(espace, {"grist": grist, "confirmer": "oui"})
        self.assertEqual(self.client.get(url).json()["partages"][0]["id"], travail["id"])

    def test_changer_espace_depuis_un_lien_vers_une_page_grist(self):
        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        ancien = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        nouveau = "https://grist.numerique.gouv.fr/o/docs/autre-document"
        self.client.post(espace, {"grist": ancien, "confirmer": "oui"})
        donnees = {"grist": nouveau + "/Untitled-document/p/2", "confirmer": "oui",
                   "espace_attendu": ancien}
        page = self.client.post(espace, donnees)
        self.assertContains(page, "Confirmer le changement d’espace", status_code=400)
        self.assertFalse(page.context["confirmer"])
        self.assertEqual(PartageGristClasse.objects.get(classe=self.classe).url, ancien)
        self.assertEqual(self.client.post(espace, {**donnees, "changement": "autre-document"}).status_code, 302)
        self.assertEqual(PartageGristClasse.objects.get(classe=self.classe).url, donnees["grist"])
        lien_precis = nouveau + "/autres-tests"
        self.assertRedirects(self.client.post(espace, {"grist": lien_precis}), espace)
        self.assertEqual(PartageGristClasse.objects.get(classe=self.classe).url, lien_precis)
        synchronisation = self.client.get(reverse("synchroniser_grist")).json()["partages"][0]
        self.assertEqual(synchronisation["api"], "https://grist.numerique.gouv.fr/o/docs/api/docs/autre-document")

    def test_changer_espace_apres_suspension_demande_confirmation(self):
        self.adopter()
        self.ecole.nom = "Ecole Imaginaire"
        self.ecole.save(update_fields=["nom"])
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        ancien = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        nouveau = "https://grist.numerique.gouv.fr/o/docs/autre-document"
        self.client.post(espace, {"grist": ancien, "confirmer": "oui"})
        self.client.post(espace, {"action": "suspendre"})
        page = self.client.get(espace)
        self.assertContains(page, 'data-partage-actif="non"')
        self.assertContains(page, "Ecole Imaginaire · Partage entre classes")
        self.assertNotContains(page, "École Ecole Imaginaire")
        self.assertContains(page, "Reprendre la synchronisation")
        page = self.client.get(espace, {"grist": nouveau})
        self.assertContains(page, "Confirmer le changement d’espace")
        donnees = {"grist": nouveau, "confirmer": "oui", "espace_attendu": ancien}
        page = self.client.post(espace, donnees)
        self.assertContains(page, "Confirmer le changement d’espace", status_code=400)
        partage = PartageGristClasse.objects.get(classe=self.classe)
        self.assertFalse(partage.actif)
        self.assertEqual(partage.url, ancien)
        self.assertEqual(self.client.post(espace, {**donnees, "changement": "autre-document"}).status_code, 302)
        partage.refresh_from_db()
        self.assertTrue(partage.actif)
        self.assertEqual(partage.url, nouveau)

    def test_preparer_retrait_suspend_uniquement_le_raccordement_confirme(self):
        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        lien = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        self.client.post(espace, {"grist": lien, "confirmer": "oui"})
        partage = PartageGristClasse.objects.get(classe=self.classe)
        donnees = {"action": "preparer-retrait", "identifiant_attendu": str(partage.identifiant),
                   "url_attendue": lien}
        self.assertEqual(self.client.post(espace, {**donnees, "url_attendue": "autre"}).status_code, 409)
        self.assertTrue(PartageGristClasse.objects.get(pk=partage.pk).actif)
        for _ in range(2):
            resultat = self.client.post(espace, donnees).json()
            self.assertEqual(resultat["identifiant"], str(partage.identifiant))
            self.assertEqual(resultat["api"], "https://grist.numerique.gouv.fr/o/docs/api/docs/document-fictif")
        self.assertEqual(self.client.get(reverse("synchroniser_grist")).json()["partages"], [])

    def modifier_licence_fixture(self, licence):
        self.a.source.licence = licence
        self.a.source.save(update_fields=["licence"])
        self.a.contenu["source"]["licence"] = licence
        type(self.a).objects.filter(pk=self.a.pk).update(contenu=self.a.contenu)

    def test_raccordement_reutilise_la_licence_confirmee_dans_le_partage(self):
        from .models import InformationsPartageReferentielClasse

        adoption = self.adopter()
        self.modifier_licence_fixture("")
        InformationsPartageReferentielClasse.objects.create(
            classe=self.classe, adoption=adoption, licences_sources=[""],
            donnees={"licence": "CC-BY-SA-4.0"},
        )
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        self.assertContains(self.client.get(espace), "sera partagée sous licence")
        reponse = self.client.post(espace, {
            "grist": "https://grist.numerique.gouv.fr/o/docs/document-fictif", "confirmer": "oui",
        })
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(PartageGristClasse.objects.get(classe=self.classe).licence, "CC-BY-SA-4.0")
        self.assertContains(self.client.get(espace), "Licence confirmée pour le partage")

    def test_licence_manquante_et_changement_de_licence_ne_bloquent_pas(self):
        self.adopter()
        self.modifier_licence_fixture("Non renseignée")
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        grist = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        self.assertContains(self.client.get(espace), "Licence d’origine non renseignée")
        reponse = self.client.post(espace, {"grist": grist, "confirmer": "oui", "nom_espace": "Équipe"})
        self.assertEqual(reponse.status_code, 302)
        partage = PartageGristClasse.objects.get(classe=self.classe)
        self.modifier_licence_fixture("CC-BY-4.0")
        from pwa.partage_grist import projection
        self.assertIn("CC-BY-4.0", projection(partage))

    def test_licence_peut_etre_renseignee_depuis_l_espace(self):
        self.adopter()
        self.modifier_licence_fixture("")
        url = reverse("paquets_referentiels_classe", args=[self.classe.pk])
        url += "?volet=exporter&depuis=espace&licence=1"
        requete = {"HTTP_HX_REQUEST": "true"}
        page = self.client.get(url, **requete)
        self.assertContains(page, 'id="licence-espace-partage"')
        self.assertNotContains(page, 'data-export-classe')
        choix = {**page.context["partage_classe"].initial, "action": "enregistrer-partage",
                 "licence": "CC-BY-SA-4.0"}
        resultat = self.client.post(url, choix, **requete)
        self.assertContains(resultat, "Licence enregistrée")
        self.assertFalse(PartageGristClasse.objects.exists())

    def test_invitation_prefill_sans_ecriture_puis_reouverture_sans_effet(self):
        self.adopter()
        invitation = reverse("invitation_grist")
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        grist = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        destination = self.client.get(invitation, {"grist": grist}, follow=True)
        self.assertContains(destination, grist)
        self.assertFalse(PartageGristClasse.objects.exists())
        self.assertContains(self.client.get(invitation, {"grist": "https://example.org/abc"}),
                            "Collez le lien", status_code=400)
        self.client.post(espace, {"grist": grist, "confirmer": "oui"})
        partage = PartageGristClasse.objects.get()
        identifiant = partage.identifiant
        self.client.post(espace, {"action": "suspendre"})
        self.assertRedirects(self.client.get(espace, {"grist": grist}), espace)
        self.assertRedirects(self.client.get(espace, {"grist": grist.replace("/o/docs", "")}), espace)
        partage.refresh_from_db()
        self.assertEqual(partage.identifiant, identifiant)
        self.assertFalse(partage.actif)

    def test_reprise_propose_un_nom_actuel_ou_saisi_et_conserve_le_nom_grist(self):
        from pwa.partage_grist import nom_espace_propose

        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        synchro = reverse("synchroniser_grist")
        champs = {"grist": "https://grist.numerique.gouv.fr/o/docs/document-fictif", "confirmer": "oui"}
        self.assertEqual(self.client.post(espace, {**champs, "nom_espace": "Ancien nom"}).status_code, 302)
        partage = PartageGristClasse.objects.get(classe=self.classe)
        identifiant = partage.identifiant

        for nom_saisi, attendu in (("Choix de la classe", "Choix de la classe"), ("", nom_espace_propose(self.classe))):
            with self.subTest(nom_saisi=nom_saisi):
                travail = self.client.get(synchro).json()["partages"][0]
                retrait = self.client.post(espace, {
                    "action": "preparer-retrait", "identifiant_attendu": travail["id"],
                    "url_attendue": champs["grist"],
                })
                self.assertEqual(retrait.status_code, 200)
                page = self.client.get(espace)
                self.assertContains(page, nom_espace_propose(self.classe))
                self.assertContains(page, "Si le document Grist a déjà un nom d’espace, il est conservé.")
                self.assertEqual(self.client.post(espace, {**champs, "nom_espace": nom_saisi}).status_code, 302)
                travail = self.client.get(synchro).json()["partages"][0]
                self.assertEqual(travail["nom_espace"], attendu)
                self.assertEqual(travail["id"], str(identifiant))
                reponse = self.client.post(synchro, {
                    "id": travail["id"], "api": travail["api"], "lignes": [],
                    "nom": "Nom commun lu dans Grist",
                }, content_type="application/json")
                self.assertEqual(reponse.status_code, 200)
                partage.refresh_from_db()
                self.assertEqual(partage.nom_espace, "Nom commun lu dans Grist")

    def test_invitation_conservee_par_le_parcours_de_connexion(self):
        self.client.logout()
        invitation = reverse("invitation_grist")
        reponse = self.client.get(invitation, {"grist": "https://grist.numerique.gouv.fr/document-fictif"})
        self.assertRedirects(reponse, reverse("connexion"))
        self.assertTrue(self.client.session["suivant"].startswith(invitation + "?grist="))

    def test_journal_equipe_offline_et_fusion_apres_reception_des_branches(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .models import ContributionReferentielEquipe
        from .services.journal_referentiel_equipe import contribution, identifiant_contribution
        from .services.paquets_referentiels import empaqueter
        from .tests_import_sources_referentiels import document

        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        adresse = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        self.client.post(espace, {"grist": adresse, "confirmer": "oui"})
        equipe = reverse("referentiel_equipe_grist", args=[self.classe.pk])
        transfert = reverse("transfert_equipe_grist", args=[self.classe.pk]) + "?espace=document-fictif"
        depart = document()
        fichier = SimpleUploadedFile("equipe.zip", empaqueter(depart))
        self.assertRedirects(self.client.post(equipe, {"action": "ajouter", "paquet": fichier}), equipe)
        base = self.client.get(transfert).json()["a_envoyer"][0]
        self.assertEqual(ContributionReferentielEquipe.objects.count(), 1)
        self.assertFalse(ContributionReferentielEquipe.objects.get().envoyee)
        publier = {"action": "preparer-publication-grist", "edition": base["empreinte"]}
        self.assertEqual(self.client.post(equipe, publier).status_code, 400)
        self.assertEqual(self.client.post(transfert, base, content_type="application/json").status_code, 200)
        publication = self.client.post(equipe, publier).json()
        self.assertEqual(publication["api"], "https://grist.numerique.gouv.fr/o/docs/api/docs/document-fictif")
        self.assertEqual(publication["reference"], "equipe-grist-document-fictif")
        self.assertEqual(json.loads(publication["contenu"])["version"], base["empreinte"])

        têtes = []
        for n in (3, 2):
            doc = document(version=str(n))
            doc["domaines"][0]["competences"].append(
                {"identite": f"ajout-{n}", "code": f"A{n}", "libelle": f"Ajout {n}", "niveau": "PS"},
            )
            edition = contribution([base["empreinte"]], doc)
            cle = identifiant_contribution(edition)
            têtes.append(cle)
            for _ in range(2):
                self.assertEqual(self.client.post(transfert, {"edition": edition, "empreinte": cle},
                                                  content_type="application/json").status_code, 200)
        self.assertEqual(ContributionReferentielEquipe.objects.count(), 3)
        self.assertRedirects(self.client.post(equipe, {"action": "fusionner", "parent": sorted(têtes)}), equipe)
        a_envoyer = self.client.get(transfert).json()["a_envoyer"]
        self.assertEqual(len(a_envoyer), 1)
        fusion = a_envoyer[0]["edition"]
        self.assertEqual(fusion["parents"], sorted(têtes))
        self.assertEqual({c["identite"] for c in fusion["document"]["domaines"][0]["competences"]},
                         {"oser-parler", "ajout-2", "ajout-3"})
        self.assertEqual(VersionReferentiel.objects.count(), 1)
        self.assertRedirects(self.client.post(equipe, {"action": "catalogue", "edition": a_envoyer[0]["empreinte"]}),
                             equipe)
        self.assertEqual(VersionReferentiel.objects.filter(source__identifiant_diffusion="equipe-grist-document-fictif").count(), 1)
        self.assertEqual(self.client.get(transfert.replace("document-fictif", "autre-document")).status_code, 409)

    @override_settings(ROOT_URLCONF="carnet.urls")
    def test_routes_partage_communes_en_mode_binaire_et_protegees_sur_serveur(self):
        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        self.assertContains(self.client.get(espace), "Rejoindre l’espace de partage")
        with self.settings(MODE_LOCAL=False, MODE_PWA=False):
            self.assertEqual(self.client.get(espace).status_code, 404)


    @override_settings(ROOT_URLCONF="carnet.urls", MODE_LOCAL=False, MODE_PWA=False, GRIST_PARTAGE_SERVEUR=True)
    def test_serveur_peut_rejoindre_un_journal_grist(self):
        self.adopter()
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        equipe = reverse("referentiel_equipe_grist", args=[self.classe.pk])
        self.assertContains(self.client.get(equipe), "Créer le référentiel d’équipe")
        adresse = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        self.assertEqual(self.client.post(espace, {"grist": adresse, "confirmer": "oui"}).status_code, 302)
        suivis = reverse("suivis_referentiels_classe", args=[self.classe.pk])
        from urllib.parse import urlencode

        page = self.client.get(suivis)
        invitation = reverse("invitation_grist")
        for usage in ({}, {"usage": "suivre"}):
            lien = f'{invitation}?{urlencode({"grist": adresse, **usage})}'
            self.assertContains(page, lien.replace("&", "&amp;"))
            self.assertEqual(self.client.get(lien).status_code, 302)
        self.assertContains(page, ">Réglages</summary>")
        self.assertRedirects(self.client.post(equipe, {"action": "initialiser"}), equipe)
        travaux = self.client.get(reverse("synchroniser_grist")).json()["partages"]
        transfert = travaux[0]["transfert_equipe"]
        self.assertEqual(len(self.client.get(transfert).json()["a_envoyer"]), 1)

    def test_raccordement_integre_preserve_le_formulaire_et_rouvre_la_rubrique(self):
        self.adopter()
        suivis = reverse("suivis_referentiels_classe", args=[self.classe.pk])
        action = reverse("espace_grist_classe", args=[self.classe.pk]) + "?depuis=catalogues"
        grist = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        page = self.client.post(action, {"grist": grist})
        self.assertRegex(page.content.decode(), r"<h1(?:\s[^>]*)?>Catalogues et partage</h1>")
        self.assertContains(page, 'id="espace-partage" open', status_code=400)
        self.assertContains(page, "Cochez cette case pour confirmer", status_code=400)
        self.assertContains(page, grist, status_code=400)
        self.assertRedirects(self.client.post(action, {"grist": grist, "confirmer": "oui"}),
                             suivis + "?espace=1#espace-partage")
        page = self.client.get(suivis, {"espace": 1})
        self.assertContains(page, 'id="referentiels-espace-document-fictif" open')
        self.assertContains(page, "Premier envoi en attente")
        self.assertContains(page, ">Réglages</summary>")

    def test_ariane_et_confirmation_du_partage(self):
        self.adopter()
        suivis = reverse("suivis_referentiels_classe", args=[self.classe.pk])
        espace = reverse("espace_grist_classe", args=[self.classe.pk])
        page = self.client.get(suivis)
        self.assertContains(page, '<li aria-current="page">Catalogues et partage</li>')
        ariane = page.content.decode().split('aria-label="Fil d’Ariane"', 1)[1].split("</nav>", 1)[0]
        self.assertIn("Compétences", ariane)
        self.assertNotIn("Réglages du référentiel", ariane)
        page = self.client.get(espace)
        self.assertContains(page, "Nom si l’espace n’est pas encore nommé")
        self.assertContains(page, "Laissez le champ vide pour utiliser")
        erreur = self.client.post(espace, {"grist": "https://grist.numerique.gouv.fr/document-fictif"})
        self.assertContains(erreur, "Cochez cette case pour confirmer", status_code=400)
        self.assertContains(erreur, 'aria-required="true" aria-invalid="true"', status_code=400)
        self.assertFalse(PartageGristClasse.objects.exists())

    @override_settings(ROOT_URLCONF="carnet.urls", MODE_LOCAL=False, MODE_PWA=False)
    def test_edition_directe_du_referentiel_equipe_sur_le_serveur(self):
        from .models import ContributionReferentielEquipe
        from .services.journal_referentiel_equipe import terminaisons

        adoption = self.adopter()
        equipe = reverse("referentiel_equipe_grist", args=[self.classe.pk])
        self.assertRedirects(self.client.post(equipe, {"action": "initialiser"}), equipe)
        base = ContributionReferentielEquipe.objects.get()
        self.assertEqual(base.document_grist, "")
        self.assertRedirects(self.client.post(equipe, {
            "action": "ajouter-competence", "parent": base.empreinte, "rubrique": "LANG",
            "libelle": "Ajout commun", "niveau": "GS",
        }), equipe)
        modifiee = ContributionReferentielEquipe.objects.exclude(pk=base.pk).get()
        competence = next(c for c in modifiee.edition["document"]["domaines"][0]["competences"]
                          if c["libelle"] == "Ajout commun")
        self.assertRedirects(self.client.post(equipe, {
            "action": "modifier-competence", "parent": modifiee.empreinte,
            "reference": competence["identite"], "libelle": "Ajout renommé", "niveau": "GS",
        }), equipe)
        page = self.client.get(equipe)
        self.assertContains(page, "Ajout renommé")
        editions = dict(ContributionReferentielEquipe.objects.values_list("empreinte", "edition"))
        nouvelle = editions[terminaisons(editions)[0]]["document"]
        self.assertTrue(any(c["identite"] == competence["identite"] and c["libelle"] == "Ajout renommé"
                            for c in nouvelle["domaines"][0]["competences"]))
        adoption.refresh_from_db()
        self.assertTrue(adoption.courante)

    def test_invitation_suivi_prefill_sans_raccorder_la_classe(self):
        self.client.force_login(self.direction)
        invitation = reverse("invitation_grist")
        grist = "https://grist.numerique.gouv.fr/o/docs/document-fictif"
        page = self.client.get(invitation, {"grist": grist, "usage": "suivre"}, follow=True)
        self.assertContains(page, f'value="{grist}"')
        self.assertContains(page, 'id="ajouter-catalogue" open')
        self.assertFalse(PartageGristClasse.objects.exists())
