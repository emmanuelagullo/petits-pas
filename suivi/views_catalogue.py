from urllib.parse import urlencode
import re

from django.contrib import messages
from django.core import signing
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.urls import reverse
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.template.defaultfilters import truncatechars
from django.views.decorators.http import require_http_methods

from .autorisations import GERER_REFERENTIEL_CLASSE, GERER_REFERENTIEL_ECOLE, MODIFIER_ETAT, VOIR_SUIVI, autorise, charger_classe_autorisee
from .catalogue_competences import catalogue_classe
from .consultation_referentiels import cle_recherche_libelle, recherche_par_rubriques, rechercher_apprentissages
from .contexte_ecole import ecole_courante
from .forms_suivi_libre import PorteeCatalogueForm
from .gestion_catalogue import changer_visibilite, deplacer
from .models import AdaptationCompetence, Competence, DisponibiliteCompetenceLocale
from .navigation import ancrer_competence, chemin_classe, chemin_retour_competences, lien, lien_creation_rubrique, ouvrir_competence_depuis_collectif, retour_competences, retour_saisie_eleve
from .referentiels import adoption_courante, contenu_adoption, contenu_origine
from .rubriques import contenu_classement, groupes_suivi, regrouper_rubriques_saisie, rubriques_masquees, rubriques_saisissables
from .services.adaptations_referentiels import ajouter_au_suivi
from .services.ajouts_referentiels import catalogue_reprises, reprendre_ajout
from .services.sources_catalogue import ajouter_depuis_source, cle_source_ajout, competence_id_source, lignes_source, sources_catalogue
from .services.selection_catalogue import regler_selection
from .services.suggestions_competences import identites_exactes_externes, suggestions_externes
from .sections_competences import SECTIONS, sections_competences
from .suivi_libre import est_libre
from .views import acces_requis


FILTRES = ("source", "q", "niveau", "domaine", "sous_domaine", "ajouter", "depuis_saisie", "inclure_masquees", "inclure_competences_masquees")
CONTEXTE = ("classement", "groupe", "eleve", "collectif")
RETOUR_CATALOGUE = ("catalogue_retour", "source_retour")


def reponse_fragment_catalogue(request, contexte):
    response = render(request, "suivi/partiels/catalogue_resultats.html", contexte)
    response.headers["X-Petits-Pas-Catalogue"] = "1"
    return response


def criteres_catalogue(request):
    return {cle: request.GET[cle][:300] for cle in (*FILTRES, *CONTEXTE, *RETOUR_CATALOGUE) if cle in request.GET}


def recherche_catalogue(lignes, q, *, externe=False):
    def texte(ligne):
        return ligne["competence"]["libelle"] if externe else ligne["competence"].libelle

    return recherche_par_rubriques(lignes, q, texte=texte)


def raccourcis_catalogue(route, classe, parametres, correspondances, q, filtres, visibles, exact_visible, retour):
    """Pointer vers des résultats autorisés, en ne changeant que les critères nécessaires."""
    raccourcis = {}
    cle = cle_recherche_libelle(q)
    for ligne, origine, libelle, section, nom_source in correspondances:
        exacte = cle_recherche_libelle(libelle) == cle
        if id(ligne) in visibles or (visibles and (exact_visible or not exacte)):
            continue
        changements, indications = {}, []
        if origine != filtres["source"]:
            changements["source"] = origine
            indications.append(nom_source)
        if filtres["niveaux"] and section not in filtres["niveaux"]:
            changements["niveau"] = section
            indications.append(SECTIONS.get(section, section))
        for critere in ("domaine", "sous_domaine"):
            if filtres[critere] and filtres[critere] != ligne[critere]:
                changements[critere] = ligne[critere]
                indications.append(ligne[critere] or "toutes les sous-rubriques")
        gestion = ligne if not origine or origine in ("propositions-ecole", "ajouts-autres-classes") else (ligne.get("gestion") or {})
        for cle_masque, filtre, texte in (
            ("rubrique_masquee", "inclure_masquees", "rubrique masquée"),
            ("competence_masquee", "inclure_competences_masquees", "compétence masquée"),
        ):
            if gestion.get(cle_masque) and parametres.get(filtre) != "1":
                changements[filtre] = "1"
                indications.append(texte)
        if changements:
            url = lien(route, classe.pk, **{**parametres, **changements}, recherche_initiale=retour)
            raccourcis.setdefault(url, "Voir · " + " · ".join(indications or [nom_source]))
    return [(libelle, url) for url, libelle in list(raccourcis.items())[:5]]


def eleve_contextuel(request, classe):
    valeur = request.GET.get("eleve", "")
    if not valeur.isascii() or not valeur.isdecimal() or len(valeur) > 18:
        return None
    return classe.eleves.filter(pk=int(valeur)).first()


def choix_portee(request, classe, source, reference):
    adoption = adoption_courante(classe)
    if not adoption or adoption.clos or not autorise(request.user, MODIFIER_ETAT, classe) or not autorise(
            request.user, GERER_REFERENTIEL_CLASSE, classe):
        raise PermissionDenied
    externe = request.GET.get("reprise_externe") == "1" and bool(source)
    regle = reprise = None
    if source:
        choix = sources_catalogue(request.user, classe, adoption).get(source)
        if choix is None:
            raise PermissionDenied
        _, version, autre = choix
        if externe and cle_source_ajout(version, autre) in classe.sources_ajout_ecartees:
            raise PermissionDenied
        candidat = next((c for ref, c, _, _ in lignes_source(version, autre, utilisateur=request.user, classe=classe)
                         if ref == reference), None)
        if candidat:
            cid = competence_id_source(classe, version, reference, candidat)
            regle = AdaptationCompetence.objects.filter(classe=classe, competence_id=cid).first()
    else:
        candidats = contenu_adoption(adoption).get("competences", [])
        candidat = next((c for c in candidats if str(c["id"]) == reference), None)
        if not candidat and reference.isascii() and reference.isdecimal() and len(reference) <= 18:
            reprise = catalogue_reprises(utilisateur=request.user, ecole=classe.ecole,
                annee=classe.annee_scolaire, classe=classe).filter(competence_id=int(reference)).first()
            if reprise:
                candidat = {"id": reprise.competence_id, "libelle": reprise.competence.libelle}
        if candidat:
            competence = Competence.objects.get(pk=candidat["id"])
            if est_libre(competence):
                raise PermissionDenied
            regle = AdaptationCompetence.objects.filter(classe=classe, competence=competence).first()
    if candidat is None:
        raise Http404
    ciblee = bool(regle and regle.selection_eleves)
    eleve = eleve_contextuel(request, classe)
    collectif = request.GET.get("collectif") == "1"
    initial = {"portee": "eleves" if ciblee or eleve or collectif else "classe"}
    if externe and request.GET.get("retour_eleve") and (not eleve or not autorise(request.user, MODIFIER_ETAT, eleve)):
        raise PermissionDenied
    if eleve:
        initial["eleves"] = [eleve.pk]
    elif collectif:
        initial["eleves"] = list(classe.eleves.values_list("pk", flat=True))
    if ciblee:
        deja = set(regle.eleves_selectionnes.filter(active=True, scolarite__classe=classe,
            scolarite__eleve__archive_le__isnull=True).values_list("scolarite__eleve_id", flat=True))
        initial["eleves"] = sorted(deja | set(initial.get("eleves", [])))
    attendu = [request.user.pk, classe.pk, adoption.pk, source, reference, regle.revision if regle else 0]
    initial["jeton"] = signing.dumps(attendu, salt="portee-catalogue")
    form = PorteeCatalogueForm(request.POST if request.method == "POST" else None, classe=classe, initial=initial)
    route = "choisir_competence" if request.GET.get("depuis_saisie") == "1" else "catalogue_competences"
    criteres = criteres_catalogue(request)
    retour = lien(route, classe.pk, **criteres)
    if externe:
        retour = ((retour_saisie_eleve(request, eleve.pk) if eleve else retour_competences(request, classe))
                  or (lien("saisie_eleve", eleve.pk) if eleve else lien("choisir_competence", classe.pk)))
    if request.method == "POST" and form.is_valid():
        try:
            if signing.loads(form.cleaned_data["jeton"], salt="portee-catalogue", max_age=1800) != attendu:
                raise ValidationError("Le suivi a changé. Rechargez le formulaire de sélection.")
            with transaction.atomic():
                revision = attendu[-1]
                if source:
                    competence = ajouter_depuis_source(utilisateur=request.user, classe=classe,
                        source=source, reference=reference, adoption_attendue=adoption.pk,
                        revision_attendue=revision, exclusivement_nouvelle=externe)
                    revision = AdaptationCompetence.objects.filter(classe=classe, competence=competence
                        ).values_list("revision", flat=True).first() or 0
                if reprise:
                    reprendre_ajout(utilisateur=request.user, ecole=classe.ecole, annee=classe.annee_scolaire,
                        classe=classe, locale=reprise, adoption_attendue=adoption.pk)
                ids = form.cleaned_data["eleves"] if form.cleaned_data["portee"] == "eleves" else None
                regler_selection(utilisateur=request.user, classe=classe, competence=competence,
                    adoption_attendue=adoption.pk, revision_attendue=revision, ids=ids)
            messages.success(request, "Le suivi de cette compétence a été mis à jour.")
            if externe:
                if not eleve and retour.partition("?")[0].partition("#")[0] == lien("choisir_competence", classe.pk):
                    return redirect(ouvrir_competence_depuis_collectif(request.user, classe, competence.pk, retour))
                return redirect(ancrer_competence(retour, competence.pk))
            if eleve and ids is not None and eleve.pk in ids:
                return redirect(lien("saisie_eleve", eleve.pk, ancre=f"c{competence.pk}"))
            retour_resultat = lien(route, classe.pk, ancre=f"c{competence.pk}", **criteres)
            if route == "choisir_competence":
                return redirect(ouvrir_competence_depuis_collectif(request.user, classe, competence.pk, retour_resultat))
            return redirect(retour_resultat)
        except signing.BadSignature:
            form.add_error(None, "Le formulaire a expiré. Rechargez la page.")
        except ValidationError as cause:
            form.add_error(None, cause)
    ariane = chemin_classe(classe) + [(eleve.nom_court, retour)] if externe and eleve else chemin_retour_competences(classe, retour)
    return render(request, "suivi/portee_catalogue.html", {"classe": classe, "libelle": candidat["libelle"],
                  "ariane": ariane, "form": form, "retour": retour,
                  "ajout_suivi": bool(source or reprise or not candidat.get("active"))})


@acces_requis
@require_http_methods(["GET", "HEAD", "POST"])
def catalogue(request, pk, saisie_collective=False, *, echange_import=None, echange_export=None):
    if not saisie_collective and request.GET.get("organiser") == "1":
        from .views_rubriques import gerer_rubriques

        return gerer_rubriques(request, pk, integre=True)
    classe = charger_classe_autorisee(request.user, pk, VOIR_SUIVI, ecole=ecole_courante(request))
    route = "choisir_competence" if saisie_collective else "catalogue_competences"
    source = request.GET.get("source", "")[:40]
    filtres_ajouts = {
        "ajouts-classe": "Ajouts au référentiel de la classe",
        "propositions-ecole": "Compétences mises à disposition par l’école",
        "ajouts-autres-classes": "Ajouts d’autres classes que vous gérez",
    }
    filtre_ajouts = source if source in filtres_ajouts and not saisie_collective else ""
    if filtre_ajouts:
        source = ""
    if request.GET.get("selection"):
        return choix_portee(request, classe, source, request.GET["selection"][:120])
    recherche_initiale = retour_competences(request, classe, "recherche_initiale")
    retour_gestion = recherche_initiale or lien(route, classe.pk, **criteres_catalogue(request))
    deplacement = None
    if request.GET.get("deplacement"):
        deplacement = deplacer(request, classe, request.GET["deplacement"], retour_gestion)
        if not isinstance(deplacement, dict):
            return deplacement
    if request.method == "POST" and not deplacement and request.POST.get("action") == "visibilite_catalogue":
        return changer_visibilite(request, classe, retour_gestion)
    if request.method == "POST" and not deplacement:
        action = request.POST.get("action")
        if action not in ("ajouter_au_suivi", "ajouter_depuis_source", "ajouter_proposition"):
            raise PermissionDenied
        try:
            adoption_attendue = int(request.POST.get("adoption", ""))
            if action == "ajouter_depuis_source":
                competence = ajouter_depuis_source(utilisateur=request.user, classe=classe, source=source,
                    reference=request.POST.get("reference", ""), adoption_attendue=adoption_attendue)
                competence_id = competence.pk
            elif action == "ajouter_proposition":
                from django.shortcuts import get_object_or_404

                locale = get_object_or_404(catalogue_reprises(
                    utilisateur=request.user, ecole=classe.ecole, annee=classe.annee_scolaire, classe=classe,
                ), pk=int(request.POST.get("locale", "")))
                reprendre_ajout(utilisateur=request.user, ecole=classe.ecole, annee=classe.annee_scolaire,
                                classe=classe, locale=locale, adoption_attendue=adoption_attendue)
                competence_id = locale.competence_id
            else:
                competence_id = int(request.POST.get("competence", ""))
                ajouter_au_suivi(utilisateur=request.user, classe=classe,
                    competence_id=competence_id,
                    adoption_attendue=adoption_attendue, revision_attendue=int(request.POST.get("revision", "")))
        except ValueError:
            messages.error(request, "Rechargez le catalogue avant d’ajouter cette compétence.")
        except ValidationError as cause:
            messages.error(request, " ".join(cause.messages))
        else:
            messages.success(request, "Compétence ajoutée au suivi de la classe.")
            criteres = criteres_catalogue(request)
            if action == "ajouter_proposition" and filtre_ajouts:
                criteres.update(source="" if filtre_ajouts in ("propositions-ecole", "ajouts-autres-classes") else "ajouts-classe",
                                domaine="", sous_domaine="")
            retour = lien(route, classe.pk, ancre=f"c{competence_id}", **criteres)
            if saisie_collective:
                return redirect(ouvrir_competence_depuis_collectif(request.user, classe, competence_id, retour))
            return redirect(retour)
        return redirect(lien(route, classe.pk, **criteres_catalogue(request)))
    q = request.GET.get("q", "").strip()[:300]
    section_choisie, niveaux = sections_competences(request, classe)
    niveau = niveaux[0] if len(niveaux) == 1 else ""
    adoption = adoption_courante(classe)
    ouvert = bool(adoption and not adoption.clos)
    gerer = ouvert and autorise(request.user, GERER_REFERENTIEL_CLASSE, classe)
    cibler = ouvert and autorise(request.user, MODIFIER_ETAT, classe)
    depuis_ajout = (gerer or cibler) and request.GET.get("ajouter") == "1"
    eleve = eleve_contextuel(request, classe) if depuis_ajout else None
    collectif = saisie_collective or (depuis_ajout and request.GET.get("collectif") == "1")
    contenu = contenu_classement(adoption) if adoption else {}
    classement = next((d for d in contenu.get("domaines", [])
                       if str(d["id"]) == request.GET.get("classement")), {})
    groupe = next((g for g in contenu.get("sous_domaines", [])
                  if str(g["id"]) == request.GET.get("groupe") and g["domaine_id"] == classement.get("id")), {})
    domaine = request.GET.get("domaine", classement.get("nom", "") if not source else "")
    sous_domaine = request.GET.get("sous_domaine", groupe.get("nom", "") if not source else "")
    parametres = criteres_catalogue(request)
    if saisie_collective:
        parametres.update(collectif="1", ajouter="1", depuis_saisie="1")
    parametres["niveau"] = section_choisie
    url_resultats = lien(route, classe.pk, **parametres)
    sources = sources_catalogue(request.user, classe, adoption) if gerer else {}
    if not ouvert and not saisie_collective and autorise(request.user, GERER_REFERENTIEL_CLASSE, classe):
        from .services.sources_catalogue import sources_privees_classe

        sources = sources_privees_classe(classe)
    if source and source not in sources:
        raise PermissionDenied
    lignes = catalogue_classe(classe, request.user, reprises_ciblees=bool(q))
    regles_visibilite = {
        (cid, scope): visible for cid, scope, visible in AdaptationCompetence.objects.filter(
            Q(classe=classe) | Q(classe__isnull=True), ecole=classe.ecole,
            annee_scolaire=classe.annee_scolaire, visible__isnull=False
        ).values_list("competence_id", "classe_id", "visible")
    }
    revisions_classe = dict(AdaptationCompetence.objects.filter(classe=classe)
                           .values_list("competence_id", "revision"))
    inclure_competences_masquees = request.GET.get("inclure_competences_masquees") == "1"
    deplace = next((ligne for ligne in lignes if not ligne["disponible"]
                    and str(ligne["competence"].pk) == request.GET.get("deplace")), None)
    url_deplacement = ""
    if deplace:
        choix = {cle: valeur for cle, valeur in parametres.items()
                 if cle not in ("classement", "groupe", "source", "domaine", "sous_domaine")}
        choix.update(domaine=deplace["domaine"], sous_domaine=deplace["sous_domaine"],
                     inclure_competences_masquees=1, inclure_masquees=1)
        url_deplacement = lien(route, classe.pk, **choix)
    domaines_masques, groupes_masques = rubriques_masquees(classe)
    inclure_masquees = request.GET.get("inclure_masquees") == "1"
    for ligne in lignes:
        competence = ligne["competence"]
        ligne["competence_masquee"] = (not ligne["disponible"] and not competence.active
            and regles_visibilite.get((competence.pk, classe.pk), regles_visibilite.get((competence.pk, None))) is False)
        ligne["rubrique_masquee"] = (competence.domaine_id in domaines_masques or competence.sous_domaine_id in groupes_masques
            or ligne["domaine_affiche_id"] in domaines_masques or ligne["sous_domaine_affiche_id"] in groupes_masques)
    etats_domaines, etats_groupes = {}, {}
    for ligne in lignes:
        if ligne["disponible"]:
            continue
        competence = ligne["competence"]
        domaine_id = ligne["domaine_affiche_id"] or competence.domaine_id
        groupe_id = ligne["sous_domaine_affiche_id"] or competence.sous_domaine_id
        if domaine_id in domaines_masques:
            etats_domaines[domaine_id] = "masquee"
        else:
            etats_domaines.setdefault(domaine_id, "hors-suivi")
            if competence.active and not ligne["rubrique_masquee"]:
                etats_domaines[domaine_id] = ""
        if groupe_id is not None:
            if groupe_id in groupes_masques:
                etats_groupes[groupe_id] = "masquee"
            elif domaine_id in domaines_masques:
                etats_groupes[groupe_id] = "masquee-parente"
            else:
                etats_groupes.setdefault(groupe_id, "hors-suivi")
                if competence.active and not ligne["rubrique_masquee"]:
                    etats_groupes[groupe_id] = ""
    for ligne in lignes:
        competence = ligne["competence"]
        ligne["etat_domaine"] = etats_domaines.get(ligne["domaine_affiche_id"] or competence.domaine_id, "")
        ligne["etat_sous_domaine"] = etats_groupes.get(ligne["sous_domaine_affiche_id"] or competence.sous_domaine_id, "")
    a_des_competences_masquees = any(l["competence_masquee"] for l in lignes)
    presentes = {l["competence"].pk: l for l in lignes if not l["disponible"]}
    ajoutes = {c["id"] for c in contenu_adoption(adoption)["competences"]} - {
        c["id"] for c in contenu_origine(adoption)["competences"]
    } if adoption and filtre_ajouts == "ajouts-classe" else set()
    proposes = set(DisponibiliteCompetenceLocale.objects.filter(
        locale__ecole=classe.ecole, classe__isnull=True, annee_scolaire=classe.annee_scolaire,
    ).values_list("locale_id", flat=True)) if gerer else set()
    for ligne in lignes:
        locale = ligne["locale"]
        if not locale or not ligne["disponible"] or locale.suivi_libre:
            continue
        ligne["proposee_ecole"] = locale.pk in proposes
        ligne["ajout_proposition"] = gerer and not saisie_collective and not depuis_ajout
        if ligne["ajout_proposition"]:
            if ligne["proposee_ecole"]:
                ligne["source_ajout"] = "propositions-ecole"
            elif locale.classe_origine_id and locale.classe_origine_id != classe.pk:
                ligne["source_ajout"] = "ajouts-autres-classes"
    if filtre_ajouts == "ajouts-classe":
        lignes = [l for l in lignes if l["competence"].pk in ajoutes and l["portee"] != "cible"]
    elif filtre_ajouts:
        lignes = [l for l in lignes if l.get("ajout_proposition")
                  and (l["proposee_ecole"] if filtre_ajouts == "propositions-ecole" else
                       l["locale"].classe_origine_id and l["locale"].classe_origine_id != classe.pk)]
    catalogue_avant_masquage = lignes
    classer_propositions = not (saisie_collective or depuis_ajout or filtre_ajouts)
    if classer_propositions:
        lignes = [ligne for ligne in lignes if not ligne["disponible"]]
    if not inclure_competences_masquees:
        lignes = [l for l in lignes if not l["competence_masquee"] or l["locale"] and not l["locale"].suivi_libre]
    if not inclure_masquees:
        lignes = [ligne for ligne in lignes if not ligne["rubrique_masquee"]]
    cle = cle_recherche_libelle(q)
    locales_trouvees = recherche_catalogue(catalogue_avant_masquage, q) if cle else []
    correspondances = [
        (l, l["source_ajout"], l["competence"].libelle, l["competence"].niveau,
         filtres_ajouts[l["source_ajout"]]) if classer_propositions and l.get("source_ajout")
        else (l, "", l["competence"].libelle, l["competence"].niveau, "Catalogue de la classe")
        for l in locales_trouvees
    ]
    exacte_locale = any(cle_recherche_libelle(c[2]) == cle for c in correspondances)
    sources_ajout = {cle_source: choix for cle_source, choix in sources.items()
                     if cle_source == source or cle_source_ajout(choix[1], choix[2]) not in classe.sources_ajout_ecartees}
    externes_par_source = {
        identifiant: list(lignes_source(version, autre, utilisateur=request.user, classe=classe))
        for identifiant, (_, version, autre) in sources_ajout.items()
        if identifiant == source or (cle and not exacte_locale and not saisie_collective)
    }
    for identifiant, externes in externes_par_source.items():
        if not cle or identifiant == source:
            continue
        index = [{"libelle": c["libelle"], "ligne": dict(
            competence=c, domaine=nom, sous_domaine=sous,
                                  domaine_affiche_id=c.get("domaine_affiche_id", nom),
                                  sous_domaine_affiche_id=c.get("sous_domaine_affiche_id", sous))} for _, c, nom, sous in externes]
        correspondances.extend(
            (l, identifiant, l["competence"]["libelle"], l["competence"]["niveau"], sources[identifiant][0])
            for l in (item["ligne"] for item in rechercher_apprentissages(index, q))
        )
    if source:
        _, version, autre = sources[source]
        externes = externes_par_source[source]
        disponibles = [dict(reference=ref, competence=c, domaine=nom, sous_domaine=sous,
                                  domaine_affiche_id=c.get("domaine_affiche_id", nom),
                                  sous_domaine_affiche_id=c.get("sous_domaine_affiche_id", sous))
                       for ref, c, nom, sous in externes]
        if version and version.contenu.get("origine") == "source_declaree":
            from .identites_referentiels import references_suivi
            ids = references_suivi(classe.ecole, version)
        else:
            ids = {ref: c["id"] for ref, c, _, _ in externes}
        for ligne in disponibles:
            deja = presentes.get(ids.get(ligne["reference"]))
            ligne["gestion"] = deja
            if gerer and version and version.contenu.get("origine") == "source_declaree":
                ligne["variante_externe"] = lien("ajouts_classe", classe.pk, source_variante=source,
                    reference_variante=ligne["reference"], origine="catalogue", retour=url_resultats)
            ligne["deja_suivie"] = bool(deja and deja["competence"].active)
            ligne["ancre"] = f"c{ids[ligne['reference']]}" if deja else ""
            if ligne["deja_suivie"]:
                ligne["url"] = lien("saisie_competence", classe.pk, ids[ligne["reference"]], filtre=niveau or "tous", retour=lien(route, classe.pk, ancre=ligne["ancre"], **parametres))
            if cibler and gerer and not ligne["deja_suivie"] and not (deja and deja["competence_masquee"]):
                ligne["choix_portee"] = lien("catalogue_competences", classe.pk,
                    **parametres, selection=ligne["reference"])
        if cle:
            correspondances.extend(
                (l, source, l["competence"]["libelle"], l["competence"]["niveau"], sources[source][0])
                for l in recherche_catalogue(disponibles, q, externe=True)
            )
        disponibles = [l for l in disponibles if not l["gestion"] or (
            (inclure_competences_masquees or not l["gestion"]["competence_masquee"])
            and (inclure_masquees or not l["gestion"]["rubrique_masquee"]))]
        lignes = []
    else:
        disponibles = []
    categories = disponibles if source else lignes
    domaines = list(dict.fromkeys(l["domaine"] for l in categories))
    if classement and not source and classement["nom"] not in domaines:
        domaines.append(classement["nom"])
    if domaine not in domaines:
        domaine = ""
    groupes = list(dict.fromkeys(l["sous_domaine"] for l in categories
                                 if l["sous_domaine"] and (not domaine or l["domaine"] == domaine)))
    if groupe and domaine == classement.get("nom") and not source and groupe["nom"] not in groupes:
        groupes.append(groupe["nom"])
    if sous_domaine not in groupes:
        sous_domaine = ""
    ids_ajoutables = {c["id"] for c in contenu_origine(adoption).get("competences", [])} if ouvert and gerer else set()
    illustration_modifiable = (route == "catalogue_competences" and not depuis_ajout and not source
                               and not (adoption and adoption.clos)
                               and autorise(request.user, MODIFIER_ETAT, classe))
    for ligne in presentes.values():
        competence = ligne["competence"]
        locale = ligne["locale"]
        retour_ligne = lien(route, classe.pk, ancre=f"c{competence.pk}", **parametres)
        if illustration_modifiable:
            ligne["illustration_url"] = lien("presentation_competence_classe", classe.pk, competence.pk,
                                            retour=retour_ligne)
            ligne["phrases_url"] = lien("presentation_competence_classe", classe.pk, competence.pk,
                                       volet="phrases", retour=retour_ligne)
        if competence.active:
            ligne["url"] = lien("saisie_competence", classe.pk, competence.pk, filtre=niveau or "tous", retour=retour_ligne)
        if gerer and (not (locale and locale.suivi_libre) or cibler):
            origine = {"recherche_initiale": recherche_initiale} if recherche_initiale else {}
            retour_modification = ancrer_competence(recherche_initiale, competence.pk) if recherche_initiale else retour_ligne
            ligne["deplacement"] = lien(route, classe.pk, **parametres, **origine, deplacement=competence.pk,
                                        ancre="deplacement-competence")
            ligne["revision_gestion"] = revisions_classe.get(competence.pk, 0)
            if cibler and competence.active and not (locale and locale.suivi_libre):
                ligne["modifier_suivi"] = lien("catalogue_competences", classe.pk, **parametres, selection=competence.pk)
            if ligne["competence_masquee"]:
                ligne["visibilite"] = "reafficher"
            elif competence.active:
                ligne["visibilite"] = "masquer"
            if not (locale and locale.suivi_libre):
                ligne["variante"] = lien("ajouts_classe", classe.pk, variante=competence.pk,
                                        origine="catalogue", retour=retour_modification)
            if locale:
                ligne["modifier"] = lien("ajout_classe", classe.pk, locale.pk, origine="catalogue", retour=retour_modification)
            else:
                ligne["modifier"] = lien("adaptation_competence_classe", classe.pk, competence.pk, retour=retour_modification)
    for ligne in catalogue_avant_masquage:
        competence = ligne["competence"]
        if competence.pk in ids_ajoutables and not competence.active and not ligne["competence_masquee"]:
            ligne["ajout_au_suivi"] = True
            ligne["revision"] = revisions_classe.get(competence.pk, 0)
        locale = ligne["locale"]
        if cibler and ligne["disponible"] and locale and locale.suivi_libre:
            contexte = {"eleve": eleve.pk} if eleve else {"collectif": 1} if collectif else {}
            ligne["choix_portee"] = lien("eleves_apprentissage", classe.pk, locale.pk, filtre=niveau or "tous",
                origine="catalogue", retour=url_resultats, **contexte)
        if gerer and cibler and not (locale and locale.suivi_libre) and not ligne["competence_masquee"]:
            if ligne["disponible"] or not competence.active:
                ligne["choix_portee"] = lien("catalogue_competences", classe.pk, **parametres, selection=competence.pk)
    def classement_retenu(ligne):
        return (not domaine or ligne["domaine"] == domaine) and (not sous_domaine or ligne["sous_domaine"] == sous_domaine)

    lignes = recherche_catalogue([
        l for l in lignes if classement_retenu(l) and (not niveaux or l["competence"].niveau in niveaux)
    ], q)
    disponibles = recherche_catalogue([
        l for l in disponibles if classement_retenu(l) and (not niveaux or l["competence"]["niveau"] in niveaux)
    ], q, externe=True)
    deplacement_en_ligne = bool(deplacement and (
        any(l["competence"].pk == deplacement["competence"]["id"] for l in lignes)
        or any(l["gestion"] and l["gestion"]["competence"].pk == deplacement["competence"]["id"] for l in disponibles)
    ))
    visibles = {id(l) for l in (*lignes, *disponibles)}
    exacte = any(cle_recherche_libelle(c[2]) == cle for c in correspondances)
    exacte_visible = any(id(c[0]) in visibles and cle_recherche_libelle(c[2]) == cle for c in correspondances)
    recherches_elargies = raccourcis_catalogue(
        route, classe, parametres, sorted(correspondances, key=lambda c: cle_recherche_libelle(c[2]) != cle), q,
        {"source": source, "niveaux": niveaux, "domaine": domaine,
        "url_grille_classe": reverse("grille_classe", args=[classe.pk]) + "?" + urlencode(
            [("filtres", 1), ("origine", "saisie"), *(("niveaux", v) for v in niveaux)]), "sous_domaine": sous_domaine},
        visibles, exacte_visible, recherche_initiale or url_resultats,
    )
    lignes_reprises = lignes if saisie_collective else [
        ligne for ligne in locales_trouvees
        if ligne["disponible"] and ligne["locale"] and ligne["locale"].suivi_libre
        and classement_retenu(ligne) and (not niveaux or ligne["competence"].niveau in niveaux)
        and (inclure_masquees or not ligne["rubrique_masquee"])
    ] if classer_propositions else []
    reprises_locales = [
        {"libelle": ligne["competence"].libelle, "section": SECTIONS.get(ligne["competence"].niveau),
         "url": ligne["choix_portee"]}
        for ligne in lignes_reprises if ligne.get("choix_portee") and (ligne["disponible"] or not ligne["competence"].active)
    ] if cle and not source else []
    reprise_externe = []
    if saisie_collective and gerer and cibler and cle and not source:
        reprise_externe = suggestions_externes(request, classe, adoption, q, niveaux=niveaux,
                                              retour=url_resultats, sources=sources, exacte_locale=exacte_locale)
    from .distinction_competences import signer_distinction
    from .catalogue_competences import cle_libelle

    ids_exactes_visibles = {l["competence"].pk for l in lignes
                           if cle and cle_libelle(l["competence"].libelle) == cle_libelle(q)}
    distinction = (signer_distinction(request.user, adoption, q, ids_exactes_visibles | identites_exactes_externes(reprise_externe))
                   if ouvert and cle and (ids_exactes_visibles or not exacte) else "")
    section_creation = {"choisir_section": 1} if len(niveaux) > 1 else {}
    ajouts_rubriques = {}
    if gerer and cibler and not (saisie_collective or depuis_ajout or source or filtre_ajouts or deplacement):
        groupes_par_domaine = {}
        for sous in contenu.get("sous_domaines", []):
            groupes_par_domaine.setdefault(sous["domaine_id"], []).append(sous)
        def url_ajout_rubrique(identifiant, sous_id=None):
            return lien_creation_rubrique(classe, identifiant, sous_id, filtre=niveau or "tous",
                origine="catalogue", depuis_rubrique=1, retour=url_resultats, **section_creation)

        for rubrique in contenu.get("domaines", []):
            identifiant = rubrique["id"]
            nom = rubrique["nom"]
            if domaine and nom != domaine:
                continue
            enfants = groupes_par_domaine.get(identifiant, [])
            groupes_editables = {
                sous["id"]: {"id": sous["id"], "nom": sous["nom"], "ordre": sous["ordre"],
                             "ajout_url": url_ajout_rubrique(identifiant, sous["id"])}
                for sous in enfants if not sous_domaine or sous["nom"] == sous_domaine
            }
            if sous_domaine and not groupes_editables:
                continue
            ajouts_rubriques[identifiant] = {
                "id": identifiant, "nom": nom, "ordre": rubrique["ordre"], "groupes": groupes_editables,
                "ajout_url": url_ajout_rubrique(identifiant) if not sous_domaine else "",
            }
    rubriques_suivi = []
    vue_suivi = saisie_collective and not (deplacement or source or inclure_masquees or inclure_competences_masquees)
    effectif = nombre_suivi = 0
    if vue_suivi:
        from .referentiels import arbre_competences
        from .statistiques import repartition_competences

        resultats = {l["competence"].pk: l for l in lignes if not l["disponible"]}
        arbre = arbre_competences(classe.ecole, niveaux or None, classe=classe)
        competences_suivies = []
        for rubrique in rubriques_saisissables(regrouper_rubriques_saisie(arbre, adoption), classe):
            if domaine and domaine != rubrique.nom:
                continue
            groupes_rubrique = []
            for sous_id, nom, competences in groupes_suivi(rubrique, rubrique.visibles):
                if sous_domaine and sous_domaine != nom:
                    continue
                suivies = [c for c in competences if c.pk in resultats] if q else competences
                if q and not suivies:
                    continue
                competences_suivies.extend(suivies)
                groupe_affiche = {"id": sous_id, "nom": nom, "lignes": [
                    {"competence": c, "url": lien("saisie_competence", classe.pk, c.pk, filtre=niveau or "tous",
                       retour=ancrer_competence(url_resultats, c.pk))} for c in suivies
                ]}
                if sous_id and (gerer or cibler):
                    groupe_affiche["ajout_url"] = lien_creation_rubrique(classe, rubrique, sous_id, filtre=niveau or "tous",
                        origine="catalogue", collectif=1,
                        libelle=q, retour=url_resultats, **section_creation)
                groupes_rubrique.append(groupe_affiche)
            if groupes_rubrique or not (q or sous_domaine):
                entree = {"id": rubrique.pk, "nom": rubrique.nom, "groupes": groupes_rubrique}
                if (gerer or cibler) and not sous_domaine:
                    entree["ajout_url"] = lien_creation_rubrique(classe, rubrique, filtre=niveau or "tous",
                        origine="catalogue", collectif=1, libelle=q, retour=url_resultats, **section_creation)
                rubriques_suivi.append(entree)
        nombre_suivi = len(competences_suivies)
        effectif = repartition_competences(classe, competences_suivies)
    # Le sous-domaine d'origine sert à la création, même après consultation d'une autre source.
    criteres_creation = {**parametres, "source": "", "domaine": "", "sous_domaine": ""} if source else parametres
    creation = {"libelle": q, "origine": "catalogue",
                "retour": lien(route, classe.pk, **criteres_creation)}
    if classement:
        creation["domaine"] = classement["id"]
    if groupe:
        creation["sous_domaine"] = groupe["id"]
    if not classement and not source and domaine:
        correspondance = next((d for d in contenu.get("domaines", []) if d["nom"] == domaine), None)
        if correspondance:
            creation["domaine"] = correspondance["id"]
            sous = next((g for g in contenu.get("sous_domaines", []) if g["nom"] == sous_domaine
                         and g["domaine_id"] == correspondance["id"]), None)
            if sous:
                creation["sous_domaine"] = sous["id"]
    cible_creation = {"eleve": eleve.pk} if eleve else {"collectif": 1} if collectif else {}
    selections = (
        ("source", sources[source][0] if source else filtres_ajouts.get(filtre_ajouts, "")),
        ("domaine", domaine), ("sous_domaine", sous_domaine),
        ("inclure_masquees", "Rubriques masquées incluses" if inclure_masquees else ""),
        ("inclure_competences_masquees", "Compétences masquées incluses" if inclure_competences_masquees else ""),
    )
    reinitialiser = {cle: valeur for cle, valeur in parametres.items() if cle not in dict(selections)}
    reinitialiser.update(domaine="", sous_domaine="")
    filtres_actifs = []
    for critere, libelle in selections:
        if libelle:
            sans_filtre = {**parametres, critere: ""}
            if critere in ("source", "domaine"):
                sans_filtre["sous_domaine"] = ""
            if critere == "source":
                sans_filtre["domaine"] = ""
            filtres_actifs.append((libelle, lien(route, classe.pk, **sans_filtre)))
    masque = next((l for l in presentes.values() if l["competence_masquee"]
                   and str(l["competence"].pk) == request.GET.get("masquee")), None)
    url_voir_masquee = lien(route, classe.pk, ancre=f"c{masque['competence'].pk}",
        **{**parametres, "inclure_competences_masquees": 1}) if masque else ""
    from .identites_referentiels import identifiant_source_classe, identifiant_source_ecole
    from .models import ReceptionReferentielGrist, SuiviSourceClasse
    from .services.catalogues_externes import catalogues_grist_connus, identite_grist, reglages_catalogues_classe
    from .services.choix_bases_referentiels import choix_bases

    nouveaux = None
    from .services.sources_catalogue import ordre_provenance

    groupes_sources = {}
    provenances = {}
    if sources:
        suivis = set(SuiviSourceClasse.objects.filter(classe=classe).values_list("reference", flat=True))
        recus = set(ReceptionReferentielGrist.objects.filter(source__ecole=classe.ecole)
                    .values_list("source_id", flat=True))
        externes = {
            identifiant(portee, identite_grist(catalogue["url"], reference["reference"])): catalogue["nom"]
            for catalogue in catalogues_grist_connus(reglages_catalogues_classe(classe)).values()
            for reference in catalogue["referentiels"]
            for identifiant, portee in ((identifiant_source_ecole, classe.ecole), (identifiant_source_classe, classe))
        }
        for cle_source, (titre, version, autre) in sources_ajout.items():
            if autre:
                provenance, groupe_source = "classes", "Autres classes"
            elif version.source_id in recus:
                provenance, groupe_source = "espace", "Espace de partage"
            elif version.source.identifiant in externes:
                provenance, groupe_source = "grist", externes[version.source.identifiant]
            elif version.source.classe_privee_id:
                provenance, groupe_source = "ecole", "Référentiels ajoutés par la classe"
            elif version.source.ecole_id:
                provenance, groupe_source = "ecole", "École"
            else:
                provenance, groupe_source = "instance", "Catalogue Petits Pas"
            provenances[groupe_source] = provenance
            reference = f"source-{version.source_id}" if version else cle_source
            groupes_sources.setdefault(groupe_source, []).append((cle_source, titre, reference in suivis))
        if adoption:
            autorisees = choix_bases(classe.ecole, classe.annee_scolaire).versions
            nouveaux = max((v for v in autorisees if v.source_id == adoption.version.source_id
                            and v.pk > adoption.version_id), key=lambda v: v.pk, default=None)
    if not saisie_collective and autorise(request.user, GERER_REFERENTIEL_CLASSE, classe):
        from .identites_referentiels import competences_document, reference_competence, references_suivi
        from .services.licences_diffusion import droits_competence, licence_creation_effective, resoudre_licence

        base = adoption.version if adoption else None
        notices = {}
        defaut_creation = licence_creation_effective(classe.ecole, classe, adoption, annee=classe.annee_scolaire)
        if base and base.contenu.get("origine") == "source_declaree":
            ids = references_suivi(classe.ecole, base)
            notices = {ids[ref]: droits_competence(base.contenu, c)[0]
                       for c in competences_document(base.contenu)
                       if (ref := reference_competence(c)) in ids}
        for ligne in lignes:
            locale = ligne["locale"]
            if locale and locale.suivi_libre:
                continue
            competence = ligne["competence"]
            if locale and not locale.definition.get("variante_de"):
                ligne["licence_affichee"] = resoudre_licence(
                    locale.licence_partage, creation=True,
                    defaut_creation=defaut_creation,
                )[0]
            else:
                origine = notices.get(competence.pk, "")
                ligne["licence_affichee"] = resoudre_licence(locale.licence_partage if locale else "", origine=origine)[0]
            if locale and (locale.auteur_id == request.user.pk or autorise(request.user, GERER_REFERENTIEL_ECOLE, classe.ecole)):
                ligne["lien_licence"] = lien("ajout_classe", classe.pk, locale.pk, retour=url_resultats, ancre="modifier-licence")
        version_affichee = sources[source][1] if source else None
        if version_affichee and version_affichee.contenu.get("origine") == "source_declaree":
            for ligne in disponibles:
                licence, _ = droits_competence(version_affichee.contenu, ligne["competence"])
                ligne["licence_affichee"] = resoudre_licence(licence)[0]

    from .services.apercu_mises_a_jour import edition_continue_suivi

    contexte = {
        "edition_examinable": bool(nouveaux and edition_continue_suivi(adoption, nouveaux)),
        "peut_reprendre_source": gerer,
        "deplacement": deplacement, "deplacement_en_ligne": deplacement_en_ligne, "url_deplacement": url_deplacement, "url_voir_masquee": url_voir_masquee,
        "a_des_competences_masquees": a_des_competences_masquees,
        "inclure_competences_masquees": inclure_competences_masquees,
        "inclure_masquees": inclure_masquees, "rubriques_masquees": bool(domaines_masques or groupes_masques),
        "ouvrir_export": request.GET.get("export") == "1",
        "publication_export": request.GET.get("publication", "") if re.fullmatch(
            r"[0-9]{1,18}", request.GET.get("publication", "")) else "",
        "partage_depuis_catalogue": gerer and classe.etat == classe.ACTIVE and not (depuis_ajout or saisie_collective),
        "saisie_collective": saisie_collective, "vue_suivi": vue_suivi, "rubriques": rubriques_suivi,
        "effectif": effectif, "filtre": niveau or "tous", "responsable": cibler,
        "libelle_creation": f"+ Créer « {truncatechars(q, 55)} »" if q else "+ Créer une compétence",
        "creer_en_priorite": not (correspondances or reprise_externe), "creation_proposee": not exacte and not (len(reprise_externe) == 1 and reprise_externe[0]["exacte"]),
        "distinction": distinction, "reprise_externe": reprise_externe, "reprises_locales": reprises_locales, "recherches_elargies": recherches_elargies,
        "classe": classe, "adoption": adoption, "ariane": chemin_classe(classe),
        "q": q, "niveau": niveau, "section_choisie": section_choisie, "sections": SECTIONS,
        "niveaux": niveaux, "domaine": domaine,
        "url_grille_classe": reverse("grille_classe", args=[classe.pk]) + "?" + urlencode(
            [("filtres", 1), ("origine", "saisie"), *(("niveaux", v) for v in niveaux)]),
        "domaines": domaines, "groupes": groupes, "sous_domaine": sous_domaine,
        "source": source, "sources": sources,
        "filtre_ajouts": filtre_ajouts, "filtres_ajouts": list(filtres_ajouts.items()) if gerer and not saisie_collective and not depuis_ajout else [],
        "source_partageable": bool(source and (autre and not autre.clos or version and version.contenu.get("origine") == "source_declaree")),
        "groupes_sources": [(nom, groupes_sources[nom]) for nom in sorted(
            groupes_sources, key=lambda nom: ordre_provenance(provenances[nom]),
        )],
        "nouvelle_edition": nouveaux, "nom_source": sources[source][0] if source else "",
        "disponibles": disponibles, "lignes": lignes, "ajouts_rubriques": ajouts_rubriques, "nombre": nombre_suivi if vue_suivi else len(lignes) + len(disponibles),
        "depuis_ajout": depuis_ajout, "peut_ajouter": gerer or cibler,
        "peut_regler_referentiel": autorise(request.user, GERER_REFERENTIEL_CLASSE, classe),
        "url_creation": lien("ajouter_reussite", classe.pk, filtre=niveau or "tous", creer=1,
            **creation, **cible_creation, **section_creation) if cibler else "",
        "contexte_ajout": {cle: parametres[cle] for cle in CONTEXTE if cle in parametres},
        "eleve": eleve, "collectif": collectif,
        "url_catalogue": reverse(route, args=[classe.pk]),
        "url_resultats": url_resultats,
        "url_organisation": lien("catalogue_competences", classe.pk, organiser=1, retour=url_resultats)
            if gerer and not saisie_collective and not depuis_ajout and not request.GET.get("source") else "",
        "recherche_initiale": recherche_initiale,
        "url_effacer": lien(route, classe.pk, **{**parametres, "q": ""}),
        "filtres_actifs": filtres_actifs, "url_reinitialiser": lien(route, classe.pk, **reinitialiser),
    }
    if request.GET.get("fragment") == "1":
        return reponse_fragment_catalogue(request, contexte)
    groupe_retour = request.GET.get("catalogue_retour", "")
    source_retour = request.GET.get("source_retour", "")
    if re.fullmatch(r"catalogue-[a-f0-9]{12}|referentiels-espace-[A-Za-z0-9_-]{8,64}|destinations-publication", groupe_retour):
        focus = f"parcourir-{source_retour}" if re.fullmatch(r"(?:source|classe)-[0-9]+", source_retour) else groupe_retour
        contexte["retour_catalogues"] = lien("suivis_referentiels_classe", classe.pk, catalogue=groupe_retour, ancre=focus)
    contexte["echange_import"] = echange_import
    contexte["echange_export"] = echange_export
    return render(request, "suivi/choisir_competence.html" if saisie_collective else "suivi/catalogue_competences.html", contexte)
