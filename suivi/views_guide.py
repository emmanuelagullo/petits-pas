"""Servir le guide statique livré avec un paquet local ou un déploiement."""
from pathlib import PurePosixPath
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.urls import Resolver404, get_script_prefix, resolve, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_safe

from .contexte_ecole import ecole_courante
from .exports_classe import export_classe_disponible
from .exports_ecole import export_ecole_disponible
from .services import acces_local
from .services.catalogues_externes import partage_grist_disponible
from .views import acces_requis


@require_safe
def guide_local(request, chemin):
    if any(segment in {".", ".."} for segment in PurePosixPath(chemin).parts):
        raise Http404
    racine = settings.GUIDE_LOCAL.resolve()
    fichier = (racine / chemin).resolve()
    if fichier.is_dir() and (not chemin or chemin.endswith("/")):
        fichier = (fichier / "index.html").resolve()
    if not fichier.is_relative_to(racine) or not fichier.is_file():
        raise Http404
    return FileResponse(fichier.open("rb"))


def adresse_guide():
    """Adresse du document et possibilité de l’afficher dans Petits Pas."""
    if settings.GUIDE_URL is not None:
        adresse = settings.GUIDE_URL.strip()
        return adresse, bool(adresse and getattr(settings, "MODE_PWA", False))
    if (settings.GUIDE_LOCAL / "guide/index.html").is_file():
        return reverse("guide_local", kwargs={"chemin": "guide/"}), True
    return "", False


RETOURS_GUIDE = {
    "accueil": "Revenir à l’accueil de Petits Pas",
    "classe_detail": "Revenir à la classe",
    "collaborateurs_classe": "Revenir aux collaborateurs",
    "catalogue_competences": "Revenir aux compétences",
    "suivis_referentiels_classe": "Revenir à Catalogues et partage",
    "choisir_competence": "Revenir à la saisie collective",
    "saisie_competence": "Revenir à la saisie de la compétence",
    "saisie_eleve": "Revenir au suivi de l’élève",
    "importer_eleves": "Revenir à la gestion des élèves",
    "sauvegardes_locales": "Revenir aux sauvegardes locales",
}


def libelle_retour_guide(retour):
    try:
        route = resolve("/" + urlsplit(retour).path.removeprefix(get_script_prefix()))
    except Resolver404:
        return "Revenir à la page précédente"
    return RETOURS_GUIDE.get(route.url_name, "Revenir à la page précédente")


def profil_guide(request):
    ecole = ecole_courante(request)
    navigateur = getattr(settings, "MODE_PWA", False)
    conditions = {
        "navigateur": navigateur,
        "programme": settings.MODE_LOCAL and not navigateur,
        "local": settings.MODE_LOCAL,
        "service": not settings.MODE_LOCAL,
        "pdf-direct": not navigateur,
        "courriel": settings.EMAIL_DISPONIBLE,
        "second-facteur": settings.DOUBLE_FACTEUR_DISPONIBLE,
        "secours": acces_local.disponible(),
        "collaboration": partage_grist_disponible(),
        "export-classe": export_classe_disponible(ecole.pk if ecole else None),
        "export-ecole": export_ecole_disponible(ecole),
    }
    return " ".join(nom for nom, disponible in conditions.items() if disponible)


@acces_requis
@require_safe
def guide_pratique(request):
    adresse, integre = adresse_guide()
    if not integre:
        raise Http404
    retour = request.GET.get("retour", "")
    if (not retour.startswith(get_script_prefix())
            or not url_has_allowed_host_and_scheme(retour, allowed_hosts=set())
            or urlsplit(retour).path == reverse("guide_pratique")):
        retour = reverse("accueil")
    return render(request, "suivi/guide_pratique.html", {
        "adresse_guide": adresse,
        "profil_guide": profil_guide(request),
        "styles_guide": urljoin(adresse, "../css/guide-pratique.css"),
        "retour_guide": retour,
        "libelle_retour_guide": libelle_retour_guide(retour),
    })
