"""Périmètre des compétences dans les trois vues de travail."""

from .models import Scolarite


SECTIONS = {"PS": "Petite section", "MS": "Moyenne section", "GS": "Grande section"}


def sections_classe(classe):
    presents = set(Scolarite.objects.filter(
        classe=classe, annee_scolaire=classe.annee_scolaire, eleve__archive_le__isnull=True,
    ).values_list("niveau", flat=True).distinct())
    return tuple(section for section in SECTIONS if section in presents)


def sections_competences(request, classe, *, scolarite=None):
    cle = str(classe.pk) if classe else None
    memoire = request.session.get("sections_competences", {})
    explicite = request.GET.get("niveau", request.GET.get("niveaux"))
    if explicite == "classe":
        explicite = "contexte"
    if explicite == "":
        explicite = "tous"
    modes = {*SECTIONS, "contexte", "tous"}
    choix = explicite if explicite in modes else memoire.get(cle, "contexte")
    if cle and explicite in modes and request.GET.get("memoriser_section") == "1":
        if memoire.get(cle) != choix:
            request.session["sections_competences"] = {**memoire, cle: choix}
    if choix in SECTIONS:
        return choix, (choix,)
    if choix == "contexte" and scolarite:
        return choix, (scolarite.niveau,)
    if choix == "contexte" and classe:
        return choix, sections_classe(classe)
    return choix, ()
