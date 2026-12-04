from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.urls import reverse

from .models import AdaptationCompetence, AdoptionReferentiel, Classe, Competence, Eleve, EtatAnnuelObservation, Observation, Scolarite, Trace, TraceCommune, VersionSourceEcole
from .presentation import illustration_effective, propositions
from .referentiels import arbre_competences, observations_annee
from .services.adoption_bases_referentiels import apercu_adoption, adopter_base
from .services.choix_bases_referentiels import publier_choix_application
from .services.cloture_referentiels import clore
from .services.contextes_referentiels import usage_pour_saisie
from .services.pedagogie import modifier_etat
from .services.reprise_referentiels import reprendre
from .tests import Base
from .tests_import_sources_referentiels import document, importer


class AdoptionBases(Base):
    def setUp(self):
        super().setUp()
        reprendre(self.ecole.pk)
        doc = document()
        doc["domaines"][0]["competences"][0].update(icone="parler", formulations=[{"code": "p1", "texte": "<prénom> prend la parole."}])
        self.a = importer(doc)[0]
        self.b = importer(document("autre-fictive"))[0]
        publier_choix_application(annee=self.classe.annee_scolaire, versions_ids=[self.a.pk, self.b.pk],
            proposee_id=self.a.pk, revision_attendue=0)
        self.entrer()

    def adopter(self, version=None):
        version = version or self.a
        apercu = apercu_adoption(utilisateur=self.enseignant, classe=self.classe, version_id=version.pk)
        if apercu["garde"]["niveau"] == "rouge" and not apercu["meme"]:
            from .fixtures_garde_fous import ouvrir_exception_fictive
            ouvrir_exception_fictive(self.classe)
            apercu = apercu_adoption(utilisateur=self.enseignant, classe=self.classe, version_id=version.pk)
        return adopter_base(utilisateur=self.enseignant, classe=self.classe, version_id=version.pk,
            revisions_attendues=apercu["revisions"], adoption_attendue=apercu["adoption_id"],
            garde_attendue=apercu["garde"]["empreinte"])

    def test_deplacement_catalogue_local_et_retour_filtre(self):
        from .exports_classe import selection_classe
        from .models import Domaine, SousDomaine
        from .referentiels import contenu_adoption
        from .services.rubriques import enregistrer_rubrique

        adoption = self.adopter()
        competence = adoption.usages.get().competence
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=competence, statut="reussi")
        originale = competence.domaine_id
        options = dict(adoption_id=adoption.pk, rubrique_id=None, ordre=1, masquee=False)
        enregistrer_rubrique(self.enseignant, self.classe, genre="domaine", domaine_id=None, nom="Atelier", **options)
        domaine = Domaine.objects.get(nom="Atelier")
        enregistrer_rubrique(self.enseignant, self.classe, genre="sous_domaine", domaine_id=domaine.pk,
                             nom="Oral", **options)
        groupe = SousDomaine.objects.get(domaine=domaine)
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        params = {"q": "parle", "domaine": "Langage", "deplacement": competence.pk}
        page = self.client.get(catalogue, params)
        self.assertContains(page, "Emplacement actuel · Langage")
        url = page.wsgi_request.get_full_path()
        reponse = self.client.post(url, {"domaine": domaine.pk, "sous_domaine": groupe.pk,
            "jeton": page.context["deplacement"]["jeton"]}, follow=True)
        self.assertContains(reponse, "Déplacée vers Atelier → Oral.")
        self.assertContains(reponse, "Voir dans la rubrique")
        self.assertIn("q=parle", reponse.context["url_deplacement"])
        ligne = next(c for c in contenu_adoption(adoption)["competences"] if c["id"] == competence.pk)
        self.assertEqual((ligne["domaine_id"], ligne["sous_domaine_id"]), (domaine.pk, groupe.pk))
        competence.refresh_from_db()
        self.assertEqual(competence.domaine_id, originale)
        self.assertTrue(Observation.objects.filter(competence=competence, statut="reussi").exists())
        selection, _ = selection_classe(self.classe, self.enseignant)
        self.assertTrue(SousDomaine.objects.filter(selection[SousDomaine], pk=groupe.pk).exists())

    def test_catalogue_masque_et_reaffiche_une_competence_ciblee(self):
        from .models import EleveApprentissage
        from .referentiels import competence_saisissable
        from .services.ajouts_referentiels import creer_ajout
        from .services.suivi_libre import associer

        adoption = self.adopter()
        locale = creer_ajout(utilisateur=self.enseignant, ecole=self.ecole, annee=self.classe.annee_scolaire,
            classe=self.classe, adoption_attendue=adoption.pk, domaine_id=adoption.contenu["domaines"][0]["id"],
            libelle="J’écoute mon voisin", niveau="PS", suivi_libre=True)
        associer(utilisateur=self.enseignant, classe=self.classe, locale=locale, ids=[self.eleve.pk],
                 adoption_attendue=adoption.pk)
        competence = locale.competence
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=competence, statut="reussi")
        url = reverse("catalogue_competences", args=[self.classe.pk])
        action = {"action": "visibilite_catalogue", "competence": competence.pk, "adoption": adoption.pk}
        self.assertRedirects(self.client.post(url, {**action, "visibilite": "masquer", "revision": 0}), f"{url}?masquee={competence.pk}")
        self.assertContains(self.client.get(url, {"masquee": competence.pk}), "Voir la compétence retirée du suivi")
        self.assertNotContains(self.client.get(url), competence.libelle)
        filtre = f"{url}?inclure_competences_masquees=1"
        self.assertContains(self.client.get(filtre), competence.libelle)
        self.assertContains(self.client.get(filtre), "Remettre dans le suivi")
        self.assertFalse(competence_saisissable(self.classe, competence, eleve=self.eleve))
        self.assertRedirects(self.client.post(filtre, {**action, "visibilite": "reafficher", "revision": 1}), f"{filtre}#c{competence.pk}")
        self.assertTrue(competence_saisissable(self.classe, competence, eleve=self.eleve))
        self.assertTrue(EleveApprentissage.objects.filter(disponibilite__locale=locale, active=True).exists())
        self.assertTrue(Observation.objects.filter(competence=competence, statut="reussi").exists())

    def test_saisie_collective_cree_seulement_sans_correspondance(self):
        self.adopter()
        url = reverse("choisir_competence", args=[self.classe.pk])
        page = self.client.get(url, {"q": "parlé", "niveau": "GS", "fragment": 1})
        self.assertEqual(page.headers["X-Petits-Pas-Catalogue"], "1")
        self.assertContains(page, "Des correspondances sont accessibles avec d’autres filtres ou dans une autre source.")
        self.assertFalse(page.context["creer_en_priorite"])
        page = self.client.get(url, {"q": "zqjx inventée"})
        self.assertContains(page, "Créer « zqjx inventée »")
        self.assertNotContains(page, "Configurer le référentiel de la classe")
        creation = self.client.get(page.context["url_creation"])
        self.assertEqual(creation.context["form"].initial["libelle"], "zqjx inventée")
        self.assertContains(creation, f"{url}?q=")
        page = self.client.get(url, {"q": "parlé"})
        self.assertContains(page, 'class="repartition-observations"')
        self.assertContains(page, "Tout déplier")
        self.assertNotContains(page, "Voir le suivi")
        detail = self.client.get(page.context["lignes"][0]["url"])
        self.assertEqual(detail.context["ariane"][-1][1],
                         page.context["url_resultats"] + f'#c{page.context["lignes"][0]["competence"].pk}')

    def test_catalogue_ecarte_la_creation_si_le_libelle_existe_hors_section(self):
        adoption = self.adopter()
        competence = adoption.usages.get().competence
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        page = self.client.get(catalogue, {"q": competence.libelle.upper() + " !", "niveau": "GS"})
        self.assertNotContains(page, "Retirer le filtre Grande section")
        self.assertEqual(page.context["section_choisie"], "GS")
        self.assertNotContains(page, "Périmètre")
        self.assertFalse(page.context["creation_proposee"])
        nom, url = page.context["recherches_elargies"][0]
        self.assertIn("Petite section", nom)
        self.assertIn("niveau=PS", url)
        retrouvee = self.client.get(url)
        self.assertContains(retrouvee, "Voir le suivi")
        self.assertIn("niveau=GS", retrouvee.context["recherche_initiale"])
        self.assertIn("niveau%3DGS", retrouvee.context["lignes"][0]["modifier"])
        self.assertContains(self.client.get(catalogue, {"q": "parlé"}), "Créer une compétence distincte")
        self.assertContains(self.client.get(catalogue, {"q": "Assemble une mosaïque de galets"}),
                            "Créer « Assemble une mosaïque de galets »")

    def test_catalogue_retrouve_la_recherche_initiale_apres_correction_de_section(self):
        from .services.ajouts_referentiels import creer_ajout

        adoption = self.adopter()
        locale = creer_ajout(utilisateur=self.enseignant, ecole=self.ecole,
            annee=self.classe.annee_scolaire, classe=self.classe, adoption_attendue=adoption.pk,
            domaine_id=adoption.contenu["domaines"][0]["id"], libelle="Je trie des galets", niveau="PS")
        classe = self.client.get(reverse("classe_detail", args=[self.classe.pk]))
        self.assertNotContains(classe, "Réglages du référentiel")
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        page = self.client.get(catalogue, {"q": locale.competence.libelle, "niveau": "GS"})
        self.assertContains(page, "Réglages du référentiel")
        self.assertFalse(page.context["creation_proposee"])
        _, url = page.context["recherches_elargies"][0]
        retrouvee = self.client.get(url)
        modifier = retrouvee.context["lignes"][0]["modifier"]
        jeton = self.client.get(modifier).context["jeton"]
        resultat = self.client.post(modifier, {"action": "classement", "jeton": jeton, "niveau": "GS",
            "domaine": locale.competence.domaine_id, "sous_domaine": ""})
        initiale = page.context["url_resultats"]
        self.assertRedirects(resultat, initiale + f"#c{locale.competence_id}")
        corrigee = self.client.get(initiale)
        self.assertContains(corrigee, f'id="c{locale.competence_id}"')
        self.assertContains(corrigee, "Voir le suivi")

    def test_rubriques_classe_activation_masquage_et_cloture(self):
        from .exports_classe import selection_classe
        from .models import CompetenceLocale, Domaine, RubriqueClasse, SousDomaine
        from .referentiels import contenu_adoption
        adoption = self.adopter()
        from .navigation import lien

        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        retour = catalogue + "?q=introuvable&niveau=GS"
        page = self.client.get(retour)
        self.assertContains(page, "Organiser les rubriques")
        url = page.context["url_organisation"]
        self.assertRedirects(self.client.get(reverse("gerer_rubriques", args=[self.classe.pk])),
                             lien("catalogue_competences", self.classe.pk, organiser=1, retour=catalogue))
        mode = self.client.get(url)
        self.assertNotContains(mode, 'type="search"')
        self.assertContains(mode, "Terminer l’organisation")
        self.assertIn("q=introuvable", mode.context["terminer_organisation"])
        base = {"adoption_id": adoption.pk, "ordre": 2}
        self.assertRedirects(self.client.post(url, {**base, "genre": "domaine", "nom": "Projets"}), url)
        domaine = Domaine.objects.get(nom="Projets")
        self.assertContains(self.client.get(url), "Projets")
        self.assertRedirects(self.client.post(url, {**base, "genre": "sous_domaine", "domaine_id": domaine.pk,
            "nom": "Jardin"}), url)
        sous = SousDomaine.objects.get(domaine=domaine)
        self.assertTrue(RubriqueClasse.objects.filter(classe=self.classe, sous_domaine=sous, creee=True).exists())
        collectif = reverse("choisir_competence", args=[self.classe.pk])
        page = self.client.get(collectif)
        self.assertContains(page, f'data-rubrique-cle="s-{domaine.pk}-{sous.pk}" open')
        rubrique = next(r for r in page.context["rubriques"] if r["id"] == domaine.pk)
        groupe = next(g for g in rubrique["groupes"] if g["id"] == sous.pk)
        creation = self.client.get(groupe["ajout_url"])
        self.assertEqual(creation.context["form"].initial["portee"], "classe")
        self.assertEqual(creation.context["form"]["domaine"].value(), str(domaine.pk))
        self.assertEqual(creation.context["form"]["sous_domaine"].value(), str(sous.pk))
        self.assertFalse(creation.context["form"]["reussite"].value())
        auto = self.client.get(page.context["url_creation"])
        self.assertTemplateUsed(auto, "suivi/suivi_libre.html")
        self.assertContains(auto, "Choisir qui suivra cette compétence", count=1)
        self.assertContains(auto, 'data-choisir-image="om-livre"')
        self.assertNotContains(auto, "Retrouver une compétence déjà créée")
        self.assertNotContains(page, "Suivre pour les élèves sélectionnés")
        self.assertContains(page, 'class="bouton discret" data-creation-competence')

        self.assertContains(page, "+ Créer une compétence")
        self.assertNotContains(self.client.get(collectif, {"q": "zzz"}), 'data-rubrique-cle="s-')

        post = self.client.post(groupe["ajout_url"], {
            "jeton": creation.context["form"]["jeton"].value(), "portee": "classe",
            "domaine": domaine.pk, "sous_domaine": sous.pk, "niveau": "PS", "libelle": "Je plante une graine",
        })
        self.assertEqual(post.status_code, 302)
        ajout = CompetenceLocale.objects.get(competence__libelle="Je plante une graine")
        self.assertTrue(post.url.startswith(reverse("saisie_competence", args=[self.classe.pk, ajout.competence_id])))
        trouve = self.client.get(collectif, {"q": "graine"})
        rubrique = next(r for r in trouve.context["rubriques"] if r["id"] == domaine.pk)
        groupe = next(g for g in rubrique["groupes"] if g["id"] == sous.pk)
        preselection = self.client.get(groupe["ajout_url"]).context["form"]
        self.assertEqual(preselection["libelle"].value(), "graine")
        self.assertEqual(preselection["sous_domaine"].value(), str(sous.pk))
        self.assertEqual(ajout.competence.sous_domaine_id, sous.pk)
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=ajout.competence, statut="reussi")
        self.assertRedirects(self.client.post(url, {**base, "genre": "domaine", "rubrique_id": domaine.pk,
            "nom": "Projets collectifs", "ordre": 1, "masquee": "on"}), url + f"#domaine-{domaine.pk}")
        collectif = reverse("choisir_competence", args=[self.classe.pk])
        self.assertNotContains(self.client.get(collectif), "Je plante une graine")
        self.assertContains(self.client.get(collectif, {"inclure_masquees": 1}), "Je plante une graine")
        catalogue_masquees = self.client.get(catalogue, {"inclure_masquees": 1, "niveau": "tous"})
        self.assertContains(catalogue_masquees, 'data-rubrique-etat="masquee"')
        self.assertContains(catalogue_masquees, 'data-rubrique-etat="masquee-parente"')
        self.assertTrue(Observation.objects.filter(competence=ajout.competence, statut="reussi").exists())
        self.assertEqual(next(d["nom"] for d in contenu_adoption(adoption)["domaines"] if d["id"] == domaine.pk),
                         "Projets collectifs")
        self.assertEqual(Domaine.objects.get(pk=domaine.pk).nom, "Projets")
        selection, _ = selection_classe(self.classe, self.enseignant)
        self.assertEqual(RubriqueClasse.objects.filter(selection[RubriqueClasse]).count(), 2)
        self.assertTrue(SousDomaine.objects.filter(selection[SousDomaine], pk=sous.pk).exists())
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            finale = clore(utilisateur=self.enseignant, classe=self.classe)
        self.assertTrue(any(d["nom"] == "Projets collectifs" for d in finale.etat_final["contenu"]["domaines"]))
        self.assertEqual(self.client.post(url, {**base, "genre": "domaine", "nom": "Trop tard"}).status_code, 400)

    def test_creation_depuis_la_recherche_collective_ouvre_la_saisie(self):
        from .models import CompetenceLocale
        from .navigation import lien

        adoption = self.adopter()
        url = reverse("choisir_competence", args=[self.classe.pk])
        texte = "Je reconnais le romarin"
        page = self.client.get(url, {"q": texte, "niveau": "tous"})
        action = page.context["url_creation"]
        form = self.client.get(action).context["form"]
        resultat = self.client.post(action, {
            "jeton": form["jeton"].value(), "libelle": texte, "portee": "classe",
            "domaine": adoption.contenu["domaines"][0]["id"], "niveau": "PS",
        })
        competence = CompetenceLocale.objects.get(competence__libelle=texte).competence
        retour = lien("choisir_competence", self.classe.pk, repere_competence=1, niveau="tous",
                      ancre=f"c{competence.pk}")
        self.assertRedirects(resultat, lien("saisie_competence", self.classe.pk, competence.pk, retour=retour))
        self.assertContains(self.client.get(retour), texte)

    def test_creation_depuis_une_sous_rubrique_vide_du_catalogue(self):
        from .models import Domaine, SousDomaine
        from .services.rubriques import enregistrer_rubrique

        adoption = self.adopter()
        options = {"adoption_id": adoption.pk, "rubrique_id": None, "ordre": None, "masquee": None}
        enregistrer_rubrique(self.enseignant, self.classe, genre="domaine", nom="Jardin",
                             domaine_id=None, **options)
        domaine = Domaine.objects.get(nom="Jardin")
        enregistrer_rubrique(self.enseignant, self.classe, genre="sous_domaine", nom="Semis",
                             domaine_id=domaine.pk, **options)
        sous = SousDomaine.objects.get(domaine=domaine, nom="Semis")
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        page = self.client.get(catalogue, {"niveau": "tous"})
        self.assertContains(page, "Semis")
        emplacement = page.context["ajouts_rubriques"][domaine.pk]
        self.assertContains(page, f'href="{emplacement["ajout_url"].replace("&", "&amp;")}"')
        url = emplacement["groupes"][sous.pk]["ajout_url"]
        self.assertContains(page, f'href="{url.replace("&", "&amp;")}"')
        creation = self.client.get(url)
        self.assertEqual(creation.context["form"].initial["domaine"], str(domaine.pk))
        self.assertEqual(creation.context["form"].initial["sous_domaine"], str(sous.pk))
        self.assertEqual(creation.context["form"].initial["portee"], "classe")
        self.assertEqual(creation.context["form"].initial["libelle"], "")
        self.assertNotContains(self.client.get(catalogue, {"q": "introuvable"}), "Semis")
        self.assertNotContains(self.client.get(catalogue, {"source": f"version-{self.b.pk}"}),
                               "data-ajout-dans-rubrique")
        enregistrer_rubrique(self.enseignant, self.classe, genre="sous_domaine", nom=None,
                             domaine_id=domaine.pk, **{**options, "rubrique_id": sous.pk, "masquee": True})
        self.assertNotIn(sous.pk, self.client.get(catalogue, {"inclure_masquees": 1})
                         .context["ajouts_rubriques"][domaine.pk]["groupes"])

    def test_deplacer_sous_rubrique_preserve_son_identite(self):
        from .models import Domaine, SousDomaine
        from .referentiels import contenu_adoption
        from .services.ajouts_referentiels import classement_local, creer_ajout

        adoption = self.adopter()
        url = reverse("catalogue_competences", args=[self.classe.pk]) + "?organiser=1"
        base = {"adoption_id": adoption.pk}
        for nom in ("Projets", "Jardinage"):
            self.assertEqual(self.client.post(url, {**base, "genre": "domaine", "nom": nom}).status_code, 302)
        origine = Domaine.objects.get(nom="Projets")
        destination = Domaine.objects.get(nom="Jardinage")
        self.assertEqual(self.client.post(url, {**base, "genre": "sous_domaine", "nom": "Semis",
                                              "domaine_id": origine.pk}).status_code, 302)
        sous = SousDomaine.objects.get(domaine=origine, nom="Semis")
        locale = creer_ajout(utilisateur=self.enseignant, ecole=self.classe.ecole, annee=self.classe.annee_scolaire,
                            classe=self.classe, adoption_attendue=adoption.pk, domaine_id=origine.pk,
                            sous_domaine_id=sous.pk, libelle="Je sème des radis", niveau="PS")
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=locale.competence, statut="reussi")
        mouvement = {**base, "action": "rattacher", "domaine_id": origine.pk, "rubrique_id": sous.pk,
                     "destination_id": destination.pk}
        self.assertEqual(self.client.post(url, mouvement).status_code, 302)
        self.assertEqual(self.client.post(url, mouvement).status_code, 400)
        contenu = contenu_adoption(adoption)
        self.assertIn(sous.pk, [s["id"] for s in contenu["sous_domaines"] if s["domaine_id"] == destination.pk])
        self.assertEqual(SousDomaine.objects.get(pk=sous.pk).domaine_id, origine.pk)
        competence = next(c for c in contenu["competences"] if c["id"] == locale.competence_id)
        self.assertEqual((competence["domaine_id"], competence["sous_domaine_id"]), (destination.pk, sous.pk))
        self.assertTrue(Observation.objects.filter(competence=locale.competence, statut="reussi").exists())
        self.assertEqual(classement_local(self.classe.ecole, [contenu], destination.pk, sous.pk, True, self.classe),
                         (origine, sous))

    def test_ajout_local_est_affiche_dans_la_rubrique_de_la_base(self):
        from .services.ajouts_referentiels import creer_ajout

        adoption = self.adopter()
        domaine = adoption.contenu["domaines"][0]
        ajout = creer_ajout(utilisateur=self.enseignant, ecole=self.ecole, annee=self.classe.annee_scolaire,
            classe=self.classe, adoption_attendue=adoption.pk, domaine_id=domaine["id"], sous_domaine_id=None,
            libelle="Je parle à distance", niveau="PS")
        self.assertNotEqual(ajout.competence.domaine_id, domaine["id"])
        collectif = reverse("choisir_competence", args=[self.classe.pk])
        page = self.client.get(collectif)
        self.assertContains(page, f'<h3>{domaine["nom"]}</h3>', count=1, html=True)
        self.assertContains(page, ajout.competence.libelle)
        self.assertNotContains(page, "Ajouts —")
        rubriques = reverse("gerer_rubriques", args=[self.classe.pk])
        self.assertEqual(self.client.post(rubriques, {"adoption_id": adoption.pk, "genre": "domaine",
            "rubrique_id": domaine["id"], "operation": "visibilite", "masquee": 1}).status_code, 302)
        self.assertNotContains(self.client.get(collectif), ajout.competence.libelle)

    def test_reordonner_rubriques_par_bouton_et_par_glisser(self):
        from .models import RubriqueClasse
        from .referentiels import contenu_adoption

        adoption = self.adopter()
        url = reverse("gerer_rubriques", args=[self.classe.pk]) + "?ordre=1"
        base = {"adoption_id": adoption.pk, "genre": "domaine"}
        for nom in ("Projets", "Ateliers"):
            self.assertEqual(self.client.post(url, {**base, "nom": nom, "operation": "nom"}).status_code, 302)
        domaines = contenu_adoption(adoption)["domaines"]
        premier, projets, ateliers = [d["id"] for d in domaines]
        avant = ",".join(str(d["id"]) for d in domaines)
        self.assertEqual(self.client.post(url, {**base, "operation": "visibilite",
            "rubrique_id": ateliers, "masquee": "on"}).status_code, 302)
        monter = {**base, "rubrique_id": ateliers, "ordre_initial": avant, "action": "monter"}
        self.assertEqual(self.client.post(url, monter).status_code, 302)
        self.assertContains(self.client.post(url, monter), "L’ordre a changé", status_code=400)
        self.assertEqual([d["id"] for d in contenu_adoption(adoption)["domaines"]], [premier, ateliers, projets])
        glisser = {**monter, "action": "glisser", "ordre_initial": f"{premier},{ateliers},{projets}"}
        self.assertContains(self.client.post(url, {**glisser, "cible_id": 999999}),
                            "au même niveau", status_code=400)
        self.assertEqual(self.client.post(url, {**glisser, "cible_id": projets, "apres": "1"}).status_code, 302)
        self.assertEqual([d["id"] for d in contenu_adoption(adoption)["domaines"]], [premier, projets, ateliers])
        self.assertTrue(RubriqueClasse.objects.get(classe=self.classe, domaine_id=ateliers).masquee)

    def test_recherche_dynamique_reutilise_les_resultats_et_le_contexte(self):
        adoption = self.adopter()
        domaine = adoption.contenu["domaines"][0]
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        criteres = {"q": "parlé", "ajouter": 1, "classement": domaine["id"], "eleve": self.eleve.pk}
        page = self.client.get(catalogue, criteres)
        fragment = self.client.get(catalogue, {**criteres, "fragment": 1})
        self.assertEqual(fragment.headers["X-Petits-Pas-Catalogue"], "1")
        self.assertTemplateUsed(page, "suivi/partiels/catalogue_resultats.html")
        self.assertContains(fragment, "Je parle")
        self.assertNotContains(fragment, "<!doctype html>")
        self.assertEqual(fragment.context["domaine"], domaine["nom"])
        creation = self.client.get(fragment.context["url_creation"])
        self.assertEqual(creation.context["form"].initial["eleves"], [self.eleve.pk])
        self.assertEqual(creation.context["form"].initial["libelle"], "parlé")
        self.assertEqual(creation.context["form"]["domaine"].value(), str(domaine["id"]))

    def test_cocher_tous_les_eleves_ninclut_pas_les_futurs_inscrits(self):
        from .referentiels import competence_saisissable
        competence = self.adopter().usages.get().competence
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        url = f"{catalogue}?ajouter=1&collectif=1&selection={competence.pk}"
        form = self.client.get(url).context["form"]
        self.assertEqual(form["portee"].value(), "eleves")
        self.assertEqual(form["eleves"].value(), [self.eleve.pk])
        self.assertEqual(self.client.post(url, {"jeton": form["jeton"].value(),
            "portee": "eleves", "eleves": [self.eleve.pk]}).status_code, 302)
        nouveau = Eleve.objects.create(ecole=self.ecole, prenom="Camille")
        Scolarite.objects.create(eleve=nouveau, classe=self.classe, annee_scolaire=self.classe.annee_scolaire, niveau="PS")
        self.assertFalse(competence_saisissable(self.classe, competence, eleve=nouveau))
        form = self.client.get(url).context["form"]
        self.assertEqual(self.client.post(url, {"jeton": form["jeton"].value(),
            "portee": "classe"}).status_code, 302)
        self.assertTrue(competence_saisissable(self.classe, competence, eleve=nouveau))
        self.assertFalse(Observation.objects.exists())

    def test_ajouter_depuis_un_autre_referentiel_autorise(self):
        adoption = self.adopter()
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        url = f"{catalogue}?source=version-{self.b.pk}"
        reference = self.b.definitions.get().identite.identifiant
        self.assertContains(self.client.get(url), "Ajouter au suivi")
        reponse = self.client.post(url, {"action": "ajouter_depuis_source",
            "adoption": adoption.pk, "reference": reference})
        regle = AdaptationCompetence.objects.get(classe=self.classe)
        self.assertRedirects(reponse, url + f"#c{regle.competence_id}")
        self.assertTrue(regle.ajout)
        self.assertEqual(regle.competence.origine_source.identite.source_id, self.b.source_id)
        self.assertEqual(usage_pour_saisie(self.classe, regle.competence).adoption_id, adoption.pk)
        self.assertFalse(Observation.objects.exists())
        self.assertEqual(self.client.get(f"{catalogue}?source=version-99999").status_code, 403)

    def test_reprendre_une_competence_dune_classe_accessible(self):
        adoption = self.adopter()
        destination = self.classe
        autre = Classe.objects.create(ecole=self.ecole, nom="Autre classe", annee_scolaire=destination.annee_scolaire)
        affectation = self.affecter_enseignant(autre)
        autre.activer()
        self.classe = autre
        origine = self.adopter(self.b)
        self.classe = destination
        competence = origine.usages.get().competence
        url = reverse("catalogue_competences", args=[destination.pk]) + f"?source=classe-{autre.pk}"
        self.assertContains(self.client.get(url), competence.libelle)
        self.assertRedirects(self.client.post(url, {"action": "ajouter_depuis_source",
            "adoption": adoption.pk, "reference": str(competence.pk)}), url + f"#c{competence.pk}")
        self.assertEqual(AdaptationCompetence.objects.get(classe=destination).competence_id, competence.pk)
        from .referentiels import contenu_adoption
        from .services.adaptations_referentiels import enregistrer_adaptation

        enregistrer_adaptation(utilisateur=self.enseignant, ecole=self.ecole, annee=autre.annee_scolaire,
            classe=autre, competence=competence, libelle="Reformulation commune", visible=None,
            adoption_attendue=origine.pk, revision_attendue=0)
        definitions = {c["id"]: c for c in contenu_adoption(adoption)["competences"]}
        self.assertEqual(definitions[competence.pk]["libelle"], "Reformulation commune")
        destination.refresh_from_db()
        self.assertTrue(any(e["champ"] == "Libellé" and e["resultat"] == "Actualisé"
                            for e in destination.historique_heritage))


        self.assertFalse(Observation.objects.exists())
        affectation.delete()
        self.assertContains(self.client.get(url), "Reformulation commune")
        self.assertEqual(self.client.get(reverse("grille_classe", args=[autre.pk])).status_code, 404)
        self.assertRedirects(self.client.post(url, {"action": "ajouter_depuis_source",
            "adoption": adoption.pk, "reference": str(competence.pk)}), url + f"#c{competence.pk}")

    def test_recherche_retrouve_un_suivi_cible_reutilisable(self):
        from .services.ajouts_referentiels import creer_ajout

        self.adopter()
        destination = self.classe
        autre = Classe.objects.create(ecole=self.ecole, nom="Atelier précédent",
                                     annee_scolaire=destination.annee_scolaire)
        affectation = self.affecter_enseignant(autre)
        autre.activer()
        self.classe = autre
        adoption = self.adopter()
        locale = creer_ajout(utilisateur=self.enseignant, ecole=self.ecole, annee=autre.annee_scolaire,
            classe=autre, adoption_attendue=adoption.pk, domaine_id=adoption.contenu["domaines"][0]["id"],
            libelle="Je dessine une constellation", niveau="GS", suivi_libre=True)
        url = reverse("catalogue_competences", args=[destination.pk])
        page = self.client.get(url, {"q": locale.competence.libelle, "niveau": "tous"})
        self.assertFalse(page.context["creation_proposee"])
        choix = page.context["reprises_locales"][0]["url"]
        self.assertContains(self.client.get(choix), "Reprendre une compétence pour des élèves")
        affectation.delete()
        page = self.client.get(url, {"q": locale.competence.libelle, "niveau": "tous"})
        self.assertTrue(page.context["creer_en_priorite"])
        self.assertEqual(self.client.get(choix).status_code, 403)
        self.affecter_enseignant(autre)
        form = self.client.get(choix).context["form"]
        ajout = self.client.post(choix, {"jeton": form["jeton"].value(), "eleves": [self.eleve.pk]})
        self.assertRedirects(ajout, page.context["url_resultats"] + f"#c{locale.competence_id}")
        self.assertFalse(Observation.objects.exists())

    def test_choisir_les_eleves_du_catalogue_sans_perdre_les_observations(self):
        from .exports_classe import selection_classe
        from .models import EleveCompetenceSelectionnee, bornes_annee_scolaire
        from .referentiels import competence_saisissable
        from .services.pedagogie import enregistrer_trace
        adoption = self.adopter()
        competence = adoption.usages.get().competence
        autre = Eleve.objects.create(ecole=self.ecole, prenom="Camille")
        scolarite = Scolarite.objects.create(eleve=autre, classe=self.classe, annee_scolaire=self.classe.annee_scolaire, niveau="PS")
        modifier_etat(utilisateur=self.enseignant, eleve=autre, competence=competence, statut=Observation.REUSSI)
        trace = enregistrer_trace(utilisateur=self.enseignant, eleve=autre, competence=competence,
            scolarite=scolarite, valeurs={"commentaire": "Une trace conservée",
                                         "date_observation": bornes_annee_scolaire(self.classe.annee_scolaire)[0]})
        url = reverse("catalogue_competences", args=[self.classe.pk]) + f"?selection={competence.pk}"

        def regler(portee, eleves):
            formulaire = self.client.get(url).context["form"]
            return self.client.post(url, {"jeton": formulaire["jeton"].value(), "portee": portee, "eleves": eleves})

        self.assertEqual(regler("eleves", [self.eleve.pk]).status_code, 302)
        self.assertTrue(competence_saisissable(self.classe, competence, eleve=self.eleve))
        self.assertFalse(competence_saisissable(self.classe, competence, eleve=autre))
        with self.assertRaises(PermissionDenied):
            usage_pour_saisie(self.classe, competence, eleve=autre)
        ligne = next(c for d in arbre_competences(self.ecole, classe=self.classe, eleve=autre)
                     for c in d.visibles if c.pk == competence.pk)
        self.assertFalse(ligne.saisie_ouverte)
        self.assertEqual(Observation.objects.get(eleve=autre, competence=competence).statut, Observation.REUSSI)
        trace.refresh_from_db()
        self.assertIsNone(trace.supprime_le)
        self.assertEqual(trace.commentaire, "Une trace conservée")
        projection, *_ = selection_classe(self.classe, self.enseignant)
        self.assertEqual(EleveCompetenceSelectionnee.objects.filter(
            projection[EleveCompetenceSelectionnee]).get().scolarite_id, self.scolarite.pk)
        self.assertEqual(regler("classe", []).status_code, 302)
        self.assertTrue(competence_saisissable(self.classe, competence, eleve=autre))

    def test_recherche_eleve_etend_la_selection_dune_competence_commune(self):
        from .services.selection_catalogue import regler_selection
        from .suivi_libre import eleves_suivis

        adoption = self.adopter()
        competence = adoption.usages.get().competence
        autre = Eleve.objects.create(ecole=self.ecole, prenom="Camille")
        Scolarite.objects.create(eleve=autre, classe=self.classe,
            annee_scolaire=self.classe.annee_scolaire, niveau="PS")
        regler_selection(utilisateur=self.enseignant, classe=self.classe, competence=competence,
                         adoption_attendue=adoption.pk, revision_attendue=0, ids=[self.eleve.pk])
        page = self.client.get(reverse("saisie_eleve", args=[autre.pk]), {"q": competence.libelle})
        self.assertContains(page, "Activer le suivi pour cet élève")
        activation = self.client.post(page.context["url_resultats"], {
            "action": "activer-suivi", "adoption": adoption.pk, "competence": competence.pk, "revision": 1,
        })
        apres = self.client.get(activation.url)
        self.assertContains(apres, f'id="etat-c{competence.pk}"')
        self.assertIn("retour_eleve=", apres.content.decode())
        self.assertEqual(eleves_suivis(self.classe, competence), {autre.pk, self.eleve.pk})
        self.assertFalse(Observation.objects.filter(eleve=autre).exists())

    def test_bandeau_sections_memorise_par_classe_et_url_prioritaire(self):
        self.adopter()
        autre = Eleve.objects.create(ecole=self.ecole, prenom="Camille")
        Scolarite.objects.create(eleve=autre, classe=self.classe,
            annee_scolaire=self.classe.annee_scolaire, niveau="GS")
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        collectif = reverse("choisir_competence", args=[self.classe.pk])
        eleve = reverse("saisie_eleve", args=[autre.pk])
        page = self.client.get(collectif)
        self.assertEqual(page.context["section_choisie"], "contexte")
        self.assertEqual(page.context["niveaux"], ("PS", "GS"))
        creation = self.client.get(page.context["url_creation"]).context["form"]
        self.assertEqual(creation["niveau"].value(), "")
        self.assertIn("niveaux=PS&niveaux=GS", page.context["url_grille_classe"])
        self.assertNotContains(page, 'name="source"')
        self.assertContains(self.client.get(catalogue), 'name="source"')
        self.assertEqual(self.client.get(eleve).context["filtre"], "GS")

        self.client.get(eleve, {"niveau": "MS", "memoriser_section": 1, "fragment": 1})
        self.assertEqual(self.client.get(collectif).context["niveaux"], ("MS",))
        self.assertEqual(self.client.get(catalogue, {"niveau": "tous"}).context["niveaux"], ())
        self.assertEqual(self.client.get(catalogue, {"niveaux": "GS"}).context["niveaux"], ("GS",))
        self.assertEqual(self.client.get(catalogue).context["niveaux"], ("MS",))

    def test_reprise_externe_depuis_les_saisies_preserve_le_contexte_et_le_suivi(self):
        from .suivi_libre import eleves_suivis

        self.adopter()
        doc = document("nouvelle-source")
        doc["domaines"][0]["competences"][0]["libelle"] = libelle = "Je reconnais un cercle"
        version = importer(doc)[0]
        publier_choix_application(annee=self.classe.annee_scolaire,
            versions_ids=[self.a.pk, self.b.pk, version.pk], proposee_id=self.a.pk, revision_attendue=1)
        eleve = reverse("saisie_eleve", args=[self.eleve.pk])
        collectif = reverse("choisir_competence", args=[self.classe.pk])
        criteres = {"q": libelle, "niveau": "tous"}
        choix = self.client.get(collectif, criteres).context["reprise_externe"][0]["url"]
        self.assertEqual(self.client.get(choix).context["form"]["portee"].value(), "classe")
        page = self.client.get(eleve, criteres)
        suggestion, = page.context["reprise_externe"]
        self.assertTrue(suggestion["exacte"])
        self.assertContains(page, "Ajouter au suivi")
        self.assertFalse(page.context["creation_proposee"])
        presque = self.client.get(eleve, {**criteres, "q": "reconnais un cercle"})
        self.assertContains(presque, "Chercher dans les autres référentiels")
        self.assertTrue(presque.context["creation_proposee"])

        url = suggestion["url"]
        form = self.client.get(url).context["form"]
        self.assertEqual(form["portee"].value(), "eleves")
        self.assertEqual(list(form["eleves"].value()), [self.eleve.pk])
        donnees = {"portee": "eleves", "eleves": [self.eleve.pk], "jeton": form["jeton"].value()}
        ajout = self.client.post(url, donnees)
        regle = AdaptationCompetence.objects.get(classe=self.classe)
        retour = page.context["url_resultats"] + f"#c{regle.competence_id}"
        self.assertRedirects(ajout, retour)
        self.assertEqual(eleves_suivis(self.classe, regle.competence), {self.eleve.pk})
        self.assertFalse(Observation.objects.exists())
        self.assertFalse(self.client.get(eleve, criteres).context["reprise_externe"])
        repetition = self.client.get(choix).context["form"]
        self.client.post(choix, {"portee": "classe", "jeton": repetition["jeton"].value()})
        self.assertEqual(eleves_suivis(self.classe, regle.competence), {self.eleve.pk})

    def test_creation_et_saisie_privilegient_la_correspondance_externe_exacte(self):
        from .services.ajouts_referentiels import creer_ajout

        adoption = self.adopter()
        doc = document("nouvelle-source")
        libelle = "Je reconnais un cercle"
        doc["domaines"][0]["competences"][0].update(libelle=libelle, niveau="GS")
        version = importer(doc)[0]
        publier_choix_application(annee=self.classe.annee_scolaire,
            versions_ids=[self.a.pk, self.b.pk, version.pk], proposee_id=self.a.pk, revision_attendue=1)
        creer_ajout(utilisateur=self.enseignant, ecole=self.ecole, annee=self.classe.annee_scolaire,
            classe=self.classe, adoption_attendue=adoption.pk, domaine_id=adoption.contenu["domaines"][0]["id"],
            libelle="Je reconnais un cercle rouge", niveau="PS")
        eleve = reverse("saisie_eleve", args=[self.eleve.pk])
        recherche = self.client.get(eleve, {"q": libelle, "niveau": "tous"})
        self.assertTrue(recherche.context["reprise_externe"][0]["exacte"])
        self.assertContains(recherche, "Créer une compétence distincte")

        url = reverse("ajouter_reussite", args=[self.classe.pk])
        contexte = {"creer": 1, "eleve": self.eleve.pk, "origine": "eleve", "niveaux": "PS"}
        page = self.client.get(url, {**contexte, "libelle": libelle})
        self.assertTrue(page.context["reprise_externe_prioritaire"])
        self.assertContains(page, "Grande section")
        self.assertContains(page, "Voir les compétences proches")
        reprise = self.client.get(page.context["reprise_externe"][0]["url"])
        self.assertEqual(list(reprise.context["form"]["eleves"].value()), [self.eleve.pk])

        deja = self.client.get(url, {**contexte, "libelle": libelle,
                                    "distinction": recherche.context["distinction"]})
        self.assertFalse(deja.context["distinction_a_confirmer"])
        self.assertFalse(deja.context["reprise_externe_prioritaire"])

        from urllib.parse import urlencode

        conflit = self.client.post(f"{url}?{urlencode(contexte)}", {
            "jeton": page.context["form"]["jeton"].value(), "libelle": libelle, "niveau": "PS",
            "portee": "eleves", "eleves": [self.eleve.pk], "domaine": adoption.contenu["domaines"][0]["id"],
        })
        self.assertContains(conflit, "Vérifiez le choix sous le champ")
        self.assertTrue(conflit.context["reprise_externe_prioritaire"])

        self.classe.sources_ajout_ecartees = [f"source-{version.source_id}"]
        self.classe.save(update_fields=["sources_ajout_ecartees"])
        fragment = self.client.get(url, {**contexte, "correspondances": 1, "texte": libelle})
        self.assertFalse(fragment.context["reprise_externe"])
        self.assertFalse(fragment.context["distinction_a_confirmer"])

    def test_ajouter_depuis_un_autre_referentiel_pour_un_eleve(self):
        self.adopter()
        reference = self.b.definitions.get().identite.identifiant
        url = reverse("catalogue_competences", args=[self.classe.pk]) + f"?source=version-{self.b.pk}&selection={reference}"
        form = self.client.get(url).context["form"]
        self.assertEqual(form["portee"].value(), "classe")
        self.assertFalse(AdaptationCompetence.objects.filter(classe=self.classe).exists())
        reponse = self.client.post(url, {"portee": "eleves", "eleves": [self.eleve.pk],
                                        "jeton": form["jeton"].value()})
        regle = AdaptationCompetence.objects.get(classe=self.classe)
        self.assertRedirects(reponse, url.partition("&selection=")[0] + f"#c{regle.competence_id}")
        self.assertEqual(regle.eleves_selectionnes.get().scolarite_id, self.scolarite.pk)
        self.assertTrue(regle.selection_eleves)
        self.assertFalse(Observation.objects.exists())

    def test_catalogue_actif_a_la_carte_sans_creer_observation(self):
        self.client.force_login(self.direction)
        creation = reverse("creer_classe")
        page = self.client.get(creation, {"annee_scolaire": self.classe.annee_scolaire})
        self.assertContains(page, "Partir d’un suivi vide")
        reponse = self.client.post(creation, {"nom": "Classe fictive à la carte",
            "annee_scolaire": self.classe.annee_scolaire, "base": "ecole", "selection_manuelle": "on",
            "jeton_choix": page.context["formulaire"]["jeton_choix"].value()})
        self.assertEqual(reponse.status_code, 302)
        self.classe = Classe.objects.get(nom="Classe fictive à la carte")
        self.affecter_enseignant(self.classe)
        self.classe.activer()
        self.client.force_login(self.enseignant)
        adoption = AdoptionReferentiel.objects.get(classe=self.classe, courante=True)
        self.assertTrue(adoption.selection_manuelle)
        competence = adoption.usages.get().competence
        AdaptationCompetence.objects.create(ecole=self.ecole, annee_scolaire=self.classe.annee_scolaire,
                                           competence=competence, visible=True)
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        page = self.client.get(catalogue, {"q": "Je parle"})
        self.assertContains(page, "Ajouter au suivi")
        self.assertFalse(any(d.visibles for d in arbre_competences(self.ecole, classe=self.classe)))
        with self.assertRaises(PermissionDenied):
            usage_pour_saisie(self.classe, competence)

        donnees = {"action": "ajouter_au_suivi", "adoption": adoption.pk, "revision": 0}
        self.client.post(catalogue, {**donnees, "competence": self.competence.pk})
        self.assertFalse(any(d.visibles for d in arbre_competences(self.ecole, classe=self.classe)))
        self.assertRedirects(self.client.post(catalogue + "?q=parle", {**donnees, "competence": competence.pk}),
                             catalogue + f"?q=parle#c{competence.pk}")
        self.assertEqual([c.pk for d in arbre_competences(self.ecole, classe=self.classe) for c in d.visibles],
                         [competence.pk])
        self.assertFalse(Observation.objects.exists())

        autre = self.adopter(self.b)
        self.assertTrue(autre.selection_manuelle)
        self.assertFalse(any(d.visibles for d in arbre_competences(self.ecole, classe=self.classe)))
        self.client.post(catalogue, {**donnees, "competence": competence.pk})
        self.assertFalse(any(d.visibles for d in arbre_competences(self.ecole, classe=self.classe)))

    def test_apercu_sans_ecriture_puis_identites_et_contexte(self):
        nombre = Competence.objects.count()
        apercu = apercu_adoption(utilisateur=self.enseignant, classe=self.classe, version_id=self.a.pk)
        self.assertEqual(apercu["communes"], 0)
        self.assertEqual(Competence.objects.count(), nombre)
        self.assertFalse(VersionSourceEcole.objects.exists())
        adoption = self.adopter()
        competence = Competence.objects.get(pk=adoption.contenu["competences"][0]["id"])
        self.assertTrue(adoption.usages.get().cle_definition.startswith("source-"))
        self.assertEqual(arbre_competences(self.ecole, classe=self.classe)[0].visibles[0].libelle, "Je parle")
        self.assertEqual(illustration_effective(self.ecole, competence, self.classe).icone, "parler")
        self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=competence, statut="reussi")
        self.assertEqual(EtatAnnuelObservation.objects.get().usage.adoption_id, adoption.pk)
        with self.assertRaises(PermissionDenied): usage_pour_saisie(self.classe, self.competence)

    def test_deux_bases_sans_assimilation_et_retour_sans_doublon(self):
        a = self.adopter()
        b = self.adopter(self.b)
        retour = self.adopter()
        self.assertNotEqual(a.usages.get().competence_id, b.usages.get().competence_id)
        self.assertEqual(a.usages.get().competence_id, retour.usages.get().competence_id)
        self.assertEqual(AdoptionReferentiel.objects.filter(classe=self.classe, courante=True).count(), 1)
        self.assertEqual(Observation.objects.count(), 0)

    def test_changement_renseigne_conserve_trace_et_refuse_ancienne_saisie(self):
        self.creer_trace(commentaire="Trace conservée")
        avant = list(Trace.objects.values())
        observations = list(Observation.objects.values())
        annuels = list(EtatAnnuelObservation.objects.values())
        self.adopter()
        self.assertEqual(list(Trace.objects.values()), avant)
        self.assertEqual(list(Observation.objects.values()), observations)
        self.assertEqual(list(EtatAnnuelObservation.objects.values()), annuels)
        with self.assertRaises(PermissionDenied): usage_pour_saisie(self.classe, self.competence)
        page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout"})
        self.assertContains(page, "Trace conservée")
        self.assertContains(page, self.competence.libelle)

    def test_changement_cloture_et_retour_conservent_acquis_et_presentation(self):
        premiere = self.adopter()
        competence = premiere.usages.get().competence
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=competence, statut="reussi")
        etat = EtatAnnuelObservation.objects.get()
        self.adopter(self.b)
        self.assertEqual(illustration_effective(self.ecole, competence, self.classe).icone, "parler")
        self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
        self.assertFalse(Observation.objects.filter(competence=self.classe._adoption_referentiel_lecture.usages.get().competence).exists())
        retour = self.adopter()
        self.assertEqual(retour.usages.get().competence_id, competence.pk)
        etat.refresh_from_db()
        self.assertEqual(etat.usage.adoption_id, premiere.pk)
        self.adopter(self.b)
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            finale = clore(utilisateur=self.enseignant, classe=self.classe)
            ancien = next(c for c in finale.etat_final["contenu"]["competences"] if c["id"] == competence.pk)
            self.assertFalse(ancien["active"])
            self.assertEqual(finale.etat_final["etats"][0]["statut"], "reussi")
            self.assertTrue(illustration_effective(self.ecole, competence, self.classe).photo.endswith(".svg"))
            self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
            self.assertIn(competence.pk, [c.pk for d in arbre_competences(self.ecole, classe=self.classe, inclure_ids=[competence.pk]) for c in d.visibles])
            EtatAnnuelObservation.objects.filter(pk=etat.pk).update(statut="en_cours")
            etats, _ = observations_annee(self.eleve, self.eleve.scolarites.get(classe=self.classe))
            self.assertEqual(etats[competence.pk].statut, "reussi")
            page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout"})
            self.assertContains(page, "Je parle")
            pdf = self.client.get(reverse("carnet_pdf", args=[self.eleve.pk]), {"contenu": "tout"})
            self.assertEqual(pdf.status_code, 200)
            self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_changement_conserve_trace_commune_et_attributions(self):
        from .services.traces_communes import enregistrer_commune
        premiere = self.adopter()
        competence = premiere.usages.get().competence
        enregistrer_commune(utilisateur=self.enseignant, classe=self.classe,
            competence=competence, ids=[self.eleve.pk], valeurs={"commentaire": "Activité fictive partagée"})
        communes = list(TraceCommune.objects.values())
        personnelles = list(Trace.objects.values())
        self.adopter(self.b)
        self.assertEqual(list(TraceCommune.objects.values()), communes)
        self.assertEqual(list(Trace.objects.values()), personnelles)
        self.assertEqual(TraceCommune.objects.get().usage_referentiel.adoption_id, premiere.pk)
        page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout"})
        self.assertContains(page, "Activité fictive partagée")

    def test_permission_revision_et_adoption_perimees(self):
        apercu = apercu_adoption(utilisateur=self.enseignant, classe=self.classe, version_id=self.a.pk)
        self.adopter(self.b)
        with self.assertRaises(ValidationError):
            adopter_base(utilisateur=self.enseignant, classe=self.classe, version_id=self.a.pk,
                revisions_attendues=apercu["revisions"], adoption_attendue=apercu["adoption_id"],
            garde_attendue=apercu["garde"]["empreinte"])
        with self.assertRaises(PermissionDenied):
            apercu_adoption(utilisateur=get_user_model().objects.create_user(username="sans-affectation-fictif"), classe=self.classe, version_id=self.a.pk)

    def test_nouvelle_classe_n_affiche_pas_tout_catalogue(self):
        self.adopter()
        nouvelle = Classe.objects.create(ecole=self.ecole, nom="Papillons", annee_scolaire=self.classe.annee_scolaire)
        self.assertEqual(arbre_competences(self.ecole, classe=nouvelle), [])
        with self.assertRaises(PermissionDenied): usage_pour_saisie(nouvelle, self.competence)
        self.assertFalse(AdoptionReferentiel.objects.filter(classe=nouvelle).exists())

    def test_interface_jeton_et_confirmation(self):
        url = reverse("referentiel_classe", args=[self.classe.pk])
        page = self.client.get(url)
        self.assertContains(page, "Choisir le référentiel de la classe")
        self.assertFalse(VersionSourceEcole.objects.exists())
        page = self.client.post(url, {"action": "apercu", "version": self.a.pk})
        jeton = page.context["jeton"]
        self.assertTrue(jeton)
        self.assertEqual(self.client.post(url, {"action": "confirmer", "mot_de_passe": "ens-mdp", "jeton": "invalide"}).status_code, 400)
        self.assertRedirects(self.client.post(url, {"action": "confirmer", "mot_de_passe": "ens-mdp", "jeton": jeton}),
                             reverse("classe_detail", args=[self.classe.pk]))
        self.assertEqual(AdoptionReferentiel.objects.get(classe=self.classe, courante=True).version_id, self.a.pk)
        self.assertEqual(self.client.post(url, {"action": "confirmer", "mot_de_passe": "ens-mdp", "jeton": jeton}).status_code, 400)

    def test_version_non_autorisee_refusee(self):
        hors = importer(document("hors-liste"))[0]
        with self.assertRaises(ValidationError): self.adopter(hors)
        self.assertEqual(self.client.post(reverse("referentiel_classe", args=[self.classe.pk]),
            {"action": "apercu", "version": hors.pk}).status_code, 400)

    def test_cloture_definitions_et_ressources_source(self):
        adoption = self.adopter()
        competence = adoption.usages.get().competence
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=competence, statut="en_cours")
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            finale = clore(utilisateur=self.enseignant, classe=self.classe)
            self.assertEqual(finale.etat_final["contenu"]["competences"][0]["libelle"], "Je parle")
            self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
            with self.assertRaises(ValidationError): self.adopter(self.b)

    def test_acquisition_hors_base_reste_dans_parcours_complet(self):
        self.adopter()
        # Un élève arrivé plus tard peut avoir un apprentissage d'une autre base.
        self.creer_trace(commentaire="Acquisition fictive conservée")
        page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout"})
        self.assertContains(page, "Acquisition fictive conservée")
        self.assertContains(page, self.competence.libelle)

    def test_deux_versions_gardent_leurs_images_et_phrases(self):
        premiere = self.adopter()
        doc = document(version="2")
        doc["domaines"][0]["competences"][0].update(icone="livre", formulations=[{"code": "p1", "texte": "Autre proposition fidèle."}])
        deux = importer(doc)[0]
        publier_choix_application(annee=self.classe.annee_scolaire, versions_ids=[self.a.pk, self.b.pk, deux.pk],
                                 proposee_id=self.a.pk, revision_attendue=1)
        autre = Classe.objects.create(ecole=self.ecole, nom="Hirondelles", annee_scolaire=self.classe.annee_scolaire)
        apercu = apercu_adoption(utilisateur=self.direction, classe=autre, version_id=deux.pk)
        adoption = adopter_base(utilisateur=self.direction, classe=autre, version_id=deux.pk,
                               revisions_attendues=apercu["revisions"], adoption_attendue=None,
                               garde_attendue=apercu["garde"]["empreinte"])
        competence = adoption.usages.get().competence
        self.assertEqual(competence.pk, premiere.usages.get().competence_id)
        self.assertEqual(illustration_effective(self.ecole, competence, self.classe).icone, "parler")
        self.assertEqual(illustration_effective(self.ecole, competence, autre).icone, "livre")
        self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
        self.assertEqual(propositions(competence, autre)[0]["texte"], "Autre proposition fidèle.")

        # Une autre classe a adopté une définition plus récente ; elle ne doit
        # pas remplacer celle de notre parcours après un changement de base.
        self.adopter(self.b)
        self.assertEqual(illustration_effective(self.ecole, competence, self.classe).icone, "parler")
        self.assertEqual(propositions(competence, self.classe)[0]["texte"], "<prénom> prend la parole.")
        arbre = arbre_competences(self.ecole, classe=self.classe, inclure_ids=[competence.pk])
        ancienne = next(c for d in arbre for c in d.visibles if c.pk == competence.pk)
        self.assertEqual(ancienne.icone, "parler")
