#!/usr/bin/env bash
# Publikuje docs/ na GitHub Pages (publiczne repo Czekoloczek/modpacki, strona z folderu docs/)
# i czeka, aż strona poda nową paczkę.
#   ./opublikuj.sh ["krótki opis zmiany"]
# Opis trafia do opisu commita (przydaje się, gdy wersja kolegów się nie zmieniła).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPIS="${1:-}"
PACK="$DIR/docs/paczka-swiateczna"
cd "$DIR"
python3 -I sprawdz.py indeks "$PACK" >/dev/null
git add -A
git add --force docs   # pliki paczki muszą trafić do repo, nawet gdyby złapał je jakiś .gitignore
python3 -I sprawdz.py git "$PACK"
if git diff --cached --quiet; then
    echo "brak zmian do opublikowania"
else
    WERSJA="$(python3 -I -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["version"])' "$PACK/pack.toml")"
    git commit -q -m "Paczka Swiateczna $WERSJA${OPIS:+: $OPIS}"
    git push -q
fi
echo "czekam, aż GitHub Pages poda tę wersję (zwykle 1–2 min)…"
python3 -I sprawdz.py online "$PACK" "$(head -n1 adres.txt)" --czekaj 600
echo "opublikowane – gracze dostaną zmiany przy następnym uruchomieniu gry"
