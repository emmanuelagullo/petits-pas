from itertools import groupby

from django import template

register = template.Library()


@register.simple_tag
def rubriques_catalogue(lignes):
    rubriques = []
    for identifiant, valeurs in groupby(lignes, lambda ligne: ligne.get("domaine_affiche_id") or ligne["domaine"]):
        domaine = list(valeurs)
        groupes = []
        for cle, valeurs_groupe in groupby(domaine, lambda ligne: ligne.get("sous_domaine_affiche_id") or ligne["sous_domaine"]):
            groupe = list(valeurs_groupe)
            groupes.append({"id": cle, "nom": groupe[0]["sous_domaine"], "lignes": groupe})
        rubriques.append({"id": identifiant, "nom": domaine[0]["domaine"], "groupes": groupes})
    return rubriques
