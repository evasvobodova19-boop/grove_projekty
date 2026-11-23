# GrovePi+ monitor teploty a vlhkosti

[English](README.md) · [Čeština](README.cs.md)

Aplikace pro Raspberry Pi průběžně měří teplotu a relativní vlhkost, zobrazuje je na LCD a ukládá naměřené hodnoty do SQLite.

Projekt slouží také k praktickému procvičování architektury aplikací v Pythonu, integrace hardwaru, ukládání dat do databáze a automatického testování.

## Hardware a technologie

- Raspberry Pi 3 s rozšiřující deskou GrovePi+.
- Grove DHT11 na digitálním portu D7 a Grove RGB LCD.
- Cílové prostředí Python 3.7.3, ovladače `grovepi` a `grove_rgb_lcd`, databáze SQLite a testy v pytestu.

## Co aplikace umí

- Při startu připraví databázi, doplní číselníky a zaregistruje senzory z konfigurace. Měřicí cyklus spustí podle příznaku `enabled` senzoru `DHT_01`.
- Čte teplotu a vlhkost. Po každém cyklu standardně čeká 5 sekund.
- Zobrazí a uloží i částečné měření. Chybějící hodnotu zobrazí jako `--` a do databáze zapíše jen dostupné hodnoty. Čas měření ukládá v UTC.
- Zapisuje výsledky a chyby do `grove_monitor.log`. Když čtení selže, pokusí se zobrazit `Sensor error` a přeskočí zápis. Při selhání zápisu ponechá výsledek na LCD a pokračuje dalším cyklem.
- Platná měření ukládá nezávisle na chybách displeje.

## Architektura

| Modul | Odpovědnost |
| --- | --- |
| `main.py`, `config.py` | Nastavení portu, typu senzoru a intervalu, inicializace komponent a ukončení přes Ctrl+C. |
| `sensor_reader.py`, `measurement_models.py` | Rozhraní `SensorReader`, čtení a kontrola hodnot DHT11, datový model `SensorReading`. |
| `display.py` | Inicializace LCD a formátování naměřených hodnot a chybového stavu. |
| `measurement_runner.py` | Měřicí smyčka, logování a nezávislá obsluha chyb čtení, zobrazení a ukládání. Ukládání volá přes předanou funkci. |
| `measurement_service.py`, `unit_of_work.py` | Validace měření proti definici senzoru a jedna transakce na měření včetně rollbacku při chybě. |
| `measurement_repository.py`, `sensor_repository.py` | Zápis měření a načítání definic senzorů ze SQLite. |
| `database.py`, `database_seed.py`, `sensor_registration.py` | Připojení a schéma SQLite, výchozí číselníky a registrace nakonfigurovaných senzorů. |

## Spuštění na Raspberry Pi

1. Zapojte DHT11 do portu D7 na GrovePi+ a připojte Grove RGB LCD.
2. Ověřte, že jsou v cílovém prostředí dostupné moduly `grovepi` a `grove_rgb_lcd`.
3. V `config.py` zkontrolujte nastavení `DHT_01` a `enabled=True`. Z kořene projektu spusťte:

   ```sh
   python3 main.py
   ```

Databáze se při startu vytvoří v `data/monitoring.db`. Aplikaci ukončíte pomocí Ctrl+C. Pro samostatné ověření senzoru a displeje slouží skripty v `hardware_tests/`.

## Automatické testy

V prostředí s dostupným pytestem spusťte z kořene projektu:

```sh
python -m pytest
```

Testy v `tests/` nahrazují hardware a používají dočasnou SQLite databázi. Pokrývají mimo jiné částečná měření, selhání displeje a rollback při chybě zápisu.

## Další rozvoj

- Ověřit dlouhodobý nepřetržitý provoz na Raspberry Pi 3 s Pythonem 3.7.3.
- Rozšířit měřicí cyklus na více nakonfigurovaných senzorů.
- Doplnit prohlížení a export historie měření.
- Přidat REST API pro přístup k naměřeným datům.

## Aktuální stav

Aplikace v současné verzi obsluhuje jeden senzor (`DHT_01`). Automatické testy proběhly na Pythonu 3.14 a ověřily měřicí cyklus a ukládání se simulovaným hardwarem. Funkčnost aplikace byla ověřena na Raspberry Pi s Pythonem 3.7.3. Dlouhodobý nepřetržitý provoz zbývá ověřit.
