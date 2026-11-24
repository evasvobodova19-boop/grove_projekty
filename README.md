# GrovePi+ Temperature and Humidity Monitor

[English](README.md) · [Čeština](README.cs.md)

This Raspberry Pi application measures temperature and relative humidity, displays readings on an LCD, and stores them in SQLite.

The project also provides hands-on practice with Python application architecture, hardware integration, database persistence, and automated testing.

## Hardware and technology

- Raspberry Pi 3 with a GrovePi+ expansion board.
- Grove DHT11 on digital port D7 and a Grove RGB LCD.
- Python 3.7.3 as the target runtime, the `grovepi` and `grove_rgb_lcd` drivers, SQLite for storage, and pytest for automated tests.

## Implemented features

- Initializes the database, seeds lookup tables, and registers configured sensors at startup. The `enabled` flag for `DHT_01` controls whether the measurement loop starts.
- Reads temperature and humidity and waits 5 seconds after each cycle by default.
- Displays and stores partial readings. Missing values appear as `--` on the LCD, and only available values are stored. Measurement timestamps are stored in UTC.
- Logs readings and errors to `grove_monitor.log`. If a sensor read fails, the application tries to show `Sensor error` and skips the database write. If a write fails, the LCD keeps the reading and the loop continues.
- Saves valid readings independently of display errors.

## Architecture

| Module | Responsibility |
| --- | --- |
| `main.py`, `config.py` | Configure the port, sensor type, and interval, initialize components, and handle shutdown with Ctrl+C. |
| `sensor_reader.py`, `measurement_models.py` | Define the `SensorReader` interface and `SensorReading` data model, and read and validate DHT11 values. |
| `display.py` | Initializes the LCD and formats readings and the error message. |
| `measurement_runner.py` | Runs the measurement loop, logs results, and handles read, display, and save errors independently. Calls a supplied function to save readings. |
| `measurement_service.py` | Validates readings against the sensor definition and saves each reading in its own transaction. |
| `unit_of_work.py` | Manages one SQLite connection and transaction per use. Repositories share that connection. |
| `measurement_repository.py`, `sensor_repository.py` | Store readings, load sensor definitions, and insert new sensors using the supplied connection. |
| `database.py`, `database_seed.py` | Open SQLite connections with foreign-key enforcement enabled, define the schema, and seed lookup tables. Schema creation and seeding use a supplied connection. |
| `database_initializer.py`, `sensor_registration.py` | Prepare the schema and lookup data, then register configured sensors through `SensorRepository` in a separate transaction. |

`UnitOfWork` begins a transaction when its context opens. The caller explicitly confirms successful changes with `commit()`. Exiting the context with an open transaction rolls it back and closes the connection.

## Running on Raspberry Pi

1. Connect the DHT11 to port D7 on the GrovePi+ and connect the Grove RGB LCD.
2. Make sure the `grovepi` and `grove_rgb_lcd` modules are available in the target Python environment.
3. Check the `DHT_01` settings in `config.py` and make sure `enabled=True`. Run the application from the repository root:

   ```sh
   python3 main.py
   ```

At startup, the application creates any missing schema objects in `data/monitoring.db` and seeds lookup data in the same transaction. Once that transaction commits, it registers all configured sensors in a second transaction and leaves existing sensor records intact. A failure in either step prevents the measurement loop from starting. If registration fails, the registration transaction rolls back and the prepared database remains committed.

Press Ctrl+C to stop the application. Use the scripts in `hardware_tests/` to check the sensor and LCD separately.

## Automated tests

With pytest available in your Python environment, run this command from the repository root:

```sh
python -m pytest
```

The tests in `tests/` use simulated hardware and temporary SQLite databases. They cover partial readings, display failures, rollback during database preparation, sensor registration and measurement writes, and startup failures that prevent measurement.

## Roadmap

- Verify continuous operation over extended periods on Raspberry Pi 3 with Python 3.7.3.
- Extend the measurement loop to handle multiple configured sensors.
- Add browsing and export for measurement history.
- Add a REST API for access to measurement data.

## Project status

The current application monitors one sensor (`DHT_01`). The automated tests for the database refactoring ran on Python 3.14 with simulated hardware. A previous version was functionally verified on a Raspberry Pi running Python 3.7.3. Verification of the refactored version and extended continuous operation on the Raspberry Pi is still pending.
