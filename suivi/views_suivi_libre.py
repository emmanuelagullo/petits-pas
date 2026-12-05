import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from django.contrib import messages
from django.core import signing
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .autorisations import GERER_REFERENTIEL_CLASSE, MODIFIER_ETAT, autorise, charger_classe_autorisee, charger_eleve_autorise
from .catalogue_competences import catalogue_classe, cle_libelle, doublons_classe
from .consultation_referentiels import rechercher_apprentissages
from .distinction_competences import lire_distinction, signer_distinction
from .models import CompetenceLocale
from .navigation import chemin_retour_competences, ancrer_competence, filtre_competences, lien, ouvrir_competence_depuis_collectif, retour_catalogue_ajout
from .forms_suivi_libre import CreationCompetenceForm, ReussiteLibreForm, SelectionElevesForm
from .rubriques import contenu_classement
from .referentiels import adoption_courante, classe_historique
from .services.suggestions_competences import identites_exactes_externes, suggestions_externes
from .services.suivi_libre import ajouter_reussite, associer
from .services.medias_django import preparer_image
from .views import _retour_grille_eleve, acces_requis
from .contexte_ecole import ecole_courante


def _correspondances_creation(request, classe, adoption, texte, eleve, retour_catalogue, retour_eleve):
    if not cle_libelle(texte):
        return {}
    lignes = catalogue_classe(classe, request.user, reprises_ciblees=True)
    cle = cle_libelle(texte)
    exactes = [ligne for ligne in lignes if cle_libelle(ligne["competence"].libelle) == cle]
    ids = {ligne["competence"].pk for ligne in exactes}
    deja = lire_distinction(request.GET.get("distinction", ""), request.user, adoption, texte)
    proches = []
    if not exactes and len(cle) >= 3:
        proches = [item["ligne"] for item in rechercher_apprentissages(
            [{"libelle": ligne["competence"].libelle, "ligne": ligne} for ligne in lignes], texte)[:4]]
    for ligne in exactes or proches:
        competence, locale = ligne["competence"], ligne["locale"]
        recherche = {"q": competence.libelle, "niveau": "tous"}
        if eleve and competence.active and not ligne["disponible"]:
            from .referentiels import competence_saisissable
            suit = competence_saisissable(classe, competence, eleve=eleve)
            peut_activer = autorise(request.user, GERER_REFERENTIEL_CLASSE, classe)
            if suit or peut_activer and ligne["portee"] == "cible":
                ligne["url_doublon"] = lien("saisie_eleve", eleve.pk, ancre=f"c{competence.pk}", **recherche)
                ligne["action_doublon"] = "Voir le suivi de cet élève" if suit else "Activer le suivi pour cet élève"
                continue
        if competence.active and not ligne["disponible"]:
            ligne["url_doublon"] = lien("saisie_competence", classe.pk, competence.pk, retour=retour_catalogue)
            ligne["action_doublon"] = "Voir le suivi"
        elif not competence.active and not ligne["disponible"]:
            continue
        elif locale and locale.suivi_libre:
            ligne["url_doublon"] = lien("eleves_apprentissage", classe.pk, locale.pk, origine="catalogue",
                                       retour=retour_catalogue, **({"eleve": eleve.pk} if eleve else {}))
            ligne["action_doublon"] = "Ajouter au suivi"
        elif autorise(request.user, GERER_REFERENTIEL_CLASSE, classe):
            ligne["url_doublon"] = lien("catalogue_competences", classe.pk, selection=competence.pk,
                                       **({"eleve": eleve.pk} if eleve else {}))
            ligne["action_doublon"] = "Ajouter au suivi"
    reprise_externe = []
    if autorise(request.user, GERER_REFERENTIEL_CLASSE, classe):
        destination = retour_eleve if eleve else retour_catalogue
        if not destination:
            destination = lien("saisie_eleve", eleve.pk) if eleve else lien("choisir_competence", classe.pk)
        adresse = urlsplit(destination)
        contexte = {k: v for k, v in parse_qsl(adresse.query) if k == "retour"}
        retour = adresse._replace(query=urlencode({**contexte, "q": texte, "niveau": "tous"}), fragment="").geturl()
        reprise_externe = suggestions_externes(request, classe, adoption, texte, retour=retour,
                                              eleve=eleve, exacte_locale=bool(exactes))
    ids |= identites_exactes_externes(reprise_externe)
    a_confirmer = bool(ids - deja)
    reprise_externe_prioritaire = a_confirmer and len(reprise_externe) == 1 and reprise_externe[0]["exacte"]
    return {"exactes": exactes, "proches": proches, "distinction_a_confirmer": a_confirmer, "identites_exactes": ids,
            "reprise_externe": reprise_externe, "reprise_externe_prioritaire": reprise_externe_prioritaire,
            "distinction_deja_acceptee": bool(ids) and not a_confirmer,
            "correspondances_presentees": signer_distinction(request.user, adoption, texte, ids) if ids else ""}


@acces_requis
@require_http_methods(["GET", "POST"])
def suivi_libre(request, pk, locale_pk=None):
    classe = charger_classe_autorisee(request.user, pk, MODIFIER_ETAT, ecole=ecole_courante(request))
    filtre = filtre_competences(request)
    adoption = adoption_courante(classe)
    if not adoption or classe_historique(classe):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("Préparez les choix d’une classe ouverte avant de saisir.")
    locale = get_object_or_404(CompetenceLocale, pk=locale_pk, ecole=classe.ecole,
                             suivi_libre=True) if locale_pk else None
    from .suivi_libre import peut_reprendre
    if locale and not peut_reprendre(request.user, classe, locale):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    if locale and request.method == "GET" and locale.disponibilites.filter(classe=classe).exists():
        return redirect(lien("saisie_competence", classe.pk, locale.competence_id, filtre=filtre))
    initial = {"domaine": request.GET.get("domaine"), "sous_domaine": request.GET.get("sous_domaine")}
    if not locale:
        initial["reussite"] = request.GET.get("origine") != "catalogue" or request.GET.get("collectif") == "1"
        initial["libelle"] = request.GET.get("libelle", "")[:300]
        if filtre != "tous":
            initial["niveau"] = filtre
    if request.GET.get("collectif") == "1":
        initial["eleves"] = list(classe.eleves.values_list("pk", flat=True))
    eleve = None
    if request.GET.get("eleve"):
        eleve = charger_eleve_autorise(request.user, request.GET["eleve"], MODIFIER_ETAT, ecole=classe.ecole)
        if not eleve.scolarites.filter(classe=classe).exists():
            from django.http import Http404
            raise Http404
        initial.update(eleves=[eleve.pk], niveau=(filtre if request.GET.get("origine") == "eleve"
                                                 and filtre != "tous" else eleve.niveau), reussite=True)
    creation = not locale and request.GET.get("creer") == "1"
    if creation:
        portee_classe = autorise(request.user, GERER_REFERENTIEL_CLASSE, classe)
        initial["portee"] = ("classe" if portee_classe and request.GET.get("portee") != "eleves"
                             and (not eleve or request.GET.get("portee") == "classe") else "eleves")
        if "niveau" not in initial:
            from .sections_competences import sections_classe

            sections = sections_classe(classe)
            initial["niveau"] = sections[0] if len(sections) == 1 else ""
        initial["reussite"] = False
    retour_catalogue = retour_catalogue_ajout(request, classe)
    retour_eleve = ""
    if eleve and creation and request.GET.get("origine") == "eleve":
        ancre = request.GET.get("rubrique_retour", "")[:80]
        if not re.fullmatch(r"(?:sous-)?rubrique-suivi-[0-9]+(?:-[0-9]+)?", ancre):
            ancre = "competences-eleve"
        grille = _retour_grille_eleve(request)
        criteres = {k: v for k, v in {
            "retour": grille, "q": request.GET.get("q", "")[:300],
            "domaine": request.GET.get("domaine_filtre", "")[:300],
            "sous_domaine": request.GET.get("sous_domaine_filtre", "")[:300],
        }.items() if v}
        section_retour = request.GET.get("section_retour")
        if section_retour in {"contexte", "tous"}:
            criteres["niveau"] = section_retour
        retour_eleve = lien("saisie_eleve", eleve.pk, filtre=filtre, ancre=ancre, **criteres)
    if creation and request.method == "GET" and request.GET.get("correspondances") == "1":
        contexte = _correspondances_creation(request, classe, adoption, request.GET.get("texte", "")[:300],
                                             eleve, retour_catalogue, retour_eleve)
        reponse = render(request, "suivi/partiels/correspondances_creation.html", contexte)
        reponse.headers["X-Petits-Pas-Correspondances"] = "1"
        reponse.headers["Cache-Control"] = "no-store"
        return reponse
    attendu = {"classe": classe.pk, "compte": request.user.pk, "adoption": adoption.pk, "locale": locale_pk}
    initial["jeton"] = signing.dumps(attendu, salt="suivi-libre")
    options = dict(classe=classe, initial=initial)
    if not locale:
        options["contenu"] = contenu_classement(adoption)
    if creation:
        options["portee_classe"] = portee_classe
    formulaire = CreationCompetenceForm if creation else SelectionElevesForm if locale else ReussiteLibreForm
    form = formulaire(
        request.POST if request.method == "POST" else None, request.FILES or None, **options)
    if creation and not initial.get("niveau"):
        form.fields["niveau"].widget.attrs.update({
            "aria-describedby": "repere-section-aide", "data-validation-a-la-soumission": "",
        })
        form.fields["niveau"].choices = [("", "Choisir une section"), *form.fields["niveau"].choices]
    doublons = []
    correspondances = None
    if request.method == "POST" and form.is_valid():
        try:
            if signing.loads(form.cleaned_data["jeton"], salt="suivi-libre", max_age=1800) != attendu:
                raise ValidationError("Les choix ont changé. Consultez à nouveau ce formulaire.")
            if locale:
                associer(utilisateur=request.user, classe=classe, locale=locale,
                    ids=form.cleaned_data["eleves"], adoption_attendue=adoption.pk,
                    retirer=request.POST.get("action") == "retirer")
                messages.success(request, "Disponibilité mise à jour, sans attribution de réussite.")
                if eleve and eleve.pk in form.cleaned_data["eleves"]:
                    return redirect(lien("saisie_eleve", eleve.pk, filtre=filtre, ancre=f"c{locale.competence_id}"))
                if retour_catalogue:
                    retour_catalogue = ancrer_competence(retour_catalogue, locale.competence_id)
                    if retour_catalogue.partition("?")[0].partition("#")[0] == lien("catalogue_competences", classe.pk):
                        return redirect(retour_catalogue)
                return redirect(lien("saisie_competence", classe.pk, locale.competence_id, filtre=filtre,
                                     **({"retour": retour_catalogue} if retour_catalogue else {})))
            d = form.cleaned_data
            if creation:
                deja = lire_distinction(request.GET.get("distinction", ""), request.user, adoption, d["libelle"])
                if request.POST.get("confirmer_doublon") == "1":
                    deja |= lire_distinction(request.POST.get("correspondances_presentees", ""),
                                            request.user, adoption, d["libelle"])
                correspondances = _correspondances_creation(
                    request, classe, adoption, d["libelle"], eleve, retour_catalogue, retour_eleve)
                if correspondances.get("identites_exactes", set()) - deja:
                    raise ValidationError("Une compétence porte déjà ce libellé. Vérifiez le choix sous le champ de description.")
            elif request.POST.get("confirmer_doublon") != "1":
                doublons = doublons_classe(classe, d["libelle"], request.user)
                if doublons:
                    raise ValidationError("Vérifiez la compétence existante avant de créer un doublon.")
            if d.get("portee") == "classe":
                from .services.ajouts_referentiels import creer_ajout

                resultat = creer_ajout(utilisateur=request.user, ecole=classe.ecole, annee=classe.annee_scolaire,
                    classe=classe, adoption_attendue=adoption.pk, domaine_id=d["domaine"],
                    sous_domaine_id=d["sous_domaine"], libelle=d["libelle"], niveau=d["niveau"], icone=d["icone"])
                messages.success(request, "Compétence ajoutée au référentiel de la classe.")
            else:
                photo = preparer_image(d["photo"]) if d.get("photo") else None
                resultat = ajouter_reussite(utilisateur=request.user, classe=classe,
                    ids=d["eleves"], domaine_id=d["domaine"], sous_domaine_id=d["sous_domaine"],
                    libelle=d["libelle"], niveau=d["niveau"], date_observation=d["date_observation"],
                    commentaire=d["commentaire"], photo=photo, adoption_attendue=adoption.pk, reussite=d["reussite"], icone=d["icone"])
                messages.success(request, "Compétence ajoutée au suivi des élèves sélectionnés.")
            if retour_eleve:
                if d.get("portee") == "classe" or eleve.pk in d["eleves"]:
                    destination = urlsplit(retour_eleve)
                    parametres = {k: v for k, v in parse_qsl(destination.query)
                                  if k not in {"q", "domaine", "sous_domaine"}}
                    if filtre != "tous" and d["niveau"] != filtre:
                        parametres.pop("niveaux", None)
                        parametres["niveau"] = d["niveau"]
                    retour_eleve = destination._replace(query=urlencode(parametres)).geturl()
                    retour_eleve = ancrer_competence(retour_eleve, resultat.competence_id)
                return redirect(retour_eleve)
            if eleve:
                return redirect(lien("saisie_eleve", eleve.pk, filtre=filtre, ancre=f"c{resultat.competence_id}"))
            if retour_catalogue:
                destination = urlsplit(retour_catalogue)
                if creation and destination.path == lien("choisir_competence", classe.pk):
                    return redirect(ouvrir_competence_depuis_collectif(
                        request.user, classe, resultat.competence_id, retour_catalogue))
                if creation and request.GET.get("depuis_rubrique") != "1":
                    filtres = {k: v for k, v in parse_qsl(destination.query) if k not in
                               {"q", "niveau", "niveaux", "domaine", "sous_domaine", "classement", "groupe", "source"}}
                    retour_catalogue = destination._replace(query=urlencode(filtres)).geturl()
                retour_catalogue = ancrer_competence(retour_catalogue, resultat.competence_id)
                if retour_catalogue.partition("?")[0].partition("#")[0] == lien("catalogue_competences", classe.pk):
                    return redirect(retour_catalogue)
            return redirect(lien("saisie_competence", classe.pk, resultat.competence_id, filtre=filtre,
                                 **({"retour": retour_catalogue} if retour_catalogue else {})))
        except (signing.BadSignature, ValidationError) as exc:
            form.add_error(None, "Le formulaire a expiré. Consultez à nouveau cette page." if isinstance(exc, signing.BadSignature) else exc)
    from .presentation import images_du_choix_icone

    images = images_du_choix_icone(form.fields["icone"].choices) if not locale else {}
    if correspondances is None:
        correspondances = (_correspondances_creation(
            request, classe, adoption, str(form["libelle"].value() or "")[:300], eleve,
            retour_catalogue, retour_eleve,
        ) if creation else {})
    titre = "Reprendre une compétence pour des élèves" if locale else (
        "Créer une compétence" if creation else "Créer une compétence pour des élèves")
    ariane_retour = chemin_retour_competences(classe, retour_catalogue) if retour_catalogue else []
    return render(request, "suivi/suivi_libre.html", {"classe": classe, "form": form,
        "titre_suivi_libre": titre, "ariane_retour": ariane_retour,
        "locale": locale, "creation": creation, "images_fournies": images, "doublons": doublons, "eleve": eleve,
        **correspondances, "retour_catalogue": retour_catalogue, "retour_eleve": retour_eleve, "selection_initiale": bool(initial.get("eleves"))})


@acces_requis
@require_http_methods(["POST"])
def activer_suivi(request, pk, locale_pk, eleve_pk):
    classe = charger_classe_autorisee(request.user, pk, MODIFIER_ETAT, ecole=ecole_courante(request))
    locale = get_object_or_404(CompetenceLocale, pk=locale_pk, ecole=classe.ecole, suivi_libre=True)
    adoption = adoption_courante(classe)
    if not adoption or classe_historique(classe):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    if request.POST.get("action") not in ("activer", "desactiver"):
        from django.http import HttpResponseBadRequest
        return HttpResponseBadRequest("Action inconnue.")
    try:
        associer(utilisateur=request.user, classe=classe, locale=locale, ids=[eleve_pk],
                 adoption_attendue=int(request.POST.get("adoption", 0)),
                 retirer=request.POST["action"] == "desactiver")
    except (ValidationError, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect(lien("saisie_competence", classe.pk, locale.competence_id, filtre=filtre_competences(request)))
