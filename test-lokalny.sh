#!/usr/bin/env bash
# Próbna instalacja paczki przez prawdziwy unsup (bez Minecrafta i bez okna).
#   ./test-lokalny.sh          – z lokalnego docs/ (file://)
#   ./test-lokalny.sh online   – ze strony (adres.txt)
# Rozpakowuje instancję Prism do katalogu tymczasowego i uruchamia w niej unsup
# w trybie standalone. Potem porównuje każdy plik z mrpackiem i uruchamia unsup
# drugi raz (ma nic nie zmienić). Mody pobiera z Modrinth (~430 MiB).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACK="$DIR/docs/paczka-swiateczna"
if [ "${1:-}" = online ]; then
    URL="$(head -n1 "$DIR/adres.txt")"
else
    URL="file://$(python3 -I -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$PACK/pack.toml")"
fi
TMP="$(mktemp -d "$DIR/test.XXXXXX")"   # na dysku, nie w /tmp (tmpfs)
PRISM="$(python3 -I "$DIR/instancja.py" --pack "$PACK/pack.toml" --url "$URL" \
    --unsup-dir "$DIR/unsup" --out "$TMP/dist" | head -n1)"
mkdir "$TMP/inst"
(cd "$TMP/inst" && unzip -q "$PRISM")
sed -i 's/^version=1$/version=1\nno_gui=true/' "$TMP/inst/minecraft/unsup.ini"
grep -q '^force_env=client$' "$TMP/inst/minecraft/unsup.ini"

cd "$TMP/inst/minecraft"
echo "== źródło: $URL"
echo "== pierwsze uruchomienie (log: $TMP/unsup-1.log)"
timeout 900 nice -n 19 java -Xmx1g -jar "$DIR/unsup/unsup.jar" > "$TMP/unsup-1.log" 2>&1 \
    || { tail -n 30 "$TMP/unsup-1.log"; echo "NIEUDANE: unsup zakończył się błędem"; exit 1; }
python3 -I "$DIR/sprawdz.py" instalacja "$DIR/pack.oczekiwane.json" "$TMP/inst/minecraft" \
    || { echo "NIEUDANE: pliki nie zgadzają się z mrpackiem"; exit 1; }
echo "== drugie uruchomienie (log: $TMP/unsup-2.log)"
timeout 300 nice -n 19 java -Xmx1g -jar "$DIR/unsup/unsup.jar" > "$TMP/unsup-2.log" 2>&1 || true
if grep -q "up-to-date" "$TMP/unsup-2.log"; then
    echo "OK: instalacja zgodna z mrpackiem, drugie uruchomienie nic nie zmieniło"
    rm -rf "$TMP"
else
    tail -n 30 "$TMP/unsup-2.log"; echo "NIEUDANE: drugie uruchomienie coś zmieniało (katalog: $TMP)"; exit 1
fi
