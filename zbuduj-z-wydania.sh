#!/usr/bin/env bash
# Buduje paczkę z pliku .mrpack dołączonego do wydania (Releases) w repo na GitHubie.
#   ./zbuduj-z-wydania.sh [TAG]
# Bez TAG bierze najnowsze wydanie. Robi to samo co zbuduj.sh, tylko mrpack pobiera z wydania
# do wydanie/. Tam zostaje też kopia „(bez ustawien)”, którą workflow dołącza potem do wydania.
# Tego skryptu używa workflow .github/workflows/paczka.yml. Lokalnie potrzebuje gh.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
W="$DIR/wydanie"
cd "$DIR"

TAG="${1:-}"
[ -n "$TAG" ] || TAG="$(gh release view --json tagName -q .tagName)"
echo "wydanie: $TAG"

rm -rf "$W"
mkdir -p "$W"
gh release download "$TAG" --pattern '*.mrpack' --dir "$W"
mapfile -d '' MRPACKI < <(find "$W" -maxdepth 1 -name '*.mrpack' ! -iname '*bez*ustawien*' -print0)
if [ "${#MRPACKI[@]}" -eq 0 ]; then
    # Workflow po budowaniu usuwa z wydania oryginał autorów (są w nim ich prywatne pliki), więc
    # przy ponownym budowaniu zostaje tylko kopia bez ustawień. Czyszczenie jej jeszcze raz
    # niczego nie psuje, a nowe wpisy z pomijane.txt i tak zadziałają.
    mapfile -d '' MRPACKI < <(find "$W" -maxdepth 1 -iname '*bez*ustawien*.mrpack' -print0)
    if [ "${#MRPACKI[@]}" -eq 1 ]; then
        echo "w wydaniu nie ma już oryginału – buduję z kopii bez ustawień"
        mv "${MRPACKI[0]}" "$W/z-wydania.mrpack"
        MRPACKI=("$W/z-wydania.mrpack")
    fi
fi
if [ "${#MRPACKI[@]}" -ne 1 ]; then
    echo "w wydaniu $TAG musi być dokładnie jeden plik .mrpack od autorów paczki (jest ${#MRPACKI[@]})" >&2
    exit 1
fi
# Stara kopia „bez ustawien” z poprzedniego budowania tego wydania nie jest potrzebna.
find "$W" -maxdepth 1 -iname '*bez*ustawien*' -delete

WERSJA="$(python3 -I -c 'import json, sys, zipfile; print(json.loads(zipfile.ZipFile(sys.argv[1]).read("modrinth.index.json"))["versionId"])' "${MRPACKI[0]}")"
if [ "$WERSJA" != "$TAG" ]; then
    echo "uwaga: wersja w mrpacku to $WERSJA, a tag wydania to $TAG" >&2
fi

"$DIR/zbuduj.sh" "${MRPACKI[0]}"
