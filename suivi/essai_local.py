"""Installation du ZIP fictif dans un emplacement réservé à l’essai."""
from io import BytesIO
from pathlib import Path
import shutil
from .paquet_local import appliquer_restauration, preparer_restauration

MARQUEUR = "version-ecole-fictive"


def version_installee(destination):
    try:
        return int((Path(destination) / MARQUEUR).read_text())
    except (OSError, ValueError):
        return 0


def installer_ecole_fictive(archive, destination, *, version=None, renouveler=False):
    destination = Path(destination)
    existante = (destination / "carnet.sqlite3").is_file()
    if destination.is_symlink() or (existante and not renouveler):
        raise ValueError("L'espace existe déjà : aucune école ne sera remplacée.")
    if not existante and destination.exists() and any(destination.iterdir()):
        raise ValueError("L'espace d'essai doit être vide.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = BytesIO(archive) if isinstance(archive, (bytes, bytearray)) else archive
    preparation = preparer_restauration(source, destination.parent, destination.name,
                                       taille_max=64 * 1024**2, fichiers_max=5000)
    try:
        if version is not None:
            (preparation.etape / MARQUEUR).write_text(str(version))
        if existante:
            return appliquer_restauration(destination, preparation)
        if destination.exists():
            destination.rmdir()
        preparation.etape.rename(destination)
    finally:
        if preparation.etape.exists():
            shutil.rmtree(preparation.etape)
