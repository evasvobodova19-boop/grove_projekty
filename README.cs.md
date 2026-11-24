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
| `measurement_service.py` | Ověřuje měření podle definice senzoru a každé měření ukládá v samostatné transakci. |
| `unit_of_work.py` | Pro každé použití spravuje jedno spojení SQLite a jednu transakci. Repozitáře toto spojení sdílejí. |
| `measurement_repository.py`, `sensor_repository.py` | Přes předané spojení ukládají měření, načítají definice senzorů a vkládají nové senzory. |
| `database.py`, `database_seed.py` | Otevírají spojení SQLite se zapnutou kontrolou cizích klíčů, definují schéma a plní číselníky. Vytvoření schématu a plnění číselníků používají předané spojení. |
| `database_initializer.py`, `sensor_registration.py` | Připravují schéma a číselníky a poté v samostatné transakci registrují nakonfigurované senzory přes `SensorRepository`. |

`UnitOfWork` zahájí transakci při vstupu do bloku `with`. Volající úspěšné změny výslovně potvrdí voláním `commit()`. Při opuštění bloku s otevřenou transakcí provede `UnitOfWork` rollback a uzavře spojení.

## Spuštění na Raspberry Pi

1. Zapojte DHT11 do portu D7 na GrovePi+ a připojte Grove RGB LCD.
2. Ověřte, že jsou v cílovém prostředí dostupné moduly `grovepi` a `grove_rgb_lcd`.
3. V `config.py` zkontrolujte nastavení `DHT_01` a `enabled=True`. Z kořene projektu spusťte:

   ```sh
   python3 main.py
   ```

Při startu aplikace vytvoří chybějící objekty schématu v `data/monitoring.db` a v téže transakci doplní číselníky. Po potvrzení této transakce zaregistruje v další transakci všechny nakonfigurované senzory a zachová existující záznamy senzorů. Selhání kteréhokoli kroku zabrání spuštění měřicí smyčky. Při selhání registrace se její transakce vrátí a změny z přípravy databáze zůstanou uložené.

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

Aplikace v současné verzi obsluhuje jeden senzor (`DHT_01`). Automatické testy refaktoringu databáze proběhly na Pythonu 3.14 se simulovaným hardwarem. Funkčnost předchozí verze byla ověřena na Raspberry Pi s Pythonem 3.7.3. Ověření upravené verze a dlouhodobého nepřetržitého provozu na Raspberry Pi ještě zbývá.
