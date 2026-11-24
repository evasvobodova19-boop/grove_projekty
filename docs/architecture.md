# GrovePi+ monitor architecture

English · [Čeština](architecture.cs.md)

## Overview and responsibilities

The Raspberry Pi application reads temperature and relative humidity, displays results on the Grove RGB LCD, and stores them in SQLite at `data/monitoring.db`.

| Component | Responsibility |
| --- | --- |
| `main.py`, `config.py` | `main.py` wires the application as the Composition Root. `config.py` provides sensor settings, the interval, and the database path. |
| `SensorReader`, `DHTReader`, `display.py` | `SensorReader` defines the read interface. `DHTReader` calls the supplied `grovepi.dht` driver and filters values. `display.py` drives the LCD through `grove_rgb_lcd`. |
| `MeasurementRunner` | Runs the read, log, display, save, and wait cycle. The default waiting function is `time.sleep`. |
| `measurement_models.py`, `sensor_models.py` | Carry readings and individual values, and definitions of sensors and allowed measurement types, respectively. |
| `database_initializer.py`, `sensor_registration.py` | Prepare the schema and lookup data and register configured sensors. |
| `MeasurementService` | Validates a reading against the sensor definition and controls the save transaction. |
| `UnitOfWork`, `database.py`, `database_seed.py` | `UnitOfWork` manages the connection and transaction. `database.py` opens connections and creates the schema. `database_seed.py` seeds reference data. |
| `SensorRepository`, `MeasurementRepository` | The former loads definitions and registers sensors. The latter inserts the reading and its value rows. Both use the supplied connection. |

## Component diagram

Solid arrows show source-code dependencies, dotted arrows show dependencies supplied during construction, and thick arrows show inheritance from an abstract base class. `main.py` gives `MeasurementRunner` a `DHTReader` through the `SensorReader` interface, the interval, the `show_measurement` and `show_error` display functions, and the bound `MeasurementService.save` method as `save_measurement`. The sequence diagrams show the order of runtime calls.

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
    UOW -.->|SQLite connection| SR
    UOW -.->|SQLite connection| MR
    SR --> Definitions["sensor_models.py"]
    MR --> Reading
    DB --> Config
    DB --> SQLite["sqlite3"]
```

## Application initialization

Registration processes every entry in `config.SENSORS`, including disabled entries, and preserves existing records with the same code. After registration, `main.py` checks `enabled` for `DHT_01`. Loading `display.py` requires the LCD driver when `main.py` is imported. LCD initialization itself follows the `enabled` check.

```mermaid
sequenceDiagram
    participant M as main.py
    participant I as initialize_database
    participant G as register_sensors
    participant U as UnitOfWork
    participant B as SQLite
    participant H as DHTReader / display.py
    participant R as MeasurementRunner

    M->>I: Prepare database
    I->>U: Enter transaction 1
    U->>B: BEGIN
    I->>B: create_schema(connection)
    I->>B: seed_database(connection)
    Note over I,B: Steps proceed while they succeed. An open transaction rolls back and closes on error.
    break Opening, BEGIN, schema creation or seeding fails
        I-->>M: Raise error
    end
    I->>U: commit()
    U->>B: Commit, then close on success
    break Commit or connection cleanup raises an error
        U-->>I: Raise error
        I-->>M: Raise error
    end
    I-->>M: Completed

    M->>G: Register configured sensors
    G->>U: Enter transaction 2
    U->>B: BEGIN
    loop For every sensor in config.SENSORS
        G->>B: SensorRepository.register(...)
    end
    Note over G,B: On error, roll back and close the open registration transaction.
    Note over G,B: The first transaction is already committed.
    break Opening, BEGIN or sensor registration fails
        G-->>M: Raise error
    end
    G->>U: commit()
    U->>B: Commit, then close on success
    break Commit or connection cleanup raises an error
        U-->>G: Raise error
        G-->>M: Raise error
    end
    G-->>M: Completed

    M->>M: Check DHT_01.enabled
    alt Sensor disabled
        Note over M: Log and return
    else Sensor enabled
        M->>H: Import grovepi.dht, create DHTReader, initialize LCD
        break Hardware setup fails
            H-->>M: Raise error
        end
        M->>R: Create service and runner with injected dependencies
        M->>R: run()
    end
```

## Measurement loop

Valid temperature and humidity form a complete reading. Exactly one valid value forms a partial reading, and only that value is passed for storage. The application logs readings and errors to `grove_monitor.log`. The loop waits after completing the display and save attempts. `main.py` handles Ctrl+C while the loop is running.

```mermaid
sequenceDiagram
    participant R as MeasurementRunner
    participant D as DHTReader
    participant L as display.py
    participant S as MeasurementService
    participant U as UnitOfWork
    participant B as SQLite

    loop Each cycle
        R->>D: read()
        D->>D: Call injected driver and filter invalid values
        alt Driver or response error, or no valid values
            D-->>R: Raise error
            R->>R: Log read error
            R->>L: show_error()
            Note over R,L: If error display also fails, log that failure.
        else One or two valid values
            D-->>R: SensorReading with UTC timestamp
            R->>R: Log reading
            R->>L: show_measurement(reading)
            alt Displaying the reading fails
                L-->>R: Raise error
                R->>R: Log display error
                R->>L: show_error()
                Note over R,L: If error display also fails, log that failure.
            else Displaying the reading succeeds
                Note over L: Both values for a complete reading, -- for a missing value.
            end
            R->>S: save_measurement(reading)
            S->>U: Enter save transaction
            U->>B: BEGIN
            Note over S,B: Each step runs after the preceding step succeeds.
            S->>B: SensorRepository.get_by_code(...)
            S->>S: Validate sensor, allowed measurement types and supplied values
            S->>B: MeasurementRepository.save(reading)
            opt Opening, validation and writes succeed
                S->>U: commit()
                U->>B: Commit, then close on success
            end
            alt Save succeeds
                S-->>R: Return reading ID
            else Opening, validation, write or commit raises an error
                Note over U,B: Roll back and close if the transaction is still open.
                S-->>R: Raise error
                R->>R: Log save error
            end
        end
        R->>R: sleep(interval)
    end
```

## Database model

```mermaid
erDiagram
    sensor_types ||..o{ sensors : "types"
    sensor_types ||--o{ sensor_type_measurement_types : "maps"
    measurement_types ||--o{ sensor_type_measurement_types : "maps"
    data_types ||..o{ measurement_types : "types"
    units |o..o{ measurement_types : "describes"
    sensors ||..o{ readings : "produces"
    readings ||..o{ measurement_values : "contains"
    measurement_types ||..o{ measurement_values : "defines"

    sensor_type_measurement_types {
        INTEGER sensor_type_id PK, FK
        INTEGER measurement_type_id PK, FK
    }
    measurement_types {
        INTEGER id PK
        INTEGER data_type_id FK
        INTEGER unit_id FK "NULL allowed"
    }
    measurement_values {
        INTEGER id PK
        INTEGER reading_id FK
        INTEGER measurement_type_id FK
        any value "NOT NULL"
    }
```

### SQLite constraints

`unit_id` may be `NULL`. The other foreign keys are mandatory, and all foreign keys use `ON DELETE RESTRICT`. The junction table has a composite primary key. The pair `(reading_id, measurement_type_id)` is unique, and `value` is required and has no declared column type. `sensors.active` accepts `0` or `1`. The schema allows a reading with zero value rows.

### Application rules

`SensorReading` requires at least one value and unique measurement type codes within a reading. It normalizes the reading timestamp to UTC. `MeasurementService` requires an existing active sensor and checks each value against the sensor type's allowed measurement types and their data types (`REAL`, `INTEGER`, `TEXT`). Numeric values for `REAL` must be finite.

### Current configuration and reference data

The loop monitors `DHT_01` on D7 and waits five seconds after each cycle by default. The configured `enabled` flag controls whether the loop starts. The database `active` flag is checked when saving. Seeding adds the `DHT` sensor type, the `REAL` and `TEXT` data types, and mappings from `DHT` to `TEMPERATURE` in `CELSIUS` and `HUMIDITY` in `PERCENT`. Both seeded measurement types use `REAL`.

## Connections and transaction boundaries

On entering `with`, `UnitOfWork` opens one connection through `database.open_connection()` with foreign-key enforcement enabled and executes `BEGIN`. Repositories are created on first use and share that connection. The initializer passes it directly to the schema creation and seeding functions.

The initializer commits the schema and reference data together. Registration commits all sensors in a second transaction. The service commits each reading together with its values. Repositories execute SQL through the supplied connection and leave commit and connection cleanup to the caller and `UnitOfWork`.

A successful `commit()` commits the transaction and closes the connection. When the context exits with an open transaction, `UnitOfWork` rolls it back and closes the connection. If the commit itself fails, it attempts rollback and connection cleanup and re-raises the original error. If opening the connection or `BEGIN` fails, the remaining steps in that transaction are skipped.
