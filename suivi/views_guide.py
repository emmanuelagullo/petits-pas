"""Servir le guide statique livré avec un paquet local ou un déploiement."""
from pathlib import PurePosixPath

from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe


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
