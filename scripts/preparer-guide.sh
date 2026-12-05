#!/bin/sh
# Construit séparément le guide portable de ce commit.
set -eu
cd "$(dirname "$0")/.."
command -v hugo >/dev/null || {
    echo 'Hugo Extended est nécessaire pour préparer le guide.' >&2
    exit 1
}
destination="$(pwd)/dist/guide-petits-pas"
test -f site/static/captures/guide/classes/catalogues.png || {
    echo 'Préparez les captures avec scripts/generer-captures-site.sh.' >&2
    exit 1
}
if [ ! -d site/theme-communs/hugo/pas ]; then
    git submodule update --init site/theme-communs
fi
sh scripts/preparer-site.sh
temporaire=$(mktemp -d)
trap 'rm -rf "$temporaire"' EXIT
HUGO_RELATIVEURLS=true hugo --source site --baseURL / \
    --destination "$temporaire" --minify --panicOnWarning
test -s "$temporaire/guide/index.html"
test -s "$temporaire/guide-conditions.json"
printf '%s\n' "${CI_COMMIT_SHA:-$(git rev-parse HEAD)}" > "$temporaire/commit-guide.txt"
mkdir -p "$(dirname "$destination")"
rm -rf "$destination"
mv "$temporaire" "$destination"
