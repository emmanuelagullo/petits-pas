#!/usr/bin/env python3
"""Vérifie la structure, les liens et les captures du guide pratique."""

import json
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from suivi.configuration_demo import charger_configuration_demo

CONTENU = RACINE / "site" / "content"
GUIDE = CONTENU / "guide"
DONNEES_GUIDE = RACINE / "site" / "data" / "guide.yaml"
DONNEES_DEMONSTRATION = RACINE / "site" / "data" / "demonstration.yaml"

CHAMPS_FICHE = {
    "title",
    "description",
    "categorie",
    "publics",
    "intentions",
    "prerequis",
    "depart",
    "statut",
}
CAPTURES_GENERALES = {
    "captures/connexion.png",
    "captures/classe.png",
    "captures/acquisitions.png",
    "captures/carnet.png",
    "captures/direction.png",
    "captures/guide/local/gestion.png",
    "captures/guide/local/sauvegardes.png",
}


def lire_entete(chemin):
    texte = chemin.read_text(encoding="utf-8")
    if not texte.startswith("+++\n"):
        return {}, texte
    try:
        entete, corps = texte[4:].split("\n+++\n", 1)
    except ValueError as erreur:
        raise RuntimeError(f"{chemin} : en-tête TOML non terminé.") from erreur
    try:
        return tomllib.loads(entete), corps
    except tomllib.TOMLDecodeError as erreur:
        raise RuntimeError(f"{chemin} : en-tête TOML invalide : {erreur}") from erreur


def resoudre_contenu(page, cible, *, lien_page=False):
    cible = unquote(urlsplit(cible).path)
    if cible.startswith("/"):
        base = CONTENU / cible.lstrip("/")
    else:
        # Sur le site, une fiche.md est publiée sous fiche/ : les liens
        # relatifs partent de cette URL, pas du dossier source de fiche.md.
        repertoire_url = (
            page.with_suffix("") if lien_page and page.stem != "_index" else page.parent
        )
        base = repertoire_url / cible
    candidats = [base]
    if base.suffix not in {".md", ".org"}:
        candidats.extend((base.with_suffix(".md"), base.with_suffix(".org"), base / "_index.md", base / "_index.org"))
    return next((candidat for candidat in candidats if candidat.is_file()), None)


def verifier_liens(page, corps, erreurs):
    cibles_relref = re.findall(r'{{<\s*relref\s+"([^"]+)"\s*>}}', corps)
    for cible in cibles_relref:
        if resoudre_contenu(page, cible) is None:
            erreurs.append(f"{page} : cible relref introuvable : {cible}")

    for cible in (re.findall(r"(?<!!)\[[^]]+\]\(([^)]+)\)", corps)
                  + re.findall(r"\[\[([^]\n]+)\](?:\[[^]\n]*\])?\]", corps)):
        cible = cible.strip()
        if (
            not cible
            or cible.startswith(("{{<", "#", "mailto:"))
            or urlsplit(cible).scheme
        ):
            continue
        if resoudre_contenu(page, cible, lien_page=True) is None:
            erreurs.append(f"{page} : lien interne introuvable : {cible}")


def attributs_capture(appel):
    return dict(re.findall(r'(\w+)="([^"]*)"', appel))


def verifier_guide():
    configuration = charger_configuration_demo(DONNEES_DEMONSTRATION)
    with DONNEES_GUIDE.open(encoding="utf-8") as fichier:
        nomenclature = yaml.safe_load(fichier)
    categories = set(nomenclature["categories"])
    publics = set(nomenclature["publics"])
    statuts = set(nomenclature["statuts"])
    captures_declarees = set(CAPTURES_GENERALES)
    captures_guide_declarees = set()
    for scenario in configuration["scenarios"]:
        for cle in ("capture", "capture_mobile"):
            if cle not in scenario:
                continue
            capture = f"captures/{scenario[cle]}"
            captures_declarees.add(capture)
            if capture.startswith("captures/guide/"):
                captures_guide_declarees.add(capture)

    erreurs = []
    profils = json.loads((RACINE / "site/static/guide-conditions.json").read_text(encoding="utf-8"))
    for chemin in profils["fiches"].keys() | profils["variantes"].keys():
        if not chemin.endswith("/") or resoudre_contenu(CONTENU / "_index.md", "/" + chemin) is None:
            erreurs.append(f"Guide intégré : chemin de fiche ou de rubrique invalide : {chemin}")
    captures_utilisees = set()
    fiches = []
    for page in sorted([*CONTENU.rglob("*.md"), *CONTENU.rglob("*.org")]):
        entete, corps = lire_entete(page)
        if not page.is_relative_to(GUIDE) and not entete.get("fiche"):
            continue
        verifier_liens(page, corps, erreurs)
        for bloc in re.findall(r'{{<\s*guide-selon\s+[^>]+>}}(.*?){{<\s*/guide-selon\s*>}}', corps, re.S):
            for shortcode in re.findall(r"{{<\s*([\w-]+)", bloc):
                if shortcode not in {"ref", "relref"}:
                    erreurs.append(f"{page} : {shortcode} dans guide-selon ; placer le composant hors du bloc.")
        for appel in re.findall(r"{{<\s*capture-guide\s+([^>]+)>}}", corps):
            attributs = attributs_capture(appel)
            manquants = {"src", "alt", "caption"} - set(attributs)
            if manquants:
                erreurs.append(
                    f"{page} : capture-guide sans " + ", ".join(sorted(manquants))
                )
                continue
            source = attributs["src"]
            captures_utilisees.add(source)
            if source not in captures_declarees:
                erreurs.append(
                    f"{page} : capture non déclarée dans la démonstration : {source}"
                )

        if not entete.get("fiche"):
            continue
        fiches.append(page)
        manquants = CHAMPS_FICHE - set(entete)
        if manquants:
            erreurs.append(
                f"{page} : métadonnées manquantes : {', '.join(sorted(manquants))}"
            )
            continue
        if entete["categorie"] not in categories:
            erreurs.append(f"{page} : catégorie inconnue : {entete['categorie']}")
        inconnus = set(entete["publics"]) - publics
        if inconnus:
            erreurs.append(f"{page} : publics inconnus : {', '.join(sorted(inconnus))}")
        if entete["statut"] not in statuts:
            erreurs.append(f"{page} : statut inconnu : {entete['statut']}")
        if not entete["intentions"]:
            erreurs.append(f"{page} : aucune intention de recherche.")

    non_utilisees = captures_guide_declarees - captures_utilisees
    if non_utilisees:
        erreurs.append(
            "Captures du guide déclarées mais non utilisées : "
            + ", ".join(sorted(non_utilisees))
        )

    if erreurs:
        raise RuntimeError("\n".join(erreurs))
    print(
        f"Guide vérifié : {len(fiches)} fiches, "
        f"{len(captures_utilisees)} captures utilisées, liens internes valides."
    )


if __name__ == "__main__":
    verifier_guide()
