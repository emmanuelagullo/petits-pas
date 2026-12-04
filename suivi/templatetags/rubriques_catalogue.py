from itertools import groupby

from django import template

register = template.Library()


@register.simple_tag
def rubriques_catalogue(lignes, emplacements=None, afficher_vides=False):
    emplacements = emplacements or {}
    rubriques = []
    for identifiant, valeurs in groupby(lignes, lambda ligne: ligne.get("domaine_affiche_id") or ligne["domaine"]):
        domaine = list(valeurs)
        groupes = []
        for cle, valeurs_groupe in groupby(domaine, lambda ligne: ligne.get("sous_domaine_affiche_id") or ligne["sous_domaine"]):
            groupe = list(valeurs_groupe)
            groupes.append({"id": cle, "nom": groupe[0]["sous_domaine"], "lignes": groupe,
                            "etat": groupe[0].get("etat_sous_domaine"), "ordre": groupe[0].get("ordre_sous_domaine", 0)})
        rubriques.append({"id": identifiant, "nom": domaine[0]["domaine"], "groupes": groupes,
                         "etat": domaine[0].get("etat_domaine"), "ordre": domaine[0].get("ordre_domaine", 0)})
    if not emplacements:
        return rubriques
    par_id = {rubrique["id"]: rubrique for rubrique in rubriques}
    for identifiant, emplacement in emplacements.items():
        rubrique = par_id.get(identifiant)
        if rubrique is None:
            if not afficher_vides:
                continue
            rubrique = {**emplacement, "groupes": []}
            rubriques.append(rubrique)
        rubrique["ajout_url"] = emplacement["ajout_url"]
        enfants = emplacement["groupes"]
        presents = {groupe["id"]: groupe for groupe in rubrique["groupes"]}
        for sous_id, enfant in enfants.items():
            if sous_id in presents:
                presents[sous_id]["ajout_url"] = enfant["ajout_url"]
            elif afficher_vides:
                rubrique["groupes"].append(enfant)
        rubrique["groupes"].sort(key=lambda groupe: (groupe["ordre"], groupe["id"] if isinstance(groupe["id"], int) else 0))
    return sorted(rubriques, key=lambda rubrique: (rubrique["ordre"], rubrique["id"] if isinstance(rubrique["id"], int) else 0))
