"""Servir le guide statique livré avec un paquet local ou un déploiement."""
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.urls import get_script_prefix, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_safe
from django.views.decorators.clickjacking import xframe_options_sameorigin

from .views import acces_requis


@require_safe
@xframe_options_sameorigin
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
        "retour_guide": retour,
    })
