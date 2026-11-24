import pytest

import database
from database_initializer import initialize_database
from sensor_models import MeasurementTypeDefinition, SensorDefinition
from sensor_repository import SensorRepository
from unit_of_work import UnitOfWork


@pytest.fixture
def seeded_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_FILE", tmp_path / "monitoring.db")
    initialize_database()


def insert_sensor(connection, active=1, type_code="DHT"):
    connection.execute(
        "INSERT INTO sensors (code, name, sensor_type_id, active, created_at) "
        "VALUES ('SENSOR_1', 'Test sensor', "
        "(SELECT id FROM sensor_types WHERE code = ?), ?, '2026-01-01T00:00:00')",
        (type_code, active),
    )


@pytest.mark.parametrize("active", [True, False])
def test_get_by_code_loads_dht_configuration(seeded_database, active):
    with UnitOfWork() as uow:
        connection = uow.connection
        insert_sensor(connection, active=active)
        uow.commit()

    with UnitOfWork() as uow:
        sensor = SensorRepository(uow.connection).get_by_code("SENSOR_1")

    assert sensor.active is active
    assert sensor == SensorDefinition(
        code="SENSOR_1",
        active=active,
        sensor_type_code="DHT",
        measurement_types=(
            MeasurementTypeDefinition("HUMIDITY", "REAL", "PERCENT"),
            MeasurementTypeDefinition("TEMPERATURE", "REAL", "CELSIUS"),
        ),
    )


def test_get_by_code_returns_none_for_unknown_sensor(seeded_database):
    with UnitOfWork() as uow:
        insert_sensor(uow.connection)
        repository = SensorRepository(uow.connection)
        assert repository.get_by_code("UNKNOWN") is None
        assert repository.get_by_code("SENSOR_1' OR 1=1 --") is None


def test_get_by_code_returns_empty_tuple_without_supported_types(seeded_database):
    with UnitOfWork() as uow:
        connection = uow.connection
        connection.execute("INSERT INTO sensor_types (code, name) VALUES ('OTHER', 'Other')")
        insert_sensor(connection, type_code="OTHER")

        assert SensorRepository(connection).get_by_code("SENSOR_1") == SensorDefinition(
            "SENSOR_1", True, "OTHER", ()
        )


def test_get_by_code_loads_text_measurement_without_unit(seeded_database):
    with UnitOfWork() as uow:
        connection = uow.connection
        insert_sensor(connection)
        measurement_type_id = connection.execute(
            "INSERT INTO measurement_types (code, name, data_type_id) "
            "VALUES ('STATUS', 'Status', (SELECT id FROM data_types WHERE code = 'TEXT'))"
        ).lastrowid
        connection.execute(
            "INSERT INTO sensor_type_measurement_types (sensor_type_id, measurement_type_id) "
            "VALUES ((SELECT id FROM sensor_types WHERE code = 'DHT'), ?)",
            (measurement_type_id,),
        )

        sensor = SensorRepository(connection).get_by_code("SENSOR_1")

    assert sensor.measurement_types == (
        MeasurementTypeDefinition("HUMIDITY", "REAL", "PERCENT"),
        MeasurementTypeDefinition("STATUS", "TEXT", None),
        MeasurementTypeDefinition("TEMPERATURE", "REAL", "CELSIUS"),
    )


def test_repository_leaves_connection_and_transaction_with_caller(seeded_database):
    def row_factory(cursor, row):
        return row[0]

    with UnitOfWork() as uow:
        connection = uow.connection
        connection.row_factory = row_factory
        insert_sensor(connection)

        sensor = SensorRepository(connection).get_by_code("SENSOR_1")
        assert sensor.code == "SENSOR_1"
        assert connection.in_transaction
        assert connection.row_factory is row_factory
        assert connection.execute("SELECT code FROM sensors").fetchone() == "SENSOR_1"

    with UnitOfWork() as uow:
        assert SensorRepository(uow.connection).get_by_code("SENSOR_1") is None
