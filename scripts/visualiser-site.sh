#!/bin/sh
# Prévisualiser le site depuis un clone Petits Pas.
set -eu

cd "$(dirname -- "$0")/.."
if ! command -v hugo >/dev/null 2>&1; then
    echo "Hugo Extended est nécessaire. Chargez le profil Guix (.envrc.guix) ou consultez site/README.md." >&2
    exit 1
fi
if [ ! -d site/theme-communs/hugo/pas ]; then
    git submodule update --init site/theme-communs
fi
sh scripts/preparer-site.sh
exec hugo server --source site "$@"
