#!/usr/bin/env python3
"""Buduje paczki startowe dla graczy z pack.toml i adresu, pod którym leży paczka.

    python3 -I instancja.py --pack pack/pack.toml --url https://…/pack.toml \
        --unsup-dir unsup/ --out dist/ [--ikona ikona.png]

- <out>/<katalog paczki>-prism.zip – instancja Prism Launchera: Minecraft + loader
  + komponent unsup i minecraft/unsup.ini; po imporcie i starcie unsup pobiera paczkę,
- <out>/<katalog paczki>-inne-launchery.zip – unsup.jar + unsup.ini + instrukcja.
- --ikona: obrazek PNG zapisany w zipie Prisma jako <katalog paczki>.png, z iconKey o tej nazwie.
"""
import argparse
import json
import tomllib
import zipfile
from pathlib import Path

LOADER_UID = {
    "neoforge": ("net.neoforged", "NeoForge"),
    "forge": ("net.minecraftforge", "Forge"),
    "fabric": ("net.fabricmc.fabric-loader", "Fabric Loader"),
    "quilt": ("org.quiltmc.quilt-loader", "Quilt Loader"),
}


def unsup_ini(url, name):
    return f"""; unsup – aktualizator paczki „{name}”. Nie zmieniaj, chyba że wiesz po co.
version=1
preset=minecraft
source_format=packwiz
source={url}
; aktualizacje bez pytania; pyta tylko, gdy zmieniłeś plik, który paczka też zmienia
behavior=semi
enforce_secure_hashes=true
; to instancja gracza – mody tylko-klienckie zawsze, bez zgadywania po klasach gry
force_env=client

[branding]
modpack_name={name}
"""


INNE = """Paczka „{name}” z automatycznymi aktualizacjami – launcher inny niż Prism

1. Zainstaluj w launcherze Minecraft {mc} z {loader} {loader_ver}
   (albo zaimportuj zwykły plik .mrpack paczki).
2. Do folderu gry tej instancji (tam, gdzie są mods/ i config/) wrzuć
   unsup.jar i unsup.ini z tego archiwum.
3. W ustawieniach instancji, w argumentach Javy (JVM), dopisz:
       -javaagent:unsup.jar
   Jeśli launcher nie znajdzie pliku, podaj pełną ścieżkę do unsup.jar.
   Modrinth App nie pozwala na -javaagent. Tam w „Argumenty Javy”
   (Java i pamięć) wpisz zamiast tego:
       -agentlib:instrument=unsup.jar
   Nie używaj do tego zmiennych środowiskowych (JDK_JAVA_OPTIONS,
   JAVA_TOOL_OPTIONS): dziedziczą je inne procesy Javy uruchamiane przez
   mody, np. Crash Assistant, i unsup działa wtedy w nich drugi raz.
4. Uruchom grę. Przed startem pojawi się okienko unsup, które pobierze
   i potem przy każdym uruchomieniu będzie aktualizować paczkę.

Zmiany wersji Minecrafta albo {loader} trzeba tu przestawić ręcznie
(w Prismie unsup robi to sam).

unsup: licencja LGPL-3.0, źródła: https://git.sleeping.town/exa/unsup
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, required=True)
    ap.add_argument("--url", required=True, help="pełny adres pack.toml")
    ap.add_argument("--unsup-dir", type=Path, required=True, help="katalog z unsup.jar i diy.y2k.unsup.json")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ram", type=int, default=6144, help="maks. pamięć w MiB w instancji Prism")
    ap.add_argument("--ikona", type=Path, help="obrazek PNG na ikonę instancji w Prismie")
    a = ap.parse_args()
    slug = a.pack.resolve().parent.name  # np. paczka-swiateczna – jak w adresie paczki
    ikona = a.ikona.read_bytes() if a.ikona else None
    if ikona is not None and not ikona.startswith(b"\x89PNG\r\n\x1a\n"):
        raise SystemExit(f"{a.ikona} to nie plik PNG")

    pack = tomllib.loads(a.pack.read_text(encoding="utf-8"))
    name = pack["name"]
    vers = pack["versions"]
    mc = vers["minecraft"]
    loaders = [k for k in vers if k in LOADER_UID]
    if len(loaders) != 1:
        raise SystemExit(f"oczekiwałem jednego loadera w [versions], jest: {loaders}")
    loader = loaders[0]
    uid, lname = LOADER_UID[loader]

    patch = json.loads((a.unsup_dir / "diy.y2k.unsup.json").read_text(encoding="utf-8"))
    if "unsup" in vers and patch["version"] != vers["unsup"]:
        raise SystemExit(f"komponent unsup {patch['version']} ≠ unsup {vers['unsup']} w pack.toml")

    mmc_pack = {
        "components": [
            {"cachedName": "Minecraft", "cachedVersion": mc, "important": True,
             "uid": "net.minecraft", "version": mc},
            {"cachedName": lname, "cachedRequires": [{"equals": mc, "uid": "net.minecraft"}],
             "cachedVersion": vers[loader], "uid": uid, "version": vers[loader]},
            # komponent z patches/ (jak po „Importuj komponenty”) – bez pola version
            {"cachedName": patch["name"], "cachedVersion": patch["version"], "uid": patch["uid"]},
        ],
        "formatVersion": 1,
    }
    instance_cfg = "\n".join([
        "[General]",
        "ConfigVersion=1.3",
        "InstanceType=OneSix",
        f"name={name}",
        # Prism przy imporcie szuka obok instance.cfg obrazka o nazwie z iconKey i kopiuje go do
        # swoich ikon. Własna nazwa, bo przy „default” podmieniłby domyślną ikonę wszystkich instancji.
        f"iconKey={slug if ikona is not None else 'default'}",
        "OverrideMemory=true",
        "MinMemAlloc=1024",
        f"MaxMemAlloc={a.ram}",
        "",
    ])
    ini = unsup_ini(a.url, name)

    def add(z, arcname, data):
        zi = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
        zi.external_attr = 0o644 << 16  # bez tego unzip tworzy pliki 0600
        # bez kompresji: deflate z zlib-ng (lokalnie) i z zlib (GitHub Actions) daje inne bajty,
        # a zipy leżą w repo, więc każde budowanie na innej maszynie robiłoby pusty commit
        zi.compress_type = zipfile.ZIP_STORED
        z.writestr(zi, data)

    a.out.mkdir(parents=True, exist_ok=True)
    prism = a.out / f"{slug}-prism.zip"
    with zipfile.ZipFile(prism, "w") as z:
        add(z, "instance.cfg", instance_cfg)
        if ikona is not None:
            add(z, f"{slug}.png", ikona)
        add(z, "mmc-pack.json", json.dumps(mmc_pack, indent=4, ensure_ascii=False) + "\n")
        add(z, f"patches/{patch['uid']}.json", json.dumps(patch, indent=4) + "\n")
        add(z, "minecraft/unsup.ini", ini)

    inne = a.out / f"{slug}-inne-launchery.zip"
    with zipfile.ZipFile(inne, "w") as z:
        add(z, "unsup.jar", (a.unsup_dir / "unsup.jar").read_bytes())
        add(z, "unsup.ini", ini)
        add(z, "PRZECZYTAJ.txt", INNE.format(name=name, mc=mc, loader=lname, loader_ver=vers[loader]))

    print(f"{prism}\n{inne}")


if __name__ == "__main__":
    main()
