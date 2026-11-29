#!/usr/bin/env bash
# Régénérer les captures publiques sur une école fictive temporaire.
set -euo pipefail
cd "$(dirname -- "$0")/.."

python_captures=python3
if [[ $# == 1 && "$1" == --guix ]]; then
    navigateur=${PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH:-$(command -v chromium || command -v ungoogled-chromium || true)}
    moteur_js=$(command -v node || true)
    if [[ ! -x "$navigateur" || ! -x "$moteur_js" ]]; then
        echo 'Chargez le profil .envrc.guix pour utiliser Chromium et Node.js.' >&2
        exit 1
    fi
    export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="$navigateur" PLAYWRIGHT_NODEJS_PATH="$moteur_js"
    version_python=$(python3 -c 'import sys; print(sys.implementation.cache_tag)')
    version_playwright=$(<requirements-captures.txt)
    venv="${XDG_CACHE_HOME:-$HOME/.cache}/petits-pas/captures/$version_python/$version_playwright"
    python_captures="$venv/bin/python"
    if [[ ! -x "$python_captures" ]]; then
        python3 -m venv --system-site-packages --without-pip "$venv"
    fi
    if ! "$python_captures" -c 'import importlib.metadata as m, sys; assert m.version("playwright") == sys.argv[1]' "${version_playwright#playwright==}" 2>/dev/null; then
        python3 -m pip --python "$python_captures" install --requirement requirements-captures.txt
    fi
elif (( $# )); then
    echo "Usage : bash scripts/generer-captures-site.sh [--guix]" >&2
    exit 2
fi

"$python_captures" -c 'import playwright.sync_api' || {
    echo 'Installez Playwright Python et Chromium (voir site/README.md).' >&2
    exit 1
}

# Ne jamais lancer une recette avec la base ou les fournisseurs du profil actif.
while IFS= read -r variable; do
    case "$variable" in CARNET_*|DATABASE_URL|DJANGO_SETTINGS_MODULE) unset "$variable";; esac
done < <(compgen -e)

dossier_captures=$(mktemp -d)
serveur=
arreter_serveur() {
    if [[ -n "$serveur" ]]; then
        kill "$serveur" 2>/dev/null || true
        wait "$serveur" 2>/dev/null || true
        serveur=
    fi
}
nettoyer() {
    code=$?
    arreter_serveur
    if (( code != 0 )) && [[ -f "$dossier_captures/serveur.log" ]]; then
        tail -n 25 "$dossier_captures/serveur.log" >&2
    fi
    rm -rf -- "$dossier_captures"
}
trap nettoyer EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

export CARNET_SQLITE_PATH="$dossier_captures/carnet.sqlite3"
export CARNET_MEDIA_ROOT="$dossier_captures/media"
export CARNET_STATIC_ROOT="$dossier_captures/static"
export CARNET_ENVIRONNEMENT_EPHEMERE=oui CARNET_DEBUG=1
export CARNET_HOSTS=127.0.0.1,localhost CARNET_FORCER_HTTPS=non
export CARNET_EMAIL_DESACTIVE=oui CARNET_ANTIBRUTEFORCE=non
export CARNET_GRIST_PARTAGE_SERVEUR=oui
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')

python3 manage.py migrate --noinput
python3 manage.py preparer_demonstration

capturer() {
    CARNET_MODE_LOCAL="$1" python3 manage.py runserver "127.0.0.1:$port" --noreload \
        >>"$dossier_captures/serveur.log" 2>&1 &
    serveur=$!
    shift
    "$python_captures" scripts/capturer-demonstration.py --base-url "http://127.0.0.1:$port" \
        --output "$dossier_captures/images" "$@"
    arreter_serveur
}
capturer non
capturer oui --mode-local
python3 scripts/verifier-captures-demonstration.py --input "$dossier_captures/images"
mkdir -p site/static/captures
cp -R "$dossier_captures/images/." site/static/captures/
