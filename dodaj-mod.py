#!/usr/bin/env python3
"""Dodaje do lustra mod spoza mrpacka kolegów jako metaplik packwiz w dodatki/ (z Modrinth).

    python3 -I dodaj-mod.py PROJEKT [WERSJA] [--side both|client|server]

PROJEKT to slug albo id projektu na Modrinth (z adresu modrinth.com/mod/SLUG).
Bez WERSJI bierze najnowszą wersję pod Minecrafta i loader paczki (z pack.toml).
WERSJA to version_number albo id wersji z Modrinth. --side domyślnie both.
zbuduj.sh dokłada dodatki do każdej wersji paczki, ale pomija te, które koledzy
mają już w mrpacku. Usunięcie dodatku: skasuj jego plik z dodatki/mods/ i przebuduj.
"""
import argparse
import json
import sys
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

DIR = Path(__file__).resolve().parent
PACK = DIR / "docs/paczka-swiateczna/pack.toml"
API = "https://api.modrinth.com/v2"
UA = {"User-Agent": "mrpack2packwiz/1.0 (private modpack tool)"}
LOADERY = ("neoforge", "forge", "fabric", "quilt")


def api(sciezka):
    with urllib.request.urlopen(urllib.request.Request(API + sciezka, headers=UA), timeout=30) as r:
        return json.load(r)


def toml(s):
    """Napis TOML (napis JSON jest też poprawnym napisem TOML)."""
    return json.dumps(s, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projekt")
    ap.add_argument("wersja", nargs="?")
    ap.add_argument("--side", choices=("both", "client", "server"), default="both")
    a = ap.parse_args()

    wersje = tomllib.loads(PACK.read_text(encoding="utf-8"))["versions"]
    mc = wersje["minecraft"]
    loader = next(l for l in LOADERY if l in wersje)
    proj = api("/project/" + urllib.parse.quote(a.projekt, safe=""))
    q = urllib.parse.urlencode({"loaders": json.dumps([loader]), "game_versions": json.dumps([mc])})
    lista = api(f"/project/{proj['id']}/version?{q}")  # od najnowszej
    if a.wersja:
        lista = [v for v in lista if a.wersja in (v["version_number"], v["id"])]
    if not lista:
        sys.exit(f"{proj['title']}: nie ma wersji {a.wersja or ''} dla Minecrafta {mc} z {loader}")
    v = lista[0]
    f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
    tekst = "\n".join([
        f"name = {toml(proj['title'])}",
        f"filename = {toml(f['filename'])}",
        f"side = {toml(a.side)}",
        "",
        "[download]",
        f"url = {toml(f['url'])}",
        'hash-format = "sha512"',
        f"hash = {toml(f['hashes']['sha512'])}",
        "",
        "[update]",
        "[update.modrinth]",
        f"mod-id = {toml(proj['id'])}",
        f"version = {toml(v['id'])}",
    ]) + "\n"
    cel = DIR / "dodatki/mods" / f"{proj['slug']}.pw.toml"
    cel.parent.mkdir(parents=True, exist_ok=True)
    cel.write_text(tekst, encoding="utf-8")
    print(f"{cel.relative_to(DIR)}: {proj['title']} {v['version_number']} ({f['filename']}, side {a.side})")
    for d in v.get("dependencies", []):
        if d.get("dependency_type") == "required":
            print(f"  wymaga projektu {d.get('project_id')} – dodaj go też, jeśli nie ma go w paczce")
    print("teraz zbuduj.sh z ostatnim mrpackiem kolegów, potem opublikuj.sh")


if __name__ == "__main__":
    main()
