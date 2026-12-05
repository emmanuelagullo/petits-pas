#!/usr/bin/env python3
"""Ouvrir le Django existant dans une fenêtre locale PyWebView (#L1)."""

import argparse
import ctypes
import errno
import shlex
import shutil
import subprocess
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Event, RLock, Thread
from zipfile import BadZipFile

from pas_communs import local as bureau
from pas_communs import moteur, notification, pango_macos


def paquet_par_defaut():
    # os.name vaut « posix » sous macOS comme sous Linux : sys.platform distingue le dossier des données.
    plateforme = "nt" if os.name == "nt" else sys.platform
    return bureau.paquet_par_defaut("petits-pas", environnement=os.environ, plateforme=plateforme)


verrouiller = bureau.verrouiller


def copier_paquet(source, destination):
    return bureau.copier_paquet(source, destination, nom_base="carnet.sqlite3")


def configurer_environnement(paquet, cle):
    # Une ancienne configuration serveur ne doit pas masquer la version du programme installé.
    os.environ.pop("CARNET_VERSION", None)
    os.environ["CARNET_DEBUG"] = "0"
    os.environ["CARNET_MODE_LOCAL"] = "oui"
    # Déclare l'appareil de l'école : ouvre la clé de secours et le dernier recours.
    os.environ["CARNET_ACCES_LOCAL_AUTONOME"] = "oui"
    os.environ["CARNET_HOSTS"] = "127.0.0.1,localhost"
    os.environ["CARNET_EMAIL_DESACTIVE"] = "oui"
    os.environ.pop("CARNET_EMAIL_BACKEND", None)
    os.environ["CARNET_SECRET_KEY"] = cle
    os.environ["CARNET_SQLITE_PATH"] = str(paquet / "carnet.sqlite3")
    os.environ["CARNET_MEDIA_ROOT"] = str(paquet / "media")
    os.environ["CARNET_STATIC_ROOT"] = str(paquet / "staticfiles")
    os.environ["CARNET_STATIC_URL"] = "/static/"
    os.environ["DJANGO_SETTINGS_MODULE"] = "carnet.settings"
    if os.name == "nt" and getattr(sys, "frozen", False):
        # _MEIPASS est le dossier _internal du paquet PyInstaller.
        bibliotheques = Path(sys._MEIPASS)
        if (bibliotheques / "libgobject-2.0-0.dll").is_file():
            os.environ["WEASYPRINT_DLL_DIRECTORIES"] = str(bibliotheques)
    # Sous macOS, les bibliothèques Pango du .app doivent être connues avant tout import de WeasyPrint.
    pango_macos.preparer_pango_embarque()


def migration_necessaire(paquet):
    return bureau.migration_necessaire(paquet, nom_base="carnet.sqlite3")


def proteger_avant_migration(paquet):
    return bureau.proteger_avant_migration(paquet, nom_base="carnet.sqlite3")


@contextmanager
def progression_migration():
    """Informer pendant une migration Windows sans exposer une console."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        yield
        return
    titre = "Petits Pas — mise à jour de l'école"
    fenetre = ctypes.windll.user32
    # Les handles Windows sont des pointeurs 64 bits sur les postes x64.
    fenetre.FindWindowW.restype = ctypes.c_void_p
    fenetre.GetDlgItem.argtypes = (ctypes.c_void_p, ctypes.c_int)
    fenetre.EnableWindow.argtypes = (ctypes.c_void_p, ctypes.c_bool)
    fenetre.GetSystemMenu.argtypes = (ctypes.c_void_p, ctypes.c_bool)
    fenetre.GetSystemMenu.restype = ctypes.c_void_p
    fenetre.EnableMenuItem.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint)
    fenetre.DrawMenuBar.argtypes = (ctypes.c_void_p,)
    fenetre.PostMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    fil = Thread(
        target=fenetre.MessageBoxW,
        args=(None, "Mise à jour de l'école en cours. Merci de patienter.", titre, 0),
        daemon=True,
    )
    fil.start()
    handle = None
    for _ in range(30):
        handle = fenetre.FindWindowW(None, titre)
        if handle:
            # MessageBox affiche normalement « OK ». Neutraliser ce bouton
            # et la fermeture système pour toute la durée de l'opération.
            fenetre.EnableWindow(fenetre.GetDlgItem(handle, 1), False)
            menu = fenetre.GetSystemMenu(handle, False)
            fenetre.EnableMenuItem(menu, 0xF060, 0x0001)  # SC_CLOSE, MF_GRAYED
            fenetre.DrawMenuBar(handle)
            break
        time.sleep(0.1)
    try:
        yield
    finally:
        if handle:
            fenetre.PostMessageW(handle, 0x10, 0, 0)  # WM_CLOSE
        fil.join(timeout=1)


def verifier_pdf_macos():
    """Le .app embarque Pango, WeasyPrint le charge par chemin absolu et trouve des polices."""
    import warnings

    if getattr(sys, "frozen", False):
        for _, nom in pango_macos.BIBLIOTHEQUES:
            if not (Path(sys._MEIPASS) / nom).is_file():
                raise RuntimeError(f"Bibliothèque PDF absente du paquet macOS : {nom}")
    pango_macos.preparer_pango_embarque()
    from weasyprint import HTML

    with warnings.catch_warnings(record=True) as avertissements:
        warnings.simplefilter("always")
        pdf = HTML(string="<p>Vérification PDF Petits Pas</p>").write_pdf()
    polices = [str(a.message) for a in avertissements if "fontconfig" in str(a.message).lower()]
    if polices:
        raise RuntimeError("Polices introuvables pour le PDF macOS : " + polices[0])
    if not pdf.startswith(b"%PDF-"):
        raise RuntimeError("Le paquet macOS ne produit pas de PDF.")


def verifier_distribution(projet):
    """Contrôler les ressources nécessaires avant toute création de paquet."""
    import django
    import webview
    from django.core.management import call_command
    from django.contrib.staticfiles import finders
    from django.core.files.storage import storages
    from django.template.loader import get_template
    from django.core.wsgi import get_wsgi_application

    django.setup()
    call_command("check")
    get_wsgi_application()  # Vérifie les middlewares chargés par leur nom.
    storages["staticfiles"]  # Vérifie le backend avant collectstatic.
    get_template("suivi/connexion.html")
    if not finders.find("suivi/carnet.css"):
        raise SystemExit("La feuille de style est absente de la distribution.")
    if not (projet / "referentiel" / "trame-cycle1.yaml").is_file():
        raise SystemExit("La trame pédagogique est absente de la distribution.")
    if getattr(sys, "frozen", False) and not (projet / "referentiel/demo/ecole-fictive.zip").is_file():
        raise SystemExit("L'école fictive est absente de la distribution.")
    if os.environ.get("CARNET_GUIDE_PAQUET"):
        from django.conf import settings

        for fichier in ("guide/index.html", "guide-conditions.json"):
            if not (settings.GUIDE_LOCAL / fichier).is_file():
                raise SystemExit(f"Le guide est incomplet dans la distribution : {fichier}.")
    if os.name == "nt":
        # L'import de webview seul ne charge pas pythonnet. Vérifier ici la
        # passerelle .NET réellement utilisée au démarrage sous Windows.
        import clr  # noqa: F401
        if getattr(sys, "frozen", False):
            for nom in ("libgobject-2.0-0.dll", "libglib-2.0-0.dll", "libpango-1.0-0.dll"):
                if not (Path(sys._MEIPASS) / nom).is_file():
                    raise RuntimeError(f"Bibliothèque PDF absente du paquet Windows : {nom}")
        from weasyprint import HTML

        pdf = HTML(string="<p>Vérification PDF Petits Pas</p>").write_pdf()
        if not pdf.startswith(b"%PDF-"):
            raise RuntimeError("Le paquet Windows ne produit pas de PDF.")
    elif sys.platform == "darwin":
        # WKWebView via PyObjC : l'import de webview seul ne charge pas le moteur Cocoa.
        import webview.platforms.cocoa  # noqa: F401

        verifier_pdf_macos()
    else:
        import gi

        try:
            gi.require_version("WebKit2", "4.1")
        except ValueError:
            try:
                gi.require_version("WebKit2", "4.0")
            except ValueError as exc:
                raise SystemExit(
                    "WebKit2 (4.1 ou 4.0) est absent du paquet ou de la machine. "
                    "Vérifiez GI_TYPELIB_PATH lors de la construction et installez WebKitGTK."
                ) from exc
        from gi.repository import Gtk, WebKit2  # noqa: F401

    print(f"Django {django.get_version()} et PyWebView : distribution vérifiée.")


def choisir_paquet(habituel, defaut, essai=False):
    habituel = Path(habituel).expanduser().resolve()
    destination = Path(defaut).parent / "essai-fictif"
    espace_essai = destination.resolve()
    if destination.is_symlink() or habituel.is_relative_to(espace_essai) or espace_essai.is_relative_to(habituel):
        raise ValueError("L'espace d'essai doit être distinct du paquet habituel, sans lien symbolique.")
    return espace_essai if essai else habituel


def arguments_espace(arguments, espace, dossier=None):
    resultat = []
    iterator = iter(arguments)
    for argument in iterator:
        if argument == "--apercu":
            next(iterator, None)
        elif argument.startswith("--apercu="):
            continue
        elif argument != "--essai":
            resultat.append(argument)
    if espace == "essai":
        resultat.append("--essai")
    elif espace == "apercu":
        resultat.extend(["--apercu", str(dossier)])
    return resultat


class DiagnosticDemarrage(RuntimeError):
    """Message bref destiné à l’utilisateur, avec le dossier du paquet concerné."""

    def __init__(self, message, paquet):
        super().__init__(message)
        self.paquet = paquet


def main():
    projet = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    ancien_paquet = projet / "paquet-autonome"
    defaut = paquet_par_defaut()
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument(
        "--paquet",
        type=Path,
        default=Path(
            os.environ.get("PETITS_PAS_PAQUET_AUTONOME", defaut)
        ),
        help=f"répertoire des données autonomes (défaut : {defaut})",
    )
    analyseur.add_argument(
        "--copier-paquet", type=Path, metavar="DESTINATION",
        help="copier le paquet choisi vers DESTINATION, puis quitter",
    )
    analyseur.add_argument(
        "--deplacer-paquet", type=Path, metavar="DESTINATION",
        help=argparse.SUPPRESS,
    )
    analyseur.add_argument(
        "--creer-ecole",
        metavar="NOM",
        help="initialiser une école et ses comptes dans ce paquet, puis quitter",
    )
    analyseur.add_argument("--commune", default="", help="commune de l'école créée")
    analyseur.add_argument(
        "--charger-referentiel",
        action="store_true",
        help="charger la trame pédagogique provisoire dans l'école existante, puis quitter",
    )
    analyseur.add_argument(
        "--verifier-distribution", action="store_true",
        help="contrôler les modules, modèles et ressources sans créer de paquet",
    )
    analyseur.add_argument("--essai", action="store_true",
        help="ouvrir l'école fictive dans un dossier distinct, sans toucher au paquet habituel")
    analyseur.add_argument("--apercu", type=Path, help="rouvrir une copie ZIP déjà vérifiée par Petits Pas")
    arguments = analyseur.parse_args()
    if arguments.apercu and (arguments.essai or arguments.creer_ecole or arguments.charger_referentiel
                            or arguments.copier_paquet or arguments.deplacer_paquet):
        analyseur.error("--apercu ne se combine pas avec un autre espace ou une opération sur les données")
    if arguments.essai and (arguments.creer_ecole or arguments.charger_referentiel
                           or arguments.copier_paquet or arguments.deplacer_paquet):
        analyseur.error("--essai ne se combine pas avec une opération sur les données")
    if arguments.commune and not arguments.creer_ecole:
        analyseur.error("--commune nécessite --creer-ecole")
    if arguments.creer_ecole and arguments.charger_referentiel:
        analyseur.error("--creer-ecole charge déjà le référentiel")
    destination_demande = arguments.copier_paquet or arguments.deplacer_paquet
    if arguments.copier_paquet and arguments.deplacer_paquet:
        analyseur.error("choisissez une seule option de copie")
    if destination_demande and (
        arguments.creer_ecole or arguments.charger_referentiel or arguments.commune
    ):
        analyseur.error("--copier-paquet ne se combine pas avec l'initialisation")
    try:
        paquet = choisir_paquet(arguments.paquet, defaut, arguments.essai)
        if arguments.apercu:
            sys.path.insert(0, str(projet))
            from suivi.apercu_local import verifier_dossier
            paquet = verifier_dossier(arguments.apercu, arguments.paquet, defaut.parent / "essai-fictif")
    except (ValueError, OSError) as erreur:
        raise SystemExit(str(erreur)) from erreur
    os.environ["CARNET_ESPACE_ESSAI"] = "oui" if arguments.essai else "non"
    os.environ["CARNET_ESPACE_APERCU"] = "oui" if arguments.apercu else "non"
    if paquet == projet:
        raise SystemExit(
            "Le paquet autonome doit être un répertoire distinct du projet."
        )

    if os.environ.get("DATABASE_URL") or os.environ.get("CARNET_S3_BUCKET"):
        raise SystemExit("Le mode local requiert SQLite et les médias sur disque.")
    if os.environ.get("CARNET_ENVIRONNEMENT_EPHEMERE") == "oui":
        raise SystemExit("Le mode local ne peut pas utiliser la démonstration jetable.")

    os.umask(0o077)
    if arguments.verifier_distribution:
        os.chdir(projet)
        sys.path.insert(0, str(projet))
        configurer_environnement(paquet, "verification-distribution")
        os.environ["CARNET_SQLITE_PATH"] = ":memory:"
        verifier_distribution(projet)
        return
    if destination_demande:
        destination = destination_demande.expanduser().resolve()
        if paquet == destination:
            analyseur.error("la source et la destination sont identiques")
        copier_paquet(paquet, destination)
        return
    if not paquet.exists():
        precedents = sorted(paquet.parent.glob(f".{paquet.name}-avant-restauration-*"))
        if precedents:
            raise DiagnosticDemarrage(
                "Une restauration a peut-être été interrompue. Le dossier de l’école est absent. "
                "Un paquet précédent est conservé à côté. Demandez de l’aide avant de le remplacer.",
                paquet,
            )
    if (
        paquet == defaut.resolve() and not (paquet / "carnet.sqlite3").exists()
        and ancien_paquet.is_dir()
    ):
        raise SystemExit(
            f"Un paquet existe déjà dans le dépôt : {ancien_paquet}\n"
            f"Copiez-le avec : python scripts/lancer-local.py --paquet "
            f"{ancien_paquet} --copier-paquet {paquet}"
        )
    if paquet.exists() and (paquet / "secret-key").exists() != (paquet / "carnet.sqlite3").exists():
        raise DiagnosticDemarrage(
            "Le paquet est incomplet. La base ou sa clé manque. Retrouvez une copie complète avant de réessayer.",
            paquet,
        )

    os.chdir(projet)
    sys.path.insert(0, str(projet))
    # Le verrou protège aussi la première écriture de la clé.
    try:
        paquet.parent.mkdir(parents=True, exist_ok=True)
        with verrouiller(paquet):
            if arguments.essai and not (paquet / "carnet.sqlite3").exists():
                installer_demonstration(projet, paquet)
            cle = bureau.initialiser_paquet(paquet, nom_base="carnet.sqlite3")
            configurer_environnement(paquet, cle)
            redemarrer = executer(paquet, projet, arguments)
    except PermissionError as cause:
        raise DiagnosticDemarrage("L’accès au dossier des données est refusé. Vérifiez vos droits d’accès.", paquet) from cause
    except OSError as cause:
        if cause.errno == errno.ENOSPC:
            raise DiagnosticDemarrage("Le disque des données est plein. Libérez de la place avant de relancer Petits Pas.", paquet) from cause
        raise DiagnosticDemarrage("Petits Pas n’a pas pu accéder aux fichiers nécessaires.", paquet) from cause
    if redemarrer:
        if getattr(sys, "frozen", False):
            os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
        else:
            os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]])


def installer_demonstration(projet, paquet, *, renouveler=False):
    import json
    from suivi.essai_local import installer_ecole_fictive

    archive = projet / "referentiel/demo/ecole-fictive.zip"
    if not archive.is_file():
        raise ValueError("L’école fictive manque. Depuis les sources, lancez scripts/construire-ecole-fictive.py.")
    version = json.loads(archive.with_suffix(".json").read_text(encoding="utf-8"))["version_jeu"]
    installer_ecole_fictive(archive, paquet, version=version, renouveler=renouveler)


def executer(paquet, projet, arguments):
    try:
        import django
        from django.core.management import call_command
        from django.core.wsgi import get_wsgi_application
    except ImportError as exc:
        raise SystemExit(
            f"Dépendance Python absente : {exc}. Vérifiez l'environnement du projet."
        ) from exc

    # Avec DEBUG désactivé, WhiteNoise lit les fichiers collectés au moment
    # de la construction de l'application WSGI. Collecter d'abord et isoler
    # cette sortie du staticfiles des autres profils du projet.
    django.setup()
    from suivi.paquet_local import (
        EspaceDisqueInsuffisant, SchemaPaquetIncompatible, verifier_espace_disque, verifier_migrations_paquet,
    )

    base = paquet / "carnet.sqlite3"
    try:
        verifier_migrations_paquet(base)
    except SchemaPaquetIncompatible as cause:
        raise DiagnosticDemarrage(
            "Cette école a été utilisée avec une version plus récente ou incompatible. "
            "Ouvrez-la avec une version compatible de Petits Pas.", paquet
        ) from cause

    migration = migration_necessaire(paquet)
    if migration:
        try:
            # La copie SQLite est le minimum avant de commencer la migration.
            verifier_espace_disque(paquet, base.stat().st_size, "préparer la copie avant la mise à jour")
        except EspaceDisqueInsuffisant as cause:
            raise DiagnosticDemarrage(str(cause), paquet) from cause

    call_command("collectstatic", interactive=False, verbosity=0)
    application = get_wsgi_application()
    if migration:
        with progression_migration():
            proteger_avant_migration(paquet)
            call_command("migrate", interactive=False, verbosity=0)
        print("Mise à jour de l'école terminée.")
        if os.name == "nt" and getattr(sys, "frozen", False):
            ctypes.windll.user32.MessageBoxW(
                None, "La mise à jour de l'école est terminée. Petits Pas va s'ouvrir.",
                "Petits Pas", 0x40,
            )
    else:
        call_command("migrate", interactive=False, verbosity=0)
    referentiel = projet / "referentiel" / "trame-cycle1.yaml"
    if arguments.creer_ecole:
        from suivi.models import Ecole

        if Ecole.objects.exists():
            raise SystemExit("Ce paquet contient déjà une école.")
        call_command("creer_ecole", arguments.creer_ecole, commune=arguments.commune)
        call_command("charger_referentiel", str(referentiel))
        from suivi.services.reprise_referentiels import preparer_nouvelle_ecole
        preparer_nouvelle_ecole(Ecole.objects.get())
        return
    if arguments.charger_referentiel:
        call_command("charger_referentiel", str(referentiel))
        return

    try:
        import webview
    except ImportError as exc:
        raise SystemExit(
            f"PyWebView est absent : {exc}. Installez requirements-local.txt."
        ) from exc
    from suivi.paquet_local import annuler_preparation, appliquer_restauration, restauration_en_attente

    requetes = RLock()
    redemarrage_demande = Event()
    renouvellement_demande = Event()
    fenetre = None

    class CommandesFenetre:
        def appliquer_et_redemarrer(self):
            # L'API JS n'a accès à cette commande qu'après confirmation Django.
            if restauration_en_attente() is None or fenetre is None:
                return False
            redemarrage_demande.set()
            fenetre.destroy()
            return True

        def changer_espace(self, espace):
            if espace not in {"essai", "habituel"} or fenetre is None or restauration_en_attente() is not None:
                return False
            with requetes:
                # Les chemins ne viennent jamais de l'écran ; seul le drapeau change.
                sys.argv[:] = arguments_espace(sys.argv, espace)
                redemarrage_demande.set()
                fenetre.destroy()
                return True

        def renouveler_essai(self):
            if not arguments.essai or fenetre is None:
                return False
            with requetes:
                if restauration_en_attente() is not None or redemarrage_demande.is_set():
                    return False
                renouvellement_demande.set()
                redemarrage_demande.set()
                fenetre.destroy()
            return True

        def ouvrir_apercu(self):
            from suivi import apercu_local
            with requetes:
                if fenetre is None or restauration_en_attente() is not None or not apercu_local.ouverture_demandee():
                    return False
                copie = apercu_local.detacher()
                sys.argv[:] = arguments_espace(sys.argv, "apercu", copie.etape)
                redemarrage_demande.set()
                fenetre.destroy()
                return True

        def reprendre_apercu(self):
            from suivi import apercu_local
            with requetes:
                if fenetre is None or restauration_en_attente() is not None or apercu_local.preparation() is not None:
                    return False
                dossier = apercu_local.derniere_copie(paquet.parent, arguments.paquet,
                    paquet_par_defaut().parent / "essai-fictif")
                if dossier is None:
                    return False
                sys.argv[:] = arguments_espace(sys.argv, "apercu", dossier)
                redemarrage_demande.set()
                fenetre.destroy()
                return True

    commandes = CommandesFenetre()

    serveur = bureau.ServeurBureau(application, verrou=requetes,
        ecritures_bloquees=lambda: restauration_en_attente() is not None,
        message_blocage="Restauration prête : appliquez et redémarrez Petits Pas.\n")
    serveur.__enter__()
    try:
        try:
            serveur.verifier_css("static/suivi/carnet.css")
        except Exception as exc:
            raise SystemExit(f"Échec du chargement du CSS local : {exc}") from exc
        # Ne pas placer l'objet fenêtre sur js_api : PyWebView parcourt les
        # attributs publics de cet objet et récursait dans fenetre.native.
        # Indice seulement : un composant absent n'interdit pas toujours la fenêtre, qui reste tentée.
        if sys.platform != "linux":
            moteur.signaler_moteur("Petits Pas", notifier=notifier_systeme())
        fenetre = bureau.creer_fenetre(
            "Petits Pas — ZIP à vérifier" if arguments.apercu else ("Petits Pas — espace d’essai" if arguments.essai else "Petits Pas"), serveur.url,
            commandes=commandes,
        )
        webview.start()
    finally:
        serveur.fermer()
        etape = restauration_en_attente()
        if etape is not None:
            with requetes:
                from django.db import connections

                connections.close_all()
                ancien = appliquer_restauration(paquet, etape)
                print(f"Restauration appliquée. Paquet précédent conservé : {ancien}")
        else:
            annuler_preparation()
        from suivi import apercu_local
        apercu_local.annuler()
        if renouvellement_demande.is_set():
            from django.db import connections

            connections.close_all()
            try:
                installer_demonstration(projet, paquet, renouveler=True)
            except (ValueError, OSError, BadZipFile) as cause:
                notifier_systeme()(f"Renouvellement de la démonstration impossible : {cause}")
    return redemarrage_demande.is_set()


def afficher_erreur_windows(message):
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, message, "Petits Pas", 0x10)


def notifier_systeme():
    """Message pour l'utilisateur, selon le système : boîte Windows, alerte macOS, sinon sortie d'erreur."""
    if os.name == "nt":
        return afficher_erreur_windows
    if sys.platform == "darwin":
        return notification.notifier_macos("Petits Pas")
    return lambda message: print(message, file=sys.stderr)


def environnement_outils_bureau():
    environnement = os.environ.copy()
    if sys.platform == "linux" and getattr(sys, "frozen", False):
        original = environnement.get("LD_LIBRARY_PATH_ORIG")
        if original is None:
            environnement.pop("LD_LIBRARY_PATH", None)
        else:
            environnement["LD_LIBRARY_PATH"] = original
    return environnement


def ouvrir_dossier_diagnostic(dossier):
    if os.name == "nt":
        os.startfile(dossier)
    else:
        commande = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.run([commande, str(dossier)], check=True, env=environnement_outils_bureau())


def afficher_diagnostic(message, dossier):
    chemin = dossier
    while not chemin.is_dir() and chemin != chemin.parent:
        chemin = chemin.parent
    message = f"{message}\n\nDossier des données :\n{dossier}"
    try:
        if os.name == "nt":
            # Ctrl+C copie le contenu d’une boîte de dialogue Windows standard.
            texte = message + "\n\nCtrl+C pour copier ce diagnostic. Ouvrir le dossier ?"
            if ctypes.windll.user32.MessageBoxW(None, texte, "Petits Pas", 0x134) == 6:
                ouvrir_dossier_diagnostic(chemin)
            return
        if sys.platform == "darwin":
            litteral = notification.litteral_applescript
            script = (
                f"set diagnostic to {litteral(message)}\n"
                'set choix to button returned of (display alert "Petits Pas" message diagnostic '
                'as critical buttons {"Fermer", "Copier le diagnostic", "Ouvrir le dossier"} default button "Fermer")\n'
                'if choix is "Copier le diagnostic" then set the clipboard to diagnostic\n'
                'return choix'
            )
            resultat = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=True)
            if resultat.stdout.strip() == "Ouvrir le dossier":
                ouvrir_dossier_diagnostic(chemin)
            return
        if shutil.which("zenity") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            resultat = subprocess.run(
                ["zenity", "--text-info", "--title=Petits Pas", "--width=600", "--height=315",
                 "--ok-label=Fermer", "--extra-button=Ouvrir le dossier"],
                input=message, capture_output=True, text=True, env=environnement_outils_bureau(),
            )
            if resultat.stdout.strip() == "Ouvrir le dossier":
                ouvrir_dossier_diagnostic(chemin)
            if resultat.returncode in (0, 1):
                return
    except (OSError, subprocess.SubprocessError):
        pass
    print(f"{message}\n\nOuvrir le dossier : {shlex.join(['xdg-open', str(chemin)])}"
          if sys.platform == "linux" else message, file=sys.__stderr__)


def demarrer_avec_diagnostic():
    paquet = paquet_par_defaut()
    journal = paquet.parent / "logs" / "dernier-demarrage.log"
    erreur = None

    def lancer():
        nonlocal erreur
        try:
            return main()
        except DiagnosticDemarrage as cause:
            erreur = cause
            raise
        except SystemExit as cause:
            if isinstance(cause.code, str) and cause.code.startswith("Ce paquet est déjà ouvert : "):
                dossier = Path(cause.code.removeprefix("Ce paquet est déjà ouvert : "))
                erreur = DiagnosticDemarrage("Ce paquet est déjà ouvert. Revenez à la fenêtre de Petits Pas.", dossier)
            raise

    def signaler(message):
        if erreur is not None:
            afficher_diagnostic(f"{erreur}\n\nJournal de démarrage :\n{journal}", erreur.paquet)
        else:
            afficher_diagnostic(message, paquet)

    verifier = "--verifier-distribution" in sys.argv
    try:
        return bureau.demarrer_avec_journal(lancer, journal, application="Petits Pas",
            notifier=signaler, interactif=not verifier)
    except SystemExit:
        if verifier:
            try:
                print(journal.read_text(encoding="utf-8"), file=sys.stderr, end="")
            except OSError:
                pass
        raise


if __name__ == "__main__":
    try:
        import faulthandler

        faulthandler.enable()  # Trace Python d'un plantage natif (SIGBUS, SIGSEGV) ; sans effet sans sortie d'erreur.
    except Exception:
        pass
    if getattr(sys, "frozen", False):
        demarrer_avec_diagnostic()
    else:
        main()
