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
| `measurement_service.py`, `unit_of_work.py` | Validate readings against the sensor definition and manage one transaction per reading, rolling back on failure. |
| `measurement_repository.py`, `sensor_repository.py` | Write readings and load sensor definitions from SQLite. |
| `database.py`, `database_seed.py`, `sensor_registration.py` | Manage the SQLite connection and schema, seed lookup tables, and register configured sensors. |

## Running on Raspberry Pi

1. Connect the DHT11 to port D7 on the GrovePi+ and connect the Grove RGB LCD.
2. Make sure the `grovepi` and `grove_rgb_lcd` modules are available in the target Python environment.
3. Check the `DHT_01` settings in `config.py` and make sure `enabled=True`. Run the application from the repository root:

   ```sh
   python3 main.py
   ```

The application creates `data/monitoring.db` at startup. Press Ctrl+C to stop it. Use the scripts in `hardware_tests/` to check the sensor and LCD separately.

## Automated tests

With pytest available in your Python environment, run this command from the repository root:

```sh
python -m pytest
```

The tests in `tests/` use simulated hardware and a temporary SQLite database. They cover partial readings, display failures, and rollback after a failed write.

## Roadmap

- Verify continuous operation over extended periods on Raspberry Pi 3 with Python 3.7.3.
- Extend the measurement loop to handle multiple configured sensors.
- Add browsing and export for measurement history.
- Add a REST API for access to measurement data.

## Project status

The current application monitors one sensor (`DHT_01`). The automated tests ran on Python 3.14 and covered the measurement loop and persistence with simulated hardware. The application was functionally verified on a Raspberry Pi running Python 3.7.3. Extended continuous operation remains to be verified.
