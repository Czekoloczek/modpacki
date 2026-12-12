# Paczka Świąteczna – auto-updating mirror

An auto-updating mirror of the *Paczka Świąteczna* Minecraft modpack (Minecraft 1.21.1, NeoForge)
for [unsup](https://git.sleeping.town/exa/unsup). The pack is served from `docs/` through GitHub
Pages at `https://modpack.czekoloczek.me/paczka-swiateczna/pack.toml`.

- **Players:** [dla-graczy.md](dla-graczy.md) (in Polish). It covers the Prism Launcher zip with
  auto-updates and the plain `.mrpack` from [Releases](https://github.com/Czekoloczek/modpacki/releases/latest).
- **Pack authors:** a new version is a release with the exported `.mrpack`, see
  [NOWA-WERSJA.md](NOWA-WERSJA.md) (in Polish).

## How it works

1. A published release with the authors' `.mrpack` starts `.github/workflows/paczka.yml`.
2. `oczysc-mrpack.py` removes the authors' personal files listed in `pomijane.txt`: voice chat
   microphone and volumes, stats, minimap settings, JEI history and similar.
3. `mrpack2packwiz.py` converts the cleaned pack to [packwiz](https://packwiz.infra.link/) in
   `docs/paczka-swiateczna/`. Mods from Modrinth are downloaded from Modrinth's CDN and checked by
   hash, and the rest of the files come from this site. `instancja.py` builds the zips in
   `docs/pobierz/`.
4. The workflow commits `docs/`, waits until Pages serves the new version, attaches the cleaned
   `.mrpack` to the release and deletes the authors' original `.mrpack` from it.

unsup checks `pack.toml` before each game start and downloads only what changed. Files that a
player changed are not overwritten without asking, and files that are not part of the pack
(worlds, `options.txt`, extra mods) are never touched.

## Files

| file | purpose |
|---|---|
| `JAK-TO-DZIALA.md` | how packwiz, unsup and the build fit together (in Polish) |
| `zbuduj.sh` | `.mrpack` → cleaned copy → `docs/` |
| `zbuduj-z-wydania.sh` | the same, with the `.mrpack` downloaded from a release |
| `oczysc-mrpack.py`, `pomijane.txt` | removes personal files from the `.mrpack` |
| `mrpack2packwiz.py` | `.mrpack` → packwiz (packwiz has no `.mrpack` import) |
| `dodaj-mod.py`, `dodatki/` | a mod from Modrinth added on top of the authors' pack |
| `instancja.py` | Prism instance zip and zip for other launchers |
| `ikona.png` | launcher icon (PNG, square), added to the cleaned `.mrpack` and the Prism zip |
| `sprawdz.py` | checks: index, changes between versions, git, the live site |
| `opublikuj.sh` | local publishing: commit, push, wait for Pages |
| `test-lokalny.sh` | test install through unsup without Minecraft |
| `pobierz-unsup.py`, `unsup/` | unsup jar checked against the author's signature |

## Building locally

Needs Python 3.11 or newer, [packwiz](https://github.com/packwiz/packwiz) at commit `170b22d`
(the same as in CI, so the result is identical) and `gh` for releases.

```bash
./zbuduj.sh "Paczka Swiateczna 1.0.2.mrpack"
./zbuduj-z-wydania.sh 1.0.2
./opublikuj.sh "short note"
./test-lokalny.sh
```

## Contributing

Pack authors with write access publish new versions through releases. If a personal file of yours
ended up in the pack, add its path to `pomijane.txt` and rebuild (Actions → Zbuduj paczkę → Run
workflow).

## Licenses and thanks

Thanks to the authors of Paczka Świąteczna and of all the mods in it. Mods and their configs belong
to their authors. unsup is by [exa](https://git.sleeping.town/exa/unsup) (LGPL-3.0), packwiz by
the [packwiz](https://github.com/packwiz/packwiz) contributors.
