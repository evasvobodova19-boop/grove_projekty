import sqlite3
from datetime import datetime, timezone
from unittest.mock import MagicMock, Mock, call

import pytest

import database
from database_initializer import initialize_database
from measurement_models import MeasurementValue, SensorReading
from measurement_service import (
    MeasurementConfigurationError,
    MeasurementService,
    MeasurementValidationError,
)
from sensor_models import MeasurementTypeDefinition, SensorDefinition
from unit_of_work import UnitOfWork


MEASURED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_reading(*values):
    return SensorReading(
        "SENSOR_1", MEASURED_AT, tuple(MeasurementValue(code, value) for code, value in values)
    )


def sensor_definition(active=True):
    return SensorDefinition(
        "SENSOR_1",
        active,
        "DHT",
        (
            MeasurementTypeDefinition("TEMPERATURE", "REAL", "CELSIUS"),
            MeasurementTypeDefinition("COUNT", "INTEGER", None),
            MeasurementTypeDefinition("STATUS", "TEXT", None),
            MeasurementTypeDefinition("CUSTOM", "UNKNOWN_TYPE", None),
        ),
    )


@pytest.fixture
def uow():
    work = MagicMock()
    work.__enter__.return_value = work
    work.sensors.get_by_code.return_value = sensor_definition()
    work.measurements.save.return_value = 42
    return work


@pytest.mark.parametrize(
    "values",
    [
        (("TEMPERATURE", 21.5), ("COUNT", 3), ("STATUS", "ready")),
        (("TEMPERATURE", 21),),
        (("STATUS", ""),),
    ],
)
def test_save_validates_and_commits_original_reading(uow, values):
    factory = Mock(return_value=uow)
    reading = make_reading(*values)
    assert MeasurementService(factory).save(reading) == 42
    factory.assert_called_once_with()
    assert uow.mock_calls == [
        call.__enter__(),
        call.sensors.get_by_code("SENSOR_1"),
        call.measurements.save(reading),
        call.commit(),
        call.__exit__(None, None, None),
    ]
    assert uow.measurements.save.call_args[0][0] is reading


def test_save_asks_factory_for_new_unit_of_work_each_time(uow):
    second = MagicMock()
    second.__enter__.return_value = second
    second.sensors.get_by_code.return_value = sensor_definition()
    second.measurements.save.return_value = 43
    factory = Mock(side_effect=[uow, second])
    service = MeasurementService(factory)
    reading = make_reading(("TEMPERATURE", 21))

    assert service.save(reading) == 42
    assert service.save(reading) == 43
    assert factory.call_args_list == [call(), call()]
    for work in (uow, second):
        work.measurements.save.assert_called_once_with(reading)
        work.commit.assert_called_once_with()


@pytest.mark.parametrize(
    "sensor, message",
    [(None, "Unknown sensor.*SENSOR_1"), (sensor_definition(False), "Inactive sensor.*SENSOR_1")],
)
def test_save_rejects_missing_or_inactive_sensor(uow, sensor, message):
    uow.sensors.get_by_code.return_value = sensor
    with pytest.raises(MeasurementValidationError, match=message):
        MeasurementService(Mock(return_value=uow)).save(make_reading(("TEMPERATURE", 21)))
    uow.measurements.save.assert_not_called()
    uow.commit.assert_not_called()


@pytest.mark.parametrize(
    "code, value, error, message",
    [
        ("HUMIDITY", 48, MeasurementValidationError, "SENSOR_1.*HUMIDITY"),
        ("TEMPERATURE", "21", MeasurementValidationError, "TEMPERATURE.*REAL"),
        ("COUNT", 3.0, MeasurementValidationError, "COUNT.*INTEGER"),
        ("COUNT", "3", MeasurementValidationError, "COUNT.*INTEGER"),
        ("STATUS", 3, MeasurementValidationError, "STATUS.*TEXT"),
        ("TEMPERATURE", float("nan"), MeasurementValidationError, "TEMPERATURE.*finite"),
        ("TEMPERATURE", float("inf"), MeasurementValidationError, "TEMPERATURE.*finite"),
        ("TEMPERATURE", float("-inf"), MeasurementValidationError, "TEMPERATURE.*finite"),
        ("CUSTOM", 1, MeasurementConfigurationError, "CUSTOM.*UNKNOWN_TYPE"),
    ],
)
def test_save_validates_all_values_before_writing(uow, code, value, error, message):
    first = ("STATUS", "ready") if code == "TEMPERATURE" else ("TEMPERATURE", 21)
    reading = make_reading(first, (code, value))
    with pytest.raises(error, match=message):
        MeasurementService(Mock(return_value=uow)).save(reading)
    uow.measurements.save.assert_not_called()
    uow.commit.assert_not_called()


@pytest.fixture
def service_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_FILE", tmp_path / "monitoring.db")
    initialize_database()
    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute("INSERT INTO data_types (code, name) VALUES ('INTEGER', 'Integer')")
        connection.execute(
            "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
            "VALUES (?, ?, (SELECT id FROM sensor_types WHERE code = 'DHT'), ?)",
            ("SENSOR_1", "Test sensor", MEASURED_AT.isoformat()),
        )
        for code, data_type in (("COUNT", "INTEGER"), ("STATUS", "TEXT")):
            measurement_type_id = connection.execute(
                "INSERT INTO measurement_types (code, name, data_type_id) "
                "VALUES (?, ?, (SELECT id FROM data_types WHERE code = ?))",
                (code, code, data_type),
            ).lastrowid
            connection.execute(
                "INSERT INTO sensor_type_measurement_types (sensor_type_id, measurement_type_id) "
                "VALUES ((SELECT id FROM sensor_types WHERE code = 'DHT'), ?)",
                (measurement_type_id,),
            )
        uow.commit()


@pytest.mark.parametrize("integer", [-(2 ** 63), 2 ** 63 - 1])
def test_save_commits_supported_values(service_database, integer):
    reading = make_reading(("TEMPERATURE", 21.5), ("COUNT", integer), ("STATUS", "ready"))
    reading_id = MeasurementService().save(reading)
    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT id FROM readings").fetchall() == [(reading_id,)]
        assert connection.execute(
            "SELECT mt.code, mv.value, typeof(mv.value) FROM measurement_values AS mv "
            "JOIN measurement_types AS mt ON mt.id = mv.measurement_type_id "
            "WHERE mv.reading_id = ? ORDER BY mt.code",
            (reading_id,),
        ).fetchall() == [
            ("COUNT", integer, "integer"),
            ("STATUS", "ready", "text"),
            ("TEMPERATURE", 21.5, "real"),
        ]


def assert_no_reading_rows():
    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT COUNT(*) FROM readings").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM measurement_values").fetchone() == (0,)


def test_save_rolls_back_partial_write_on_database_error(service_database):
    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute(
            """
            CREATE TRIGGER reject_second_value
            BEFORE INSERT ON measurement_values
            WHEN EXISTS (
                SELECT 1 FROM measurement_values WHERE reading_id = NEW.reading_id
            )
            BEGIN
                SELECT RAISE(ABORT, 'second value rejected');
            END
            """
        )
        uow.commit()

    reading = make_reading(("TEMPERATURE", 21.5), ("COUNT", 3))
    with pytest.raises(sqlite3.IntegrityError, match="second value rejected"):
        MeasurementService().save(reading)
    assert_no_reading_rows()


@pytest.mark.parametrize("code", ["COUNT", "TEMPERATURE"])
@pytest.mark.parametrize("integer", [-(2 ** 63) - 1, 2 ** 63, 10 ** 1000])
def test_save_rolls_back_when_integer_exceeds_sqlite_range(service_database, code, integer):
    reading = make_reading(("STATUS", "ready"), (code, integer))
    with pytest.raises(OverflowError):
        MeasurementService().save(reading)
    assert_no_reading_rows()
