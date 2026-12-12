# Nowa wersja Paczki Świątecznej (dla autorów paczki)

Na początek przyjmij zaproszenie do repo (mail albo dzwonek na GitHubie → **Accept invitation**).
Potem każdą nową wersję wydajesz z przeglądarki, bez instalowania czegokolwiek.

## Wydanie nowej wersji

1. Wyeksportuj paczkę z launchera do pliku `.mrpack`, tak jak zawsze.
2. Otwórz https://github.com/Czekoloczek/modpacki/releases/new
3. **Choose a tag** → wpisz numer wersji, np. `1.0.2` → **Create new tag**.
   Tag powinien być taki sam jak wersja wpisana przy eksporcie.
4. Tytuł dowolny, np. `Paczka Swiateczna 1.0.2`. W opisie możesz wypisać zmiany.
5. Przeciągnij plik `.mrpack` w pole **Attach binaries** i poczekaj, aż się wgra.
6. **Publish release**.

Potem w zakładce **Actions** ruszy „Zbuduj paczkę” (ok. 2–3 min). Zielony znaczek oznacza,
że wszystko poszło:
- **Gracze z auto-aktualizacją** dostaną nową wersję przy następnym uruchomieniu gry.
- **Do wydania dochodzi plik `Paczka-Swiateczna-1.0.2-bez-ustawien.mrpack`.** To Twój mrpack bez prywatnych
  plików (mikrofon i głośności z Voice Chatu, minimapa, statystyki itd.). Ten plik dawaj
  ludziom zamiast własnego eksportu.
- **Twój oryginalny plik znika z wydania.** Są w nim Twoje prywatne pliki, a repo jest
  publiczne. Przez minutę, zanim budowanie się skończy, da się go jednak pobrać.

## Gdy coś pójdzie nie tak

Czerwony krzyżyk w Actions: kliknij ten bieg, opis błędu jest w kroku oznaczonym na czerwono.

- **„musi być dokładnie jeden plik .mrpack”:** do wydania nie trafił plik albo trafiły dwa.
  Popraw wydanie (**Edit**) i uruchom budowanie jeszcze raz (niżej).

**Ponowne budowanie:** **Actions** → po lewej **Zbuduj paczkę** → **Run workflow** → w polu
wpisz tag (puste = najnowsze wydanie) → **Run workflow**.

## Prywatne pliki w paczce

Lista plików, które są wycinane z mrpacka, jest w `pomijane.txt`. Jeśli w paczce siedzi
jeszcze jakiś Twój prywatny plik, dopisz go tam: otwórz plik na GitHubie, kliknij ołówek,
dopisz ścieżkę (np. `config/jakis-mod-client.toml`) i kliknij **Commit changes**. Potem
uruchom ponowne budowanie.

## Czego nie ruszać

- **Folder `docs/`:** to zbudowana paczka na stronie. Każde budowanie nadpisze tam ręczne zmiany.
- **Reszta repo:** skrypty budowania (opis w README.md).
