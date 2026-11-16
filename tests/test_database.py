import pytest

import database


TABLES = {
    "sensor_types",
    "data_types",
    "units",
    "sensors",
    "measurement_types",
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


def test_initialize_creates_schema(isolated_database):
    assert not isolated_database.parent.exists()

    database.initialize_database()

    assert isolated_database.is_file()

    with database.get_connection() as connection:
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
            "idx_readings_sensors_measured_at": "readings",
            "idx_measuremt_values_type": "measurement_values",
        }

        reading_columns = [
            row[2]
            for row in connection.execute(
                "PRAGMA index_info('idx_readings_sensors_measured_at')"
            )
        ]
        value_columns = [
            row[2]
            for row in connection.execute(
                "PRAGMA index_info('idx_measuremt_values_type')"
            )
        ]

        assert reading_columns == ["sensor_id", "measured_at"]
        assert value_columns == ["measurement_type_id"]


def test_initialize_is_idempotent(isolated_database):
    database.initialize_database()

    with database.get_connection() as connection:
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

    database.initialize_database()

    with database.get_connection() as connection:
        assert connection.execute(
            "SELECT id, code, name FROM sensor_types ORDER BY id"
        ).fetchall() == original_rows

        assert connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "ORDER BY type, name"
        ).fetchall() == original_schema


def test_initialize_leaves_tables_empty(isolated_database):
    database.initialize_database()

    with database.get_connection() as connection:
        for table in sorted(TABLES):
            # Table names come from the fixed list above, not user input.
            count = connection.execute(
                'SELECT COUNT(*) FROM "{}"'.format(table)
            ).fetchone()[0]

            assert count == 0, table


def test_get_connection_commits_changes(isolated_database):
    database.initialize_database()

    with database.get_connection() as connection:
        connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("DHT", "Temperature and humidity sensor"),
        )

    with database.get_connection() as connection:
        rows = connection.execute(
            "SELECT code, name FROM sensor_types"
        ).fetchall()

    assert rows == [("DHT", "Temperature and humidity sensor")]


def test_get_connection_rolls_back_on_error(isolated_database):
    database.initialize_database()

    with database.get_connection() as connection:
        connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
            ("EXISTING", "Previously committed"),
        )

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with database.get_connection() as connection:
            connection.executemany(
                "INSERT INTO sensor_types (code, name) VALUES (?, ?)",
                [
                    ("NEW_1", "First new sensor type"),
                    ("NEW_2", "Second new sensor type"),
                ],
            )
            raise RuntimeError("Simulated failure")

    with database.get_connection() as connection:
        rows = connection.execute(
            "SELECT code FROM sensor_types ORDER BY code"
        ).fetchall()

    assert rows == [("EXISTING",)]


def test_get_connection_enables_foreign_keys(isolated_database):
    # Foreign key enforcement must be enabled separately on every connection.
    for _ in range(2):
        with database.get_connection() as connection:
            enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]

            assert enabled == 1
