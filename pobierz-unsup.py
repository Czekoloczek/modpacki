#!/usr/bin/env python3
"""Pobiera wydanie unsup z Forgejo autora i sprawdza podpis kluczem z unsup/release.pub.

    python3 -I pobierz-unsup.py 1.3.1

Podmienia unsup/unsup.jar i unsup/diy.y2k.unsup.json tylko wtedy, gdy podpis się zgadza.
Potem zbuduj.sh wpisze nową wersję do pack.toml, a instancje Prism same zaktualizują
komponent unsup przy następnym starcie.
"""
import base64
import json
import sys
import urllib.request
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

BASE = "https://git.sleeping.town/exa/unsup/releases/download"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pobierz-unsup/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    ver = sys.argv[1].lstrip("v")
    d = Path(__file__).resolve().parent / "unsup"
    jar = get(f"{BASE}/v{ver}/unsup-{ver}.jar")
    sig = base64.b64decode(get(f"{BASE}/v{ver}/unsup-{ver}.jar.sig").decode().splitlines()[1])
    patch = json.loads(get(f"{BASE}/v{ver}/diy.y2k.unsup.json"))
    pub = base64.b64decode((d / "release.pub").read_text().splitlines()[1])
    if pub[:2] != b"Ed" or sig[:2] != b"Ed" or pub[2:10] != sig[2:10]:
        sys.exit("podpis zrobiony innym kluczem niż unsup/release.pub – nie podmieniam")
    Ed25519PublicKey.from_public_bytes(pub[10:]).verify(sig[10:], jar)  # wyjątek = zły podpis
    if patch.get("uid") != "diy.y2k.unsup" or patch.get("version") != ver:
        sys.exit(f"nieoczekiwany komponent: {patch}")
    # Prism pobiera jar z repozytorium Mavena wskazanego w komponencie – musi być tym samym plikiem
    for agent in patch.get("+agents", []):
        group, artifact, v = agent["name"].split(":")
        url = f"{agent['url'].rstrip('/')}/{group.replace('.', '/')}/{artifact}/{v}/{artifact}-{v}.jar"
        if get(url) != jar:
            sys.exit(f"{url} różni się od podpisanego jara – nie podmieniam")
    (d / "unsup.jar").write_bytes(jar)
    (d / "diy.y2k.unsup.json").write_text(json.dumps(patch, indent="\t") + "\n", encoding="utf-8")
    print(f"unsup {ver}: podpis OK, zapisane w {d}")


if __name__ == "__main__":
    main()
