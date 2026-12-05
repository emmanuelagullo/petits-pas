# -*- mode: python ; coding: utf-8 -*-
from functools import partial
from pathlib import Path
import os
import subprocess
import sys
from pas_communs.construction import assembler

racine = next((p for p in (Path(SPECPATH).resolve(), Path(SPECPATH).resolve().parent)
    if (p / "scripts/lancer-local.py").is_file()), None)
if racine is None:
    raise FileNotFoundError(f"Lanceur introuvable depuis {SPECPATH}")
# Passer l’icône aux cibles natives sans changer les autres options du socle.
construction = dict(globals())
icones = racine / "scripts/icones"
if sys.platform == "win32":
    construction["EXE"] = partial(EXE, icon=str(icones / "PetitsPas.ico"))
elif sys.platform == "darwin":
    construction["BUNDLE"] = partial(BUNDLE, icon=str(icones / "PetitsPas.icns"))
ressources = [("version-application.txt", "."), ("suivi/templates", "suivi/templates"),
              ("suivi/static", "suivi/static"), ("referentiel", "referentiel")]
if valeur_guide := os.environ.get("CARNET_GUIDE_PAQUET"):
    guide = Path(valeur_guide).resolve()
    commit = (os.environ.get("CI_COMMIT_SHA") or os.environ.get("GITHUB_SHA")
              or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=racine, text=True).strip())
    if (guide / "commit-guide.txt").read_text().strip() != commit or not (guide / "guide/index.html").is_file():
        raise ValueError("Le guide du paquet ne correspond pas à ce commit.")
    ressources.append((str(guide), "guide-petits-pas"))
collation = assembler(racine, construction, nom="PetitsPas", settings="carnet.settings",
    ressources=ressources,
    paquets=["comptes", "suivi"], paquets_ressources=["django.contrib.admin"],
    imports=["carnet.settings", "carnet.urls", "carnet.wsgi", "whitenoise.middleware", "whitenoise.storage"],
    pango_variable="PETITS_PAS_PANGO_BIN",
    # macOS : identité stable du programme (ne jamais la changer) et nom affiché avec espace.
    bundle_identifiant="fr.inria.petitspas", nom_affiche="Petits Pas",
    exclusions=["gunicorn", "psycopg", "storages", "boto3", "botocore"])
