import logging
from datetime import datetime, timezone
from unittest.mock import Mock, call

import pytest

import database
from database_initializer import initialize_database
from measurement_models import MeasurementValue, SensorReading
from measurement_runner import MeasurementRunner
from measurement_service import MeasurementService
from sensor_reader import SensorReadError, SensorReader
from sensor_registration import register_sensors
from unit_of_work import UnitOfWork


@pytest.mark.parametrize("failing_component", ["reader", "display", "both_display_calls", "save"])
def test_runner_reports_error_and_continues(failing_component, caplog):
    reading = SensorReading(
        "TEST", datetime.now(timezone.utc), (MeasurementValue("HUMIDITY", 61),)
    )
    reader = Mock(spec=SensorReader)
    show_measurement = Mock()
    show_error = Mock()
    save = Mock()
    interrupt = KeyboardInterrupt()
    sleep = Mock(side_effect=[None, interrupt])
    events = Mock()
    events.attach_mock(reader, "reader")
    events.attach_mock(show_measurement, "show_measurement")
    events.attach_mock(show_error, "show_error")
    events.attach_mock(save, "save")
    events.attach_mock(sleep, "sleep")

    if failing_component == "reader":
        reader.read.side_effect = [SensorReadError("read failed"), reading]
        first_cycle_calls = [call.show_error()]
        expected_log = "Measurement error: read failed"
    else:
        reader.read.return_value = reading
        first_cycle_calls = [call.show_measurement(reading)]
        if failing_component == "save":
            save.side_effect = [RuntimeError("write failed"), 1]
            expected_log = "Measurement save error for TEST: write failed"
        else:
            show_measurement.side_effect = [RuntimeError("display failed"), None]
            first_cycle_calls.append(call.show_error())
            expected_log = "Display error: display failed"
        if failing_component == "both_display_calls":
            show_error.side_effect = RuntimeError("fallback failed")
        first_cycle_calls.append(call.save(reading))

    runner = MeasurementRunner(
        reader, 2.5, show_measurement, show_error, sleep=sleep, save_measurement=save
    )

    with caplog.at_level(logging.INFO), pytest.raises(KeyboardInterrupt) as caught:
        runner.run()

    assert caught.value is interrupt
    assert events.mock_calls == [
        call.reader.read(),
        *first_cycle_calls,
        call.sleep(2.5),
        call.reader.read(),
        call.show_measurement(reading),
        call.save(reading),
        call.sleep(2.5),
    ]
    assert show_measurement.call_args[0][0] is reading
    assert str(reading) in caplog.messages
    assert save.call_args[0][0] is reading
    assert expected_log in caplog.messages
    if failing_component == "both_display_calls":
        assert "Error displaying sensor error: fallback failed" in caplog.messages


def test_runner_propagates_interrupt_from_reader_without_handling_it_as_an_error():
    reader = Mock(spec=SensorReader)
    interrupt = KeyboardInterrupt()
    reader.read.side_effect = interrupt
    show_measurement = Mock()
    show_error = Mock()
    sleep = Mock()
    save = Mock()
    runner = MeasurementRunner(
        reader, 5, show_measurement, show_error, sleep=sleep, save_measurement=save
    )

    with pytest.raises(KeyboardInterrupt) as caught:
        runner.run()

    assert caught.value is interrupt
    show_measurement.assert_not_called()
    show_error.assert_not_called()
    sleep.assert_not_called()
    save.assert_not_called()


@pytest.mark.parametrize("reject_second_value", [False, True])
def test_runner_persists_readings_and_recovers_from_rollback(
    tmp_path, monkeypatch, caplog, reject_second_value
):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_FILE", tmp_path / "monitoring.db")
    initialize_database()
    register_sensors()
    if reject_second_value:
        with UnitOfWork() as uow:
            connection = uow.connection
            connection.execute("""
                CREATE TRIGGER reject_second_value
                BEFORE INSERT ON measurement_values
                WHEN EXISTS (
                    SELECT 1 FROM measurement_values WHERE reading_id = NEW.reading_id
                )
                BEGIN
                    SELECT RAISE(ABORT, 'second value rejected');
                END
            """)
            uow.commit()

    full_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    partial_time = datetime(2026, 1, 2, tzinfo=timezone.utc)
    full = SensorReading("DHT_01", full_time, (
        MeasurementValue("TEMPERATURE", 22.5), MeasurementValue("HUMIDITY", 60),
    ))
    partial = SensorReading("DHT_01", partial_time, (MeasurementValue("HUMIDITY", 61),))
    reader = Mock(spec=SensorReader)
    reader.read.side_effect = [full, partial]
    show_measurement = Mock()
    show_error = Mock()
    runner = MeasurementRunner(
        reader, 5, show_measurement, show_error,
        sleep=Mock(side_effect=[None, KeyboardInterrupt()]),
        save_measurement=MeasurementService().save,
    )

    with pytest.raises(KeyboardInterrupt):
        runner.run()

    assert show_measurement.call_args_list == [call(full), call(partial)]
    show_error.assert_not_called()
    with UnitOfWork() as uow:
        connection = uow.connection
        timestamps = connection.execute(
            "SELECT measured_at FROM readings ORDER BY measured_at"
        ).fetchall()
        values = connection.execute(
            "SELECT measurement_types.code, measurement_values.value "
            "FROM measurement_values "
            "JOIN measurement_types ON measurement_types.id = measurement_values.measurement_type_id "
            "ORDER BY measurement_values.reading_id, measurement_types.code"
        ).fetchall()
    if reject_second_value:
        assert timestamps == [(partial_time.isoformat(),)]
        assert values == [("HUMIDITY", 61)]
        assert "Measurement save error for DHT_01: second value rejected" in caplog.messages
    else:
        assert timestamps == [(full_time.isoformat(),), (partial_time.isoformat(),)]
        assert values == [("HUMIDITY", 60), ("TEMPERATURE", 22.5), ("HUMIDITY", 61)]
