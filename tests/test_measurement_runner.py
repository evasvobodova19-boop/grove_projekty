import logging
from datetime import datetime, timezone
from unittest.mock import Mock, call

import pytest

from measurement_models import MeasurementValue, SensorReading
from measurement_runner import MeasurementRunner
from sensor_reader import SensorReadError, SensorReader


@pytest.mark.parametrize("failing_component", ["reader", "display"])
def test_runner_reports_error_and_continues(failing_component, caplog):
    reading = SensorReading(
        "TEST", datetime.now(timezone.utc), (MeasurementValue("HUMIDITY", 61),)
    )
    reader = Mock(spec=SensorReader)
    show_measurement = Mock()
    show_error = Mock()
    interrupt = KeyboardInterrupt()
    sleep = Mock(side_effect=[None, interrupt])
    events = Mock()
    events.attach_mock(reader, "reader")
    events.attach_mock(show_measurement, "show_measurement")
    events.attach_mock(show_error, "show_error")
    events.attach_mock(sleep, "sleep")

    if failing_component == "reader":
        reader.read.side_effect = [SensorReadError("read failed"), reading]
        first_display_calls = []
    else:
        reader.read.return_value = reading
        show_measurement.side_effect = [RuntimeError("display failed"), None]
        first_display_calls = [call.show_measurement(reading)]

    runner = MeasurementRunner(reader, 2.5, show_measurement, show_error, sleep=sleep)

    with caplog.at_level(logging.INFO), pytest.raises(KeyboardInterrupt) as caught:
        runner.run()

    assert caught.value is interrupt
    assert events.mock_calls == [
        call.reader.read(),
        *first_display_calls,
        call.show_error(),
        call.sleep(2.5),
        call.reader.read(),
        call.show_measurement(reading),
        call.sleep(2.5),
    ]
    assert show_measurement.call_args[0][0] is reading
    assert str(reading) in caplog.messages
    assert "Measurement error: {} failed".format(
        "read" if failing_component == "reader" else "display"
    ) in caplog.messages


def test_runner_propagates_interrupt_from_reader_without_handling_it_as_an_error():
    reader = Mock(spec=SensorReader)
    interrupt = KeyboardInterrupt()
    reader.read.side_effect = interrupt
    show_measurement = Mock()
    show_error = Mock()
    sleep = Mock()
    runner = MeasurementRunner(reader, 5, show_measurement, show_error, sleep=sleep)

    with pytest.raises(KeyboardInterrupt) as caught:
        runner.run()

    assert caught.value is interrupt
    show_measurement.assert_not_called()
    show_error.assert_not_called()
    sleep.assert_not_called()
