#!/usr/bin/env python3
"""Zamienia paczkę Modrinth (.mrpack) na paczkę w formacie packwiz.

    python3 -I mrpack2packwiz.py PACZKA.mrpack KATALOG [--unsup WERSJA] [--dodatki KATALOG_DODATKÓW]

- pliki z modrinth.index.json -> metapliki *.pw.toml (pobierane z CDN Modrinth,
  z hashem sha512 z mrpacka; strona klient/serwer z pola env),
- overrides/ i client-overrides/ -> zwykłe pliki paczki (serwowane razem z nią),
- dodatki (metapliki modów spoza mrpacka, robi je dodaj-mod.py) -> kopiowane do paczki,
  chyba że ten sam mod jest już w mrpacku (wtedy wygrywa wersja kolegów),
- pack.toml, pusty index.toml, unsup.toml i .packwizignore.

Potem w KATALOGU trzeba uruchomić `packwiz refresh` (robi to zbuduj.sh).
KATALOG musi nie istnieć albo być pusty.
"""
import argparse
import hashlib
import json
import posixpath
import re
import sys
import tomllib
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

LOADERS = {"neoforge": "neoforge", "forge": "forge",
           "fabric-loader": "fabric", "quilt-loader": "quilt"}
MR_URL = re.compile(r"^https://cdn\.modrinth\.com/data/([A-Za-z0-9]{8})/versions/([A-Za-z0-9]{8})/[^/]+$")
# pliki, których override nie może nadpisać (należą do paczki/aktualizatora)
RESERVED = {"pack.toml", "index.toml", "unsup.toml", "unsup.sig", "unsup.ini", ".packwizignore",
            ".nojekyll", "CNAME"}
GIT_FILES = {".gitignore", ".gitattributes", ".gitmodules"}
MAX_UNPACKED = 4 * 1024**3


def warn(msg):
    print("uwaga:", msg, file=sys.stderr)


def tq(s):
    """Napis TOML w cudzysłowie."""
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o < 0x20 or o == 0x7F:
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def safe_rel(p):
    """Ścieżka względna, która nie wychodzi poza katalog; None, gdy podejrzana."""
    p = p.replace("\\", "/")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
        return None
    parts = p.split("/")
    if any(x in ("", ".", "..") for x in parts):
        return None
    return posixpath.join(*parts)


def side_of(env):
    """(side, optional) z pola env mrpacka; side None = plik nie trafia nigdzie."""
    if not env:
        return "both", False
    c = env.get("client", "required")
    s = env.get("server", "required")
    if c == "unsupported" and s == "unsupported":
        return None, False
    if c == "unsupported":
        return "server", s == "optional"
    if s == "unsupported":
        return "client", c == "optional"
    return "both", c == "optional"


def slugify(name):
    stem = re.sub(r"\.(jar|zip)$", "", name.lower())
    stem = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return stem or "plik"


def rdzen(nazwa):
    """Nazwa pliku moda bez wersji: DimensionAccessManager-1.21.1-4.0.2.jar -> dimensionaccessmanager."""
    n = re.sub(r"\.(jar|zip)$", "", nazwa.lower())
    return re.split(r"[-_+ ]v?\d", n, maxsplit=1)[0]


def project_info(ids):
    """Nazwy i slugi projektów z API Modrinth (tylko do ładnych nazw plików)."""
    info = {}
    ids = sorted(ids)
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        url = ("https://api.modrinth.com/v2/projects?ids="
               + urllib.parse.quote(json.dumps(chunk, separators=(",", ":"))))
        req = urllib.request.Request(url, headers={"User-Agent": "mrpack2packwiz/1.0 (private modpack tool)"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                for p in json.load(r):
                    info[p["id"]] = p
        except Exception as e:  # nazwy nie są konieczne do działania paczki
            warn(f"nie pobrałem nazw projektów z Modrinth ({e}); nazwy wezmę z plików")
            return {}
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mrpack", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--unsup", default=None, help="wersja unsup wpisywana do [versions] w pack.toml")
    ap.add_argument("--dodatki", type=Path, default=None,
                    help="katalog z metaplikami modów spoza mrpacka (dodatki/, robi je dodaj-mod.py)")
    a = ap.parse_args()

    out = a.out
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} nie jest pusty")

    z = zipfile.ZipFile(a.mrpack)
    if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
        sys.exit("mrpack po rozpakowaniu ma ponad 4 GiB – przerywam")
    idx = json.loads(z.read("modrinth.index.json"))
    if idx.get("game") != "minecraft" or idx.get("formatVersion") != 1:
        sys.exit("to nie jest mrpack dla Minecrafta w formacie 1")
    deps = dict(idx.get("dependencies", {}))
    mc = deps.pop("minecraft", None)
    loaders = {LOADERS[k]: v for k, v in deps.items() if k in LOADERS}
    if not mc or len(loaders) != 1:
        sys.exit(f"nieobsługiwane zależności: {idx.get('dependencies')}")
    for k in deps:
        if k not in LOADERS:
            warn(f"pomijam nieznaną zależność {k}={deps[k]}")

    # --- overrides: zwykłe pliki paczki ---
    raw = {}
    names = [i for i in z.infolist() if not i.is_dir()]
    for prefix in ("overrides/", "client-overrides/"):  # client-overrides wygrywają
        for info in names:
            if not info.filename.startswith(prefix):
                continue
            rel = safe_rel(info.filename[len(prefix):])
            if rel is None:
                warn(f"pomijam podejrzaną ścieżkę {info.filename!r}")
                continue
            if rel in RESERVED or rel.endswith(".pw.toml"):
                warn(f"pomijam {info.filename} (nazwa zarezerwowana dla paczki)")
                continue
            if posixpath.basename(rel) in GIT_FILES:
                # packwiz i tak ich nie indeksuje, a w repo gita zmieniłyby, co trafia na serwer
                warn(f"pomijam {info.filename} (plik gita)")
                continue
            if prefix == "client-overrides/":
                warn(f"{rel}: client-overrides trafia też na serwer (packwiz nie ma strony dla zwykłych plików)")
            raw[rel] = info
    skipped_server = sum(1 for i in names if i.filename.startswith("server-overrides/"))
    if skipped_server:
        warn(f"pomijam {skipped_server} plików z server-overrides/")

    # --- pliki z indeksu: metapliki ---
    files = idx.get("files", [])
    mr_ids = set()
    for f in files:
        m = MR_URL.match(f["downloads"][0]) if f.get("downloads") else None
        if m:
            mr_ids.add(m.group(1))
    info = project_info(mr_ids)

    metas = {}
    targets = set()
    for f in files:
        rel = safe_rel(f["path"])
        if rel is None:
            warn(f"pomijam podejrzaną ścieżkę {f['path']!r}")
            continue
        side, optional = side_of(f.get("env"))
        if side is None:
            warn(f"pomijam {rel} (env: ani klient, ani serwer)")
            continue
        if rel in raw:
            warn(f"{rel} jest też w overrides – zostaje wersja z overrides (jak w Modrinth)")
            continue
        if not f.get("downloads"):
            sys.exit(f"{rel}: brak adresu pobierania")
        if "sha512" not in f.get("hashes", {}):
            sys.exit(f"{rel}: brak sha512 w mrpacku")
        url = f["downloads"][0]
        d, fname = posixpath.split(rel)
        m = MR_URL.match(url)
        proj = info.get(m.group(1)) if m else None
        base = slugify(proj["slug"]) if proj else slugify(fname)
        key = posixpath.join(d, base + ".pw.toml")
        n = 2
        while key in metas:
            key = posixpath.join(d, f"{base}-{n}.pw.toml")
            n += 1
        lines = [
            f"name = {tq(proj['title'] if proj else fname)}",
            f"filename = {tq(fname)}",
            f"side = {tq(side)}",
            "",
            "[download]",
            f"url = {tq(url)}",
            'hash-format = "sha512"',
            f"hash = {tq(f['hashes']['sha512'])}",
        ]
        if optional:
            lines += ["", "[option]", "optional = true", "default = true"]
        if m:
            lines += ["", "[update]", "[update.modrinth]",
                      f"mod-id = {tq(m.group(1))}", f"version = {tq(m.group(2))}"]
        metas[key] = "\n".join(lines) + "\n"
        targets.add(rel)

    # --- dodatki: mody spoza mrpacka; ten sam mod w mrpacku (projekt, plik albo nazwa bez wersji) wygrywa ---
    dodatkowe = {}
    if a.dodatki and a.dodatki.is_dir():
        projekty = {m.group(1) for f in files for m in [MR_URL.match((f.get("downloads") or [""])[0])] if m}
        rdzenie = {(posixpath.dirname(t), rdzen(posixpath.basename(t))) for t in list(raw) + list(targets)}
        for p in sorted(a.dodatki.rglob("*.pw.toml")):
            rel = safe_rel(p.relative_to(a.dodatki).as_posix())
            tekst = p.read_text(encoding="utf-8")
            meta = tomllib.loads(tekst)
            cel = posixpath.join(posixpath.dirname(rel), meta["filename"])
            mod_id = meta.get("update", {}).get("modrinth", {}).get("mod-id")
            if (mod_id in projekty or cel in raw or cel in targets
                    or (posixpath.dirname(cel), rdzen(meta["filename"])) in rdzenie):
                warn(f"dodatek {meta['name']} jest już w mrpacku – pomijam go (usuń dodatki/{rel})")
                continue
            if rel in metas:
                sys.exit(f"dodatek {rel}: metaplik o tej nazwie jest już w paczce")
            if meta["download"]["hash-format"] != "sha512":
                sys.exit(f"dodatek {rel}: oczekuję hash-format sha512")
            metas[rel] = tekst
            targets.add(cel)
            if meta.get("side", "both") in ("client", "both"):
                dodatkowe[cel] = "sha512:" + meta["download"]["hash"]
            print(f"dodatek: {meta['name']} ({meta['filename']})")

    # Windows nie odróżnia wielkości liter – dwa takie pliki by się nadpisały
    seen = {}
    for t in list(raw) + list(targets):
        low = t.lower()
        if low in seen and seen[low] != t:
            warn(f"{t} i {seen[low]} różnią się tylko wielkością liter (problem na Windowsie)")
        seen[low] = t

    # --- zapis ---
    out.mkdir(parents=True, exist_ok=True)
    for rel, zi in raw.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(z.read(zi))
    for rel, text in metas.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    versions = {"minecraft": mc, **loaders}
    if a.unsup:
        versions["unsup"] = a.unsup
    pack = [f"name = {tq(idx.get('name') or a.mrpack.stem)}"]
    if idx.get("summary"):
        pack.append(f"description = {tq(idx['summary'])}")
    pack += [
        f"version = {tq(idx.get('versionId') or '0')}",
        'pack-format = "packwiz:1.1.0"',
        "",
        "[index]",
        'file = "index.toml"',
        'hash-format = "sha256"',
        'hash = ""',
        "",
        "[versions]",
    ] + [f"{k} = {tq(v)}" for k, v in versions.items()]
    (out / "pack.toml").write_text("\n".join(pack) + "\n", encoding="utf-8")
    (out / "index.toml").write_text('hash-format = "sha256"\n', encoding="utf-8")
    # unsup czyta unsup.toml, gdy w [versions] jest "unsup"; nie synchronizujemy go do graczy
    (out / "unsup.toml").write_text("# rozszerzenia unsup (flavor groups itp.) – na razie brak\n", encoding="utf-8")
    (out / ".packwizignore").write_text(
        "# serwowane, ale nie kopiowane do graczy\n/unsup.toml\n/unsup.sig\n/.nojekyll\n/CNAME\n",
        encoding="utf-8")

    # manifest kontrolny: co gracz-klient powinien mieć po instalacji (ścieżka -> sha256)
    expect = {}
    for rel, zi in raw.items():
        expect[rel] = hashlib.sha256(z.read(zi)).hexdigest()
    for f in files:
        rel = safe_rel(f["path"])
        side, _ = side_of(f.get("env"))
        if rel and side in ("client", "both") and rel not in raw:
            expect[rel] = "sha512:" + f["hashes"]["sha512"]
    expect.update(dodatkowe)
    exp_path = out.parent / (out.name + ".oczekiwane.json")
    exp_path.write_text(json.dumps(expect, indent=1, sort_keys=True), encoding="utf-8")

    print(f"{idx.get('name')} {idx.get('versionId')}: MC {mc}, {', '.join(f'{k} {v}' for k, v in loaders.items())}")
    print(f"metaplików: {len(metas)}, zwykłych plików: {len(raw)}, plików klienta do sprawdzenia: {len(expect)}")


if __name__ == "__main__":
    main()
