from datetime import datetime, timedelta

import pytest

import config
import database
from database_initializer import initialize_database
from sensor_registration import register_sensors
from unit_of_work import UnitOfWork


@pytest.fixture
def configured_sensors(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_FILE", tmp_path / "monitoring.db")
    initialize_database()

    sensors = {
        "DHT_TEST": {
            "name": "Configured sensor",
            "type_code": "DHT",
            "port": 7,
            "hardware_type": 0,
            "enabled": True,
        }
    }
    monkeypatch.setattr(config, "SENSORS", sensors)
    return sensors


@pytest.mark.parametrize("enabled", [True, False])
def test_registers_new_sensor_as_active(configured_sensors, enabled):
    configured_sensors["DHT_TEST"]["enabled"] = enabled

    register_sensors()

    with UnitOfWork() as uow:
        connection = uow.connection
        code, name, type_code, active, created_at = connection.execute(
            "SELECT sensors.code, sensors.name, sensor_types.code, active, created_at "
            "FROM sensors JOIN sensor_types ON sensor_types.id = sensors.sensor_type_id"
        ).fetchone()

    assert (code, name, type_code, active) == ("DHT_TEST", "Configured sensor", "DHT", 1)
    assert datetime.fromisoformat(created_at).utcoffset() == timedelta(0)


def test_repeated_registration_keeps_single_sensor(configured_sensors):
    register_sensors()
    register_sensors()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute("SELECT code FROM sensors").fetchall() == [("DHT_TEST",)]


@pytest.mark.parametrize("configured_type", ["DHT", "UNKNOWN"])
def test_preserves_existing_sensor(configured_sensors, configured_type):
    configured_sensors["DHT_TEST"]["type_code"] = configured_type
    with UnitOfWork() as uow:
        connection = uow.connection
        type_id = connection.execute(
            "INSERT INTO sensor_types (code, name) VALUES ('OTHER', 'Other')"
        ).lastrowid
        existing_sensor = ("DHT_TEST", "Stored name", type_id, 0, "2026-01-01T00:00:00")
        connection.execute(
            "INSERT INTO sensors (code, name, sensor_type_id, active, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            existing_sensor,
        )
        uow.commit()

    register_sensors()

    with UnitOfWork() as uow:
        connection = uow.connection
        assert connection.execute(
            "SELECT code, name, sensor_type_id, active, created_at FROM sensors"
        ).fetchall() == [existing_sensor]


def test_unknown_sensor_type_rolls_back_registration(configured_sensors):
    configured_sensors["UNKNOWN_SENSOR"] = dict(
        configured_sensors["DHT_TEST"], type_code="UNKNOWN_TYPE"
    )

    with pytest.raises(ValueError, match="Unknown sensor type 'UNKNOWN_TYPE' for sensor 'UNKNOWN_SENSOR'"):
        register_sensors()

    with UnitOfWork() as uow:
        assert uow.connection.execute("SELECT code FROM sensors").fetchall() == []
        assert uow.connection.execute("SELECT code FROM sensor_types").fetchall() == [("DHT",)]
        assert uow.connection.execute(
            "SELECT COUNT(*) FROM sensor_type_measurement_types"
        ).fetchone() == (2,)
