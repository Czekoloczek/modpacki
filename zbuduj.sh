#!/usr/bin/env bash
# Buduje paczkę packwiz i paczki startowe dla graczy z pliku .mrpack od kolegów.
#   ./zbuduj.sh "Paczka Swiateczna 1.0.2.mrpack"
# Wynik (w docs/, czyli na stronie po opublikuj.sh):
#   docs/paczka-swiateczna/  – paczka: pack.toml, index.toml, metapliki, configi
#   docs/pobierz/            – zip instancji Prism + zip dla innych launcherów
# Najpierw robi obok kopię mrpacka „(bez ustawien)” bez plików z pomijane.txt (osobiste ustawienia
# kolegów) i dopiero z niej buduje paczkę – ta kopia to poprawiony mrpack do rozdania.
# Mody spoza mrpacka z dodatki/ (dodaj-mod.py) trafiają do każdej wersji, chyba że koledzy już je mają.
# Poprzednia wersja zostaje w pack.poprzedni/ – skrypt pokazuje, co się zmieniło.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACK="$DIR/docs/paczka-swiateczna"

[ $# -eq 1 ] || { echo "użycie: $0 PLIK.mrpack" >&2; exit 2; }
MRPACK="$(realpath "$1")"
case "$MRPACK" in
    *" (bez ustawien).mrpack") echo "podaj oryginalny mrpack od kolegów, nie kopię „(bez ustawien)”" >&2; exit 2;;
esac
CZYSTY="${MRPACK%.mrpack} (bez ustawien).mrpack"

# Paczkę mogą też wydawać inni przez wydania na GitHubie (NOWA-WERSJA.md), więc najpierw
# sprawdzam, czy lokalne repo nie jest za GitHubem – inaczej push w opublikuj.sh by nie przeszedł.
if git -C "$DIR" rev-parse -q --verify '@{u}' >/dev/null 2>&1; then
    git -C "$DIR" fetch -q
    if [ "$(git -C "$DIR" rev-list --count 'HEAD..@{u}')" -gt 0 ]; then
        echo "na GitHubie jest nowsza wersja repo – najpierw: git -C \"$DIR\" pull" >&2
        exit 1
    fi
fi
UNSUP="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$DIR/unsup/diy.y2k.unsup.json")"

# Ikona instancji w launcherach (ikona.png): trafia do mrpacka „(bez ustawien)” i do zipa dla Prisma.
IKONA=()
[ -f "$DIR/ikona.png" ] && IKONA=(--ikona "$DIR/ikona.png")

NOWY="$DIR/pack.nowy"
rm -rf "$NOWY" "$NOWY.oczekiwane.json"
python3 -I "$DIR/oczysc-mrpack.py" "$MRPACK" "$CZYSTY" --lista "$DIR/pomijane.txt" "${IKONA[@]}"
python3 -I "$DIR/mrpack2packwiz.py" "$CZYSTY" "$NOWY" --unsup "$UNSUP" --dodatki "$DIR/dodatki"
(cd "$NOWY" && packwiz refresh >/dev/null)
python3 -I "$DIR/sprawdz.py" indeks "$NOWY"

if [ -d "$PACK" ]; then
    echo "--- zmiany względem poprzedniej wersji:"
    python3 -I "$DIR/sprawdz.py" roznice "$PACK" "$NOWY" | tail -n 40
    rm -rf "$DIR/pack.poprzedni"
    mv "$PACK" "$DIR/pack.poprzedni"
fi
mv "$NOWY" "$PACK"
mv "$NOWY.oczekiwane.json" "$DIR/pack.oczekiwane.json"

python3 -I "$DIR/instancja.py" --pack "$PACK/pack.toml" --url "$(head -n1 "$DIR/adres.txt")" \
    --unsup-dir "$DIR/unsup" --out "$DIR/docs/pobierz" "${IKONA[@]}" >/dev/null
echo "poprawiony mrpack: $CZYSTY"
echo "gotowe – teraz: $DIR/opublikuj.sh"
