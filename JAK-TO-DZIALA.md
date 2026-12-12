# Jak działają auto-aktualizacje paczki (packwiz + unsup)

W skrócie: na stronie leży spis wszystkich plików paczki z sumami kontrolnymi. Przy każdym
uruchomieniu gry mały program **unsup** porównuje ten spis z folderem gracza i dociąga tylko
różnice. Spis buduje się sam na GitHubie, gdy autor wrzuci nowy `.mrpack` jako wydanie.

Trzy elementy:

- **packwiz:** format paczki, czyli spis plików z sumami kontrolnymi.
- **unsup:** aktualizator, który startuje razem z grą i doprowadza folder gracza do zgodności ze spisem.
- **GitHub:** repo z wydaniami, Actions, które budują spis z `.mrpack`, i Pages, które wystawiają go pod stałym adresem.

## 1. Co leży na stronie (format packwiz)

Paczka ma adres https://modpack.czekoloczek.me/paczka-swiateczna/pack.toml. W środku są:

- **`pack.toml`:** nazwa i wersja paczki, wersje Minecrafta i NeoForge oraz suma kontrolna pliku `index.toml`.
- **`index.toml`:** lista wszystkich plików paczki, każdy z sumą sha256.
- **`mods/*.pw.toml`:** zamiast pliku `.jar` „wizytówka” moda: nazwa pliku, link do pobrania,
  suma sha512 i strona (`client`, `server` albo `both`). Na przykład:

  ```toml
  name = "Exposure: Polaroid"
  filename = "exposure_polaroid-neoforge-1.21.1-1.1.6.jar"
  side = "both"

  [download]
  url = "https://cdn.modrinth.com/data/WEWiqYkW/versions/WfVyzdJL/exposure_polaroid-neoforge-1.21.1-1.1.6.jar"
  hash-format = "sha512"
  hash = "3bd93c62…"
  ```

- **Wszystko inne:** configi, shadery, resourcepacki i mody, których nie ma na Modrinth, leżą na stronie jako zwykłe pliki.

W wersji 1.0.1 jest 198 modów pobieranych z Modrinth i 27 modów spoza Modrinth (np. FTB,
NeoTinkers) leżących na stronie. Pełna instalacja to około 430 MB, z czego ze strony
pochodzi tylko około 73 MB. Resztę gracz pobiera prosto z serwerów Modrinth.

## 2. Co się dzieje przy uruchomieniu gry (unsup)

1. Prism uruchamia Javę z dodatkiem unsup (komponent „unsup” w instancji). unsup działa,
   zanim wystartuje Minecraft.
2. unsup czyta `unsup.ini` z folderu instancji. Jest tam adres `pack.toml` i ustawienia.
3. Pobiera `pack.toml`, który ma kilkaset bajtów. Jeśli suma `index.toml` jest taka sama jak
   przy ostatniej aktualizacji, nie robi nic i gra startuje bez żadnego okienka.
4. Jeśli suma jest inna, pobiera `index.toml` i porównuje go z plikiem `.unsup-state.json`.
   W tym pliku unsup zapisuje, co zainstalował poprzednim razem i z jakimi sumami. Nowe i
   zmienione pliki pobiera, a pliki usunięte z paczki kasuje.
5. Każdy pobrany plik sprawdza sumą kontrolną. Jeśli suma się nie zgadza, przerywa i niczego nie podmienia.
6. Zmiany składa najpierw w `.unsup-tmp`, a potem podmienia wszystko naraz. Folder nigdy nie
   zostaje zaktualizowany w połowie.
7. Jeśli nowa wersja zmienia wersję NeoForge albo Minecrafta, unsup zmienia ją w Prismie i
   prosi o ponowne uruchomienie gry.

## 3. Co z plikami gracza

unsup wie, co sam zainstalował, więc rozróżnia trzy przypadki:

- **Pliki spoza paczki** (światy, `options.txt`, zrzuty ekranu, mody dodane przez gracza):
  unsup ich nie rusza, bo nigdy ich nie instalował.
- **Plik z paczki zmieniony przez gracza** (np. config), który nowa wersja też zmienia: okienko pyta.
  **Nie** zostawia wersję gracza. **Tak** bierze wersję z paczki, a wersja gracza zostaje obok jako `.orig`.
- **Plik usunięty z paczki:** jeśli gracz go nie zmieniał, znika bez pytania. Jeśli zmieniał, okienko pyta.

Okienko pokazuje się tylko przy uruchomieniu z launchera. Uruchomiony ręcznie
(`java -jar unsup.jar`) unsup nie pokazuje okienek i na każde pytanie odpowiada „Tak”, czyli
nadpisuje zmiany gracza.

## 4. Skąd się bierze nowa wersja (GitHub)

1. Autor eksportuje paczkę do `.mrpack` i dodaje ją do nowego wydania na GitHubie
   (instrukcja krok po kroku jest w [NOWA-WERSJA.md](NOWA-WERSJA.md)).
2. Wydanie uruchamia w Actions workflow „Zbuduj paczkę”, który:
   - pobiera `.mrpack` z wydania;
   - wycina z niego prywatne pliki autora wymienione w [pomijane.txt](pomijane.txt)
     (mikrofon, głośności, minimapa, statystyki);
   - zamienia mody z Modrinth na wizytówki `.pw.toml`, a resztę kopiuje jako zwykłe pliki;
   - zapisuje wynik w folderze `docs/` i robi commit.
3. GitHub Pages wystawia `docs/` pod adresem modpack.czekoloczek.me. Od tej chwili każdy
   gracz dostaje nową wersję przy następnym uruchomieniu gry.
4. Do wydania dochodzi `.mrpack` bez prywatnych plików, a oryginał autora z wydania znika.

Autorzy dalej składają paczkę w swoim launcherze i eksportują `.mrpack`. Packwiza nie muszą znać.
Da się też pracować na packwizie bezpośrednio (program `packwiz`, np. `packwiz modrinth add`).
Wtedy repo samo jest paczką, a każdą zmianę widać jako osobny commit.

## 5. Przy większej skali

- **Bezpieczeństwo.** Mod to program. Kto może wydać nową wersję, ten może uruchomić dowolny
  kod na komputerze każdego gracza przy jego następnym uruchomieniu gry. Prawo zapisu w repo
  dawajcie tylko zaufanym osobom i każda z nich powinna mieć włączone 2FA na GitHubie. unsup
  umie sprawdzać podpis paczki (signify), ale jego autor pisze, że to wciąż funkcja eksperymentalna.
- **Licencje modów.** 27 modów spoza Modrinth leży na publicznej stronie, czyli je
  rozpowszechniamy, a część licencji na to nie pozwala. unsup potrafi pobierać mody prosto z
  CurseForge (wizytówka w trybie `metadata:curseforge`), ale nasz konwerter jeszcze tego nie
  robi. Przed większą skalą trzeba to dorobić albo sprawdzić licencje tych modów.
- **Transfer.** GitHub Pages ma miękki limit 100 GB miesięcznie i 1 GB na stronę. Pełna
  instalacja ciągnie ze strony około 73 MB, czyli w limicie mieści się około 1300 pełnych
  instalacji miesięcznie. Aktualizacje pobierają tylko różnice, a mody z Modrinth w ogóle nie liczą się do limitu.
- **Serwer.** unsup umie też aktualizować serwer. Każdy mod ma w wizytówce pole `side`, więc
  serwer pomija mody tylko dla klienta, a gracze mody tylko dla serwera. Serwer potrzebuje
  własnego `unsup.ini` z `force_env=server`.
- **Mody do wyboru.** unsup ma „flavors”: przy pierwszym uruchomieniu gracz wybiera wariant,
  np. z shaderami albo bez. Ustawia się to w `unsup.toml` paczki (u nas jest pusty).
- **Więcej paczek.** Każda paczka może mieć własny folder w `docs/` i własny adres. Skrypty
  w repo są dziś napisane pod jedną paczkę i trzeba by je uogólnić.
- **Inne launchery.** W Prismie unsup instaluje się sam razem z instancją. W innych launcherach
  trzeba ręcznie dopisać `-javaagent:unsup.jar` w argumentach Javy, więc działa to tylko tam,
  gdzie launcher ma takie pole.

## Źródła

- unsup: https://git.sleeping.town/exa/unsup (licencja LGPL-3.0)
- packwiz: https://packwiz.infra.link/
