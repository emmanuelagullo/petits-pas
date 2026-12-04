import mimetypes

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .autorisations import ADMINISTRER_ECOLE, MODIFIER_ETAT, VOIR_SUIVI, autorise, charger_classe_autorisee, classes_accessibles
from .contexte_ecole import ecole_courante
from .forms_presentation import AffichageIllustrationForm, IllustrationForm
from .models import Competence, IconeRecueEcole, ParametresCarnet, ReglagePresentation
from .navigation import chemin_classe, lien, retour_competences, ancrer_competence
from .referentiels import arbre_competences, competence_classe
from .presentation import affichage_avec_photos, illustration_effective, images_du_choix_icone, propositions, reglages_du_perimetre
from .services.presentation import enregistrer_affichage, enregistrer_formulation, enregistrer_reglage, verifier_droit
from .services.medias_django import preparer_image
from .views import acces_requis, _supprimer_media_apres_validation


def url_illustration(illustration):
    if illustration.photo:
        return reverse("media_presentation", args=[illustration.reglage_id])
    return illustration.url_png or (static(illustration.statique) if illustration.statique else "")


def _perimetre(request, classe_pk):
    ecole = ecole_courante(request)
    classe = charger_classe_autorisee(request.user, classe_pk, MODIFIER_ETAT, ecole=ecole) if classe_pk else None
    verifier_droit(request.user, ecole, classe)
    return ecole, classe


@acces_requis
def regler_presentation(request, classe_pk=None, competence_pk=None):
    ecole = ecole_courante(request)
    if classe_pk is None and not autorise(request.user, ADMINISTRER_ECOLE, ecole):
        # Ne pas deviner une classe : l'utilisateur choisit explicitement
        # le périmètre de ses réglages, sans ouvrir les réglages de l'école.
        competence = Competence.objects.filter(pk=competence_pk, domaine__ecole=ecole).first() if competence_pk else None
        destinations = []
        for classe in classes_accessibles(request.user, MODIFIER_ETAT, ecole=ecole):
            if competence:
                volet = request.GET.get("volet")
                url = lien("presentation_competence_classe", classe.pk, competence.pk,
                           **({"volet": "phrases"} if volet == "phrases" else {}))
            else:
                url = reverse("presentation_classe", args=[classe.pk])
            destinations.append({"classe": classe, "url": url})
        return render(request, "suivi/presentation_acces_refuse.html",
                      {"destinations": destinations}, status=403)
    ecole, classe = _perimetre(request, classe_pk)
    competence = get_object_or_404(Competence, pk=competence_pk, domaine__ecole=ecole) if competence_pk else None
    if competence:
        from .suivi_libre import est_libre
        if est_libre(competence) and (not classe or not autorise(request.user, MODIFIER_ETAT, classe)):
            raise PermissionDenied
    retour = retour_competences(request, classe) if classe and competence else ""
    action = request.POST.get("action", "illustration")
    action_phrase = action in {"formulation", "ajouter_formulation"}
    volet_phrases = bool(competence and (request.GET.get("volet") == "phrases" or action_phrase))
    adaptations_ecole = not (classe or competence) and request.GET.get("volet") == "competences"
    en_ligne = bool(retour and not volet_phrases and request.headers.get("HX-Request") == "true")
    if classe and competence:
        competence_classee = competence_classe(classe, competence)
        if retour and competence_classee is None:
            raise Http404
        competence = competence_classee or competence
    filtres = {"ecole": ecole, "classe": classe, "competence": competence}
    reglage = ReglagePresentation.objects.filter(**filtres).first() or ReglagePresentation(**filtres)
    ancien_nom = reglage.photo.name if reglage.photo else ""
    form = IllustrationForm(instance=reglage)
    choix = (classe or ecole).illustration_avec_photos
    affichage_form = AffichageIllustrationForm(classe=classe, initial={
        "choix": "heriter" if choix is None else "avec_photos" if choix else "sans_photo"})
    erreur = None
    if request.method == "POST":
        try:
            if action == "illustration" and not (volet_phrases or adaptations_ecole):
                form = IllustrationForm(request.POST, request.FILES, instance=reglage)
                if form.is_valid():
                    nouveau_reglage = form.save(commit=False)
                    fichier = request.FILES.get("photo")
                    if fichier and form.cleaned_data.get("photo") is fichier:
                        famille = "trace" if competence else "couverture"
                        nouveau_reglage.photo = preparer_image(fichier, famille=famille)
                    enregistrer_reglage(request.user, nouveau_reglage)
                    if ancien_nom and ancien_nom != (reglage.photo.name if reglage.photo else ""):
                        _supprimer_media_apres_validation(ancien_nom)
                else:
                    raise ValidationError("Vérifiez le choix d'illustration.")
            elif action == "affichage" and not competence and not adaptations_ecole:
                affichage_form = AffichageIllustrationForm(request.POST, classe=classe)
                if not affichage_form.is_valid():
                    raise ValidationError("Vérifiez le choix d'affichage.")
                choix = affichage_form.cleaned_data["choix"]
                enregistrer_affichage(request.user, ecole, classe,
                                     avec_photos=None if choix == "heriter" else choix == "avec_photos")
            elif action_phrase and competence:
                enregistrer_formulation(
                    utilisateur=request.user, competence=competence, classe=classe,
                    cle=request.POST.get("cle") if action == "formulation" else None,
                    mode=request.POST.get("mode", "remplacer"), texte=request.POST.get("texte", ""),
                )
            else:
                raise Http404
            if en_ligne and action == "illustration":
                return render(request, "suivi/partiels/illustration_catalogue_enregistree.html", {
                    "classe": classe, "competence": competence,
                })
            messages.success(request, "Réglage de présentation enregistré.")
            if volet_phrases:
                return redirect(lien("presentation_competence_classe", classe.pk, competence.pk,
                                     volet="phrases", retour=retour) if classe else
                                lien("presentation_competence_ecole", competence.pk, volet="phrases"))
            return redirect(ancrer_competence(retour, competence.pk) if retour else request.path)
        except (ValidationError, ValueError) as exc:
            erreur = " ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
    illustration = illustration_effective(ecole, competence, classe)
    reglages_herites = reglages_du_perimetre(ecole, classe)
    reglages_herites.pop((classe.pk if classe else None, competence.pk if competence else None), None)
    heritee = illustration_effective(ecole, competence, classe, reglages=reglages_herites)
    apercu = {
        "image_heritee": heritee, "image_heritee_url": url_illustration(heritee),
        "image_locale_url": reverse("media_presentation", args=[reglage.pk]) if reglage.pk and ancien_nom else "",
    }
    if en_ligne:
        return render(request, "suivi/partiels/reglage_illustration.html", {
            "classe": classe, "competence": competence, "form": form, "erreur": erreur,
            "illustration": illustration, "illustration_url": url_illustration(illustration),
            "images_fournies": images_du_choix_icone(form.fields["icone"].choices),
            **apercu, "illustration_en_ligne": True, "illustration_action": request.get_full_path(),
        })
    if classe:
        ariane = chemin_classe(classe)
        destination = ""
        if competence:
            destination = retour or lien("catalogue_competences", classe.pk, ancre=f"c{competence.pk}")
        if competence:
            ariane.append(("Compétences", destination))
        libelle_retour = "Retour à Compétences"
    else:
        ariane = [("Gérer l’école", reverse("gestion"))]
        destination = lien("presentation_ecole", volet="competences") if competence else ""
        libelle_retour = "Retour aux adaptations de l’école"
        if competence or adaptations_ecole:
            ariane.append(("Référentiels de l’école", lien("referentiels_ecole")))
        if competence:
            ariane.append(("Illustrations et phrases proposées", destination))
    if competence:
        page = competence.libelle
    elif adaptations_ecole:
        page = "Illustrations et phrases proposées"
    else:
        page = "Présentation du carnet"
    domaines = []
    if adaptations_ecole:
        for domaine in arbre_competences(ecole):
            lignes = [{"competence": c, "url": reverse("presentation_competence_ecole", args=[c.pk])}
                      for c in domaine.visibles]
            if lignes:
                domaines.append((domaine, lignes))
    parametres, _ = ParametresCarnet.objects.get_or_create(ecole=ecole)
    images = images_du_choix_icone(form.fields["icone"].choices) if competence else {}
    return render(request, "suivi/presentation.html", {
        "ecole": ecole, "classe": classe, "competence": competence,
        "form": form, "erreur": erreur, "illustration": illustration,
        "affichage_form": affichage_form,
        "illustration_avec_photos": affichage_avec_photos(ecole, classe),
        "affichage_origine": "Classe" if classe and classe.illustration_avec_photos is not None else "École",
        **apercu, "illustration_url": url_illustration(illustration), "ariane": ariane, "page": page,
        "domaines": domaines, "volet_phrases": volet_phrases, "adaptations_ecole": adaptations_ecole,
        "retour_presentation": destination, "libelle_retour": libelle_retour,
        "afficher_sous_domaines": parametres.afficher_sous_domaines,
        "images_fournies": images,
        "propositions": propositions(competence, classe, inclure_masquees=True) if volet_phrases else [],
    })


@never_cache
@acces_requis
@require_safe
def icone_recue(request, empreinte):
    ecole = ecole_courante(request)
    if not (autorise(request.user, ADMINISTRER_ECOLE, ecole)
            or classes_accessibles(request.user, VOIR_SUIVI, ecole=ecole).exists()):
        raise Http404
    lien_icone = get_object_or_404(IconeRecueEcole.objects.select_related("icone"),
                                   ecole=ecole, icone__empreinte=empreinte)
    return HttpResponse(bytes(lien_icone.icone.png), content_type="image/png")


@never_cache
@acces_requis
@require_safe
def media_presentation(request, pk):
    ecole = ecole_courante(request)
    reglage = get_object_or_404(ReglagePresentation, pk=pk, ecole=ecole,
                              mode=ReglagePresentation.REMPLACER)
    if not reglage.photo:
        raise Http404
    if not autorise(request.user, ADMINISTRER_ECOLE, ecole):
        if reglage.classe_id:
            permis = autorise(request.user, VOIR_SUIVI, reglage.classe, ecole=ecole)
        else:
            permis = classes_accessibles(request.user, VOIR_SUIVI, ecole=ecole).exists()
        if not permis:
            raise Http404
    return FileResponse(default_storage.open(reglage.photo.name, "rb"),
                        content_type=mimetypes.guess_type(reglage.photo.name)[0] or "application/octet-stream")
