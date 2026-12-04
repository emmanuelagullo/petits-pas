"""Destinations de navigation du suivi, reconstruites à partir de routes nommées."""
from urllib.parse import parse_qsl, urlencode, urlsplit

from django.urls import reverse

from .referentiels import classe_historique


def filtre_competences(request):
    valeur = request.GET.get("niveaux")
    return valeur if valeur in {"PS", "MS", "GS"} else "tous"


def lien(route, *args, filtre="tous", ancre="", **params):
    if filtre != "tous":
        params["niveaux"] = filtre
    url = reverse(route, args=args)
    if params:
        url += "?" + urlencode(params)
    return url + ("#" + ancre if ancre else "")


def lien_creation_rubrique(classe, rubrique, sous_id=None, *, filtre="tous", **contexte):
    domaine = rubrique if isinstance(rubrique, int) else getattr(
        rubrique, "parents_sous_domaines", {}).get(sous_id, rubrique.pk)
    return lien("ajouter_reussite", classe.pk, filtre=filtre, creer=1, domaine=domaine,
                **({"sous_domaine": sous_id} if sous_id else {}), **contexte)


def retour_catalogue_ajout(request, classe):
    if request.GET.get("origine") != "catalogue":
        return ""
    destination = reverse("catalogue_competences", args=[classe.pk])
    return retour_competences(request, classe) or destination


def retour_competences(request, classe, parametre="retour"):
    try:
        retour = urlsplit(request.GET.get(parametre, "")[:2000])
    except ValueError:
        return ""
    destinations = {reverse(route, args=[classe.pk]) for route in ("catalogue_competences", "choisir_competence", "grille_classe")}
    return retour.geturl() if not (retour.scheme or retour.netloc) and retour.path in destinations else ""


def retour_saisie_eleve(request, eleve_pk):
    try:
        retour = urlsplit(request.GET.get("retour_eleve", "")[:6000])
    except ValueError:
        return ""
    destination = reverse("saisie_eleve", args=[eleve_pk])
    return retour.geturl() if not (retour.scheme or retour.netloc) and retour.path == destination else ""


def ancrer_competence(retour, identifiant):
    return urlsplit(retour)._replace(fragment=f"c{identifiant}").geturl()


def ouvrir_competence_depuis_collectif(utilisateur, classe, identifiant, retour):
    from .catalogue_competences import catalogue_classe
    from .models import Scolarite
    from .sections_competences import SECTIONS

    filtres = {cle: valeur for cle, valeur in parse_qsl(urlsplit(retour).query)
               if cle in {"niveau", "domaine", "sous_domaine", "inclure_masquees", "inclure_competences_masquees"}}
    choix = filtres.get("niveau", "contexte")
    ligne = next((ligne for ligne in catalogue_classe(classe, utilisateur)
                  if ligne["competence"].pk == identifiant and not ligne["disponible"]), None)
    if ligne:
        niveau = ligne["competence"].niveau
        section_hors_classe = choix == "contexte" and not Scolarite.objects.filter(
                classe=classe, annee_scolaire=classe.annee_scolaire, niveau=niveau,
                eleve__archive_le__isnull=True).exists()
        if section_hors_classe or (choix in SECTIONS and choix != niveau):
            choix = "tous"
        for cle in ("domaine", "sous_domaine"):
            if filtres.get(cle) != ligne[cle]:
                filtres.pop(cle, None)
    filtres["niveau"] = choix
    retour_liste = lien("choisir_competence", classe.pk, ancre=f"c{identifiant}", repere_competence=1, **filtres)
    return lien("saisie_competence", classe.pk, identifiant, filtre=choix if choix in SECTIONS else "tous", retour=retour_liste)


def chemin_classe(classe):
    toutes = classe.statut_annee == "passee" or classe_historique(classe)
    accueil = lien("accueil", **({"toutes": 1} if toutes else {}))
    return [("Les classes", accueil), (classe.libelle_avec_annee, lien("classe_detail", classe.pk))]


def chemin_reglages_referentiel(classe, *, catalogue, inclure_reglages=True):
    chemin = chemin_classe(classe)
    if catalogue:
        chemin.append(("Compétences", lien("catalogue_competences", classe.pk)))
    if inclure_reglages:
        chemin.append(("Réglages du référentiel", lien("referentiel_classe", classe.pk)))
    return chemin


def chemin_retour_competences(classe, retour):
    libelle = ("Saisir pour toute la classe" if urlsplit(retour).path == reverse("choisir_competence", args=[classe.pk])
              else "Compétences")
    return chemin_classe(classe) + [(libelle, retour)]


def chemin_collectif(classe, filtre, competence=None):
    ancre = f"c{competence.pk}" if competence else ""
    return chemin_classe(classe) + [
        ("Saisir pour toute la classe", lien("choisir_competence", classe.pk, filtre=filtre, ancre=ancre)),
    ]


def chemin_competence(classe, competence, filtre, *, ancre=""):
    return chemin_collectif(classe, filtre, competence) + [
        (competence.libelle, lien("saisie_competence", classe.pk, competence.pk, filtre=filtre, ancre=ancre)),
    ]
