from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

import pytest

from measurement_models import MeasurementValue, SensorReading


MEASURED_AT = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
TEMPERATURE = MeasurementValue("TEMPERATURE", 21.5)


@pytest.mark.parametrize("value", [21, 21.5, "warm"])
def test_measurement_value_accepts_supported_types(value):
    measurement = MeasurementValue("TEMPERATURE", value)
    assert measurement.value is value


@pytest.mark.parametrize("value", [True, False, None, [], {}])
def test_measurement_value_rejects_unsupported_types(value):
    with pytest.raises(TypeError, match="value"):
        MeasurementValue("TEMPERATURE", value)


@pytest.mark.parametrize("code, error", [(None, TypeError), ("", ValueError), ("  ", ValueError)])
def test_models_reject_invalid_codes(code, error):
    with pytest.raises(error, match="type_code"):
        MeasurementValue(code, 21.5)
    with pytest.raises(error, match="sensor_code"):
        SensorReading(code, MEASURED_AT, (TEMPERATURE,))


def test_sensor_reading_accepts_partial_reading_and_normalizes_time():
    local_timezone = timezone(timedelta(hours=2))
    measured_at = datetime(2026, 1, 1, 14, tzinfo=local_timezone)

    reading = SensorReading("DHT_1", measured_at, (TEMPERATURE,))

    assert reading.values == (TEMPERATURE,)
    assert reading.measured_at == MEASURED_AT
    assert reading.measured_at.tzinfo is timezone.utc


@pytest.mark.parametrize(
    "measured_at, error",
    [("2026-01-01T12:00:00+00:00", TypeError), (datetime(2026, 1, 1, 12), ValueError)],
)
def test_sensor_reading_requires_timezone_aware_datetime(measured_at, error):
    with pytest.raises(error, match="measured_at"):
        SensorReading("DHT_1", measured_at, (TEMPERATURE,))


@pytest.mark.parametrize(
    "values, error",
    [([], TypeError), ((21.5,), TypeError), ((), ValueError)],
)
def test_sensor_reading_requires_nonempty_tuple_of_measurements(values, error):
    with pytest.raises(error, match="values"):
        SensorReading("DHT_1", MEASURED_AT, values)


def test_sensor_reading_rejects_duplicate_type_codes():
    duplicate = MeasurementValue("TEMPERATURE", 22.0)
    with pytest.raises(ValueError, match="duplicate type_code: TEMPERATURE"):
        SensorReading("DHT_1", MEASURED_AT, (TEMPERATURE, duplicate))


def test_models_are_frozen():
    measurement = MeasurementValue("TEMPERATURE", 21.5)
    reading = SensorReading("DHT_1", MEASURED_AT, (measurement,))

    with pytest.raises(FrozenInstanceError):
        measurement.value = 22.0
    with pytest.raises(FrozenInstanceError):
        reading.values = ()
