"""Ajouter, proposer et reprendre des compétences, avec une portée explicite."""
from django.contrib import messages
from django.core import signing
from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .autorisations import (GERER_REFERENTIEL_CLASSE, GERER_REFERENTIEL_ECOLE,
                           autorise, charger_classe_autorisee)
from .catalogue_competences import doublons_classe
from .contexte_ecole import ecole_courante
from .forms_referentiels import AjoutCompetenceForm, AdaptationCompetenceForm, ClassementCompetenceForm
from .models import AdaptationCompetence, Competence, CompetenceLocale, CompetenceSourceEcole, SourceReferentiel, annee_scolaire_pour
from .navigation import ancrer_competence, chemin_retour_competences, filtre_competences, lien, retour_catalogue_ajout
from .ajouts_referentiels import definition_effective_ajout
from .adaptations_referentiels import contenu_adapte, contenus_ecole
from .rubriques import contenu_classement
from .referentiels import adoption_courante, competence_classe
from .presentation import catalogue_icones, illustration_effective, propositions
from .services.ajouts_referentiels import (
    catalogue_reprises, corriger_classement, creer_ajout, etat_classement,
    peut_corriger_classement, proposer_ajout, reprendre_ajout, utilisations_classement,
)
from .services.adaptations_referentiels import enregistrer_adaptation
from .services.choix_bases_referentiels import verifier_annee
from .views import acces_requis


@acces_requis
@require_http_methods(["GET", "POST"])
def ajouts(request, classe_pk=None, locale_pk=None):
    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, GERER_REFERENTIEL_CLASSE, ecole=ecole) if classe_pk else None
    direction = autorise(request.user, GERER_REFERENTIEL_ECOLE, ecole)
    if not classe and not direction:
        raise PermissionDenied
    annee = classe.annee_scolaire if classe else request.GET.get("annee", annee_scolaire_pour(timezone.localdate()))
    try:
        verifier_annee(annee)
    except ValidationError as cause:
        return render(request, "suivi/ajouts_referentiels.html", {"erreur": " ".join(cause.messages)}, status=400)
    adoption = adoption_courante(classe)
    ouvert = not classe or bool(adoption and not adoption.clos)
    contenus = [contenu_classement(adoption)] if adoption else ([] if classe else [c for _, c in contenus_ecole(ecole, annee)])
    domaines = {d["id"]: d for c in contenus for d in c.get("domaines", [])}
    sous_domaines = {d["id"]: d for c in contenus for d in c.get("sous_domaines", [])}
    choix_classement = {"domaines": domaines.values(), "sous_domaines": sous_domaines.values()}
    index_url = reverse("ajouts_classe", args=[classe.pk]) if classe else reverse("ajouts_ecole") + "?annee=" + annee
    catalogue = catalogue_reprises(utilisateur=request.user, ecole=ecole, annee=annee, classe=classe) if classe else CompetenceLocale.objects.filter(ecole=ecole, suivi_libre=False).order_by("pk")
    if locale_pk and classe:
        from .autorisations import MODIFIER_ETAT
        from django.db.models import Q
        if autorise(request.user, MODIFIER_ETAT, classe):
            catalogue = CompetenceLocale.objects.filter(Q(pk__in=catalogue.values("pk")) |
                Q(pk=locale_pk, suivi_libre=True, ecole=ecole, disponibilites__classe=classe)).distinct()
    if adoption and adoption.clos:
        catalogue = catalogue.filter(competence_id__in=[c["id"] for c in adoption.etat_final.get("contenu", {}).get("competences", [])])
    locale = next((l for l in catalogue if l.pk == locale_pk), None) if locale_pk else None
    if locale_pk and locale is None:
        raise PermissionDenied
    retour_suivi = ""
    retour_catalogue = retour_catalogue_ajout(request, classe) if classe else ""
    if classe and locale and request.GET.get("origine") == "suivi":
        from .autorisations import VOIR_SUIVI
        if autorise(request.user, VOIR_SUIVI, classe):
            retour_suivi = lien("saisie_competence", classe.pk, locale.competence_id, filtre=filtre_competences(request))
    variante = None
    filiation = None
    origine_variante = request.GET.get("variante")
    if origine_variante is not None:
        from .identites_referentiels import identifiant_diffusion
        from .suivi_libre import est_libre
        from .referentiels import contenu_adoption

        if not classe or not ouvert or locale or not origine_variante.isdecimal() or len(origine_variante) > 18:
            raise PermissionDenied
        originale = Competence.objects.filter(pk=int(origine_variante), domaine__ecole=ecole).first()
        if (not originale or est_libre(originale)
                or not any(c["id"] == originale.pk for c in contenu_adoption(adoption)["competences"])):
            raise PermissionDenied
        variante = competence_classe(classe, originale)
        if variante is None:
            raise PermissionDenied
        liaison = CompetenceSourceEcole.objects.filter(ecole=ecole, competence=originale).select_related(
            "identite__source").first()
        locale_origine = CompetenceLocale.objects.filter(competence=originale).first()
        filiation = {
            "identite": (liaison.identite.identifiant if liaison else
                         (locale_origine.definition.get("identite_portable") if locale_origine else None)
                         or originale.code),
            "source": identifiant_diffusion(liaison.identite.source if liaison else adoption.version.source),
            "edition": adoption.version.numero,
            "libelle": variante.libelle,
        }
    source_variante = request.GET.get("source_variante")
    externe = None
    if source_variante:
        from types import SimpleNamespace

        from .identites_referentiels import identifiant_diffusion
        from .services.sources_catalogue import lignes_source, sources_catalogue

        if variante or not classe or not ouvert or locale:
            raise PermissionDenied
        choix = sources_catalogue(request.user, classe, adoption).get(source_variante)
        version = choix[1] if choix else None
        if not version or version.contenu.get("origine") != "source_declaree":
            raise PermissionDenied
        reference = request.GET.get("reference_variante")
        externe = next((c for ref, c, _, _ in lignes_source(
            version, None, utilisateur=request.user, classe=classe,
        ) if ref == reference), None)
        if not externe:
            raise PermissionDenied
        filiation = {
            "source": externe.get("source_origine") or identifiant_diffusion(version.source),
            "identite": externe["identite"], "edition": version.numero, "libelle": externe["libelle"],
        }
        variante = SimpleNamespace(pk=None, libelle=externe["libelle"], niveau=externe["niveau"] or "PS",
                                   domaine_id=None, sous_domaine_id=None)
    illustration_variante = illustration_effective(ecole, variante, classe) if variante and not externe else None
    phrases_variante = externe.get("formulations", []) if externe else propositions(variante, classe) if variante else []
    icone_variante = illustration_variante.icone if illustration_variante else ""
    png_variante = illustration_variante.icone_png if illustration_variante else ""
    if externe:
        from .icones_partagees import png_en_ligne

        icone_variante = externe.get("icone", "")
        png_variante = png_en_ligne(externe.get("icone_png", ""))
    regle = AdaptationCompetence.objects.filter(ecole=ecole, annee_scolaire=annee,
        classe=classe, competence=locale.competence).first() if locale else None
    definition = definition_effective_ajout(locale) if locale else None
    proposee = contenu_adapte(ecole, annee, definition)["competences"][0] if locale else None
    from .services.licences_diffusion import licence_creation_effective, resoudre_licence

    licence_proposee, licence_est_proposee = "", False
    licence_origine = ""
    if locale:
        licence_proposee = locale.licence_partage
        origine_declaree = locale.definition.get("variante_de")
        if origine_declaree and not licence_proposee:
            reference = origine_declaree["source"]
            from django.db.models import Q

            source = SourceReferentiel.objects.filter(
                Q(ecole=ecole, identifiant_diffusion=reference) | Q(ecole__isnull=True, identifiant=reference),
            ).order_by("pk").first()
            licence_origine = source.licence if source else ""
        licence_proposee, licence_est_proposee = resoudre_licence(
            locale.licence_partage, origine=licence_origine, creation=not origine_declaree,
            defaut_creation=licence_creation_effective(ecole, classe, adoption, annee=annee),
        )
    peut_corriger_licence = bool(locale and not locale.suivi_libre
                                 and (locale.auteur_id == request.user.pk or direction))
    if request.method == "POST" and request.POST.get("action") == "corriger-licence":
        if not peut_corriger_licence:
            raise PermissionDenied
        licence, _ = resoudre_licence(request.POST.get("licence", "")[:120], origine=licence_proposee)
        CompetenceLocale.objects.filter(pk=locale.pk).update(licence_partage=licence)
        return redirect(request.get_full_path() + "#modifier-licence")
    phrases_partage = propositions(locale.competence, classe) if locale and not locale.suivi_libre else []
    if request.method == "POST" and request.POST.get("action") == "partager":
        from .services.paquets_referentiels import exporter_ajout
        from .views_paquets_referentiels import telecharger_paquet

        if not locale or locale.suivi_libre:
            raise PermissionDenied
        try:
            choisies = set(request.POST.getlist("phrase"))
            if not choisies <= {phrase["cle"] for phrase in phrases_partage}:
                raise ValidationError("Une phrase choisie n’est plus proposée pour cette compétence.")
            formulations = [{"code": phrase["cle"], "texte": phrase["texte"]}
                            for phrase in phrases_partage if phrase["cle"] in choisies]
            from .icones_partagees import MAX_PNG
            image = request.FILES.get("icone_png")
            if image and request.POST.get("icone_generique") != "oui":
                raise ValidationError("Confirmez que l’icône est générique et partageable.")
            licence, _ = resoudre_licence(request.POST.get("licence", "")[:120], origine=licence_proposee)
            paquet = exporter_ajout(locale, proposee,
                provenance=request.POST.get("provenance", ""), licence=licence,
                icone=request.POST.get("icone", ""), formulations=formulations,
                image=image.read(MAX_PNG + 1) if image else None)
            if locale.auteur_id == request.user.pk or direction:
                CompetenceLocale.objects.filter(pk=locale.pk).update(licence_partage=licence)
            return telecharger_paquet(paquet, locale.competence.libelle, type_archive="referentiel-ajout")
        except ValidationError as cause:
            messages.error(request, " ".join(cause.messages))
            return redirect(request.get_full_path())
    utilisations = utilisations_classement(locale) if locale else []
    peut_corriger = bool(locale and ouvert and peut_corriger_classement(request.user, locale, classe, utilisations))
    classement = ClassementCompetenceForm(initial={"niveau": locale.competence.niveau},
        conserver_domaine=True, **choix_classement) if peut_corriger else None
    usages_visibles = utilisations if peut_corriger else []
    regle_ecole = AdaptationCompetence.objects.filter(ecole=ecole, annee_scolaire=annee,
        classe__isnull=True, competence=locale.competence).first() if locale and classe else None
    libelle_ecole = bool(regle_ecole and regle_ecole.libelle is not None)
    proposition_ecole = bool(locale and classe and locale.disponibilites.filter(
        annee_scolaire=annee, classe__isnull=True).exists())
    libelle_direct = bool(locale and classe and locale.classe_origine_id == classe.pk and not libelle_ecole and not proposition_ecole)
    visibilite_directe = bool(locale and classe and locale.classe_origine_id == classe.pk and
        not proposition_ecole and not (regle_ecole and regle_ecole.visible is not None))
    choix_garder = "Suivre le libellé de l’école" if libelle_ecole else "Garder le libellé d’origine"
    visible_effective = regle.visible if regle and regle.visible is not None else proposee["active"] if proposee else True
    choix_visibilite_garder = (f"Suivre le choix de l’école (actuellement {'montrée' if proposee and proposee['active'] else 'masquée'})"
        if proposition_ecole or (regle_ecole and regle_ecole.visible is not None) else "Garder la visibilité proposée")
    initial = {"mode_libelle": "personnel" if regle and regle.libelle is not None else "garder",
        "libelle": regle.libelle if regle and regle.libelle is not None else (proposee["libelle"] if proposee else ""),
        "visibilite": visible_effective if visibilite_directe else
            "garder" if not regle or regle.visible is None else ("montrer" if regle.visible else "masquer")}
    contexte = {"auteur": request.user.pk, "ecole": ecole.pk, "annee": annee,
        "classe": classe.pk if classe else None, "adoption": adoption.pk if adoption else None,
        "locale": locale.pk if locale else None, "revision": regle.revision if regle else 0}
    regle_origine = (AdaptationCompetence.objects.filter(classe=classe, competence=variante,
                     annee_scolaire=annee).first() if variante and not externe else None)
    if variante:
        contexte["revision_origine"] = regle_origine.revision if regle_origine else 0
        contexte["variante"] = variante.pk
        contexte["filiation"] = filiation
        from hashlib import sha256
        import json
        contexte["presentation_variante"] = sha256(json.dumps(
            [icone_variante, png_variante, [phrase["texte"] for phrase in phrases_variante]],
            ensure_ascii=False,
        ).encode()).hexdigest()
    if peut_corriger:
        contexte["classement"] = etat_classement(locale.competence, utilisations)
    erreur = None
    doublons = []
    form = AdaptationCompetenceForm(initial=initial, choix_garder=choix_garder, libelle_direct=libelle_direct,
        visibilite_directe=visibilite_directe, choix_visibilite_garder=choix_visibilite_garder) if locale else AjoutCompetenceForm(**choix_classement, initial={"libelle": request.GET.get("libelle", "")[:300],
            "domaine": request.GET.get("domaine"), "sous_domaine": request.GET.get("sous_domaine"),
            "niveau": filtre_competences(request) if filtre_competences(request) != "tous" else "PS"})
    if variante:
        form.initial.update(libelle=variante.libelle, domaine=variante.domaine_id,
                            sous_domaine=variante.sous_domaine_id, niveau=variante.niveau)
    perime = False
    if request.method == "POST":
        try:
            try:
                donnees = signing.loads(request.POST.get("jeton", ""), salt="ajouts-referentiels", max_age=1800)
            except signing.BadSignature as cause:
                perime = True
                raise ValidationError("Cette page a expiré. Reconsultez les ajouts avant d'enregistrer.") from cause
            if donnees != contexte:
                perime = True
                raise ValidationError("Les choix ont changé. Reconsultez les ajouts avant d'enregistrer.")
            if not ouvert:
                raise ValidationError("Choisissez une base pour une classe ouverte avant d'ajouter une compétence.")
            action = request.POST.get("action")
            if action == "creer" and locale is None:
                form = AjoutCompetenceForm(request.POST, **choix_classement)
                if form.is_valid():
                    if classe and not variante and request.POST.get("confirmer_doublon") != "1":
                        doublons = doublons_classe(classe, form.cleaned_data["libelle"], request.user)
                        if doublons:
                            raise ValidationError("Vérifiez la compétence existante avant de créer un doublon.")
                    relais = bool(variante and not externe and request.POST.get("relais") == "oui")
                    if relais and regle_origine and regle_origine.selection_eleves:
                        raise ValidationError("Ajoutez la variante séparément lorsque le suivi de l’original cible des élèves.")
                    with transaction.atomic():
                        creee = creer_ajout(utilisateur=request.user, ecole=ecole, annee=annee, classe=classe,
                            adoption_attendue=contexte["adoption"], domaine_id=form.cleaned_data["domaine"],
                            libelle=form.cleaned_data["libelle"], niveau=form.cleaned_data["niveau"],
                            sous_domaine_id=form.cleaned_data["sous_domaine"], variante_de=filiation,
                            icone=icone_variante if request.POST.get("reprendre_icone") == "oui" else "",
                            icone_png=png_variante if request.POST.get("reprendre_icone") == "oui" else "",
                            formulations=([phrase["texte"] for phrase in phrases_variante]
                                          if request.POST.get("reprendre_phrases") == "oui" else ()))
                        if relais:
                            enregistrer_adaptation(utilisateur=request.user, ecole=ecole, annee=annee,
                                competence=variante, libelle=regle_origine.libelle if regle_origine else None,
                                visible=False, revision_attendue=contexte["revision_origine"], classe=classe,
                                adoption_attendue=contexte["adoption"], depuis_catalogue=True)
                    if retour_catalogue:
                        retour_catalogue = ancrer_competence(retour_catalogue, creee.competence_id)
                        if retour_catalogue.partition("?")[0].partition("#")[0] == lien("choisir_competence", classe.pk):
                            retour_suivi = lien("saisie_competence", classe.pk, creee.competence_id,
                                                filtre=filtre_competences(request), retour=retour_catalogue)
                else:
                    raise ValidationError("Vérifiez la compétence, sa section et son domaine.")
            elif action in ("reprendre", "proposer") and locale is None:
                try:
                    cible = catalogue.get(pk=int(request.POST.get("locale", "")))
                except (ValueError, CompetenceLocale.DoesNotExist) as cause:
                    raise PermissionDenied from cause
                if action == "reprendre" and classe:
                    reprendre_ajout(utilisateur=request.user, ecole=ecole, annee=annee, classe=classe,
                        locale=cible, adoption_attendue=contexte["adoption"])
                elif action == "proposer" and direction:
                    proposer_ajout(utilisateur=request.user, ecole=ecole, annee=annee, locale=cible)
                else:
                    raise PermissionDenied
            elif action == "classement" and peut_corriger:
                classement = ClassementCompetenceForm(request.POST, conserver_domaine=True, **choix_classement)
                if not classement.is_valid():
                    raise ValidationError("Vérifiez la section, le domaine et le sous-domaine.")
                corriger_classement(utilisateur=request.user, locale=locale, classe=classe, annee=annee,
                    adoption_attendue=contexte["adoption"], niveau=classement.cleaned_data["niveau"],
                    domaine_id=classement.cleaned_data["domaine"], sous_domaine_id=classement.cleaned_data["sous_domaine"],
                    etat_attendu=contexte["classement"])
                messages.success(request, "Classement corrigé. Les observations sont conservées.")
                return redirect(retour_catalogue or request.get_full_path())
            elif action == "adapter" and locale:
                form = AdaptationCompetenceForm(request.POST, choix_garder=choix_garder,
                    libelle_direct=libelle_direct, visibilite_directe=visibilite_directe,
                    choix_visibilite_garder=choix_visibilite_garder)
                if form.is_valid():
                    enregistrer_adaptation(utilisateur=request.user, ecole=ecole, annee=annee, classe=classe,
                        competence=locale.competence, adoption_attendue=contexte["adoption"],
                        revision_attendue=contexte["revision"], **{k: form.cleaned_data[k] for k in ("libelle", "visible")})
                else:
                    raise ValidationError("Vérifiez vos choix de libellé et de visibilité.")
            else:
                raise ValidationError("Choisissez une action proposée sur cette page.")
            messages.success(request, "Choix enregistré. Aucune réussite n'a été créée ou copiée.")
            return redirect(retour_suivi or retour_catalogue or index_url)
        except ValidationError as cause:
            erreur = " ".join(cause.messages)
    creation_directe = bool(classe and not locale and not variante and request.GET.get("creer") == "1")
    lignes = []
    ajouts_affiches = catalogue.none() if creation_directe or variante else catalogue
    for ajout in ajouts_affiches.select_related("classe_origine", "competence__domaine", "competence__sous_domaine"):
        retenu = ajout.disponibilites.filter(classe=classe, annee_scolaire=annee).exists() if classe else False
        propose = ajout.disponibilites.filter(classe__isnull=True, annee_scolaire=annee).exists()
        disponible = retenu if classe else ajout.disponibilites.filter(annee_scolaire=annee).exists()
        effectif = contenu_adapte(ecole, annee, definition_effective_ajout(ajout), classe)["competences"][0]
        if adoption and adoption.clos:
            effectif = next((c for c in adoption.etat_final.get("contenu", {}).get("competences", [])
                             if c["id"] == ajout.competence_id), ajout.definition["competences"][0])
        url = reverse("ajout_classe", args=[classe.pk, ajout.pk]) if classe else reverse("ajout_ecole", args=[ajout.pk]) + "?annee=" + annee
        lignes.append({"locale": ajout, "definition": effectif, "retenu": retenu, "propose": propose,
                       "url": url, "adaptable": disponible})
    adaptable = bool(locale and locale.disponibilites.filter(annee_scolaire=annee,
        **({"classe": classe} if classe else {})).exists())
    lignes.sort(key=lambda ligne: ligne["definition"]["libelle"].casefold())
    courante = next((l["definition"] for l in lignes if locale and l["locale"].pk == locale.pk), None)
    origine = locale.definition["competences"][0] if locale else None
    from .autorisations import MODIFIER_ETAT
    return render(request, "suivi/ajouts_referentiels.html", {"classe": classe, "annee": annee,
        "peut_suivi_libre": bool(classe and ouvert and autorise(request.user, MODIFIER_ETAT, classe)),
        "direction": direction, "ouvert": ouvert, "variante": variante, "creation_directe": creation_directe,
        "proposer_variante_doublon": bool(classe and ouvert),
        "icone_variante": bool(icone_variante or png_variante), "phrases_variante": phrases_variante, "relais_possible": not externe and not (regle_origine and regle_origine.selection_eleves), "doublons": doublons, "form": form, "lignes": lignes, "locale": locale,
        "origine": origine, "licence_proposee": licence_proposee, "licence_est_proposee": licence_est_proposee, "peut_corriger_licence": peut_corriger_licence, "phrases_partage": phrases_partage, "icones_partage": catalogue_icones() if locale and not locale.suivi_libre else {},
        "retour_suivi": retour_suivi, "retour_catalogue": retour_catalogue,
        "ariane": chemin_retour_competences(classe, retour_catalogue) if retour_catalogue else [], "courante": courante, "proposee": proposee, "libelle_ecole": libelle_ecole,
        "classement": classement, "usages_classement": usages_visibles,
        "visibilite_directe": visibilite_directe, "adaptable": adaptable, "index_url": index_url, "erreur": erreur,
        "jeton": None if perime else signing.dumps(contexte, salt="ajouts-referentiels")}, status=400 if erreur else 200)
