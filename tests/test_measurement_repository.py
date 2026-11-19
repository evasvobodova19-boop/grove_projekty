import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest

import database
from database_seed import seed_database
from measurement_models import MeasurementValue, SensorReading
from measurement_repository import MeasurementRepository
from unit_of_work import UnitOfWork


MEASURED_AT = datetime(2026, 1, 1, 14, tzinfo=timezone(timedelta(hours=2)))
TEMPERATURE = MeasurementValue("TEMPERATURE", 21.5)
HUMIDITY = MeasurementValue("HUMIDITY", 48)


@pytest.fixture
def measurement_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_FILE", tmp_path / "monitoring.db")
    database.initialize_database()
    seed_database()
    with database.get_connection() as connection:
        connection.execute(
            "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
            "VALUES (?, ?, (SELECT id FROM sensor_types WHERE code = ?), ?)",
            ("SENSOR_1", "Test sensor", "DHT", MEASURED_AT.isoformat()),
        )


def row_counts(connection):
    return connection.execute(
        "SELECT (SELECT COUNT(*) FROM readings), (SELECT COUNT(*) FROM measurement_values)"
    ).fetchone()


def test_save_stores_reading_and_values(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE, HUMIDITY))
    with database.get_connection() as connection:
        reading_id = MeasurementRepository(connection).save(reading)
        assert isinstance(reading_id, int)
        assert connection.execute(
            "SELECT r.id, s.code FROM readings AS r JOIN sensors AS s ON s.id = r.sensor_id"
        ).fetchall() == [(reading_id, "SENSOR_1")]
        assert connection.execute(
            "SELECT mv.reading_id, mt.code, mv.value, typeof(mv.value) "
            "FROM measurement_values AS mv "
            "JOIN measurement_types AS mt ON mt.id = mv.measurement_type_id "
            "ORDER BY mt.code"
        ).fetchall() == [
            (reading_id, "HUMIDITY", 48, "integer"),
            (reading_id, "TEMPERATURE", 21.5, "real"),
        ]


def test_save_stores_only_supplied_values(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE,))
    with database.get_connection() as connection:
        reading_id = MeasurementRepository(connection).save(reading)
        assert row_counts(connection) == (1, 1)
        assert connection.execute(
            "SELECT mv.reading_id, mt.code, mv.value FROM measurement_values AS mv "
            "JOIN measurement_types AS mt ON mt.id = mv.measurement_type_id"
        ).fetchall() == [(reading_id, "TEMPERATURE", 21.5)]


def test_save_leaves_application_validation_to_caller(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (MeasurementValue("TEMPERATURE", "warm"),))
    with database.get_connection() as connection:
        connection.execute("UPDATE sensors SET active = 0 WHERE code = ?", ("SENSOR_1",))
        connection.execute("DELETE FROM sensor_type_measurement_types")
        reading_id = MeasurementRepository(connection).save(reading)
        assert connection.execute(
            "SELECT value, typeof(value) FROM measurement_values WHERE reading_id = ?",
            (reading_id,),
        ).fetchall() == [("warm", "text")]


@pytest.mark.parametrize(
    "sensor_code, values, error",
    [
        ("MISSING_SENSOR", (TEMPERATURE,), "Unknown sensor code: 'MISSING_SENSOR'"),
        (
            "SENSOR_1",
            (TEMPERATURE, MeasurementValue("MISSING_TYPE", 1)),
            "Unknown measurement type code: 'MISSING_TYPE'",
        ),
    ],
)
def test_save_rejects_unknown_codes_before_writing(measurement_database, sensor_code, values, error):
    reading = SensorReading(sensor_code, MEASURED_AT, values)
    with closing(database.open_connection()) as connection:
        with pytest.raises(LookupError, match=error):
            MeasurementRepository(connection).save(reading)
        assert not connection.in_transaction
        assert row_counts(connection) == (0, 0)
        connection.rollback()
    with closing(database.open_connection()) as observer:
        assert row_counts(observer) == (0, 0)


def test_save_stores_measurement_and_creation_times_in_utc(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE,))
    with database.get_connection() as connection:
        before = datetime.now(timezone.utc)
        reading_id = MeasurementRepository(connection).save(reading)
        after = datetime.now(timezone.utc)
        measured_at, created_at = connection.execute(
            "SELECT measured_at, created_at FROM readings WHERE id = ?", (reading_id,)
        ).fetchone()
    assert measured_at == "2026-01-01T12:00:00+00:00"
    created = datetime.fromisoformat(created_at)
    assert created_at.endswith("+00:00")
    assert created_at == created.isoformat()
    assert before <= created <= after


def test_save_leaves_commit_and_connection_to_caller(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE, HUMIDITY))
    with closing(database.open_connection()) as connection:
        with closing(database.open_connection()) as observer:
            connection.execute("BEGIN")
            connection.row_factory = lambda cursor, row: row[0]
            row_factory = connection.row_factory
            MeasurementRepository(connection).save(reading)
            assert connection.in_transaction
            assert connection.row_factory is row_factory
            assert connection.execute("SELECT COUNT(*) FROM readings").fetchone() == 1
            assert row_counts(observer) == (0, 0)
            connection.commit()
            assert row_counts(observer) == (1, 2)


def test_caller_can_roll_back_successful_save(measurement_database):
    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE, HUMIDITY))
    with closing(database.open_connection()) as connection:
        connection.execute("BEGIN")
        MeasurementRepository(connection).save(reading)
        assert row_counts(connection) == (1, 2)
        connection.rollback()
    with closing(database.open_connection()) as observer:
        assert row_counts(observer) == (0, 0)


@pytest.mark.parametrize("use_unit_of_work", [False, True], ids=["explicit", "unit-of-work"])
def test_rollback_removes_partial_write(measurement_database, use_unit_of_work):
    with database.get_connection() as connection:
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

    reading = SensorReading("SENSOR_1", MEASURED_AT, (TEMPERATURE, HUMIDITY))

    def save_and_check_partial_write(connection):
        try:
            MeasurementRepository(connection).save(reading)
        except sqlite3.IntegrityError:
            assert connection.in_transaction
            assert row_counts(connection) == (1, 1)
            raise

    if use_unit_of_work:
        with pytest.raises(sqlite3.IntegrityError, match="second value rejected"):
            with UnitOfWork() as uow:
                save_and_check_partial_write(uow.connection)
    else:
        with closing(database.open_connection()) as connection:
            connection.execute("BEGIN")
            with pytest.raises(sqlite3.IntegrityError, match="second value rejected"):
                save_and_check_partial_write(connection)
            connection.rollback()

    with closing(database.open_connection()) as observer:
        assert row_counts(observer) == (0, 0)
