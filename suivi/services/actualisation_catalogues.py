"""Actualisation des éditions déjà reçues, dans leur périmètre d’import."""
from hashlib import sha256

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction

from suivi.autorisations import GERER_REFERENTIEL_CLASSE, GERER_REFERENTIEL_ECOLE, autorise
from suivi.identites_referentiels import identifiant_source_classe, identifiant_source_ecole
from suivi.models import Classe, Ecole, SourceReferentiel

from .catalogues_externes import adresse_grist, edition_grist, identite_grist, lire_catalogue_grist, reglages_catalogues_classe
from .identites_grist import classes_grist_locales
from .import_sources_referentiels import importer_source


def actualiser_catalogues_classe(utilisateur, classe, *, details=None):
    if classe.etat != Classe.ACTIVE or not autorise(utilisateur, GERER_REFERENTIEL_CLASSE, classe):
        return 0, []
    nombre, erreurs = 0, []
    for url, reglage in catalogues_automatiques(classe).items():
        cle = f"actualisation-grist:{classe.pk}:{sha256(url.encode()).hexdigest()}"
        if details is not None and not cache.add(cle, True, timeout=30 * 60):
            continue
        editions, erreur = actualiser_catalogue(utilisateur, classe, url, reglage["catalogue"])
        nombre += editions
        if erreur:
            erreurs.append(f'{reglage["catalogue"]["nom"]} — {erreur}')
        if details is not None:
            echecs = cache.get(cle + ":echecs", 0) + 1 if erreur else 0
            cache.set(cle + ":echecs", echecs, timeout=24 * 60 * 60)
            cache.set(cle, True, timeout=30 * 60 * 2 ** min(echecs, 3))
            details.append({"url": url, "erreur": erreur})
    return nombre, erreurs


def catalogues_automatiques(classe):
    return {url: reglage for url, reglage in reglages_catalogues_classe(classe).items()
            if reglage.get("suivre_catalogue") and reglage.get("catalogue", {}).get("url")}


def actualiser_catalogue(utilisateur, classe, url, precedent):
    try:
        catalogue = lire_catalogue_grist(precedent.get("lien", url))
        if adresse_grist(catalogue["url"])[1] != adresse_grist(url)[1]:
            raise ValidationError("L’adresse du catalogue a changé.")
        return actualiser_editions_connues(utilisateur, classe, {
            **catalogue, "url": url, "lien": precedent.get("lien", url),
        }), ""
    except ValidationError as erreur:
        return 0, " ".join(erreur.messages)


def actualiser_editions_connues(utilisateur, classe, catalogue, *, manuelle=False):
    nombre = 0
    ecole = classe.ecole
    pour_ecole = autorise(utilisateur, GERER_REFERENTIEL_ECOLE, ecole)
    locales = classes_grist_locales(ecole)
    for referentiel in catalogue["referentiels"]:
        reference = referentiel["reference"]
        if referentiel.get("contenu_courant") and reference in locales:
            continue
        numero = max(referentiel["editions"])
        identifiant = identite_grist(catalogue["url"], reference)
        source_classe = identifiant_source_classe(classe, identifiant)
        source_ecole = identifiant_source_ecole(ecole, identifiant)
        sources = SourceReferentiel.objects.filter(ecole=ecole, identifiant__in=[source_classe, source_ecole]).in_bulk(
            field_name="identifiant",
        )
        source = sources.get(source_classe) or (sources.get(source_ecole) if pour_ecole else None)
        if not source or source.versions.filter(numero=str(numero)).exists():
            continue
        document = edition_grist(catalogue.get("lien", catalogue["url"]), reference, numero)
        with transaction.atomic():
            ecole = Ecole.objects.select_for_update().get(pk=ecole.pk)
            classe = Classe.objects.select_for_update().select_related("ecole").get(pk=classe.pk)
            reglage = reglages_catalogues_classe(classe).get(catalogue["url"], {})
            if (classe.etat != Classe.ACTIVE or (not manuelle and not reglage.get("suivre_catalogue"))
                    or not autorise(utilisateur, GERER_REFERENTIEL_CLASSE, classe)
                    or (not source.classe_privee_id and not autorise(utilisateur, GERER_REFERENTIEL_ECOLE, ecole))):
                continue
            _, cree, _ = importer_source(document, ecole=ecole, classe=classe if source.classe_privee_id else None)
            nombre += cree
    return nombre
