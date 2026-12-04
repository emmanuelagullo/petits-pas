from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.urls import reverse
from .tests import Base
from .tests_adoption_bases_referentiels import AdoptionBases
from .tests_import_sources_referentiels import document, importer
from .models import (Competence, CompetenceLocale, Eleve, Scolarite, Observation,
                     EleveApprentissage, Trace, EtatAnnuelObservation, AdoptionReferentiel)
from .referentiels import arbre_competences
from .services.import_sources_referentiels import importer_source
from .services.reprise_referentiels import reprendre
from .services.choix_bases_referentiels import publier_choix_application
from .services.suivi_libre import ajouter_reussite, associer
from .services.pedagogie import modifier_etat
from .services.traces_communes import personnaliser, enregistrer_commune, supprimer_commune


class SuiviLibre(Base):
    adopter = AdoptionBases.adopter

    def setUp(self):
        Base.setUp(self)
        reprendre(self.ecole.pk)
        self.a = importer_source((settings.BASE_DIR / "referentiel/structure-cycle1.yaml").read_text())[0]
        self.b = importer(document("base-fictive"))[0]
        publier_choix_application(annee=self.classe.annee_scolaire, versions_ids=[self.a.pk, self.b.pk],
                                 proposee_id=self.a.pk, revision_attendue=0)
        self.adoption = self.adopter()
        self.autre = Eleve.objects.create(ecole=self.ecole, prenom="Inès")
        self.sc_autre = Scolarite.objects.create(eleve=self.autre, classe=self.classe,
            annee_scolaire=self.classe.annee_scolaire, niveau="PS")
        self.entree = dict(utilisateur=self.enseignant, classe=self.classe,
            domaine_id=self.adoption.contenu["domaines"][0]["id"], libelle="Je raconte ma construction",
            niveau="PS", date_observation=date(2026, 10, 1), adoption_attendue=self.adoption.pk)

    def creer(self, ids=None, **kwargs):
        return ajouter_reussite(ids=ids or [self.eleve.pk], **dict(self.entree, **kwargs))

    def test_section_de_creation_preferee_ou_choix_explicite(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        self.assertEqual(self.client.get(url, {"creer": 1}).context["form"]["niveau"].value(), "PS")
        self.sc_autre.niveau = "MS"
        self.sc_autre.save(update_fields=["niveau"])
        page = self.client.get(url, {"creer": 1})
        self.assertEqual(page.context["form"]["niveau"].value(), "")
        self.assertContains(page, "Choisissez une section pour créer la compétence.")
        page = self.client.get(url, {"creer": 1, "niveaux": "MS"})
        self.assertEqual(page.context["form"]["niveau"].value(), "MS")

    def test_structure_seule_sans_fausse_competence(self):
        self.assertEqual(self.adoption.usages.count(), 0)
        arbre = arbre_competences(self.ecole, classe=self.classe)
        self.assertEqual(len(arbre), 5)
        self.assertFalse(any(d.visibles for d in arbre))
        doc = document(); doc["domaines"][0]["competences"] = []
        with self.assertRaises(ValidationError): importer(doc)

    def test_reussite_datee_etat_modifiable_et_identite_distincte(self):
        a = self.creer(); b = self.creer()
        self.assertNotEqual(a.competence_id, b.competence_id)
        trace = Trace.objects.get(observation__competence=a.competence)
        self.assertTrue(trace.reussite)
        self.assertEqual(trace.date_observation, date(2026, 10, 1))
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=a.competence, statut="en_cours")
        trace.refresh_from_db()
        self.assertTrue(trace.reussite)
        self.assertEqual(Observation.objects.get(competence=a.competence).statut, "en_cours")
        self.assertEqual(EtatAnnuelObservation.objects.get(observation__competence=a.competence).statut, "en_cours")

    def test_recherche_eleve_reutilise_une_competence_libre_dans_sa_rubrique(self):
        locale = self.creer()
        self.client.force_login(self.enseignant)
        saisie = reverse("saisie_eleve", args=[self.autre.pk])
        self.assertNotContains(self.client.get(saisie), locale.competence.libelle)
        page = self.client.get(saisie, {"q": locale.competence.libelle, "fragment": 1})
        self.assertEqual(page.headers["X-Petits-Pas-Catalogue"], "1")
        self.assertContains(page, locale.competence.libelle)
        self.assertContains(page, "Activer le suivi pour cet élève")
        self.assertContains(page, "Créer une compétence distincte")
        resultat = self.client.post(page.context["url_resultats"], {
            "action": "activer-suivi", "adoption": self.adoption.pk, "competence": locale.competence_id,
        })
        self.assertContains(self.client.get(resultat.url), f'id="etat-c{locale.competence_id}"')
        self.assertFalse(Observation.objects.filter(eleve=self.autre).exists())
        self.assertEqual(CompetenceLocale.objects.count(), 1)

    def test_portee_et_extension_sans_attribution(self):
        a = self.creer()
        with self.assertRaises(PermissionDenied):
            modifier_etat(utilisateur=self.enseignant, eleve=self.autre, competence=a.competence, statut="reussi")
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.autre.pk], adoption_attendue=self.adoption.pk)
        self.assertFalse(Observation.objects.filter(eleve=self.autre).exists())
        self.assertEqual(EleveApprentissage.objects.count(), 2)

    def test_personnalisation_retrait_et_modification_collective(self):
        a = self.creer([self.eleve.pk, self.autre.pk], commentaire="<prenom> raconte")
        commune = a.competence.traces_communes.get()
        trace = personnaliser(utilisateur=self.enseignant, trace=commune.attributions.get(observation__eleve=self.eleve))
        enregistrer_commune(utilisateur=self.enseignant, classe=self.classe, competence=a.competence,
            ids=[self.autre.pk], valeurs={"commentaire": "Texte modifié"}, commune=commune)
        trace.refresh_from_db()
        self.assertEqual(trace.commentaire, "Lou raconte")
        self.assertTrue(trace.reussite)
        supprimer_commune(utilisateur=self.enseignant, commune=commune)
        trace.refresh_from_db(); self.assertIsNone(trace.supprime_le)
        self.assertEqual(EleveApprentissage.objects.filter(active=True).count(), 2)

    def test_sous_domaine_et_changement_de_base_conservent_suivi(self):
        s = self.adoption.contenu["sous_domaines"][0]
        a = self.creer(sous_domaine_id=s["id"])
        self.adopter(self.b)
        c = next(c for d in arbre_competences(self.ecole, classe=self.classe) for c in d.visibles if c.pk == a.competence_id)
        self.assertEqual(c.sous_domaine.nom, s["nom"])
        self.assertEqual(Trace.objects.filter(observation__competence=a.competence).count(), 1)

    def test_droits_date_et_atomicite(self):
        for options in ({"utilisateur": self.direction}, {"date_observation": date(2000, 1, 1)},
                        {"adoption_attendue": 0}, {"sous_domaine_id": 999999}):
            with self.assertRaises((PermissionDenied, ValidationError)):
                self.creer(**options)
        self.assertFalse(CompetenceLocale.objects.exists())
        self.assertFalse(Trace.objects.exists())

    def test_pas_de_promotion_dans_referentiel_commun(self):
        from .services.ajouts_referentiels import proposer_ajout, catalogue_reprises
        a = self.creer()
        with self.assertRaises(PermissionDenied):
            proposer_ajout(utilisateur=self.direction, ecole=self.ecole, annee=self.classe.annee_scolaire, locale=a)
        self.assertNotIn(a, catalogue_reprises(utilisateur=self.enseignant, ecole=self.ecole,
            annee=self.classe.annee_scolaire, classe=self.classe))

    def test_retrait_de_disponibilite_conserve_historique(self):
        a = self.creer()
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.eleve.pk], adoption_attendue=self.adoption.pk, retirer=True)
        with self.assertRaises(PermissionDenied):
            modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=a.competence, statut=None)
        self.assertEqual(Trace.objects.count(), 1)

    def test_cloture_interdit_modification_portee(self):
        from .services.cloture_referentiels import clore
        a = self.creer()
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            clore(utilisateur=self.enseignant, classe=self.classe)
        with self.assertRaises(ValidationError):
            associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
                ids=[self.autre.pk], adoption_attendue=self.adoption.pk)


class ParcoursLibre(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter
    creer = SuiviLibre.creer

    def test_categories_vides_et_sous_domaines_visibles(self):
        self.client.force_login(self.enseignant)
        for nom, args in (("saisie_eleve", [self.eleve.pk]), ("choisir_competence", [self.classe.pk])):
            page = self.client.get(reverse(nom, args=args))
            self.assertContains(page, "Ajouter une compétence")
            self.assertContains(page, "Langage oral")
            self.assertContains(page, "Découverte de l’écrit")

    def test_formulaire_sans_javascript_et_selection_expresse(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.get(url)
        d = dict(libelle="Je compose une suite fictive", domaine=self.entree["domaine_id"],
            eleves=[self.eleve.pk], niveau="PS", date_observation="2026-10-01", reussite="on",
            jeton=page.context["form"].initial["jeton"])
        reponse = self.client.post(url, d)
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(Trace.objects.get().reussite)
        self.assertEqual(EleveApprentissage.objects.count(), 1)
        self.assertFalse(Observation.objects.filter(eleve=self.autre).exists())

    def test_erreurs_rattachees_aux_champs_et_valeurs_conservees(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.get(url)
        page = self.client.post(url, dict(libelle="Texte conservé", domaine=self.entree["domaine_id"],
            eleves=[self.eleve.pk], niveau="PS", date_observation="2000-01-01",
            jeton=page.context["form"].initial["jeton"]))
        self.assertIn("date_observation", page.context["form"].errors)
        self.assertContains(page, "Texte conservé")
        self.assertFalse(CompetenceLocale.objects.exists())

    def test_portee_individuelle_carnet_complet_et_collectif(self):
        a = self.creer()
        self.client.force_login(self.enseignant)
        self.assertContains(self.client.get(reverse("saisie_eleve", args=[self.eleve.pk])), a.competence.libelle)
        self.assertNotContains(self.client.get(reverse("saisie_eleve", args=[self.autre.pk])), a.competence.libelle)
        self.assertNotContains(self.client.get(reverse("carnet", args=[self.autre.pk]), {"contenu": "tout"}), a.competence.libelle)
        page = self.client.get(reverse("saisie_competence", args=[self.classe.pk, a.competence_id]))
        self.assertContains(page, "Hors du suivi")
        self.assertContains(page, "Activer le suivi")
        self.assertEqual(self.client.post(reverse("basculer", args=[self.autre.pk, a.competence_id])).status_code, 403)

    def test_association_sans_reussite_et_refus_direction(self):
        a = self.creer()
        self.client.force_login(self.enseignant)
        url = reverse("eleves_apprentissage", args=[self.classe.pk, a.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        action = reverse("activer_suivi", args=[self.classe.pk, a.pk, self.autre.pk])
        self.assertEqual(self.client.post(action, {"action": "activer", "adoption": self.adoption.pk}).status_code, 302)
        self.assertFalse(Observation.objects.filter(eleve=self.autre).exists())
        self.client.force_login(self.direction)
        self.assertIn(self.client.get(url).status_code, (403, 404))

    def test_formulaire_perime_ne_cree_rien(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.get(url)
        jeton = page.context["form"].initial["jeton"]
        self.adopter(self.b)
        page = self.client.post(url, dict(libelle="Essai périmé", domaine=self.entree["domaine_id"],
            eleves=[self.eleve.pk], niveau="PS", date_observation="2026-10-01", jeton=jeton))
        self.assertEqual(page.status_code, 200)
        self.assertFalse(CompetenceLocale.objects.exists())

    def test_editeur_existant_reformule_libelle_sans_nouvelle_identite(self):
        a = self.creer()
        self.client.force_login(self.enseignant)
        url = reverse("ajout_classe", args=[self.classe.pk, a.pk])
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        page = self.client.post(url, {"action": "adapter", "jeton": page.context["jeton"],
            "libelle": "Je décris les étapes de ma construction", "visibilite": "on"})
        self.assertEqual(page.status_code, 302)
        self.assertEqual(CompetenceLocale.objects.count(), 1)
        page = self.client.get(reverse("saisie_eleve", args=[self.eleve.pk]))
        self.assertContains(page, "Je décris les étapes de ma construction")
        self.client.force_login(self.direction)
        self.assertIn(self.client.get(url).status_code, (403, 404))
        self.assertNotContains(self.client.get(reverse("ajouts_ecole")), a.competence.libelle)

    def test_retrait_ne_cree_pas_de_rattachement(self):
        a = self.creer()
        with self.assertRaises(ValidationError):
            associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
                ids=[self.autre.pk], adoption_attendue=self.adoption.pk, retirer=True)
        self.assertEqual(EleveApprentissage.objects.count(), 1)

    def test_fin_affectation_refuse_un_formulaire_deja_ouvert(self):
        from comptes.models import AffectationClasse
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.get(url)
        AffectationClasse.objects.filter(appartenance__utilisateur=self.enseignant).update(etat=AffectationClasse.TERMINEE)
        page = self.client.post(url, dict(libelle="Essai après fin de droit", domaine=self.entree["domaine_id"],
            eleves=[self.eleve.pk], niveau="PS", date_observation="2026-10-01", jeton=page.context["form"].initial["jeton"]))
        self.assertIn(page.status_code, (302, 403, 404))
        self.assertFalse(CompetenceLocale.objects.exists())


class CarnetsLibres(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter
    creer = SuiviLibre.creer

    def test_reussite_passee_reste_datee_apres_modification_etat(self):
        a = self.creer()
        modifier_etat(utilisateur=self.enseignant, eleve=self.eleve, competence=a.competence, statut="en_cours")
        self.client.force_login(self.enseignant)
        page = self.client.get(reverse("carnet", args=[self.eleve.pk]), {"contenu": "reussites"})
        self.assertContains(page, "Réussite observée le 1 octobre 2026")
        self.assertContains(page, "En cours d'apprentissage")
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            pdf = self.client.get(reverse("carnet_pdf", args=[self.eleve.pk]), {"contenu": "reussites"})
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        import shutil, subprocess
        if shutil.which("pdftotext"):
            texte = subprocess.run(["pdftotext", "-", "-"], input=pdf.content,
                                   capture_output=True, check=True).stdout.decode()
            self.assertIn("Je raconte ma construction", texte)
            self.assertIn("Réussite observée", texte)

    def test_masquage_et_cloture_conservent_le_carnet_et_le_sous_domaine(self):
        from .services.adaptations_referentiels import enregistrer_adaptation
        from .services.cloture_referentiels import clore
        a = self.creer(sous_domaine_id=self.adoption.contenu["sous_domaines"][0]["id"])
        enregistrer_adaptation(utilisateur=self.enseignant, ecole=self.ecole,
            annee=self.classe.annee_scolaire, classe=self.classe, adoption_attendue=self.adoption.pk,
            competence=a.competence, libelle="Je décris ma construction", visible=False, revision_attendue=0)
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            clore(utilisateur=self.enseignant, classe=self.classe)
        self.client.force_login(self.enseignant)
        page = self.client.get(reverse("carnet", args=[self.eleve.pk]),
                               {"annee": self.classe.annee_scolaire, "sous_domaines": "1"})
        self.assertContains(page, "Je décris ma construction")
        self.assertContains(page, "Langage oral")
        self.assertContains(page, "Réussite observée")

    def test_statistique_limitee_aux_eleves_encore_suivis(self):
        from .statistiques import repartition_competences
        a = self.creer([self.eleve.pk, self.autre.pk])
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.autre.pk], adoption_attendue=self.adoption.pk, retirer=True)
        c = next(c for d in arbre_competences(self.ecole, classe=self.classe) for c in d.visibles if c.pk == a.competence_id)
        repartition_competences(self.classe, [c])
        self.assertEqual(c.repartition["total"], 1)
        self.assertEqual(c.repartition["reussites"], 1)

    def test_nouvelle_annee_ouvre_suivi_sans_nouvel_etat(self):
        from .models import Classe, ReferentielAnnuel
        a = self.creer()
        c = Classe.objects.create(ecole=self.ecole, nom="Suite fictive", annee_scolaire="2027-2028")
        self.affecter_enseignant(c); c.activer()
        enfant = Eleve.objects.create(ecole=self.ecole, prenom="Jade")
        Scolarite.objects.create(eleve=enfant, classe=c, annee_scolaire=c.annee_scolaire, niveau="PS")
        annuel = ReferentielAnnuel.objects.create(ecole=self.ecole, annee_scolaire=c.annee_scolaire, version_proposee=self.a)
        ad = AdoptionReferentiel.objects.create(classe=c, annuel=annuel, version=self.a, contenu=self.adoption.contenu)
        associer(utilisateur=self.enseignant, classe=c, locale=a, ids=[enfant.pk], adoption_attendue=ad.pk)
        self.assertFalse(Observation.objects.filter(eleve=enfant).exists())
        self.assertFalse(EtatAnnuelObservation.objects.filter(annee_scolaire=c.annee_scolaire).exists())


class DeplacementsLibres(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter
    creer = SuiviLibre.creer

    def test_deplacement_conserve_origine_sans_ouvrir_le_suivi_destination(self):
        from .models import Classe
        from .suivi_libre import eleves_suivis
        a = self.creer()
        destination = Classe.objects.create(ecole=self.ecole, nom="Destination fictive",
                                            annee_scolaire=self.classe.annee_scolaire)
        self.scolarite.classe = destination
        self.scolarite.save(update_fields=["classe"])
        lien = EleveApprentissage.objects.get()
        lien.full_clean()
        self.assertEqual(lien.disponibilite.classe_id, self.classe.pk)
        self.assertNotIn(self.eleve.pk, eleves_suivis(self.classe, a.competence))
        self.assertNotIn(self.eleve.pk, eleves_suivis(destination, a.competence))
        self.assertEqual(Trace.objects.get().usage_referentiel.adoption.classe_id, self.classe.pk)

    def test_retrait_scolarite_avec_simple_disponibilite_est_explique(self):
        a = self.creer()
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.autre.pk], adoption_attendue=self.adoption.pk)
        self.client.force_login(self.direction)
        page = self.client.post(reverse("importer_eleves", args=[self.classe.pk]),
            {"action": "retirer", "eleve": self.autre.pk}, follow=True)
        self.assertEqual(page.status_code, 200)
        self.assertTrue(Scolarite.objects.filter(pk=self.sc_autre.pk).exists())
        self.assertContains(page, "compétences suivies")


class ErgonomieLibre(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter
    creer = SuiviLibre.creer

    def test_compteurs_personnels_et_desactivation_conserve_historique(self):
        from .views import _progression
        a = self.creer()
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.autre.pk], adoption_attendue=self.adoption.pk)
        eleves = [self.eleve, self.autre]
        _progression(eleves, self.ecole, classe=self.classe)
        self.assertEqual([(e.nb_reussies, e.total_competences) for e in eleves], [(1, 1), (0, 1)])
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.eleve.pk], adoption_attendue=self.adoption.pk, retirer=True)
        _progression(eleves, self.ecole, classe=self.classe)
        self.assertEqual([(e.nb_reussies, e.total_competences) for e in eleves], [(0, 0), (0, 1)])
        self.assertTrue(Trace.objects.filter(observation__eleve=self.eleve, reussite=True).exists())

    def test_creation_collective_sans_reussite_avec_icone(self):
        from .presentation import catalogue_icones
        from .models import ReglagePresentation
        icone = next(iter(catalogue_icones()))
        a = self.creer([self.eleve.pk, self.autre.pk], reussite=False, icone=icone)
        self.assertFalse(Observation.objects.filter(competence=a.competence).exists())
        self.assertEqual(a.disponibilites.get().eleves_suivis.count(), 2)
        self.assertEqual(ReglagePresentation.objects.get(competence=a.competence).icone, icone)

    def test_trace_sans_validation_et_retour_grille(self):
        a = self.creer(reussite=False, commentaire="Essai observé")
        self.assertFalse(Trace.objects.get().reussite)
        self.assertNotEqual(Observation.objects.get().statut, "reussi")
        self.client.force_login(self.enseignant)
        page = self.client.get(reverse("saisie_competence", args=[self.classe.pk, a.competence_id]))
        self.assertContains(page, "Activer le suivi")
        self.assertContains(page, "Désactiver le suivi")
        self.assertNotContains(page, "ne plus proposer")

    def test_activation_sans_reussite_refuse_contributeur_et_get(self):
        a = self.creer()
        url = reverse("activer_suivi", args=[self.classe.pk, a.pk, self.autre.pk])
        self.client.force_login(self.enseignant)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, {"action": "activer", "adoption": self.adoption.pk}).status_code, 302)
        self.assertFalse(Observation.objects.filter(eleve=self.autre).exists())
        self.client.force_login(self.direction)
        self.assertIn(self.client.post(url, {"action": "desactiver", "adoption": self.adoption.pk}).status_code, (403, 404))

    def test_revalidation_conserve_date_precedente_et_traces(self):
        a = self.creer()
        options = dict(utilisateur=self.enseignant, eleve=self.eleve, competence=a.competence)
        modifier_etat(**options, statut="en_cours", date_observation=date(2026, 10, 2))
        obs = modifier_etat(**options, statut="reussi", date_observation=date(2026, 10, 3))
        self.assertEqual(obs.date_reussite_precedente, date(2026, 10, 1))
        obs = modifier_etat(**options, statut="reussi", conserver_date=True)
        self.assertEqual(obs.date_observation, date(2026, 10, 1))
        self.assertEqual(obs.etats_annuels.get().date_derniere_reussite, date(2026, 10, 1))
        self.assertEqual(Trace.objects.get().date_observation, date(2026, 10, 1))

    def test_date_libre_validation_serveur_et_interface_sans_js(self):
        a = self.creer()
        self.client.force_login(self.enseignant)
        url = reverse("date_reussite", args=[self.eleve.pk, a.competence_id])
        page = self.client.post(url, {"choix": "autre", "date": "2000-01-01"})
        self.assertIn("date", page.context["form"].errors)
        page = self.client.post(url, {"choix": "autre", "date": "2026-10-09"})
        self.assertEqual(page.status_code, 302)
        obs = Observation.objects.get(competence=a.competence)
        self.assertEqual(obs.date_observation, date(2026, 10, 9))
        self.assertEqual(Trace.objects.get().date_observation, date(2026, 10, 1))
        page = self.client.get(reverse("saisie_eleve", args=[self.eleve.pk]))
        self.assertContains(page, 'name="choix"')
        self.assertContains(page, "Conserver la précédente réussite")
        self.client.force_login(self.direction)
        self.assertIn(self.client.post(url, {"choix": "aujourdhui"}).status_code, (403, 404))

    def test_date_refuse_suivi_inactif(self):
        a = self.creer()
        self.client.force_login(self.enseignant)
        url = reverse("date_reussite", args=[self.eleve.pk, a.competence_id])
        associer(utilisateur=self.enseignant, classe=self.classe, locale=a,
            ids=[self.eleve.pk], adoption_attendue=self.adoption.pk, retirer=True)
        self.assertEqual(self.client.post(url, {"choix": "aujourdhui"}).status_code, 403)
        self.assertEqual(Observation.objects.get(competence=a.competence).date_derniere_reussite, date(2026, 10, 1))

    def test_reussite_preselectionnee_en_individuel_et_collectif(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        self.assertTrue(self.client.get(url).context["form"]["reussite"].value())
        page = self.client.get(url, {"eleve": self.eleve.pk})
        self.assertTrue(page.context["form"]["reussite"].value())
        self.assertContains(page, "Compléments facultatifs")
        self.assertContains(page, "Réussite et trace")
        self.assertContains(page, "Ajouter une trace")
        self.assertContains(page, "Illustration de la compétence")

    def test_suivi_ferme_refuse_portee_et_date(self):
        a = self.creer()
        self.adoption.clos = True
        self.adoption.save(update_fields=["clos"])
        self.client.force_login(self.enseignant)
        url = reverse("activer_suivi", args=[self.classe.pk, a.pk, self.autre.pk])
        self.assertEqual(self.client.post(url, {"action": "activer", "adoption": self.adoption.pk}).status_code, 403)
        url = reverse("date_reussite", args=[self.eleve.pk, a.competence_id])
        self.assertEqual(self.client.post(url, {"choix": "aujourdhui"}).status_code, 403)


class ClassementLibre(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter

    def page(self, **params):
        self.client.force_login(self.enseignant)
        return self.client.get(reverse("ajouter_reussite", args=[self.classe.pk]), params)

    def test_hierarchie_sans_js_et_preselection_depuis_sous_domaine(self):
        sous = self.adoption.contenu["sous_domaines"][0]
        page = self.page(domaine=sous["domaine_id"], sous_domaine=sous["id"])
        self.assertContains(page, "Classement de la compétence")
        self.assertContains(page, '<optgroup')
        self.assertContains(page, f'data-domaine="{sous["domaine_id"]}"')
        self.assertContains(page, "Les sous-domaines sont regroupés par domaine")
        self.assertEqual(str(page.context["form"]["sous_domaine"].value()), str(sous["id"]))

    def donnees(self, sous=None, domaine=None):
        page = self.page()
        return dict(libelle="Je classe des formes fictives", niveau="PS", eleves=[self.eleve.pk],
            domaine=domaine or self.entree["domaine_id"], sous_domaine=sous or "",
            jeton=page.context["form"].initial["jeton"])

    def test_post_incoherent_refuse_sans_creation_et_conserve_texte(self):
        sous = next(s for s in self.adoption.contenu["sous_domaines"] if s["domaine_id"] != self.entree["domaine_id"])
        page = self.client.post(reverse("ajouter_reussite", args=[self.classe.pk]), self.donnees(sous=sous["id"]))
        self.assertIn("sous_domaine", page.context["form"].errors)
        self.assertContains(page, "Je classe des formes fictives")
        self.assertFalse(CompetenceLocale.objects.exists())

    def test_ajout_ordinaire_classe_dans_le_sous_domaine(self):
        self.page()
        sous = self.adoption.contenu["sous_domaines"][0]
        url = reverse("ajouts_classe", args=[self.classe.pk])
        choix = self.client.get(url).context["jeton"]
        page = self.client.post(url, {"action": "creer", "jeton": choix,
            "libelle": "Je décris un objet fictif", "niveau": "MS",
            "domaine": sous["domaine_id"], "sous_domaine": sous["id"]})
        self.assertEqual(page.status_code, 302)
        competence = CompetenceLocale.objects.get().competence
        self.assertTrue(competence.domaine.nom.startswith("Ajouts — "))
        self.assertEqual(competence.sous_domaine.nom, sous["nom"])
        self.assertEqual(competence.sous_domaine.domaine_id, competence.domaine_id)
        catalogue = self.client.get(reverse("catalogue_competences", args=[self.classe.pk]),
                                    {"q": competence.libelle})
        self.assertContains(catalogue, sous["nom"])
        self.assertContains(catalogue, competence.libelle)

        ancien_domaine, ancien_sous_domaine = competence.domaine_id, competence.sous_domaine_id
        autre_domaine = next(d["id"] for d in self.adoption.contenu["domaines"]
                             if d["id"] != sous["domaine_id"])
        detail = reverse("ajout_classe", args=[self.classe.pk, competence.origine_locale.pk])
        jeton = self.client.get(detail).context["jeton"]
        page = self.client.post(detail, {"action": "classement", "jeton": jeton,
            "niveau": "GS", "domaine": autre_domaine, "sous_domaine": ""})
        self.assertEqual(page.status_code, 302)
        competence.refresh_from_db()
        self.assertNotEqual(competence.domaine_id, ancien_domaine)
        self.assertIsNone(competence.sous_domaine_id)
        from .exports_classe import selection_classe
        from .models import Domaine, SousDomaine
        selection, _ = selection_classe(self.classe, self.enseignant)
        self.assertTrue(Domaine.objects.filter(selection[Domaine], pk=ancien_domaine).exists())
        self.assertTrue(SousDomaine.objects.filter(selection[SousDomaine], pk=ancien_sous_domaine).exists())

    def test_post_sans_js_sous_domaine_et_domaine_sans_sous_domaine(self):
        sous = self.adoption.contenu["sous_domaines"][-1]
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.post(url, self.donnees(sous=sous["id"], domaine=sous["domaine_id"]))
        self.assertEqual(page.status_code, 302)
        self.assertEqual(CompetenceLocale.objects.get().competence.sous_domaine_id, sous["id"])
        parents = {s["domaine_id"] for s in self.adoption.contenu["sous_domaines"]}
        domaine = next(d["id"] for d in self.adoption.contenu["domaines"] if d["id"] not in parents)
        autre = self.donnees(domaine=domaine)
        page = self.client.post(url, autre)
        self.assertContains(page, "Une compétence porte déjà ce libellé")
        self.assertEqual(CompetenceLocale.objects.count(), 1)
        page = self.client.post(url, {**autre, "confirmer_doublon": "1"})
        self.assertEqual(page.status_code, 302)
        self.assertTrue(CompetenceLocale.objects.order_by("pk").last().competence.sous_domaine_id is None)
        self.assertFalse(Observation.objects.exists())


class ParcoursAjoutCompetence(Base):
    setUp = SuiviLibre.setUp
    adopter = SuiviLibre.adopter

    def test_distinction_reconnait_le_libelle_et_les_competences_deja_presentees(self):
        from .distinction_competences import signer_distinction

        self.client.force_login(self.enseignant)
        competence = ajouter_reussite(ids=[self.eleve.pk], reussite=False, **self.entree).competence
        libelle = competence.libelle
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        invitation = signer_distinction(self.enseignant, self.adoption, libelle, [competence.pk])
        logique = {"creer": 1, "libelle": libelle, "distinction": invitation}
        page = self.client.get(url, logique)
        self.assertFalse(page.context["distinction_a_confirmer"])
        self.assertContains(page, "Compétences portant déjà ce libellé")
        self.assertNotContains(page, "Exemples de compétences")
        fragment = self.client.get(url, {**logique, "correspondances": 1, "texte": libelle.upper()})
        self.assertFalse(fragment.context["distinction_a_confirmer"])
        fragment = self.client.get(url, {"creer": 1, "correspondances": 1, "texte": libelle})
        self.assertTrue(fragment.context["distinction_a_confirmer"])
        self.assertEqual(fragment.headers["X-Petits-Pas-Correspondances"], "1")

        proche = self.client.get(url, {"creer": 1, "correspondances": 1, "texte": "raconte ma construction"})
        self.assertContains(proche, "Voir les compétences proches")
        self.assertContains(proche, 'class="bouton discret"')
        self.assertContains(proche, "Voir le suivi")
        self.assertFalse(proche.context["distinction_a_confirmer"])

        jeton = page.context["form"]["jeton"].value()
        donnees = {"jeton": jeton, "portee": "classe", "libelle": libelle,
                   "niveau": competence.niveau, "domaine": self.entree["domaine_id"]}
        from urllib.parse import urlencode
        destination = f"{url}?{urlencode(logique)}"
        self.assertEqual(self.client.post(destination, donnees).status_code, 302)
        conflit = self.client.post(destination, donnees)
        self.assertTrue(conflit.context["distinction_a_confirmer"])
        self.assertContains(conflit, "Vérifiez le choix sous le champ")
        confirmation = {**donnees, "confirmer_doublon": "1",
                        "correspondances_presentees": conflit.context["correspondances_presentees"]}
        self.assertEqual(self.client.post(destination, confirmation).status_code, 302)

    def test_ajouter_depuis_une_rubrique_de_leleve(self):
        self.client.force_login(self.enseignant)
        saisie = reverse("saisie_eleve", args=[self.eleve.pk])
        page = self.client.get(saisie, {"niveaux": self.eleve.niveau})
        rubrique = next(r for r in page.context["rubriques"] if r["id"] == self.entree["domaine_id"])
        self.assertContains(page, f'data-zone-sommaire="{rubrique["ancre"]}" open')
        self.assertContains(page, 'class="bouton discret"')
        self.assertContains(page, "Tout déplier")
        url = rubrique["ajout_url"]
        self.assertTrue(url.startswith(reverse("ajouter_reussite", args=[self.classe.pk])))
        creation = self.client.get(url)
        form = creation.context["form"]
        self.assertEqual(form["portee"].value(), "eleves")
        self.assertEqual(form["eleves"].value(), [self.eleve.pk])
        self.assertEqual(form["domaine"].value(), str(rubrique["id"]))
        self.assertFalse(form["reussite"].value())
        self.assertEqual(creation.context["retour_eleve"], f'{saisie}?niveaux={self.eleve.niveau}#{rubrique["ancre"]}')
        response = self.client.post(url, {
            "jeton": form["jeton"].value(), "portee": "eleves", "eleves": [self.eleve.pk],
            "libelle": "Je compare deux objets", "domaine": rubrique["id"], "niveau": self.eleve.niveau,
        })
        competence = CompetenceLocale.objects.get(competence__libelle="Je compare deux objets").competence
        self.assertRedirects(response, f"{saisie}?niveaux={self.eleve.niveau}#c{competence.pk}")
        self.assertFalse(Observation.objects.filter(competence=competence).exists())

    def test_liens_distinguent_les_parcours_sans_elargir_les_droits(self):
        self.client.force_login(self.enseignant)
        libre = reverse("ajouter_reussite", args=[self.classe.pk])
        commun = reverse("ajouts_classe", args=[self.classe.pk])
        page = self.client.get(libre)
        catalogue = reverse("catalogue_competences", args=[self.classe.pk])
        self.assertContains(page, "Créer une compétence pour des élèves")
        self.assertContains(self.client.get(commun), f'href="{catalogue}?ajouter=1"')
        page = self.client.get(catalogue, {"ajouter": 1})
        self.assertTrue(page.context["url_creation"])
        self.client.force_login(self.direction)
        self.assertNotContains(self.client.get(commun), f'href="{catalogue}?ajouter=1"')
        self.assertEqual(self.client.get(catalogue, {"ajouter": 1}).status_code, 404)

    def test_reussite_preselectionnee_sans_selection_collective_et_decochage_conserve(self):
        self.client.force_login(self.enseignant)
        url = reverse("ajouter_reussite", args=[self.classe.pk])
        page = self.client.get(url)
        self.assertTrue(page.context["form"]["reussite"].value())
        self.assertFalse(page.context["form"]["eleves"].value())
        donnees = dict(domaine=self.entree["domaine_id"], niveau="PS", eleves=[self.eleve.pk],
            jeton=page.context["form"].initial["jeton"])
        page = self.client.post(url, donnees)
        self.assertIn("libelle", page.context["form"].errors)
        self.assertFalse(page.context["form"]["reussite"].value())
        donnees["libelle"] = "Je raconte un souvenir fictif"
        self.assertEqual(self.client.post(url, donnees).status_code, 302)
        self.assertFalse(Observation.objects.exists())
