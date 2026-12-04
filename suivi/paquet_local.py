"""Adaptation Petits Pas du moteur Pas communs ; API et état local conservés."""
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile
from datetime import datetime, timedelta, timezone

from pas_communs import paquets as moteur
from pas_communs.paquets import (
    Preparation, ProfilPaquet, VERSION, TAILLE_MAX, FICHIERS_MAX, RESULTAT,
    appliquer_restauration, lire_resultat,
)

FORMAT = "petits-pas-paquet"
PROFIL = ProfilPaquet("petits-pas", FORMAT, "carnet.sqlite3", accepter_sans_application=True)
SUIVI_SAUVEGARDE = "suivi-sauvegarde.json"
_restauration = moteur.RestaurationLocale()


class SchemaPaquetIncompatible(ValueError):
    pass


class EspaceDisqueInsuffisant(ValueError):
    pass


def verifier_espace_disque(dossier, octets, operation):
    libre = shutil.disk_usage(dossier).free
    if libre < octets:
        def volume(valeur):
            return f"{valeur / 1024**2:.1f}".replace(".", ",") + " Mio"
        raise EspaceDisqueInsuffisant(
            f"Espace disque insuffisant pour {operation}. "
            f"Espace libre : {volume(libre)}. Espace minimum estimé : {volume(octets)}. "
            "Libérez de la place sur le disque des données de Petits Pas, puis réessayez."
        )


def verifier_migrations_paquet(base):
    """Refuser un schéma plus récent avant d’exécuter des migrations."""
    if not base.is_file():
        return
    with closing(sqlite3.connect(base)) as connexion:
        if not connexion.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'django_migrations'"
        ).fetchone():
            return
        appliquees = set(connexion.execute("SELECT app, name FROM django_migrations"))
    from django.db.migrations.loader import MigrationLoader

    if appliquees - set(MigrationLoader(None).disk_migrations):
        raise SchemaPaquetIncompatible("Base issue d'une version plus récente ou incompatible.")


def creer_sauvegarde(paquet, destination, *, taille_bloc=None, export_ecole=None,
                     export_classe=None, fichiers_externes=None):
    metadonnees = {}
    if export_ecole is not None:
        metadonnees["export_ecole"] = export_ecole
    if export_classe is not None:
        metadonnees["export_classe"] = export_classe
    return moteur.creer_sauvegarde(paquet, destination, profil=PROFIL,
        taille_bloc=taille_bloc, metadonnees=metadonnees, fichiers_externes=fichiers_externes)


def preparer_restauration(source, parent, nom_paquet="paquet-autonome", *,
                         taille_max=TAILLE_MAX, fichiers_max=FICHIERS_MAX,
                         migrations_connues=None, controler_disque=False):
    if controler_disque:
        with ZipFile(source) as archive:
            taille = sum(entree.file_size for entree in archive.infolist())
        if taille <= taille_max:
            verifier_espace_disque(Path(parent), taille, "préparer la sauvegarde")
    return moteur.preparer_restauration(source, parent, nom_paquet, profil=PROFIL,
        taille_max=taille_max, fichiers_max=fichiers_max, migrations_connues=migrations_connues)


def iterer_restauration(source, parent, nom_paquet="paquet-autonome", *,
                       taille_max=TAILLE_MAX, fichiers_max=FICHIERS_MAX,
                       migrations_connues=None, ouvrir_destination=None):
    return moteur.iterer_restauration(source, parent, nom_paquet, profil=PROFIL,
        taille_max=taille_max, fichiers_max=fichiers_max, migrations_connues=migrations_connues,
        ouvrir_destination=ouvrir_destination)


DELAI_RAPPEL_SAUVEGARDE = timedelta(days=7)


def _etat_sauvegarde(paquet):
    try:
        etat = json.loads((paquet / SUIVI_SAUVEGARDE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return etat if isinstance(etat, dict) else {}


def _ecrire_etat_sauvegarde(paquet, etat):
    temporaire = paquet / (SUIVI_SAUVEGARDE + ".tmp")
    temporaire.write_text(json.dumps(etat), encoding="utf-8")
    temporaire.replace(paquet / SUIVI_SAUVEGARDE)


def noter_export(paquet):
    """Un ZIP préparé n'est pas la preuve d'une copie conservée hors appareil."""
    _ecrire_etat_sauvegarde(paquet, {"prepare_le": datetime.now(timezone.utc).isoformat()})


def reporter_rappel_sauvegarde(paquet, maintenant=None):
    maintenant = maintenant or datetime.now(timezone.utc)
    etat = _etat_sauvegarde(paquet)
    etat["rappel_apres"] = (maintenant + DELAI_RAPPEL_SAUVEGARDE).isoformat()
    _ecrire_etat_sauvegarde(paquet, etat)


def _date_etat(etat, cle):
    try:
        instant = datetime.fromisoformat(etat[cle])
    except (ValueError, KeyError, TypeError):
        return None
    return instant if instant.tzinfo is not None else None


def suivi_export(paquet, maintenant=None):
    """Information propre à cet appareil, absente des ZIP de transfert."""
    maintenant = maintenant or datetime.now(timezone.utc)
    instant = _date_etat(_etat_sauvegarde(paquet), "prepare_le")
    if instant and instant > maintenant:
        instant = None
    return {"dernier_export_local": instant,
            "rappel_sauvegarde_local": instant is None
            or maintenant - instant >= DELAI_RAPPEL_SAUVEGARDE}


def rappel_sauvegarde_accueil(paquet, ecole, maintenant=None):
    from django.db.models import Q

    from .models import Bilan, EvenementAudit, Observation, Scolarite, Trace, TraceCommune

    maintenant = maintenant or datetime.now(timezone.utc)
    suivi = suivi_export(paquet, maintenant)
    if not suivi["rappel_sauvegarde_local"]:
        return False

    report = _date_etat(_etat_sauvegarde(paquet), "rappel_apres")
    if report and maintenant < report <= maintenant + DELAI_RAPPEL_SAUVEGARDE:
        return False

    modifications = EvenementAudit.objects.filter(ecole=ecole).filter(
        Q(action__startswith="eleve.") | Q(action__startswith="scolarite.")
        | Q(action__startswith="observation.") | Q(action__startswith="trace.")
        | Q(action__startswith="trace_commune.") | Q(action__startswith="bilan.")
        | Q(action__in=("classe.renommee", "referentiel.ajout_cree", "referentiel.competence_reprise",
                        "referentiel.competence_adaptee", "referentiel.rubrique_enregistree",
                        "referentiel.rubriques_reordonnees", "referentiel.sous_rubrique_deplacee"))
    )
    dernier_export = suivi["dernier_export_local"]
    if dernier_export is None:
        return ecole.eleves.exists() or modifications.exists()

    return modifications.filter(cree_le__gt=dernier_export).exists() or any(
        objets.filter(modifie_le__gt=dernier_export).exists()
        for objets in (
            Scolarite.objects.filter(eleve__ecole=ecole),
            Observation.objects.filter(eleve__ecole=ecole),
            Trace.objects.filter(scolarite__eleve__ecole=ecole),
            TraceCommune.objects.filter(classe__ecole=ecole),
            Bilan.objects.filter(scolarite__eleve__ecole=ecole),
        )
    )


def retenir_preparation(preparation):
    moteur.vider_tables_copie(preparation.etape / PROFIL.base, ("django_session",))
    _restauration.retenir(preparation)


def preparation_en_attente():
    return _restauration.preparation()


def annuler_preparation():
    return _restauration.annuler()


def confirmer_restauration():
    return _restauration.confirmer()


def restauration_en_attente():
    return _restauration.attente()
