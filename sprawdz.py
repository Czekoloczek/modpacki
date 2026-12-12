#!/usr/bin/env python3
"""Kontrole paczki.

    sprawdz.py indeks KATALOG_PACZKI            – czy index.toml obejmuje wszystkie pliki
    sprawdz.py roznice STARY_KATALOG NOWY       – co zmieniło się między wersjami paczki
    sprawdz.py instalacja OCZEKIWANE.json GRA   – czy instalacja gracza zgadza się z mrpackiem
    sprawdz.py git KATALOG_PACZKI               – czy git śledzi każdy plik paczki
    sprawdz.py online KATALOG ADRES [--pelny] [--czekaj S]
                                                – czy strona serwuje tę paczkę (--pelny: każdy plik)
"""
import concurrent.futures
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request

# pliki, które packwiz pomija domyślnie, i pliki samej paczki
POMIJANE = {"pack.toml", "index.toml"}


def wczytaj_indeks(kat):
    with open(os.path.join(kat, "index.toml"), "rb") as f:
        idx = tomllib.load(f)
    return {f["file"]: f for f in idx.get("files", [])}


def pliki(kat):
    out = set()
    for r, ds, fs in os.walk(kat):
        ds[:] = [d for d in ds if d != ".git"]
        for f in fs:
            out.add(os.path.relpath(os.path.join(r, f), kat).replace(os.sep, "/"))
    return out


def indeks(kat):
    idx = wczytaj_indeks(kat)
    ign = [l.strip().lstrip("/") for l in open(os.path.join(kat, ".packwizignore"), encoding="utf-8")
           if l.strip() and not l.startswith("#")]
    ign += [".packwizignore"]
    na_dysku = {p for p in pliki(kat) if p not in POMIJANE and not any(fnmatch.fnmatch(p, g) for g in ign)}
    brak_w_indeksie = sorted(na_dysku - set(idx))
    brak_na_dysku = sorted(set(idx) - pliki(kat))
    for p in brak_w_indeksie:
        print("POZA INDEKSEM", p)
    for p in brak_na_dysku:
        print("BRAK PLIKU", p)
    meta = sum(1 for f in idx.values() if f.get("metafile"))
    print(f"indeks: {len(idx)} wpisów ({meta} metaplików, {len(idx) - meta} plików)")
    return 1 if (brak_w_indeksie or brak_na_dysku) else 0


def cel(kat, wpis):
    """Ścieżka u gracza: dla metapliku katalog + filename."""
    if not wpis.get("metafile"):
        return wpis["file"], wpis["hash"]
    with open(os.path.join(kat, wpis["file"]), "rb") as f:
        m = tomllib.load(f)
    return os.path.dirname(wpis["file"]) + "/" + m["filename"], m["download"]["hash"]


def roznice(stary, nowy):
    a = dict(cel(stary, w) for w in wczytaj_indeks(stary).values())
    b = dict(cel(nowy, w) for w in wczytaj_indeks(nowy).values())
    dodane = sorted(set(b) - set(a))
    usuniete = sorted(set(a) - set(b))
    zmienione = sorted(p for p in set(a) & set(b) if a[p] != b[p])
    for nazwa, lista in (("+", dodane), ("-", usuniete), ("~", zmienione)):
        for p in lista:
            print(nazwa, p)
    print(f"dodane {len(dodane)}, usunięte {len(usuniete)}, zmienione {len(zmienione)}")
    return 0


def instalacja(oczekiwane, gra):
    exp = json.load(open(oczekiwane, encoding="utf-8"))
    jest = pliki(gra)
    brak, zle = [], []
    for p, h in sorted(exp.items()):
        if p not in jest:
            brak.append(p)
            continue
        dane = open(os.path.join(gra, p), "rb").read()
        if h.startswith("sha512:"):
            ok = hashlib.sha512(dane).hexdigest() == h[7:]
        else:
            ok = hashlib.sha256(dane).hexdigest() == h
        if not ok:
            zle.append(p)
    # pliki unsup i launchera, których nie ma w mrpacku
    nadmiar = sorted(p for p in jest - set(exp)
                     if not (p == "unsup.ini" or p.startswith(("unsup", ".unsup", "logs/"))))
    for nazwa, lista in (("BRAK", brak), ("ZŁY HASH", zle), ("NADMIAR", nadmiar)):
        for p in lista[:30]:
            print(nazwa, p)
    print(f"oczekiwanych {len(exp)}: brak {len(brak)}, zły hash {len(zle)}, nadmiarowe {len(nadmiar)}")
    return 1 if (brak or zle or nadmiar) else 0


def git(kat):
    kat = os.path.abspath(kat)
    wynik = subprocess.run(["git", "-C", kat, "ls-files", "-z", "--full-name", "."],
                           check=True, capture_output=True)
    gora = subprocess.run(["git", "-C", kat, "rev-parse", "--show-toplevel"],
                          check=True, capture_output=True, text=True).stdout.strip()
    sledzone = {os.path.relpath(os.path.join(gora, p), kat).replace(os.sep, "/")
                for p in wynik.stdout.decode().split("\0") if p}
    potrzebne = set(wczytaj_indeks(kat)) | {"pack.toml", "index.toml", "unsup.toml"}
    brak = sorted(potrzebne - sledzone)
    for p in brak:
        print("NIE W GICIE", p)
    # git z core.autocrlf zamienia CRLF na LF – wtedy hash z index.toml nie zgadza się ze stroną
    eol = subprocess.run(["git", "-C", kat, "ls-files", "--eol", "-z", "."],
                         check=True, capture_output=True).stdout.decode().split("\0")
    zmienione = []
    for wpis in filter(None, eol):
        info, sciezka = wpis.split("\t", 1)
        i, w = info.split()[:2]
        if i[2:] != w[2:]:  # i/lf w/crlf = w repo trafiło co innego niż na dysku
            zmienione.append(sciezka)
            print("GIT ZMIENI KOŃCE LINII", sciezka, info)
    print(f"git: {len(potrzebne) - len(brak)}/{len(potrzebne)} plików paczki śledzonych, "
          f"konwersji końców linii: {len(zmienione)}")
    return 1 if (brak or zmienione) else 0


def pobierz(url, limit=200 * 1024**2):
    req = urllib.request.Request(url, headers={"User-Agent": "sprawdz-paczke/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        dane = r.read(limit + 1)
    if len(dane) > limit:
        raise ValueError("za duży plik")
    return dane


def online(kat, adres, *opcje):
    pelny = "--pelny" in opcje
    czekaj = int(opcje[opcje.index("--czekaj") + 1]) if "--czekaj" in opcje else 0
    baza = adres.rsplit("/", 1)[0] + "/"
    lokalny = open(os.path.join(kat, "pack.toml"), "rb").read()
    koniec = time.monotonic() + czekaj
    while True:
        try:
            zdalny = pobierz(f"{adres}?t={time.time_ns()}")
        except (urllib.error.URLError, OSError, ValueError) as e:
            zdalny = f"błąd: {e}".encode()
        if zdalny == lokalny:
            print("pack.toml na stronie = lokalny")
            break
        if time.monotonic() >= koniec:
            print("pack.toml na stronie jest inny niż lokalny:", zdalny[:200].decode(errors="replace"))
            return 1
        time.sleep(15)
    if not pelny:
        return 0

    idx = wczytaj_indeks(kat)

    def sprawdz_plik(sciezka):
        url = baza + urllib.parse.quote(sciezka)
        try:
            dane = pobierz(url)
        except Exception as e:
            return sciezka, f"błąd pobierania: {e}"
        if hashlib.sha256(dane).hexdigest() != idx[sciezka]["hash"]:
            return sciezka, "zły hash"
        return sciezka, None

    zle = []
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for sciezka, blad in ex.map(sprawdz_plik, sorted(idx)):
            if blad:
                zle.append(sciezka)
                print("ZLE", sciezka, blad)
    print(f"online: {len(idx) - len(zle)}/{len(idx)} plików z indeksu zgodnych")
    return 1 if zle else 0


if __name__ == "__main__":
    cmd = {"indeks": indeks, "roznice": roznice, "instalacja": instalacja, "git": git, "online": online}
    if len(sys.argv) < 3 or sys.argv[1] not in cmd:
        sys.exit(__doc__)
    sys.exit(cmd[sys.argv[1]](*sys.argv[2:]))
