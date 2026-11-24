# Architektura GrovePi+ monitoru

[English](architecture.md) · Čeština

## Přehled a odpovědnosti

Aplikace na Raspberry Pi čte teplotu a relativní vlhkost, zobrazuje výsledky na Grove RGB LCD a ukládá je do SQLite v `data/monitoring.db`.

| Komponenta | Odpovědnost |
| --- | --- |
| `main.py`, `config.py` | `main.py` sestavuje aplikaci jako Composition Root. `config.py` obsahuje nastavení senzorů, intervalu a cesty k databázi. |
| `SensorReader`, `DHTReader`, `display.py` | `SensorReader` definuje rozhraní pro čtení. `DHTReader` volá předaný ovladač `grovepi.dht` a filtruje hodnoty. `display.py` obsluhuje LCD přes `grove_rgb_lcd`. |
| `MeasurementRunner` | Řídí cyklus čtení, logování, zobrazení, uložení a čekání. Výchozí funkcí pro čekání je `time.sleep`. |
| `measurement_models.py`, `sensor_models.py` | Nesou odečty a jednotlivé hodnoty, respektive definice senzorů a povolených typů měření. |
| `database_initializer.py`, `sensor_registration.py` | Připravují schéma a číselníky a registrují nakonfigurované senzory. |
| `MeasurementService` | Ověřuje odečet podle definice senzoru a řídí transakci uložení. |
| `UnitOfWork`, `database.py`, `database_seed.py` | `UnitOfWork` spravuje spojení a transakci. `database.py` otevírá spojení a vytváří schéma. `database_seed.py` doplňuje referenční data. |
| `SensorRepository`, `MeasurementRepository` | První načítá definice a registruje senzory. Druhý vloží odečet a řádky jeho hodnot. Oba používají předané spojení. |

## Diagram komponent

Plná šipka značí závislost ve zdrojovém kódu, tečkovaná předání závislosti při sestavování objektu a silná dědičnost z abstraktní třídy. `main.py` předává `MeasurementRunner` objekt `DHTReader` přes rozhraní `SensorReader`, interval, funkce displeje `show_measurement` a `show_error` a navázanou metodu `MeasurementService.save` jako `save_measurement`. Pořadí volání ukazují sekvenční diagramy.

```mermaid
flowchart TD
    Main["main.py · Composition Root"] --> Config["config.py"]
    Main --> Init["database_initializer.py"]
    Main --> Reg["sensor_registration.py"]
    Main --> DHT["DHTReader"]
    Main --> Driver["grovepi.dht"]
    Main --> LCD["display.py"]
    Main --> Service["MeasurementService"]
    Main --> Runner["MeasurementRunner"]
    Main -.->|DHTReader, interval, show_measurement, show_error, service.save| Runner
    Main -.->|grovepi.dht| DHT
    Runner --> Reader["SensorReader"]
    DHT ==>|ABC| Reader
    LCD --> LCDDriver["grove_rgb_lcd"]
    Runner --> Reading["measurement_models.py"]
    DHT --> Reading
    LCD --> Reading
    Service --> Reading
    Reg --> Config
    Init --> DB["database.py"]
    Init --> Seed["database_seed.py"]
    Init --> UOW["UnitOfWork"]
    Reg --> UOW
    Service --> UOW
    UOW --> DB
    UOW --> SR["SensorRepository"]
    UOW --> MR["MeasurementRepository"]
    UOW -.->|spojení SQLite| SR
    UOW -.->|spojení SQLite| MR
    SR --> Definitions["sensor_models.py"]
    MR --> Reading
    DB --> Config
    DB --> SQLite["sqlite3"]
```

## Inicializace aplikace

Registrace zpracuje všechny položky `config.SENSORS` včetně vypnutých a ponechá existující záznamy stejného kódu. Po registraci `main.py` kontroluje `enabled` u `DHT_01`. Načtení modulu `display.py` vyžaduje ovladač LCD už při importu `main.py`. Samotná inicializace LCD probíhá až po kontrole `enabled`.

```mermaid
sequenceDiagram
    participant M as main.py
    participant I as initialize_database
    participant G as register_sensors
    participant U as UnitOfWork
    participant B as SQLite
    participant H as DHTReader / display.py
    participant R as MeasurementRunner

    M->>I: Připraví databázi
    I->>U: Vstoupí do transakce 1
    U->>B: BEGIN
    I->>B: create_schema(connection)
    I->>B: seed_database(connection)
    Note over I,B: Kroky pokračují, pokud uspějí. Při chybě se otevřená transakce vrátí a spojení se uzavře.
    break Selže otevření spojení, BEGIN, vytvoření schématu nebo seedování
        I-->>M: Předá výjimku
    end
    I->>U: commit()
    U->>B: Potvrdí transakci a při úspěchu uzavře spojení
    break Potvrzení nebo uzavření spojení vyvolá chybu
        U-->>I: Předá výjimku
        I-->>M: Předá výjimku
    end
    I-->>M: Hotovo

    M->>G: Zaregistruje nakonfigurované senzory
    G->>U: Vstoupí do transakce 2
    U->>B: BEGIN
    loop Pro každý senzor v config.SENSORS
        G->>B: SensorRepository.register(...)
    end
    Note over G,B: Při chybě vrátí otevřenou transakci registrace a uzavře spojení.
    Note over G,B: První transakce je už potvrzená.
    break Selže otevření spojení, BEGIN nebo registrace senzoru
        G-->>M: Předá výjimku
    end
    G->>U: commit()
    U->>B: Potvrdí transakci a při úspěchu uzavře spojení
    break Potvrzení nebo uzavření spojení vyvolá chybu
        U-->>G: Předá výjimku
        G-->>M: Předá výjimku
    end
    G-->>M: Hotovo

    M->>M: Ověří DHT_01.enabled
    alt Senzor vypnutý
        Note over M: Zaloguje stav a skončí
    else Senzor zapnutý
        M->>H: Importuje grovepi.dht, vytvoří DHTReader a inicializuje LCD
        break Selže příprava hardwaru
            H-->>M: Předá výjimku
        end
        M->>R: Vytvoří službu a runner s předanými závislostmi
        M->>R: run()
    end
```

## Měřicí smyčka

Platná teplota a vlhkost tvoří úplný odečet. Právě jedna platná hodnota tvoří částečný odečet a pouze ta se předá k uložení. Výsledek čtení i chyby se zapisují do `grove_monitor.log`. Smyčka čeká až po dokončení pokusů o zobrazení a uložení. `main.py` během běhu smyčky obslouží ukončení přes Ctrl+C.

```mermaid
sequenceDiagram
    participant R as MeasurementRunner
    participant D as DHTReader
    participant L as display.py
    participant S as MeasurementService
    participant U as UnitOfWork
    participant B as SQLite

    loop Každý cyklus
        R->>D: read()
        D->>D: Zavolá předaný ovladač a vyřadí neplatné hodnoty
        alt Chyba ovladače či odpovědi nebo žádná platná hodnota
            D-->>R: Předá výjimku
            R->>R: Zaloguje chybu čtení
            R->>L: show_error()
            Note over R,L: Pokud selže i zobrazení chyby, zapíše toto selhání do logu.
        else Jedna nebo dvě platné hodnoty
            D-->>R: SensorReading s časem v UTC
            R->>R: Zaloguje odečet
            R->>L: show_measurement(reading)
            alt Zobrazení odečtu selže
                L-->>R: Předá výjimku
                R->>R: Zaloguje chybu displeje
                R->>L: show_error()
                Note over R,L: Pokud selže i zobrazení chyby, zapíše toto selhání do logu.
            else Zobrazení odečtu uspěje
                Note over L: Obě hodnoty při úplném odečtu, -- za chybějící hodnotu.
            end
            R->>S: save_measurement(reading)
            S->>U: Vstoupí do transakce zápisu
            U->>B: BEGIN
            Note over S,B: Každý krok proběhne po úspěchu předchozího kroku.
            S->>B: SensorRepository.get_by_code(...)
            S->>S: Ověří senzor, povolené typy měření a předané hodnoty
            S->>B: MeasurementRepository.save(reading)
            opt Otevření transakce, validace a zápis uspějí
                S->>U: commit()
                U->>B: Potvrdí transakci a při úspěchu uzavře spojení
            end
            alt Uložení uspěje
                S-->>R: Vrátí ID odečtu
            else Otevření transakce, validace, zápis nebo commit vyvolá chybu
                Note over U,B: Pokud je transakce stále otevřená, vrátí ji a uzavře spojení.
                S-->>R: Předá výjimku
                R->>R: Zaloguje chybu ukládání
            end
        end
        R->>R: sleep(interval)
    end
```

## Databázový model

```mermaid
erDiagram
    sensor_types ||..o{ sensors : "určuje typ"
    sensor_types ||--o{ sensor_type_measurement_types : "má vazbu"
    measurement_types ||--o{ sensor_type_measurement_types : "má vazbu"
    data_types ||..o{ measurement_types : "určuje typ"
    units |o..o{ measurement_types : "určuje jednotku"
    sensors ||..o{ readings : "má odečty"
    readings ||..o{ measurement_values : "obsahuje"
    measurement_types ||..o{ measurement_values : "definuje"

    sensor_type_measurement_types {
        INTEGER sensor_type_id PK, FK
        INTEGER measurement_type_id PK, FK
    }
    measurement_types {
        INTEGER id PK
        INTEGER data_type_id FK
        INTEGER unit_id FK "připouští NULL"
    }
    measurement_values {
        INTEGER id PK
        INTEGER reading_id FK
        INTEGER measurement_type_id FK
        any value "NOT NULL"
    }
```

### Omezení SQLite

`unit_id` může být `NULL`. Ostatní cizí klíče jsou povinné a všechny používají `ON DELETE RESTRICT`. Vazební tabulka má složený primární klíč. Dvojice `(reading_id, measurement_type_id)` je unikátní a `value` je povinná bez deklarovaného typu sloupce. `sensors.active` připouští `0` nebo `1`. Schéma připouští odečet bez řádků hodnot.

### Aplikační pravidla

`SensorReading` vyžaduje alespoň jednu hodnotu a jedinečné kódy typů měření v rámci odečtu. Čas odečtu převádí do UTC. `MeasurementService` vyžaduje existující aktivní senzor a kontroluje každou hodnotu podle povolených typů měření daného typu senzoru a jejich datových typů (`REAL`, `INTEGER`, `TEXT`). Číselné hodnoty typu `REAL` musí být konečné.

### Aktuální konfigurace a referenční data

Měřicí smyčka obsluhuje `DHT_01` na D7 a po každém cyklu standardně čeká pět sekund. `enabled` v konfiguraci řídí spuštění smyčky. Příznak `active` v databázi se ověřuje při ukládání. Seed přidává typ senzoru `DHT`, datové typy `REAL` a `TEXT` a mapování `DHT` na `TEMPERATURE` v `CELSIUS` a `HUMIDITY` v `PERCENT`. Oba seedované typy měření používají `REAL`.

## Spojení a transakční hranice

`UnitOfWork` při vstupu do `with` otevře jedno spojení přes `database.open_connection()` se zapnutou kontrolou cizích klíčů a provede `BEGIN`. Repozitáře vznikají při prvním použití a sdílejí toto spojení. Funkce pro vytvoření schématu a seedování je dostanou přímo od inicializátoru.

Inicializátor potvrzuje schéma a referenční data jako jeden celek. Registrace potvrzuje všechny senzory v další transakci. Služba potvrzuje každý odečet společně s jeho hodnotami. Repozitáře provádějí SQL přes předané spojení a přenechávají potvrzení a uzavření volajícímu a `UnitOfWork`.

Úspěšný `commit()` potvrdí transakci a uzavře spojení. Při opuštění kontextu s otevřenou transakcí provede `UnitOfWork` rollback a uzavře spojení. Pokud samotné potvrzení selže, pokusí se o rollback a uzavření a předá původní chybu. Pokud selže otevření spojení nebo `BEGIN`, další kroky dané transakce se neprovedou.
