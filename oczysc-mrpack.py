#!/usr/bin/env python3
"""Kopia mrpacka bez plików z listy (osobiste ustawienia i dane autorów paczki).

    python3 -I oczysc-mrpack.py WEJ.mrpack WYJ.mrpack --lista pomijane.txt [--ikona ikona.png]

- Lista: jeden wzorzec na wiersz, ścieżka w instancji
  (np. config/voicechat/voicechat-client.properties). `*` nie przechodzi przez `/`, `**`
  przechodzi, `#` zaczyna komentarz.
- Wzorce dotyczą plików w overrides/, client-overrides/ i server-overrides/.
- --ikona: obrazek PNG zapisany jako icon.png na początku mrpacka. Prism i Modrinth App ustawiają
  z niego ikonę instancji przy imporcie. Modrinth App bierze pierwszy icon.png w archiwum, więc
  ten idzie przed resztą, a icon.png autorów z głównego katalogu wypada.
- Reszta wpisów, także modrinth.index.json, przechodzi bez zmian, z tą samą datą i kompresją.
  Dzięki temu ten sam mrpack z tą samą listą daje na tej samej maszynie bajt w bajt ten sam
  plik. Na innej (np. w GitHub Actions) treść jest ta sama, ale inna biblioteka zlib inaczej
  kompresuje, więc sam plik się różni.
"""
import argparse
import json
import os
import re
import sys
import zipfile
from pathlib import Path

KATALOGI = ("overrides/", "client-overrides/", "server-overrides/")
IKONA = "icon.png"
PNG = b"\x89PNG\r\n\x1a\n"


def wzorzec(w: str) -> re.Pattern:
    out, i = [], 0
    while i < len(w):
        if w.startswith("**", i):
            out.append(".*")
            i += 2
        elif w[i] == "*":
            out.append("[^/]*")
            i += 1
        elif w[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(w[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def wczytaj_liste(plik: Path) -> list[tuple[str, re.Pattern]]:
    wynik = []
    for wiersz in plik.read_text(encoding="utf-8").splitlines():
        w = wiersz.split("#", 1)[0].strip()
        if w:
            wynik.append((w, wzorzec(w)))
    return wynik


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("wej", type=Path)
    ap.add_argument("wyj", type=Path)
    ap.add_argument("--lista", type=Path, required=True)
    ap.add_argument("--ikona", type=Path, help="obrazek PNG na ikonę instancji")
    a = ap.parse_args()
    if a.wej.resolve() == a.wyj.resolve():
        sys.exit("WEJ i WYJ to ten sam plik")
    ikona = None
    if a.ikona:
        ikona = a.ikona.read_bytes()
        if not ikona.startswith(PNG):
            sys.exit(f"{a.ikona} to nie plik PNG")

    lista = wczytaj_liste(a.lista)
    trafienia = {w: 0 for w, _ in lista}
    pominiete = []
    tmp = a.wyj.with_name(a.wyj.name + ".tmp")
    try:
        with zipfile.ZipFile(a.wej) as zin, zipfile.ZipFile(tmp, "w") as zout:
            idx = json.loads(zin.read("modrinth.index.json"))
            for f in idx.get("files", []):
                for w, r in lista:
                    if r.match(f["path"]):
                        print(f"uwaga: {f['path']} pobiera się z sieci (files w modrinth.index.json),"
                              f" wzorzec {w} go nie usunie", file=sys.stderr)
            if ikona is not None:
                zi = zipfile.ZipInfo(IKONA, date_time=(2026, 1, 1, 0, 0, 0))
                zi.external_attr = 0o644 << 16
                zi.compress_type = zipfile.ZIP_STORED  # PNG już jest skompresowany
                zout.writestr(zi, ikona)
            for info in zin.infolist():
                if ikona is not None and info.filename == IKONA:
                    continue
                kat = next((k for k in KATALOGI if info.filename.startswith(k)), None)
                if kat and not info.is_dir():
                    sciezka = info.filename[len(kat):]
                    pasujace = [w for w, r in lista if r.match(sciezka)]
                    if pasujace:
                        for w in pasujace:
                            trafienia[w] += 1
                        pominiete.append(info.filename)
                        continue
                zout.writestr(info, zin.read(info), compress_type=info.compress_type)
        os.replace(tmp, a.wyj)
    finally:
        tmp.unlink(missing_ok=True)

    for p in pominiete:
        print(f"- {p}")
    for w, n in trafienia.items():
        if n == 0:
            print(f"uwaga: wzorzec {w} z {a.lista.name} niczego nie pominął", file=sys.stderr)
    if ikona is not None:
        print(f"ikona: {a.ikona.name} jako {IKONA}")
    print(f"pominięte pliki: {len(pominiete)} → {a.wyj}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
