from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.staticfiles import finders
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from .models import Classe, Competence, Domaine, Ecole, FormulationProposee, FormulationLocale, ParametresCarnet, ReglagePresentation
from .presentation import catalogue_icones, formulations_effectives, illustration_effective, propositions
from .services.presentation import enregistrer_formulation, enregistrer_reglage
from .tests import Base


def image_fictive(nom="illustration.png"):
    contenu = BytesIO()
    Image.new("RGB", (40, 30), "#d7e8cd").save(contenu, format="PNG")
    return SimpleUploadedFile(nom, contenu.getvalue(), content_type="image/png")


class HeritagePresentation(Base):
    def test_phrases_proposees_dans_un_formulaire_dedie(self):
        from urllib.parse import urlencode

        self.entrer()
        retour = reverse("catalogue_competences", args=[self.classe.pk]) + "?q=prénom#c" + str(self.competence.pk)
        route = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
        url = route + "?" + urlencode({"volet": "phrases", "retour": retour})
        self.assertContains(self.client.get(retour), "Modifier les phrases proposées")
        page = self.client.get(url)
        self.assertContains(page, "Ajouter une proposition locale")
        self.assertNotContains(page, "Enregistrer l'illustration")
        self.assertNotContains(self.client.get(route), "Ajouter une proposition locale")
        reponse = self.client.post(url, {"action": "ajouter_formulation", "texte": "<prénom> nomme un objet."})
        self.assertRedirects(reponse, url)
        self.assertContains(self.client.get(url), "nomme un objet.")
        self.assertContains(self.client.get(url), "Retour à Compétences")
        self.assertNotContains(self.client.get(reverse("saisie_eleve", args=[self.eleve.pk])), route)

    def test_modifier_illustration_en_place_depuis_competences(self):
        from urllib.parse import urlencode

        self.entrer()
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        retour = catalogue + "?niveau=tous"
        reglage = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
        url = reglage + "?" + urlencode({"retour": retour})
        self.assertContains(self.client.get(retour), "Ajouter une illustration")
        panneau = self.client.get(url, HTTP_HX_REQUEST="true")
        self.assertContains(panneau, "Ce réglage concerne cette classe.")
        reponse = self.client.post(url, {"mode": "remplacer", "icone": "parler"}, HTTP_HX_REQUEST="true")
        self.assertContains(reponse, "Illustration enregistrée.")
        self.assertContains(reponse, "Modifier l’illustration")
        self.assertContains(reponse, f'id="illustration-catalogue-{self.competence.pk}"')
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "parler")
        self.assertContains(self.client.get(retour), "Modifier l’illustration")
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            reponse = self.client.post(url, {"mode": "remplacer", "type_image": "photo",
                                             "photo": image_fictive()}, HTTP_HX_REQUEST="true")
            self.assertContains(reponse, "Illustration enregistrée.")
            local = ReglagePresentation.objects.get(classe=self.classe, competence=self.competence)
            self.assertFalse(local.icone)
            self.assertTrue(local.photo.storage.exists(local.photo.name))
            photo = local.photo.path
            with self.captureOnCommitCallbacks(execute=True):
                reponse = self.client.post(url, {"mode": "remplacer", "type_image": "icone",
                                                 "icone": "parler"}, HTTP_HX_REQUEST="true")
            self.assertContains(reponse, "Illustration enregistrée.")
            self.assertFalse(Path(photo).exists())
        self.competence.icone = "livre"
        self.competence.save()
        panneau = self.client.get(url, HTTP_HX_REQUEST="true")
        self.assertContains(panneau, "Image proposée · Référentiel importé")
        self.assertContains(panneau, "livre")
        reponse = self.client.post(url, {"mode": "heriter"})
        self.assertRedirects(reponse, retour + f"#c{self.competence.pk}")

    def test_icone_facultative_et_choix_hierarchiques(self):
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "")
        self.competence.icone = "parler"
        self.competence.save()
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "parler")
        ecole = ReglagePresentation(ecole=self.ecole, competence=self.competence, mode="remplacer", icone="livre")
        enregistrer_reglage(self.direction, ecole)
        effective = illustration_effective(self.ecole, self.competence, self.classe)
        self.assertEqual((effective.icone, effective.provenance), ("livre", "École"))
        classe = ReglagePresentation(ecole=self.ecole, classe=self.classe, competence=self.competence, mode="desactiver")
        enregistrer_reglage(self.enseignant, classe)
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "")
        classe.mode = "heriter"
        enregistrer_reglage(self.enseignant, classe)
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "livre")

    def test_icone_recue_appartient_au_catalogue_de_son_ecole(self):
        from .forms_presentation import IllustrationForm
        from .icones_partagees import empreinte_png
        from .models import IconePartagee, IconeRecueEcole

        png = image_fictive().read()
        empreinte = empreinte_png(png)
        icone = IconePartagee.objects.create(empreinte=empreinte, png=png)
        reglage = ReglagePresentation(ecole=self.ecole, classe=self.classe, competence=self.competence)
        donnees = {"mode": "remplacer", "icone": "sha256:" + empreinte}
        self.assertFalse(IllustrationForm(donnees, instance=reglage).is_valid())
        IconeRecueEcole.objects.create(ecole=self.ecole, icone=icone)
        form = IllustrationForm(donnees, instance=reglage)
        self.assertTrue(form.is_valid(), form.errors)
        enregistrer_reglage(self.enseignant, form.save(commit=False))
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone_png,
                         donnees["icone"])

    def test_desactivation_ecole_autorise_un_choix_de_classe(self):
        enregistrer_reglage(self.direction, ReglagePresentation(
            ecole=self.ecole, competence=self.competence, mode="desactiver"))
        enregistrer_reglage(self.enseignant, ReglagePresentation(
            ecole=self.ecole, classe=self.classe, competence=self.competence,
            mode="remplacer", icone="collection"))
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "collection")

    def test_formulations_adaptees_individuellement_et_retour_heritage(self):
        f1 = FormulationProposee.objects.create(competence=self.competence, code="F1", texte="<prenom> parle")
        FormulationProposee.objects.create(competence=self.competence, code="F2", texte="<prenom> écoute")
        enregistrer_formulation(utilisateur=self.direction, competence=self.competence,
                                cle=f"base-{f1.pk}", texte="<prenom> raconte")
        self.assertEqual(formulations_effectives(self.competence, self.classe), ["<prenom> raconte", "<prenom> écoute"])
        enregistrer_formulation(utilisateur=self.enseignant, competence=self.competence,
                                classe=self.classe, cle=f"base-{f1.pk}", mode="desactiver")
        self.assertEqual(formulations_effectives(self.competence, self.classe), ["<prenom> écoute"])
        f1.texte = "Nouvelle source"
        f1.save()
        self.assertEqual(formulations_effectives(self.competence), ["<prenom> raconte", "<prenom> écoute"])
        enregistrer_formulation(utilisateur=self.enseignant, competence=self.competence,
                                classe=self.classe, cle=f"base-{f1.pk}", mode="heriter")
        self.assertEqual(formulations_effectives(self.competence, self.classe)[0], "<prenom> raconte")

    def test_ajout_ecole_adaptable_par_classe(self):
        self.assertEqual(formulations_effectives(self.competence), [])
        source = enregistrer_formulation(utilisateur=self.direction, competence=self.competence, texte="Proposition école")
        adaptation = enregistrer_formulation(utilisateur=self.enseignant, competence=self.competence,
                                             classe=self.classe, cle=f"locale-{source.pk}", texte="Proposition classe")
        self.assertEqual(adaptation.origine_locale_id, source.pk)
        self.assertEqual(formulations_effectives(self.competence), ["Proposition école"])
        self.assertEqual(formulations_effectives(self.competence, self.classe), ["Proposition classe"])

    def test_masquage_ne_detruit_pas_les_textes_deja_saisis(self):
        trace = self.creer_trace(commentaire="Texte enregistré")
        f = FormulationProposee.objects.create(competence=self.competence, code="F", texte="Texte fourni")
        enregistrer_formulation(utilisateur=self.direction, competence=self.competence,
                                cle=f"base-{f.pk}", mode="desactiver")
        self.assertEqual(formulations_effectives(self.competence, self.classe), [])
        self.assertEqual(len(propositions(self.competence, self.classe, True)), 1)
        trace.refresh_from_db()
        self.assertEqual(trace.commentaire, "Texte enregistré")

    def test_responsable_ne_modifie_pas_ecole_et_sources_hors_perimetre_refusees(self):
        with self.assertRaises(PermissionDenied):
            enregistrer_reglage(self.enseignant, ReglagePresentation(ecole=self.ecole))
        autre = Competence.objects.create(domaine=self.competence.domaine, code="AUTRE", libelle="Autre")
        f = FormulationProposee.objects.create(competence=autre, code="F", texte="Autre proposition")
        with self.assertRaises(PermissionDenied):
            enregistrer_formulation(utilisateur=self.enseignant, competence=self.competence,
                                    classe=self.classe, cle=f"base-{f.pk}", texte="Intrusion")
        autre_ecole = Ecole.objects.create(nom="Autre école")
        autre_classe = Classe.objects.create(ecole=autre_ecole, nom="Autre classe")
        with self.assertRaises(PermissionDenied):
            enregistrer_formulation(utilisateur=self.direction, competence=self.competence,
                                    classe=autre_classe, texte="Intrusion")

    def test_import_yaml_met_a_jour_source_sans_ecraser_adaptation(self):
        f = FormulationProposee.objects.create(competence=self.competence, code="F1", texte="Source")
        enregistrer_formulation(utilisateur=self.direction, competence=self.competence,
                                cle=f"base-{f.pk}", texte="Adaptation conservée")
        with TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "reference.yaml"
            fichier.write_text("domaines:\n  - code: LANG\n    nom: Langage\n    competences:\n      - code: LANG-01\n        libelle: Mise à jour\n        icone: parler\n        formulations:\n          - code: F1\n            texte: Nouvelle source\n", encoding="utf-8")
            call_command("charger_referentiel", str(fichier), ecole=self.ecole.pk, stdout=StringIO())
            f.refresh_from_db()
            self.competence.refresh_from_db()
            self.assertEqual(f.texte, "Nouvelle source")
            self.assertEqual(self.competence.icone, "parler")
            self.assertEqual(formulations_effectives(self.competence, self.classe), ["Adaptation conservée"])
            fichier.write_text(fichier.read_text().replace("icone: parler", "icone: inexistante"), encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command("charger_referentiel", str(fichier), ecole=self.ecole.pk, stdout=StringIO())

    def test_svg_fournis_disponibles_pour_collectstatic_et_paquet(self):
        catalogue = catalogue_icones()
        # Les icônes historiques restent disponibles ; le catalogue peut grandir.
        self.assertTrue({"parler", "livre", "collection"}.issubset(catalogue))
        for cle, icone in catalogue.items():
            with self.subTest(icone=cle):
                self.assertTrue(finders.find(icone["fichier"]))
        spec = (Path(__file__).resolve().parents[1] / "scripts" / "PetitsPas.spec").read_text()
        self.assertIn('("referentiel", "referentiel")', spec)


class ParcoursPresentation(Base):
    def test_vue_ecole_et_carnet_partagent_ordre_et_domaines(self):
        self.competence.ordre = 20
        self.competence.save()
        premier = Competence.objects.create(domaine=self.competence.domaine, code="PREMIER", libelle="Premier", ordre=10)
        domaine = Domaine.objects.create(ecole=self.ecole, code="AUTRE", nom="Autre domaine", ordre=10)
        dernier = Competence.objects.create(domaine=domaine, code="DERNIER", libelle="Dernier", ordre=0)
        Competence.objects.create(domaine=domaine, code="INACTIF", libelle="Inactif", active=False)
        self.client.force_login(self.direction)
        page = self.client.get(reverse("presentation_ecole"), {"volet": "competences"})
        self.assertNotContains(page, "Photo de couverture")
        self.client.force_login(self.enseignant)
        self.assertNotContains(self.client.get(reverse("presentation_classe", args=[self.classe.pk])),
                               "Modifier les phrases proposées")
        reglages = [(d.pk, [ligne["competence"].pk for ligne in lignes]) for d, lignes in page.context["domaines"]]
        carnet = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout", "regroupement": "aucun"})
        affichage = [(d.pk, [c.pk for _titre, lignes in groupes for c, _obs in lignes]) for d, groupes in carnet.context["domaines"]]
        self.assertEqual(reglages, affichage)
        self.assertEqual(reglages, [(self.competence.domaine_id, [premier.pk, self.competence.pk]), (domaine.pk, [dernier.pk])])
        parametres = ParametresCarnet.objects.get(ecole=self.ecole)
        parametres.afficher_sous_domaines = False
        parametres.save()
        self.client.force_login(self.direction)
        self.assertFalse(self.client.get(reverse("presentation_ecole"), {"volet": "competences"}).context["afficher_sous_domaines"])

    def test_icone_effective_dans_listes_et_ligne_htmx(self):
        self.competence.icone = "livre"
        self.competence.save()
        self.client.force_login(self.enseignant)
        urls = [reverse("saisie_eleve", args=[self.eleve.pk]),
                reverse("choisir_competence", args=[self.classe.pk])]
        for url in urls:
            self.assertContains(self.client.get(url), 'class="icone-liste"')
        ligne = self.client.post(reverse("basculer", args=[self.eleve.pk, self.competence.pk]),
                                 HTTP_HX_REQUEST="true")
        self.assertContains(ligne, 'class="icone-liste"')
        enregistrer_reglage(self.enseignant, ReglagePresentation(
            ecole=self.ecole, classe=self.classe, competence=self.competence, mode="desactiver"))
        for url in urls:
            self.assertNotContains(self.client.get(url), 'class="icone-liste"')

    def test_listes_eleve_ne_rechargent_pas_la_classe_par_competence(self):
        from .services.reprise_referentiels import reprendre

        Competence.objects.bulk_create([
            Competence(domaine=self.competence.domaine, code=f"GRAND-{i}",
                       libelle=f"Apprentissage fictif {i}", icone="livre")
            for i in range(40)
        ])
        self.client.force_login(self.enseignant)
        urls = [reverse("saisie_eleve", args=[self.eleve.pk]),
                reverse("contribuer_eleve", args=[self.eleve.pk])]
        # Vérifier aussi le parcours annuel : son adoption doit être réutilisée.
        for annuel in (False, True):
            if annuel:
                reprendre(self.ecole.pk)
            for url in urls:
                with self.subTest(annuel=annuel, url=url):
                    with CaptureQueriesContext(connection) as requetes:
                        page = self.client.get(url)
                    self.assertContains(page, "Apprentissage fictif 39")
                    if url == urls[0]:
                        self.assertContains(page, 'class="ligne" id="c', count=41)
                    else:
                        self.assertEqual(sum(len(lignes) for _, lignes in page.context["domaines"]), 41)
                    self.assertContains(page, 'class="icone-liste"', count=40)
                    # Une quarantaine de lignes ne doit pas entraîner plus de
                    # cent lectures de scolarité/école/adoption comme auparavant.
                    self.assertLess(len(requetes), 80)

    def test_heritage_ignore_modifications_image_et_aides_repliees(self):
        reglage = enregistrer_reglage(self.direction, ReglagePresentation(
            ecole=self.ecole, competence=self.competence, mode="remplacer", icone="livre"))
        self.client.force_login(self.direction)
        url = reverse("presentation_competence_ecole", args=[self.competence.pk])
        self.assertEqual(self.client.post(url, {"mode": "heriter", "icone": "parler"}).status_code, 302)
        reglage.refresh_from_db()
        self.assertEqual(reglage.icone, "livre")
        page = self.client.get(url)
        self.assertContains(page, '<details class="aide-presentation">', count=1)
        self.assertContains(self.client.get(url, {"volet": "phrases"}), '<details class="aide-presentation">', count=2)
        self.assertContains(page, 'data-apercu-icone')
        self.assertNotContains(page, 'details open')

    def test_galerie_facultative_partage_le_catalogue_et_le_champ_existant(self):
        self.client.force_login(self.enseignant)
        url = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
        page = self.client.get(url)
        self.assertContains(page, 'name="icone"', count=1)
        self.assertContains(page, 'data-galerie-images hidden', count=1)
        for cle, image in catalogue_icones().items():
            self.assertContains(page, f'data-choisir-image="{cle}"', count=1)
            self.assertContains(page, image["nom"])
        self.assertFalse(ReglagePresentation.objects.exists())
        # Le même POST sert au menu, à la galerie et à un navigateur sans JS.
        self.assertEqual(self.client.post(url, {"mode": "remplacer", "icone": "om-livre"}).status_code, 302)
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "om-livre")
        page = self.client.get(reverse("presentation_classe", args=[self.classe.pk]))
        self.assertNotContains(page, 'data-galerie-images')
        # Une valeur forgée ne doit pas contourner le catalogue.
        self.client.post(url, {"mode": "remplacer", "icone": "image-inconnue"})
        self.assertEqual(illustration_effective(self.ecole, self.competence, self.classe).icone, "om-livre")

    def test_fichier_ignore_hors_remplacement_conserve_ancien_choix(self):
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            self.client.force_login(self.enseignant)
            url = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
            self.client.post(url, {"mode": "remplacer", "photo": image_fictive()})
            reglage = ReglagePresentation.objects.get()
            ancien = reglage.photo.name
            for mode in ("heriter", "desactiver"):
                with self.subTest(mode=mode):
                    page = self.client.post(url, {"mode": mode, "photo": image_fictive("ignorer.png"),
                                                 "photo-clear": "on", "icone": "om-livre"})
                    self.assertEqual(page.status_code, 302)
                    reglage.refresh_from_db()
                    self.assertEqual(reglage.photo.name, ancien)
                    self.assertEqual(reglage.icone, "")
                    self.assertEqual([p for p in Path(dossier).rglob("*") if p.is_file()], [Path(reglage.photo.path)])

    def test_adaptation_et_retour_a_heritage_depuis_interface(self):
        source = FormulationProposee.objects.create(competence=self.competence, code="F", texte="Source")
        self.client.force_login(self.enseignant)
        url = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
        self.assertEqual(self.client.post(url, {"action": "formulation", "cle": f"base-{source.pk}",
                                              "mode": "remplacer", "texte": "Adaptation"}).status_code, 302)
        self.assertEqual(formulations_effectives(self.competence, self.classe), ["Adaptation"])
        self.assertEqual(self.client.post(url, {"action": "formulation", "cle": f"base-{source.pk}",
                                              "mode": "heriter", "texte": "Adaptation"}).status_code, 302)
        self.assertEqual(formulations_effectives(self.competence, self.classe), ["Source"])

    def test_remplacer_photo_par_icone_et_nettoyer_ancien_fichier(self):
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            self.client.force_login(self.direction)
            url = reverse("presentation_competence_ecole", args=[self.competence.pk])
            self.assertEqual(self.client.post(url, {"mode": "remplacer", "photo": image_fictive()}).status_code, 302)
            reglage = ReglagePresentation.objects.get()
            ancien = reglage.photo.path
            self.assertNotContains(self.client.get(url), reglage.photo.url)
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(self.client.post(url, {"mode": "remplacer", "icone": "parler",
                                                       "photo-clear": "on"}).status_code, 302)
            reglage.refresh_from_db()
            self.assertFalse(reglage.photo)
            self.assertEqual(reglage.icone, "parler")
            self.assertFalse(Path(ancien).exists())

    def test_reglages_ecole_et_classe_accessibles_selon_role(self):
        self.client.force_login(self.direction)
        self.assertEqual(self.client.get(reverse("presentation_ecole")).status_code, 200)
        self.client.force_login(self.enseignant)
        self.assertEqual(self.client.get(reverse("presentation_classe", args=[self.classe.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("presentation_ecole")).status_code, 403)

    def test_refus_ecole_propose_la_meme_competence_dans_classe_autorisee(self):
        self.client.force_login(self.enseignant)
        url = reverse("presentation_competence_ecole", args=[self.competence.pk])
        cible = reverse("presentation_competence_classe", args=[self.classe.pk, self.competence.pk])
        page = self.client.get(url)
        self.assertContains(page, "Ces réglages concernent toute l'école", status_code=403)
        self.assertContains(page, cible, status_code=403)
        self.assertEqual(self.client.get(cible).status_code, 200)
        page = self.client.post(url, {"mode": "remplacer", "icone": "livre"})
        self.assertEqual(page.status_code, 403)
        self.assertFalse(ReglagePresentation.objects.exists())

    def test_proposition_classe_dans_formulaires_individuel_et_collectif(self):
        enregistrer_formulation(utilisateur=self.enseignant, competence=self.competence,
                                classe=self.classe, texte="<prénom> observe les formes")
        self.client.force_login(self.enseignant)
        self.assertContains(self.client.get(reverse("trace", args=[self.eleve.pk, self.competence.pk])), "Lou observe les formes")
        page = self.client.get(reverse("ajouter_trace_commune", args=[self.classe.pk, self.competence.pk]))
        self.assertContains(page, "&lt;prénom&gt; observe les formes")

    def test_icone_suit_les_regles_de_selection_du_carnet(self):
        self.competence.icone = "parler"
        self.competence.save()
        self.client.force_login(self.enseignant)
        url = reverse("carnet", args=[self.eleve.pk])
        self.assertNotContains(self.client.get(url, {"contenu": "reussites"}), 'class="icone-competence"')
        self.assertContains(self.client.get(url, {"contenu": "tout"}), 'class="icone-competence"')
        enregistrer_reglage(self.enseignant, ReglagePresentation(
            ecole=self.ecole, classe=self.classe, competence=self.competence, mode="desactiver"))
        self.assertNotContains(self.client.get(url, {"contenu": "tout"}), 'class="icone-competence"')

    def test_photo_couverture_privee_et_pdf_avec_svg(self):
        self.competence.icone = "livre"
        self.competence.save()
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            self.client.force_login(self.direction)
            page = self.client.post(reverse("presentation_ecole"), {
                "mode": "remplacer", "photo": image_fictive(), "action": "illustration",
            })
            self.assertEqual(page.status_code, 302)
            reglage = ReglagePresentation.objects.get(ecole=self.ecole)
            self.assertTrue(reglage.photo.name.endswith(".jpg"))
            self.assertLessEqual(reglage.photo.width, 800)
            self.client.force_login(self.enseignant)
            self.assertEqual(self.client.get(reverse("media_presentation", args=[reglage.pk])).status_code, 200)
            page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "tout"})
            self.assertContains(page, 'class="photo-couverture"')
            pdf = self.client.get(reverse("carnet_pdf", args=[self.eleve.pk]), {"contenu": "tout"})
            self.assertEqual(pdf.status_code, 200)
            self.assertTrue(pdf.content.startswith(b"%PDF"))
            call_command("verifier_reprise_restauree", stdout=StringIO())
            reglage.mode = "desactiver"
            enregistrer_reglage(self.direction, reglage)
            self.assertEqual(self.client.get(reverse("media_presentation", args=[reglage.pk])).status_code, 404)

    def test_media_de_classe_hors_affectation_refuse(self):
        autre_classe = Classe.objects.create(ecole=self.ecole, nom="Autre classe")
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            reglage = ReglagePresentation.objects.create(ecole=self.ecole, classe=autre_classe,
                                                         mode="remplacer", photo=image_fictive())
            self.client.force_login(self.enseignant)
            self.assertEqual(self.client.get(reverse("media_presentation", args=[reglage.pk])).status_code, 404)

    def test_image_invalide_ne_modifie_pas_reglage(self):
        self.client.force_login(self.direction)
        fichier = SimpleUploadedFile("faux.png", b"pas une image", content_type="image/png")
        page = self.client.post(reverse("presentation_ecole"), {"mode": "remplacer", "photo": fichier})
        self.assertEqual(page.status_code, 200)
        self.assertFalse(ReglagePresentation.objects.exists())
