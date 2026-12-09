# GrovePi+ Temperature and Humidity Monitor

[English](README.md) · [Čeština](README.cs.md)

This Raspberry Pi application measures temperature and relative humidity, displays readings on an LCD, and stores them in SQLite.

The project also provides hands-on practice with Python application architecture, hardware integration, database persistence, and automated testing.

## Hardware and technology

- Raspberry Pi 3 with a GrovePi+ expansion board.
- Grove DHT11 on digital port D7 and a Grove RGB LCD.

### Target deployment on Raspberry Pi

The [60-minute soak test](docs/soak-test-2026-12-03.md) ran on Raspbian 10 Buster with Python 3.7.3, SQLite 3.27.2, and the `grovepi` and `grove_rgb_lcd` drivers from the `grovepi` 1.4.1 distribution. Python 3.7.3 remains the target for compatibility with the existing Raspberry Pi deployment.

Upstream security support for Python 3.7 ended on 27 June 2023. Debian Long Term Support for Buster, the base of Raspbian 10, ended on 30 June 2024. The documented deployment therefore runs on a legacy stack with limited security update coverage. [Python support status](https://devguide.python.org/versions/#unsupported-versions) · [Debian Buster support](https://www.debian.org/News/2024/20240615)

### Development on Windows

Development uses VS Code on Windows 11. The full automated test suite passed on Python 3.14.0 with pytest 8.4.2, using simulated hardware and temporary SQLite databases. This run verifies behavior in the development environment. Compatibility with Python 3.7.3 requires separate verification.

## Implemented features

- Initializes the database, seeds lookup tables, and registers configured sensors at startup. The `enabled` flag for `DHT_01` controls whether the measurement loop starts.
- Reads temperature and humidity and waits 5 seconds after each cycle by default.
- Displays and stores partial readings. Missing values appear as `--` on the LCD, and only available values are stored. Measurement timestamps are stored in UTC.
- Logs readings and errors to `grove_monitor.log`. If a sensor read fails, the application tries to show `Sensor error` and skips the database write. If a write fails, the LCD keeps the reading and the loop continues.
- Saves valid readings independently of display errors.

## Architecture

The application separates sensor reading and LCD output from the measurement loop and SQLite persistence. See the [architecture documentation](docs/architecture.md) for component responsibilities, startup and measurement flows, and the database model.

## Running on Raspberry Pi

1. Connect the DHT11 to port D7 on the GrovePi+ and connect the Grove RGB LCD.
2. Make sure the `grovepi` and `grove_rgb_lcd` modules are available in the target Python environment.
3. Check the `DHT_01` settings in `config.py` and make sure `enabled=True`. Run the application from the repository root:

   ```sh
   python3 main.py
   ```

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

The current application monitors one sensor (`DHT_01`).

The application successfully completed a 60-minute soak test on Raspberry Pi. The first reading was partial and contained an anomalous temperature. [60-minute soak test results](docs/soak-test-2026-12-03.md)

Longer continuous operation still needs verification.
