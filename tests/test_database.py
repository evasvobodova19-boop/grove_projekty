import sqlite3
from pathlib import Path
from unittest.mock import Mock, call

import pytest

import database
import database_initializer
import unit_of_work
from database_initializer import initialize_database
from unit_of_work import UnitOfWork


TABLES = {
    "sensor_types",
    "data_types",
    "units",
    "sensors",
    "measurement_types",
    "sensor_type_measurement_types",
    "readings",
    "measurement_values",
}


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    database_file = data_dir / "monitoring.db"

    monkeypatch.setattr(database, "DATA_DIR", data_dir)
    monkeypatch.setattr(database, "DATABASE_FILE", database_file)

    return database_file


@pytest.fixture
def reading_and_measurement_type(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        sensor_type_id = connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("DHT", "Temperature and humidity sensor"),
        ).lastrowid
        sensor_id = connection.execute(
            "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
            "VALUES (?, ?, ?, ?)",
            ("DHT_1", "Room sensor", sensor_type_id, "2026-01-01T00:00:00"),
        ).lastrowid
        reading_id = connection.execute(
            "INSERT INTO readings (sensor_id, measured_at, created_at) "
            "VALUES (?, ?, ?)",
            (sensor_id, "2026-01-01T00:00:00", "2026-01-01T00:00:00"),
        ).lastrowid
        data_type_id = connection.execute(
            "INSERT INTO data_types (code, name) VALUES (?, ?)",
            ("REAL", "Real number"),
        ).lastrowid
        measurement_type_id = connection.execute(
            "INSERT INTO measurement_types (code, name, data_type_id) "
            "VALUES (?, ?, ?)",
            ("TEMPERATURE", "Temperature", data_type_id),
        ).lastrowid
        uow.commit()

    return reading_id, measurement_type_id


@pytest.mark.parametrize(
    "use_null, error_message",
    [
        pytest.param(
            True, r"NOT NULL constraint failed: measurement_values\.measurement_type_id",
            id="null-type",
        ),
        pytest.param(False, "FOREIGN KEY constraint failed", id="nonexistent-type"),
    ],
)
def test_measurement_value_rejects_invalid_type(
    reading_and_measurement_type, use_null, error_message
):
    reading_id, measurement_type_id = reading_and_measurement_type
    invalid_type_id = None if use_null else measurement_type_id + 1

    with UnitOfWork() as uow:
        connection = uow.connection
        with pytest.raises(sqlite3.IntegrityError, match=error_message):
            connection.execute(
                "INSERT INTO measurement_values "
                "(reading_id, measurement_type_id, value) VALUES (?, ?, ?)",
                (reading_id, invalid_type_id, 21.5),
            )


def test_measurement_value_accepts_existing_type(reading_and_measurement_type):
    reading_id, measurement_type_id = reading_and_measurement_type

    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute(
            "INSERT INTO measurement_values "
            "(reading_id, measurement_type_id, value) VALUES (?, ?, ?)",
            (reading_id, measurement_type_id, 21.5),
        )
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute(
            "SELECT reading_id, measurement_type_id, value FROM measurement_values"
        ).fetchall() == [(reading_id, measurement_type_id, 21.5)]


def test_create_schema_creates_schema(isolated_database):
    assert not isolated_database.parent.exists()

    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    assert isolated_database.is_file()

    with UnitOfWork() as uow:
        connection = uow.connection
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert tables == TABLES

        indexes = dict(connection.execute(
            "SELECT name, tbl_name FROM sqlite_master "
            "WHERE type = 'index' AND sql IS NOT NULL"
        ))
        assert indexes == {
            "idx_readings_sensor_id_measured_at": "readings",
            "idx_measurement_values_measurement_type_id": "measurement_values",
        }

        reading_columns = [
            row[2]
            for row in connection.execute(
                "PRAGMA index_info('idx_readings_sensor_id_measured_at')"
            )
        ]
        value_columns = [
            row[2]
            for row in connection.execute(
                "PRAGMA index_info('idx_measurement_values_measurement_type_id')"
            )
        ]

        assert reading_columns == ["sensor_id", "measured_at"]
        assert value_columns == ["measurement_type_id"]


def test_create_schema_is_idempotent(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("DHT", "Temperature and humidity sensor"),
        )
        original_rows = connection.execute(
            "SELECT id, code, name FROM sensor_types ORDER BY id"
        ).fetchall()
        original_schema = connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "ORDER BY type, name"
        ).fetchall()
        uow.commit()

    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute(
            "SELECT id, code, name FROM sensor_types ORDER BY id"
        ).fetchall() == original_rows

        assert connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "ORDER BY type, name"
        ).fetchall() == original_schema


def test_create_schema_leaves_tables_empty(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        for table in sorted(TABLES):
            # Table names come from the fixed list above, not user input.
            count = connection.execute(
                'SELECT COUNT(*) FROM "{}"'.format(table)
            ).fetchone()[0]

            assert count == 0, table


def test_sensor_type_measurement_mapping_constraints(initialized_database):
    with UnitOfWork() as uow:
        connection = uow.connection
        sensor_type_id = connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES ('TEST', 'Test sensor')"
        ).lastrowid
        data_type_id = connection.execute(
            "INSERT INTO data_types (code, name) VALUES ('REAL', 'Real number')"
        ).lastrowid
        measurement_type_id = connection.execute(
            "INSERT INTO measurement_types (code, name, data_type_id) "
            "VALUES ('TEST', 'Test measurement', ?)", (data_type_id,)
        ).lastrowid
        insert_mapping = (
            "INSERT INTO sensor_type_measurement_types (sensor_type_id, measurement_type_id) "
            "VALUES (?, ?)"
        )
        connection.execute(insert_mapping, (sensor_type_id, measurement_type_id))

        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
            connection.execute(insert_mapping, (sensor_type_id, measurement_type_id))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            connection.execute(insert_mapping, (sensor_type_id + 1, measurement_type_id))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            connection.execute(insert_mapping, (sensor_type_id, measurement_type_id + 1))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            connection.execute("DELETE FROM sensor_types WHERE id = ?", (sensor_type_id,))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            connection.execute(
                "DELETE FROM measurement_types WHERE id = ?", (measurement_type_id,)
            )


def measurement_mappings(connection):
    return connection.execute(
        "SELECT sensor_types.code, measurement_types.code "
        "FROM sensor_type_measurement_types AS mapping "
        "JOIN sensor_types ON sensor_types.id = mapping.sensor_type_id "
        "JOIN measurement_types ON measurement_types.id = mapping.measurement_type_id "
        "ORDER BY sensor_types.code, measurement_types.code"
    ).fetchall()


def test_initialize_and_seed_preserve_custom_mappings(isolated_database):
    initialize_database()
    with UnitOfWork() as uow:
        connection = uow.connection
        assert measurement_mappings(connection) == [("DHT", "HUMIDITY"), ("DHT", "TEMPERATURE")]
        connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES ('CUSTOM', 'Custom sensor')"
        )
        connection.execute(
            "INSERT INTO sensor_type_measurement_types (sensor_type_id, measurement_type_id) "
            "VALUES ((SELECT id FROM sensor_types WHERE code = 'CUSTOM'), "
            "(SELECT id FROM measurement_types WHERE code = 'TEMPERATURE'))"
        )
        uow.commit()

    initialize_database()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert measurement_mappings(connection) == [
            ("CUSTOM", "TEMPERATURE"), ("DHT", "HUMIDITY"), ("DHT", "TEMPERATURE")
        ]


@pytest.mark.parametrize("fail_seed", [False, True], ids=["success", "seed-failure"])
def test_initialize_existing_database(isolated_database, fail_seed):
    original_schema = Path(__file__).with_name("fixtures") / "schema_before_sensor_type_measurements.sql"
    with UnitOfWork() as uow:
        connection = uow.connection
        # This fixed fixture contains only plain CREATE TABLE and CREATE INDEX statements.
        for statement in original_schema.read_text(encoding="utf-8").strip().rstrip(";").split(";"):
            connection.execute(statement)
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        assert {row[0] for row in tables} == TABLES - {"sensor_type_measurement_types"}
        connection.execute(
            "INSERT INTO sensor_types (id, code, name) VALUES (10, 'DHT', 'Original DHT')"
        )
        connection.execute(
            "INSERT INTO data_types (id, code, name) VALUES (20, 'REAL', 'Original real')"
        )
        connection.execute(
            "INSERT INTO measurement_types (id, code, name, data_type_id)"
            " VALUES (30, 'TEMPERATURE', 'Original temperature', 20)"
        )
        connection.execute(
            "INSERT INTO sensors (id, code, name, sensor_type_id, created_at)"
            " VALUES (40, 'DHT_1', 'Original sensor', 10, '2026-01-01T00:00:00')"
        )
        connection.execute(
            "INSERT INTO readings (id, sensor_id, measured_at, created_at)"
            " VALUES (50, 40, '2026-01-01T01:00:00', '2026-01-01T01:00:01')"
        )
        connection.execute(
            "INSERT INTO measurement_values (id, reading_id, measurement_type_id, value)"
            " VALUES (60, 50, 30, 21.5)"
        )
        historical_rows = {
            table: connection.execute('SELECT * FROM "{}"'.format(table)).fetchall()
            for table in ("sensors", "readings", "measurement_values")
        }
        if fail_seed:
            connection.execute("""
                CREATE TRIGGER reject_humidity
                BEFORE INSERT ON measurement_types
                WHEN NEW.code = 'HUMIDITY'
                BEGIN
                    SELECT RAISE(ABORT, 'seed rejected');
                END
            """)
            original_database = list(connection.iterdump())
        uow.commit()

    if fail_seed:
        with pytest.raises(sqlite3.IntegrityError, match="seed rejected"):
            initialize_database()

        with UnitOfWork() as uow:
            assert list(uow.connection.iterdump()) == original_database
        return

    initialize_database()

    with UnitOfWork() as uow:
        connection = uow.connection
        for table, rows in historical_rows.items():
            assert connection.execute('SELECT * FROM "{}"'.format(table)).fetchall() == rows
        assert connection.execute(
            "SELECT id, name FROM sensor_types WHERE code = 'DHT'"
        ).fetchone() == (10, "Original DHT")
        assert connection.execute(
            "SELECT id, name FROM measurement_types WHERE code = 'TEMPERATURE'"
        ).fetchone() == (30, "Original temperature")
        assert measurement_mappings(connection) == [("DHT", "HUMIDITY"), ("DHT", "TEMPERATURE")]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_initialize_rolls_back_partial_schema(isolated_database):
    with UnitOfWork() as uow:
        # The last CREATE INDEX fails after the tables and first index are created.
        uow.connection.execute("CREATE TABLE idx_measurement_values_measurement_type_id (id)")
        original_database = list(uow.connection.iterdump())
        uow.commit()

    with pytest.raises(sqlite3.OperationalError, match="idx_measurement_values_measurement_type_id"):
        initialize_database()

    with UnitOfWork() as uow:
        assert list(uow.connection.iterdump()) == original_database


def test_initialize_rolls_back_new_schema_and_seed_together(isolated_database, monkeypatch):
    seed_database = database_initializer.seed_database

    def seed_then_fail(connection):
        seed_database(connection)
        raise RuntimeError("seed failed")

    monkeypatch.setattr(database_initializer, "seed_database", seed_then_fail)

    with pytest.raises(RuntimeError, match="seed failed"):
        initialize_database()

    with UnitOfWork() as uow:
        assert uow.connection.execute("SELECT name FROM sqlite_master").fetchall() == []


def test_sensor_rejects_nonexistent_sensor_type(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute(
            "SELECT COUNT(*) FROM sensor_types WHERE id = ?", (999,)
        ).fetchone()[0] == 0

        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            connection.execute(
                "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
                "VALUES (?, ?, ?, ?)",
                ("INVALID_SENSOR", "Invalid sensor", 999, "2026-01-01T00:00:00"),
            )

        assert connection.execute(
            "SELECT COUNT(*) FROM sensors"
        ).fetchone()[0] == 0


def test_cannot_delete_sensor_type_used_by_sensor(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        sensor_type_id = connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("DHT", "Temperature and humidity sensor"),
        ).lastrowid
        sensor_id = connection.execute(
            "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
            "VALUES (?, ?, ?, ?)",
            ("DHT_1", "Room sensor", sensor_type_id, "2026-01-01T00:00:00"),
        ).lastrowid
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        with pytest.raises(
            sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"
        ):
            connection.execute(
                "DELETE FROM sensor_types WHERE id = ?", (sensor_type_id,)
            )

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute(
            "SELECT code, name FROM sensor_types WHERE id = ?",
            (sensor_type_id,),
        ).fetchone() == ("DHT", "Temperature and humidity sensor")
        assert connection.execute(
            "SELECT code, sensor_type_id FROM sensors WHERE id = ?",
            (sensor_id,),
        ).fetchone() == ("DHT_1", sensor_type_id)


def test_sensor_active_check_constraint(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        sensor_type_id = connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("DHT", "Temperature and humidity sensor"),
        ).lastrowid

        for active in (0, 1):
            connection.execute(
                "INSERT INTO sensors "
                "(code, name, sensor_type_id, active, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    "DHT_{}".format(active), "Room sensor", sensor_type_id,
                    active, "2026-01-01T00:00:00",
                ),
            )

        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            connection.execute(
                "INSERT INTO sensors "
                "(code, name, sensor_type_id, active, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    "DHT_INVALID", "Invalid sensor", sensor_type_id,
                    2, "2026-01-01T00:00:00",
                ),
            )
        uow.commit()

    with UnitOfWork() as uow:
        connection = uow.connection
        rows = connection.execute(
            "SELECT code, active FROM sensors ORDER BY code"
        ).fetchall()

    assert rows == [("DHT_0", 0), ("DHT_1", 1)]


@pytest.fixture
def initialized_database(isolated_database):
    with UnitOfWork() as uow:
        database.create_schema(uow.connection)
        uow.commit()


@pytest.mark.parametrize(
    "first, second", [("sensors", "measurements"), ("measurements", "sensors")]
)
def test_unit_of_work_creates_repositories_only_on_first_access(monkeypatch, first, second):
    connection = Mock(spec=sqlite3.Connection)
    constructors = {"sensors": Mock(), "measurements": Mock()}
    monkeypatch.setattr(unit_of_work, "open_connection", lambda: connection)
    monkeypatch.setattr(unit_of_work, "SensorRepository", constructors["sensors"])
    monkeypatch.setattr(unit_of_work, "MeasurementRepository", constructors["measurements"])
    uow = UnitOfWork()

    for name in constructors:
        with pytest.raises(RuntimeError, match="no active connection"):
            getattr(uow, name)

    with uow:
        for constructor in constructors.values():
            constructor.assert_not_called()

        assert getattr(uow, first) is constructors[first].return_value
        constructors[second].assert_not_called()
        assert getattr(uow, second) is constructors[second].return_value

        for name, constructor in constructors.items():
            assert getattr(uow, name) is constructor.return_value
            constructor.assert_called_once_with(uow.connection)


def test_unit_of_work_commit_finishes_transaction(initialized_database):
    uow = UnitOfWork()
    with uow:
        connection = uow.connection
        connection.execute("INSERT INTO sensor_types (code, name) VALUES ('DHT', 'DHT')")
        uow.commit()

        with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
            connection.execute("BEGIN")
        with pytest.raises(RuntimeError, match="no active connection"):
            uow.commit()

    with pytest.raises(RuntimeError, match="entered once"):
        with uow:
            pytest.fail("A second transaction was opened")

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT code FROM sensor_types").fetchall() == [("DHT",)]


@pytest.mark.parametrize(
    "fail_rollback, fail_close",
    [
        pytest.param(False, False, id="cleanup-succeeds"),
        pytest.param(True, False, id="rollback-fails"),
        pytest.param(True, True, id="rollback-and-close-fail"),
    ],
)
def test_unit_of_work_commit_failure_ends_transaction(monkeypatch, fail_rollback, fail_close):
    connection = Mock(spec=sqlite3.Connection)
    commit_error = sqlite3.OperationalError("Commit failed")
    connection.commit.side_effect = commit_error
    if fail_rollback:
        connection.rollback.side_effect = sqlite3.OperationalError("Rollback failed")
    if fail_close:
        connection.close.side_effect = sqlite3.OperationalError("Close failed")
    monkeypatch.setattr(unit_of_work, "open_connection", lambda: connection)

    with UnitOfWork() as uow:
        _ = uow.sensors, uow.measurements
        with pytest.raises(sqlite3.OperationalError) as exc_info:
            uow.commit()

        assert exc_info.value is commit_error
        with pytest.raises(RuntimeError, match="no active connection"):
            _ = uow.connection
        with pytest.raises(RuntimeError, match="no active connection"):
            uow.commit()
        for name in ("sensors", "measurements"):
            with pytest.raises(RuntimeError, match="no active connection"):
                getattr(uow, name)

    with pytest.raises(RuntimeError, match="entered once"):
        with uow:
            pytest.fail("A second transaction was opened")

    assert connection.mock_calls == [call.execute("BEGIN"), call.commit(), call.rollback(), call.close()]


def test_unit_of_work_rolls_back_and_closes_without_commit(initialized_database):
    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute("INSERT INTO sensor_types (code, name) VALUES ('DHT', 'DHT')")

    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        connection.execute("SELECT 1")
    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT code FROM sensor_types").fetchall() == []


def test_unit_of_work_rolls_back_and_closes_on_error(initialized_database):
    with pytest.raises(RuntimeError, match="Simulated failure"):
        with UnitOfWork() as uow:
            connection = uow.connection
            connection.execute("INSERT INTO sensor_types (code, name) VALUES ('DHT', 'DHT')")
            raise RuntimeError("Simulated failure")

    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        connection.execute("SELECT 1")
    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT code FROM sensor_types").fetchall() == []


def test_unit_of_work_instances_use_independent_connections(initialized_database):
    with UnitOfWork() as writer:
        writer.connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES ('DHT', 'DHT')"
        )
        with UnitOfWork() as reader:
            assert reader.connection is not writer.connection
            assert reader.connection.execute("SELECT code FROM sensor_types").fetchall() == []

        assert writer.connection.execute("SELECT code FROM sensor_types").fetchall() == [("DHT",)]
        writer.commit()


@pytest.mark.parametrize("_attempt", [1, 2])
def test_unit_of_work_enforces_foreign_keys(initialized_database, _attempt):
    with UnitOfWork() as uow:
        assert uow.connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            uow.connection.execute(
                "INSERT INTO sensors (code, name, sensor_type_id, created_at) "
                "VALUES ('DHT', 'DHT', 999, '2026-01-01T00:00:00')"
            )
