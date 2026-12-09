# GrovePi+ monitor teploty a vlhkosti

[English](README.md) · [Čeština](README.cs.md)

Aplikace pro Raspberry Pi průběžně měří teplotu a relativní vlhkost, zobrazuje je na LCD a ukládá naměřené hodnoty do SQLite.

Projekt slouží také k praktickému procvičování architektury aplikací v Pythonu, integrace hardwaru, ukládání dat do databáze a automatického testování.

## Hardware a technologie

- Raspberry Pi 3 s rozšiřující deskou GrovePi+.
- Grove DHT11 na digitálním portu D7 a Grove RGB LCD.

### Cílové nasazení na Raspberry Pi

[60minutový soak test](docs/soak-test-2026-12-03.cs.md) proběhl na Raspbianu 10 Buster s Pythonem 3.7.3, SQLite 3.27.2 a ovladači `grovepi` a `grove_rgb_lcd` z distribuce `grovepi` 1.4.1. Python 3.7.3 zůstává cílovou verzí kvůli kompatibilitě se stávajícím nasazením na Raspberry Pi.

Bezpečnostní podpora Pythonu 3.7 ze strany projektu Python skončila 27. června 2023. Dlouhodobá podpora Debianu Buster, na němž je Raspbian 10 založen, skončila 30. června 2024. Popsané nasazení tak běží ve starším prostředí s omezenou dostupností bezpečnostních aktualizací. [Stav podpory Pythonu](https://devguide.python.org/versions/#unsupported-versions) · [Podpora Debianu Buster](https://www.debian.org/News/2024/20240615)

### Vývoj na Windows

Vývoj probíhá ve VS Code na Windows 11. Kompletní sada automatických testů se simulovaným hardwarem a dočasnými databázemi SQLite prošla na Pythonu 3.14.0 s pytestem 8.4.2. Tento běh ověřuje chování ve vývojovém prostředí. Kompatibilita s Pythonem 3.7.3 vyžaduje samostatné ověření.

## Co aplikace umí

- Při startu připraví databázi, doplní číselníky a zaregistruje senzory z konfigurace. Měřicí cyklus spustí podle příznaku `enabled` senzoru `DHT_01`.
- Čte teplotu a vlhkost. Po každém cyklu standardně čeká 5 sekund.
- Zobrazí a uloží i částečné měření. Chybějící hodnotu zobrazí jako `--` a do databáze zapíše jen dostupné hodnoty. Čas měření ukládá v UTC.
- Zapisuje výsledky a chyby do `grove_monitor.log`. Když čtení selže, pokusí se zobrazit `Sensor error` a přeskočí zápis. Při selhání zápisu ponechá výsledek na LCD a pokračuje dalším cyklem.
- Platná měření ukládá nezávisle na chybách displeje.

## Architektura

Aplikace odděluje čtení senzoru a výstup na LCD od měřicí smyčky a ukládání do SQLite. Odpovědnosti komponent, průběh inicializace a měření i databázový model popisuje [dokumentace architektury](docs/architecture.cs.md).

## Spuštění na Raspberry Pi

1. Zapojte DHT11 do portu D7 na GrovePi+ a připojte Grove RGB LCD.
2. Ověřte, že jsou v cílovém prostředí dostupné moduly `grovepi` a `grove_rgb_lcd`.
3. V `config.py` zkontrolujte nastavení `DHT_01` a `enabled=True`. Z kořene projektu spusťte:

   ```sh
   python3 main.py
   ```

Aplikaci ukončíte pomocí Ctrl+C. Pro samostatné ověření senzoru a displeje slouží skripty v `hardware_tests/`.

## Automatické testy

V prostředí s dostupným pytestem spusťte z kořene projektu:

```sh
python -m pytest
```

Testy v `tests/` používají simulovaný hardware a dočasné databáze SQLite. Pokrývají částečná měření, selhání displeje, rollback při přípravě databáze, registraci senzorů a zápisu měření i chyby při startu, které zabrání spuštění měření.

## Další rozvoj

- Ověřit dlouhodobý nepřetržitý provoz na Raspberry Pi 3 s Pythonem 3.7.3.
- Rozšířit měřicí cyklus na více nakonfigurovaných senzorů.
- Doplnit prohlížení a export historie měření.
- Přidat REST API pro přístup k naměřeným datům.

## Aktuální stav

Aplikace v současné verzi obsluhuje jeden senzor (`DHT_01`).

Aplikace úspěšně dokončila 60minutový test nepřetržitého provozu na Raspberry Pi. První odečet byl částečný a obsahoval podezřelou teplotu. [Výsledky 60minutového testu](docs/soak-test-2026-12-03.cs.md)

Delší nepřetržitý provoz ještě zbývá ověřit.
