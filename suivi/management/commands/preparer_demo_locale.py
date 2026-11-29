"""Renouveler la démonstration locale sans toucher à une installation ordinaire."""
import os
import shutil
import subprocess
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from suivi.configuration_demo import charger_configuration_demo
from suivi.management.commands.preparer_catalogues_grist_recette import editions_recette
from suivi.models import Classe, Ecole
from suivi.services.catalogues_externes import CATALOGUE_DEMONSTRATION, CATALOGUES_FOURNIS, lire_catalogue_grist
from suivi.services.import_sources_referentiels import importer_source
from suivi.services.paquets_referentiels import empaqueter, lire_paquet


VARIABLES_GRIST = {
    "demo": "CARNET_GRIST_DEMO_URL",
    "temporaire": "CARNET_GRIST_TEMPORAIRE_URL",
    "attention": "CARNET_GRIST_ATTENTION_URL",
}


class Command(BaseCommand):
    help = "Préparer une démo locale neuve ou des ZIP fictifs de recette."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--neuve", action="store_true", help="Remplacer la démo, avec sauvegarde de l’ancienne.")
        parser.add_argument("--avec-grist", action="store_true", help="Inscrire le catalogue d’essai fourni.")
        parser.add_argument("--catalogue-grist", action="append", default=[], metavar="URL",
                            help="Inscrire un catalogue de recette supplémentaire, en lecture.")
        parser.add_argument("--publier-grist-demo", action="store_true", help="Publier dans les documents de recette du profil.")
        parser.add_argument("--zips", action="store_true", help="Générer les ZIP fictifs dans /tmp/petits-pas-zips/.")
        parser.add_argument("--initialiser", action="store_true", help="Initialiser une base SQLite de démo vide.")

    def handle(self, *args, **options):
        neuve, initialiser = options["neuve"], options["initialiser"]
        if neuve and initialiser:
            raise CommandError("Choisissez une seule opération d’initialisation.")
        with_grist = options["avec_grist"]
        urls = options["catalogue_grist"]
        publier = options["publier_grist_demo"]
        if (with_grist or urls or publier) and not (neuve or initialiser):
            raise CommandError("Les catalogues se préparent avec --neuve.")
        if not (neuve or initialiser or options["zips"]):
            raise CommandError("Choisissez --neuve, --zips ou les deux.")
        try:
            if neuve:
                self.reconstruire(with_grist, urls, publier)
            elif initialiser:
                self.initialiser(with_grist, urls, publier)
            if options["zips"]:
                self.generer_zips()
        except ValidationError as erreur:
            raise CommandError(" ".join(erreur.messages)) from erreur
        except (OSError, subprocess.CalledProcessError) as erreur:
            raise CommandError(f"Préparation de la démo interrompue : {erreur}") from erreur

    def dossier(self):
        base = settings.DATABASES["default"]
        if (not settings.MODE_LOCAL or not settings.ENVIRONNEMENT_EPHEMERE
                or base["ENGINE"] != "django.db.backends.sqlite3"
                or not os.environ.get("CARNET_SQLITE_PATH") or not os.environ.get("CARNET_MEDIA_ROOT")):
            raise CommandError("Chargez le profil .envrc.demo avant de préparer la base.")
        sqlite = Path(base["NAME"]).absolute()
        racine = sqlite.parent
        if (sqlite.name != "carnet.sqlite3" or Path(settings.MEDIA_ROOT).absolute() != racine / "media"
                or racine.is_symlink() or sqlite.is_symlink() or (racine / "media").is_symlink()
                or racine in {Path.home(), settings.BASE_DIR}):
            raise CommandError("Le profil doit viser un dossier de démo dédié contenant carnet.sqlite3 et media.")
        racine = racine.resolve()
        if racine.exists():
            admis = {"cle-django", "media", "staticfiles", "carnet.sqlite3",
                     "carnet.sqlite3-wal", "carnet.sqlite3-shm", "carnet.sqlite3-journal"}
            if not racine.is_dir() or any(entree.name not in admis for entree in racine.iterdir()):
                raise CommandError("Le dossier de démo contient d’autres fichiers. Vérifiez le profil .envrc.demo.")
        return racine

    def initialiser(self, with_grist, urls, publier):
        racine = self.dossier()
        if (racine / "carnet.sqlite3").exists():
            raise CommandError("L’initialisation exige un fichier SQLite absent. Utilisez --neuve.")
        recette = {scenario: os.environ.get(variable, "").strip() for scenario, variable in VARIABLES_GRIST.items()}
        recette = {scenario: url for scenario, url in recette.items() if url}
        if publier:
            if not recette:
                raise CommandError("Renseignez au moins une URL Grist de recette dans .envrc.demo.")
            from suivi.services.catalogues_externes import adresse_grist

            if any(adresse_grist(url)[1] == adresse_grist(CATALOGUE_DEMONSTRATION)[1] for url in recette.values()):
                raise CommandError("Le catalogue public se publie avec la commande --essai dédiée.")
            call_command("preparer_catalogues_grist_recette", ecrire=True, **recette)
        catalogues = {}
        if with_grist:
            catalogues[CATALOGUE_DEMONSTRATION] = CATALOGUES_FOURNIS[CATALOGUE_DEMONSTRATION]
        for url in urls:
            catalogue = lire_catalogue_grist(url)
            catalogues[catalogue["url"]] = catalogue
        call_command("migrate", interactive=False, verbosity=0)
        call_command("preparer_demonstration")
        ecole = Ecole.objects.get()
        configuration = charger_configuration_demo(settings.BASE_DIR / "site/data/demonstration.yaml")
        classe = configuration["classes"]["coccinelles"]
        coccinelles = Classe.objects.get(ecole=ecole, nom=classe["nom"], annee_scolaire=classe["annee_scolaire"])
        premiere = next(editions_recette("temporaire"))[2]
        importer_source(lire_paquet(empaqueter(premiere)), ecole=ecole, classe=coccinelles)
        if publier and "temporaire" in recette:
            catalogue = lire_catalogue_grist(recette["temporaire"])
            catalogues[catalogue["url"]] = catalogue
        if publier and "attention" in recette:
            catalogue = lire_catalogue_grist(recette["attention"])
            coccinelles.catalogues_propres = {
                catalogue["url"]: {"catalogue": catalogue, "suivre_catalogue": False},
            }
            coccinelles.save(update_fields=["catalogues_propres"])
        if catalogues:
            ecole.catalogues_referentiels = {
                url: {"catalogue": catalogue, "suivre_catalogue": False}
                for url, catalogue in catalogues.items()
            }
            ecole.save(update_fields=["catalogues_referentiels"])

    def reconstruire(self, with_grist, urls, publier):
        racine = self.dossier()
        racine.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".petits-pas-demo-", dir=racine.parent) as temporaire:
            nouvelle = Path(temporaire)
            cle = racine / "cle-django"
            if cle.is_file() and not cle.is_symlink():
                shutil.copy2(cle, nouvelle / cle.name)
            commande = [sys.executable, str(settings.BASE_DIR / "manage.py"),
                        "preparer_demo_locale", "--initialiser"]
            if with_grist:
                commande.append("--avec-grist")
            if publier:
                commande.append("--publier-grist-demo")
            for url in urls:
                commande.extend(("--catalogue-grist", url))
            env = dict(os.environ, CARNET_SQLITE_PATH=str(nouvelle / "carnet.sqlite3"),
                       CARNET_MEDIA_ROOT=str(nouvelle / "media"), CARNET_STATIC_ROOT=str(nouvelle / "staticfiles"))
            subprocess.run(commande, env=env, check=True)
            connections.close_all()

            secours = None
            if racine.exists():
                horodatage = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                secours = racine.with_name(f"{racine.name}-avant-{horodatage}")
                racine.rename(secours)
            try:
                nouvelle.rename(racine)
            except OSError:
                if secours is not None:
                    secours.rename(racine)
                raise
        self.stdout.write(f"Démo prête : {racine}")
        if secours is not None:
            self.stdout.write(f"Démo précédente conservée : {secours}")

    def generer_zips(self):
        dossier = Path("/tmp/petits-pas-zips")
        dossier.mkdir(mode=0o700, exist_ok=True)
        if dossier.is_symlink() or (hasattr(os, "getuid") and dossier.stat().st_uid != os.getuid()):
            raise CommandError("Le dossier des ZIP doit appartenir à l’utilisateur et être un dossier réel.")
        editions = [(numero, document) for _, numero, document in editions_recette("temporaire")][:2]
        selection = deepcopy(editions[0][1])
        selection["source"].update(identifiant="selection-demo-locale", titre="Sélection fictive de compétences")
        fichiers = {"petits-pas-selection-demo.zip": selection}
        fichiers.update({f"petits-pas-referentiel-demo-edition-{numero}.zip": document for numero, document in editions})
        for nom, document in fichiers.items():
            contenu = empaqueter(document)
            with NamedTemporaryFile(dir=dossier, delete=False) as fichier:
                temporaire = Path(fichier.name)
                fichier.write(contenu)
            try:
                temporaire.replace(dossier / nom)
            finally:
                temporaire.unlink(missing_ok=True)
            self.stdout.write(str(dossier / nom))
