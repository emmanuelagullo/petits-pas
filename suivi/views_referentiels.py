from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .autorisations import (GERER_REFERENTIEL_CLASSE, GERER_REFERENTIEL_ECOLE, IMPORTER_REFERENTIEL_ECOLE,
                            MODIFIER_ETAT, VOIR_SUIVI, autorise, charger_classe_autorisee)
from .contexte_ecole import ecole_courante
from .referentiels import adoption_courante
from .navigation import chemin_reglages_referentiel, lien
from .services.adoption_bases_referentiels import adopter_base, apercu_adoption
from .services.choix_bases_referentiels import choix_bases
from .views import acces_requis
from .confirmations_referentiels import ConfirmationReferentielForm, verifier_confirmation


def preparer_choix_classe(request, classe, actuelle, version_id):
    apercu = apercu_adoption(utilisateur=request.user, classe=classe, version_id=version_id)
    apercu["selection_manuelle"] = (actuelle.selection_manuelle if actuelle
                                   else request.POST.get("selection_manuelle") == "1")
    mise_a_jour = apercu["mise_a_jour"]
    jeton = signing.dumps({
        "classe": classe.pk, "auteur": request.user.pk, "version": version_id,
        "revisions": apercu["revisions"], "adoption": apercu["adoption_id"],
        "garde": apercu["garde"]["empreinte"], "selection_manuelle": apercu["selection_manuelle"],
        "adaptations": mise_a_jour["empreinte_adaptations"] if mise_a_jour else None,
    }, salt="base-classe")
    return apercu, jeton


@acces_requis
@require_http_methods(["GET", "POST"])
def choisir_base_classe(request, classe_pk):
    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, GERER_REFERENTIEL_CLASSE, ecole=ecole)
    choix = choix_bases(ecole, classe.annee_scolaire)
    actuelle = adoption_courante(classe)
    apercu, jeton, erreur = None, None, None
    if request.method == "POST":
        try:
            if request.POST.get("action") == "confirmer":
                try:
                    donnees = signing.loads(request.POST.get("jeton", ""), salt="base-classe", max_age=1800)
                except signing.BadSignature as cause:
                    raise ValidationError("L'aperçu a expiré ou n'est plus valable. Préparez un nouvel aperçu.") from cause
                if donnees["classe"] != classe.pk or donnees["auteur"] != request.user.pk:
                    raise ValidationError("Cet aperçu ne correspond pas à votre classe.")
                apercu_confirmation = apercu_adoption(utilisateur=request.user, classe=classe, version_id=donnees["version"])
                if apercu_confirmation["garde"]["empreinte"] != donnees.get("garde"):
                    raise ValidationError("La situation de la classe ou les permissions ont changé. Préparez un nouvel aperçu.")
                if not apercu_confirmation["garde"]["permis"]:
                    raise ValidationError("Le changement après saisies est interdit. Consultez les autorisations dans Avancé.")
                verifier_confirmation(request, renforcee=apercu_confirmation["garde"]["niveau"] != "info")
                adopter_base(utilisateur=request.user, classe=classe, version_id=donnees["version"],
                    revisions_attendues=donnees["revisions"], adoption_attendue=donnees["adoption"],
                    adaptations_attendues=donnees.get("adaptations"), garde_attendue=donnees.get("garde"),
                    selection_manuelle=donnees.get("selection_manuelle", False),
                    libelles_a_reprendre=request.POST.getlist("reprendre_libelle"),
                    phrases_a_reprendre=request.POST.getlist("reprendre_phrase"),
                    illustrations_a_reprendre=request.POST.getlist("reprendre_illustration"))
                messages.success(request, "La base de la classe est choisie. Aucune réussite n'a été créée ou transférée.")
                return redirect("classe_detail", pk=classe.pk)
            if request.POST.get("action") != "apercu":
                raise ValidationError("Choisissez une base et consultez son aperçu.")
            try:
                version_id = int(request.POST.get("version", ""))
            except ValueError as cause:
                raise ValidationError("Choisissez une base autorisée.") from cause
            apercu, jeton = preparer_choix_classe(request, classe, actuelle, version_id)
        except ValidationError as cause:
            erreur = " ".join(cause.messages)
    disponibles = {v.pk for v in choix.versions}
    selection_id = actuelle.version_id if actuelle and actuelle.version_id in disponibles else (choix.proposee.pk if choix.proposee else None)
    edition_demandee = next((v.pk for v in choix.versions if str(v.pk) == request.GET.get("edition")), None)
    if edition_demandee is not None:
        selection_id = edition_demandee
    if request.method == "GET" and actuelle and not actuelle.clos:
        cible = edition_demandee
        if not request.GET.get("edition"):
            # Les numéros d'édition sont des libellés. L'ordre d'enregistrement
            # indique ce qui vient d'être reçu, sans inventer un ordre éditorial.
            cible = max((v.pk for v in choix.versions if v.source_id == actuelle.version.source_id
                         and v.pk > actuelle.version_id), default=None)
        version_cible = next((v for v in choix.versions if v.pk == cible), None)
        if version_cible and cible != actuelle.version_id:
            from .services.apercu_mises_a_jour import edition_continue_suivi

            selection_id = cible
            if edition_continue_suivi(actuelle, version_cible):
                apercu, jeton = preparer_choix_classe(request, classe, actuelle, cible)
    from .services.garde_fous_referentiels import permissions
    confirmation_form = ConfirmationReferentielForm(renforcee=bool(apercu and apercu["garde"]["niveau"] != "info"))
    peut_voir_catalogue = autorise(request.user, VOIR_SUIVI, classe)
    ariane = chemin_reglages_referentiel(classe, catalogue=bool(actuelle and peut_voir_catalogue),
                                        inclure_reglages=False)
    return render(request, "suivi/choisir_base_classe.html", {"classe": classe, "choix": choix,
        "peut_importer_ecole": autorise(request.user, IMPORTER_REFERENTIEL_ECOLE, classe),
        "peut_proposer_referentiel": classe.etat == classe.ACTIVE,
        "permission": permissions(ecole, classe.annee_scolaire, classe), "confirmation_form": confirmation_form,
        "apercu_avance": bool(apercu and actuelle and not (apercu["mise_a_jour"] or {}).get("continue_suivi")),
        "actuelle": actuelle, "edition_demandee": edition_demandee, "peut_regler_phrases": autorise(request.user, MODIFIER_ETAT, classe), "peut_voir_catalogue": peut_voir_catalogue, "ariane": ariane, "selection_id": selection_id, "apercu": apercu, "jeton": jeton, "erreur": erreur}, status=400 if erreur else 200)


def choix_ecole_modifies(local, donnees):
    return (bool(local and local.restreindre) != donnees["restreindre"] or
            (local.version_proposee_id if local else None) != donnees["proposee_id"] or
            set(local.versions_autorisees.values_list("pk", flat=True) if local else []) != set(donnees["versions_ids"]))


def choix_ecole_renforces(local, donnees, demarrage):
    return choix_ecole_modifies(local, donnees) and (
        not demarrage or donnees["restreindre"] or bool(local and local.restreindre))


@acces_requis
@require_http_methods(["GET", "POST"])
def choisir_bases_ecole(request, *, echange=None):
    from django.core.exceptions import PermissionDenied
    from django.urls import reverse
    from django.utils import timezone

    from .forms_referentiels import ChoixEcoleForm
    from .models import ChoixApplicationAnnuel, ChoixEcoleAnnuel, annee_scolaire_pour
    from .services.choix_bases_referentiels import (apercu_choix_ecole, choix_superieurs,
                                                  enregistrer_choix_ecole, verifier_annee)

    ecole = ecole_courante(request)
    if not autorise(request.user, GERER_REFERENTIEL_ECOLE, ecole):
        raise PermissionDenied
    courante = annee_scolaire_pour(timezone.localdate())
    annee = (request.POST if request.method == "POST" else request.GET).get("annee", courante)
    debut = int(courante[:4])
    annees = sorted({courante, f"{debut + 1}-{debut + 2}"}
        | set(ecole.classes.values_list("annee_scolaire", flat=True))
        | set(ChoixEcoleAnnuel.objects.filter(ecole=ecole).values_list("annee_scolaire", flat=True))
        | set(ChoixApplicationAnnuel.objects.values_list("annee_scolaire", flat=True)), reverse=True)
    contexte = {"annee": annee, "annees": annees, "ecole": ecole,
                "confirmation_delegation": ConfirmationReferentielForm(auto_id="delegation_%s")}
    try:
        verifier_annee(annee)
    except ValidationError as cause:
        contexte["erreur"] = " ".join(cause.messages)
        return render(request, "suivi/choisir_bases_ecole.html", contexte, status=400)
    if request.method == "POST" and request.POST.get("action") == "deleguer_import":
        from .services.choix_bases_referentiels import regler_delegation_import
        try:
            verifier_confirmation(request)
            regler_delegation_import(request.user, ecole, request.POST.get("delegation") == "oui")
        except ValidationError as cause:
            messages.error(request, " ".join(cause.messages))
        else:
            messages.success(request, "L’autorisation d’import des responsables de classe a été enregistrée.")
        return redirect(f"{reverse('referentiels_ecole')}?annee={annee}#delegation-import")
    if request.method == "POST" and request.POST.get("action") == "completer_catalogue":
        if not settings.MODE_LOCAL:
            raise PermissionDenied
        from .services.catalogue_fourni import completer_catalogue_fourni
        try:
            _, ajoutes = completer_catalogue_fourni(annee)
        except ValidationError as cause:
            messages.error(request, " ".join(cause.messages))
        else:
            if ajoutes:
                messages.success(request, "Les référentiels fournis sont disponibles pour cette année, "
                    "selon les choix de l’école. Chaque classe garde son référentiel et ses saisies.")
            else:
                messages.info(request, "Les référentiels fournis figurent déjà dans le catalogue de cette année.")
        return redirect(f"{reverse('referentiels_ecole')}?annee={annee}")
    superieures, proposee_superieure = choix_superieurs(ecole, annee)
    choix = choix_bases(ecole, annee)
    local = ChoixEcoleAnnuel.objects.filter(ecole=ecole, annee_scolaire=annee).first()
    from .services.garde_fous_referentiels import demarrage_ecole
    demarrage = demarrage_ecole(ecole)
    initial = {"autorisations": "restreindre" if local and local.restreindre else "garder",
        "versions": list(local.versions_autorisees.values_list("pk", flat=True)) if local else [],
        "proposee": local.version_proposee_id if local else None}
    form = ChoixEcoleForm(versions=superieures, initial=initial)
    apercu, jeton, erreur = None, None, None
    if request.method == "POST":
        try:
            if request.POST.get("action") == "confirmer":
                try:
                    donnees = signing.loads(request.POST.get("jeton", ""), salt="bases-ecole", max_age=1800)
                except signing.BadSignature as cause:
                    raise ValidationError("L'aperçu a expiré ou n'est plus valable. Préparez un nouvel aperçu.") from cause
                if donnees["ecole"] != ecole.pk or donnees["auteur"] != request.user.pk or donnees["annee"] != annee:
                    raise ValidationError("Cet aperçu ne correspond pas à votre école ou à l'année choisie.")
                if donnees.get("demarrage") != demarrage:
                    raise ValidationError("La préparation de l'école a évolué. Consultez un nouvel aperçu.")
                verifier_confirmation(request, renforcee=choix_ecole_renforces(local, donnees, demarrage))
                enregistrer_choix_ecole(utilisateur=request.user, ecole=ecole, annee=annee,
                    restreindre=donnees["restreindre"], versions_ids=donnees["versions_ids"],
                    proposee_id=donnees["proposee_id"], revisions_attendues=donnees["revisions"],
                    demarrage_attendu=donnees["demarrage"])
                messages.success(request, "Les choix de l'école sont enregistrés pour cette année. Les bases des classes et leurs observations sont conservées.")
                return redirect(f"{reverse('referentiels_ecole')}?annee={annee}")
            if request.POST.get("action") != "apercu":
                raise ValidationError("Consultez les conséquences avant de confirmer.")
            form = ChoixEcoleForm(request.POST, versions=superieures)
            if not form.is_valid():
                raise ValidationError("Vérifiez les bases choisies.")
            apercu = apercu_choix_ecole(utilisateur=request.user, ecole=ecole, annee=annee,
                restreindre=form.cleaned_data["restreindre"], versions_ids=form.cleaned_data["versions"],
                proposee_id=form.cleaned_data["proposee"])
            jeton = signing.dumps({"ecole": ecole.pk, "auteur": request.user.pk, "annee": annee,
                "demarrage": demarrage, **{cle: apercu[cle] for cle in ("restreindre", "versions_ids", "proposee_id", "revisions")}}, salt="bases-ecole")
        except ValidationError as cause:
            erreur = " ".join(cause.messages)
    from .services.garde_fous_referentiels import permissions
    application = ChoixApplicationAnnuel.objects.filter(annee_scolaire=annee).first()
    contexte.update(catalogue_local=settings.MODE_LOCAL, catalogue_publie=bool(application and application.configure),
        nb_bases_superieures=len(superieures), restriction_ecole=bool(local and local.restreindre),
        demarrage=demarrage, niveau_choix="vert" if demarrage and not (local and local.restreindre) and not (apercu and apercu["restreindre"]) else "orange",
        confirmation_form=ConfirmationReferentielForm(renforcee=bool(apercu and choix_ecole_renforces(local, apercu, demarrage))), permission=permissions(ecole, annee),
        form=form, choix=choix, proposee_superieure=proposee_superieure,
        apercu=apercu, jeton=jeton, erreur=erreur)
    contexte["echange"] = echange
    return render(request, "suivi/choisir_bases_ecole.html", contexte, status=400 if erreur else 200)


@acces_requis
@require_http_methods(["GET", "POST"])
def adapter_competences(request, classe_pk=None, competence_pk=None):
    from copy import deepcopy
    from django.core.exceptions import PermissionDenied
    from django.http import Http404
    from django.shortcuts import get_object_or_404
    from django.urls import reverse
    from django.utils import timezone

    from .adaptations_referentiels import contenu_adapte, contenu_avec_emprunts, contenus_ecole
    from .forms_referentiels import AdaptationCompetenceForm
    from .models import AdaptationCompetence, AdoptionReferentiel, Competence, annee_scolaire_pour
    from .navigation import chemin_retour_competences, retour_competences
    from .referentiels import arbre_version, contenu_adoption, contenu_origine
    from .services.adaptations_referentiels import enregistrer_adaptation
    from .services.choix_bases_referentiels import verifier_annee

    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, GERER_REFERENTIEL_CLASSE, ecole=ecole) if classe_pk else None
    if not classe and not autorise(request.user, GERER_REFERENTIEL_ECOLE, ecole):
        raise PermissionDenied
    actuelle = adoption_courante(classe)
    valeurs = request.POST if request.method == "POST" else request.GET
    annee = classe.annee_scolaire if classe else valeurs.get("annee", annee_scolaire_pour(timezone.localdate()))
    try:
        verifier_annee(annee)
    except ValidationError as cause:
        return render(request, "suivi/adapter_competences.html", {"classe": classe, "annee": annee,
            "erreur": " ".join(cause.messages)}, status=400)
    if classe:
        bases = []
        deja = set()
        for adoption in AdoptionReferentiel.objects.filter(classe=classe).select_related("version__source").order_by("-courante", "-pk"):
            if adoption.version_id not in deja:
                bases.append((adoption.version, contenu_origine(adoption)))
                deja.add(adoption.version_id)
    else:
        bases = contenus_ecole(ecole, annee)
    try:
        version_id = int(valeurs.get("version", bases[0][0].pk if bases else 0))
    except (TypeError, ValueError):
        raise Http404
    selection = next((paire for paire in bases if paire[0].pk == version_id), None)
    if selection is None and (version_id or competence_pk):
        raise Http404
    version, origine = selection if selection else (None, {})
    clos = bool(actuelle and actuelle.clos)
    hors_base = bool(classe and actuelle and version_id != actuelle.version_id)
    ids_base = {c["id"] for c in origine.get("competences", [])}
    if classe and actuelle and not hors_base:
        origine = contenu_avec_emprunts(origine, classe)
    if clos:
        effectif = deepcopy(origine)
        finales = {c["id"]: c for c in contenu_adoption(actuelle).get("competences", [])}
        for definition in effectif.get("competences", []):
            definition.update(finales.get(definition["id"], {}))
    else:
        manuel = bool(actuelle and actuelle.selection_manuelle and not hors_base)
        selection = ids_base if manuel else ()
        effectif = contenu_adapte(ecole, annee, origine, classe, selection_manuelle=selection)
    index_url = reverse("adaptations_classe", args=[classe.pk]) if classe else reverse("adaptations_ecole")
    suffixe = f"?annee={annee}&version={version_id}"
    contexte = {"classe": classe, "annee": annee, "bases": [v for v, _ in bases], "version": version,
                "clos": clos, "hors_base": hors_base, "index_url": index_url + suffixe}
    retour_catalogue = retour_competences(request, classe) if classe and competence_pk else ""
    if hors_base and competence_pk and not retour_catalogue:
        from urllib.parse import urlsplit

        try:
            retour = urlsplit(request.GET.get("retour_historique", "")[:2000])
        except ValueError:
            retour = urlsplit("")
        if not retour.scheme and not retour.netloc and retour.path == reverse("consulter_referentiels_classe", args=[classe.pk]):
            retour_catalogue = retour.geturl()
            contexte["ariane"] = [*chemin_reglages_referentiel(classe, catalogue=True), ("Consulter les référentiels", retour_catalogue)]
    if retour_catalogue:
        contexte.setdefault("ariane", chemin_retour_competences(classe, retour_catalogue))
        contexte["retour_catalogue"] = retour_catalogue
    if not competence_pk:
        if request.method == "POST":
            raise Http404
        ids = [c["id"] for c in effectif.get("competences", [])]
        domaines = arbre_version(ecole, effectif, inclure_ids=ids, masquer=False, masque_actuel=False)
        for domaine in domaines:
            for competence in domaine.visibles:
                competence.url_adaptation = (reverse("adaptation_competence_classe", args=[classe.pk, competence.pk])
                    if classe else reverse("adaptation_competence_ecole", args=[competence.pk])) + suffixe
        contexte["domaines"] = domaines
        return render(request, "suivi/adapter_competences.html", contexte)
    competence = get_object_or_404(Competence, pk=competence_pk, domaine__ecole=ecole)
    definition = next((c for c in origine.get("competences", []) if c["id"] == competence.pk), None)
    if definition is None:
        raise Http404
    courante = next(c for c in effectif["competences"] if c["id"] == competence.pk)
    proposee = next(c for c in contenu_adapte(ecole, annee, origine)["competences"] if c["id"] == competence.pk) if classe else definition
    if actuelle and actuelle.selection_manuelle and not hors_base and competence.pk in ids_base:
        proposee["active"] = False
    if not classe:
        proposee = {**definition, "active": definition["active"] and competence.active}
    regle = AdaptationCompetence.objects.filter(ecole=ecole, annee_scolaire=annee,
                                               classe=classe, competence=competence).first()
    initial = {"mode_libelle": "personnel" if regle and regle.libelle is not None else "garder",
        "libelle": regle.libelle if regle and regle.libelle is not None else proposee["libelle"],
        "visibilite": "garder" if not regle or regle.visible is None else ("montrer" if regle.visible else "masquer")}
    form = AdaptationCompetenceForm(initial=initial)
    attente = {"ecole": ecole.pk, "auteur": request.user.pk, "annee": annee,
        "classe": classe.pk if classe else None, "competence": competence.pk, "version": version_id,
        "revision": regle.revision if regle else 0, "adoption": actuelle.pk if actuelle else None}
    erreur = None
    jeton = signing.dumps(attente, salt="adaptation-competence")
    if request.method == "POST":
        jeton = None
        form = AdaptationCompetenceForm(request.POST)
        try:
            try:
                signe = signing.loads(request.POST.get("jeton", ""), salt="adaptation-competence", max_age=1800)
            except signing.BadSignature as cause:
                raise ValidationError("Les choix ont expiré ou ne sont plus valables. Consultez à nouveau la compétence.") from cause
            if signe != attente:
                raise ValidationError("Les choix ou la base ont changé. Consultez à nouveau la compétence.")
            jeton = signing.dumps(attente, salt="adaptation-competence")
            if not form.is_valid():
                raise ValidationError("Vérifiez votre libellé et les choix de visibilité.")
            enregistrer_adaptation(utilisateur=request.user, ecole=ecole, annee=annee,
                competence=competence, classe=classe, libelle=form.cleaned_data["libelle"],
                visible=form.cleaned_data["visible"],
                revision_attendue=signe["revision"], adoption_attendue=signe["adoption"])
            messages.success(request, "Les choix de cette compétence sont enregistrés pour l'année. Son identité et ses observations sont conservées.")
            return redirect(retour_catalogue or request.path + suffixe)
        except ValidationError as cause:
            erreur = " ".join(cause.messages)
    contexte.update(competence=competence, origine=definition, courante=courante, proposee=proposee,
                    form=form, erreur=erreur, jeton=jeton, consultation_url=request.path + suffixe)
    return render(request, "suivi/adapter_competences.html", contexte, status=400 if erreur else 200)


@acces_requis
@require_http_methods(["GET"])
def consulter_referentiels(request, classe_pk=None):
    from django.core.exceptions import PermissionDenied
    from django.http import Http404
    from django.core.paginator import Paginator
    from django.utils import timezone
    from .autorisations import VOIR_CLASSE, ACCEDER_APPLICATION, autorise
    from .consultation_referentiels import lignes_consultation, recherche_par_rubriques, liens_documentaires
    from .models import AdoptionReferentiel, annee_scolaire_pour
    from .services.choix_bases_referentiels import verifier_annee

    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, VOIR_CLASSE, ecole=ecole) if classe_pk else None
    if not classe and not autorise(request.user, ACCEDER_APPLICATION, ecole):
        raise PermissionDenied
    annee = classe.annee_scolaire if classe else request.GET.get("annee", annee_scolaire_pour(timezone.localdate()))
    try:
        verifier_annee(annee)
    except ValidationError as cause:
        raise Http404 from cause
    disponibles = choix_bases(ecole, annee).versions
    adoptions = AdoptionReferentiel.objects.filter(classe=classe).select_related("version__source").order_by("-courante", "-pk") if classe else []
    versions = {v.pk: v for v in disponibles}
    historiques = {}
    for adoption in adoptions:
        versions[adoption.version_id] = adoption.version
        historiques.setdefault(adoption.version_id, adoption)
    try:
        version_id = int(request.GET.get("version", next(iter(versions), 0)))
    except ValueError as cause:
        raise Http404 from cause
    version = versions.get(version_id)
    if version_id and not version:
        raise Http404
    mode = request.GET.get("lecture", "source")
    adoption = historiques.get(version_id) if mode == "classe" else None
    if mode not in ("source", "classe") or (mode == "classe" and not adoption):
        raise Http404
    lignes = lignes_consultation(version, adoption) if version else []
    actuelle = adoption_courante(classe) if classe else None
    if (adoption and actuelle and not actuelle.clos and not adoption.courante
            and autorise(request.user, GERER_REFERENTIEL_CLASSE, classe)):
        from .referentiels import contenu_origine

        ids = {c["id"] for c in contenu_origine(adoption).get("competences", [])}
        for ligne in lignes:
            if ligne.get("id") in ids:
                ligne["modifier"] = lien(
                    "adaptation_competence_classe", classe.pk, ligne["id"], version=version_id,
                    retour_historique=request.get_full_path() + f"#historique-c{ligne['id']}",
                )
    total = len(lignes)
    domaines = list(dict.fromkeys(c["domaine"] for c in lignes))
    recherche = request.GET.get("q", "").strip()[:300]
    domaine = request.GET.get("domaine", "")
    groupes = list(dict.fromkeys(c["sous_domaine"] for c in lignes if c["sous_domaine"]
                                 and (not domaine or c["domaine"] == domaine)))
    sous_domaine = request.GET.get("sous_domaine", "")
    if sous_domaine not in groupes:
        sous_domaine = ""
    niveau = request.GET.get("niveau", "")
    lignes = [c for c in lignes if (not domaine or c["domaine"] == domaine)
              and (not sous_domaine or c["sous_domaine"] == sous_domaine)
              and (not niveau or c["niveau"] == niveau)]
    lignes = recherche_par_rubriques(lignes, recherche)
    page = Paginator(lignes, 60).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    retour_decouverte = ""
    contexte_decouverte = {}
    if not classe and request.GET.get("origine") == "decouverte" and autorise(
        request.user, GERER_REFERENTIEL_ECOLE, ecole,
    ):
        contexte_decouverte = {cle: request.GET[cle][:200] for cle in (
            "origine", "q_catalogue", "filtre_catalogue", "depuis", "classe", "gestion",
        ) if cle in request.GET}
        retour_decouverte = lien("decouvrir_referentiels", annee=annee,
                                 q=contexte_decouverte.get("q_catalogue", ""),
                                 filtre=contexte_decouverte.get("filtre_catalogue", ""),
                                 **{cle: contexte_decouverte[cle] for cle in ("depuis", "classe", "gestion")
                                    if cle in contexte_decouverte})
    return render(request, "suivi/consulter_referentiels.html", {"classe": classe, "annee": annee,
        "versions": versions.values(), "version": version, "historique": historiques.get(version_id),
        "disponible": version_id in {v.pk for v in disponibles}, "lecture": mode,
        "liens_source": liens_documentaires(version.source) if version else {},
        "retour_decouverte": retour_decouverte, "contexte_decouverte": contexte_decouverte,
        "total": total, "page": page, "params": params.urlencode(), "recherche": recherche,
        "groupes": groupes, "sous_domaine": sous_domaine,
        "domaines": domaines, "domaine": domaine, "niveau": niveau})


@acces_requis
@require_http_methods(["GET", "POST"])
def permissions_referentiels(request, classe_pk=None):
    from django.core.exceptions import PermissionDenied
    from django.utils import timezone
    from .models import AdoptionReferentiel, annee_scolaire_pour
    from .services.garde_fous_referentiels import permissions, regler_permission
    from .services.choix_bases_referentiels import verifier_annee

    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, GERER_REFERENTIEL_CLASSE, ecole=ecole) if classe_pk else None
    if not classe and not autorise(request.user, GERER_REFERENTIEL_ECOLE, ecole):
        raise PermissionDenied
    annee = classe.annee_scolaire if classe else (request.POST if request.method == "POST" else request.GET).get("annee", annee_scolaire_pour(timezone.localdate()))
    try:
        verifier_annee(annee)
    except ValidationError as cause:
        from django.http import Http404
        raise Http404 from cause
    etat = permissions(ecole, annee, classe)
    locale = etat["classe"] if classe else etat["ecole"]
    ouvrir = not locale
    clos = bool(classe and AdoptionReferentiel.objects.filter(classe=classe, courante=True, clos=True).exists())
    permis = not clos and (not ouvrir or (etat["application"] and (not classe or etat["ecole"])))
    attente = {"auteur": request.user.pk, "ecole": ecole.pk, "classe": classe.pk if classe else None,
               "annee": annee, "ouverte": ouvrir, "empreinte": etat["empreinte"]}
    jeton = signing.dumps(attente, salt="permissions-referentiel") if permis else None
    erreur = None
    if request.method == "POST":
        try:
            try:
                donnees = signing.loads(request.POST.get("jeton", ""), salt="permissions-referentiel", max_age=1800)
            except signing.BadSignature as cause:
                raise ValidationError("La confirmation a expiré ou n'est plus valable. Consultez à nouveau les permissions.") from cause
            if donnees != attente or not permis or request.POST.get("action") != "confirmer":
                raise ValidationError("Les permissions ont changé ou cette confirmation ne correspond pas à l'opération affichée.")
            verifier_confirmation(request, renforcee=ouvrir)
            regler_permission(utilisateur=request.user, ecole=ecole, annee=annee, classe=classe,
                ouverte=ouvrir, empreinte_attendue=donnees["empreinte"])
            messages.success(request, "L'autorisation est ouverte pour un seul changement de cette classe." if classe and ouvrir else (
                "L'école permet aux classes d'ouvrir une exception ; aucune classe ne change de base automatiquement." if ouvrir else
                "L'autorisation est refermée. Les bases actuelles et leurs saisies restent utilisables."))
            if classe:
                return redirect("referentiel_classe", classe_pk=classe.pk)
            from django.urls import reverse
            return redirect(f"{reverse('referentiels_ecole')}?annee={annee}")
        except ValidationError as cause:
            erreur = " ".join(cause.messages)
            jeton = None
    return render(request, "suivi/permissions_referentiels.html", {"classe": classe, "annee": annee,
        "permission": etat, "ouvrir": ouvrir, "locale": locale, "clos": clos, "permis": permis,
        "jeton": jeton, "erreur": erreur, "confirmation_form": ConfirmationReferentielForm(renforcee=ouvrir)},
        status=400 if erreur else 200)
