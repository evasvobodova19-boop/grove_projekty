import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from struct import error as StructError
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from measurement_models import MeasurementValue, SensorReading
from sensor_reader import (
    DHTReader,
    InvalidSensorReadingError,
    SensorCommunicationError,
    SensorReader,
    read_measurement,
)


def test_sensor_reader_requires_read_implementation():
    with pytest.raises(TypeError):
        SensorReader()


def test_each_reader_passes_its_own_settings_to_the_driver():
    driver = Mock(return_value=(23.5, 61))
    first = DHTReader("FIRST", 4, 0, driver)
    second = DHTReader("SECOND", 7, 1, driver)

    assert first.read().sensor_code == "FIRST"
    assert second.read().sensor_code == "SECOND"
    assert driver.call_args_list == [call(4, 0), call(7, 1)]


def test_sensor_reader_imports_without_grovepi_in_fresh_process():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.modules['grovepi'] = None; import sensor_reader",
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("response", [[23.5, 61], (0, 20), (50, 90)])
def test_reads_both_values_with_configured_driver(response):
    driver = Mock(return_value=response)
    reader = DHTReader("DHT_TEST", 4, 0, driver)
    before = datetime.now(timezone.utc)

    reading = reader.read()

    assert isinstance(reader, SensorReader)
    assert isinstance(reading, SensorReading)
    driver.assert_called_once_with(4, 0)
    assert reading.sensor_code == "DHT_TEST"
    assert reading.measured_at.tzinfo is timezone.utc
    assert before <= reading.measured_at <= datetime.now(timezone.utc)
    assert reading.values == (
        MeasurementValue("TEMPERATURE", response[0]),
        MeasurementValue("HUMIDITY", response[1]),
    )


@pytest.mark.parametrize("humidity", [None, float("nan"), float("inf"), 19.9, 90.1, True])
def test_reads_temperature_only_when_humidity_is_invalid(humidity):
    reader = DHTReader("DHT_TEST", 4, 0, Mock(return_value=(23.5, humidity)))

    assert reader.read().values == (MeasurementValue("TEMPERATURE", 23.5),)


@pytest.mark.parametrize("temperature", [None, float("nan"), -float("inf"), -0.1, 50.1, "23"])
def test_reads_humidity_only_when_temperature_is_invalid(temperature):
    reader = DHTReader("DHT_TEST", 4, 0, Mock(return_value=(temperature, 61)))

    assert reader.read().values == (MeasurementValue("HUMIDITY", 61),)


@pytest.mark.parametrize("response", [(None, float("nan")), (-1, 91), None, (21,), (21, 50, 0)])
def test_rejects_response_without_usable_measurements(response):
    reader = DHTReader("DHT_TEST", 4, 0, Mock(return_value=response))

    with pytest.raises(InvalidSensorReadingError, match="DHT_TEST"):
        reader.read()


def test_preserves_communication_failure():
    failure = OSError("I2C read failed")
    reader = DHTReader("DHT_TEST", 4, 0, Mock(side_effect=failure))

    with pytest.raises(SensorCommunicationError, match="DHT_TEST.*I2C read failed") as error:
        reader.read()

    assert error.value.__cause__ is failure


@pytest.mark.parametrize("failure_type", [TypeError, StructError])
def test_propagates_unexpected_driver_error(failure_type):
    failure = failure_type("driver bug")
    reader = DHTReader("DHT_TEST", 4, 0, Mock(side_effect=failure))

    with pytest.raises(failure_type) as error:
        reader.read()

    assert error.value is failure


def test_reader_does_not_log_invalid_values_or_errors(caplog):
    caplog.set_level("DEBUG")
    reader = DHTReader("DHT_TEST", 4, 0, Mock(side_effect=[(None, 61), (None, None)]))
    reader.read()
    with pytest.raises(InvalidSensorReadingError):
        reader.read()

    assert not caplog.records


def test_legacy_read_measurement_preserves_display_payload(monkeypatch):
    driver = Mock(return_value=(-2.5, 61))
    monkeypatch.setitem(sys.modules, "grovepi", SimpleNamespace(dht=driver))

    measurement = read_measurement()

    driver.assert_called_once_with(7, 0)
    assert set(measurement) == {"measured_at", "temperature", "humidity"}
    assert measurement["temperature"] == -2.5
    assert measurement["humidity"] == 61
    assert datetime.fromisoformat(measurement["measured_at"]).tzinfo is timezone.utc
