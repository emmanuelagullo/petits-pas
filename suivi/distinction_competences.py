"""Accord explicite limité au libellé et aux compétences déjà présentées."""
from django.core import signing

from .catalogue_competences import cle_libelle


SEL = "creation-competence-distincte"


def signer_distinction(utilisateur, adoption, libelle, ids):
    return signing.dumps([utilisateur.pk, adoption.pk, cle_libelle(libelle), sorted(set(ids), key=str)], salt=SEL)


def lire_distinction(jeton, utilisateur, adoption, libelle):
    try:
        compte, base, cle, ids = signing.loads(jeton, salt=SEL, max_age=4 * 3600)
    except signing.BadSignature:
        return set()
    if (compte, base, cle) == (utilisateur.pk, adoption.pk, cle_libelle(libelle)):
        return set(ids)
    return set()
