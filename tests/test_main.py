import importlib
import logging
import sys
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest


@pytest.fixture
def app(monkeypatch):
    lcd = SimpleNamespace(setText=Mock(), setRGB=Mock())
    monkeypatch.setitem(sys.modules, "grove_rgb_lcd", lcd)
    with monkeypatch.context() as imports:
        imports.setattr(logging, "basicConfig", Mock())
        # Track the imports so the modules bound to the fake LCD are restored.
        for name in ("main", "display"):
            imports.setitem(sys.modules, name, None)
            del sys.modules[name]
        application = importlib.import_module("main")

        startup = Mock()
        for name in ("initialize_database", "register_sensors"):
            monkeypatch.setattr(application, name, getattr(startup, name))
        monkeypatch.setattr(application, "MeasurementService", Mock())
        monkeypatch.setattr(application, "SENSORS", {
            "DHT_01": {"port": 4, "hardware_type": 0, "enabled": True}
        })
        yield application, lcd, startup


def test_main_reads_and_displays_measurements_after_sensor_error(app, monkeypatch, caplog):
    application, lcd, startup = app
    driver = Mock(side_effect=[OSError("I2C"), (0, 65), (23.5, None), (None, 61)])
    monkeypatch.setitem(sys.modules, "grovepi", SimpleNamespace(dht=driver))
    reader_factory = Mock(wraps=application.DHTReader)
    monkeypatch.setattr(application, "DHTReader", reader_factory)
    sleep = Mock(side_effect=[None, None, None, KeyboardInterrupt()])
    monkeypatch.setattr(
        application, "MeasurementRunner", partial(application.MeasurementRunner, sleep=sleep)
    )

    with caplog.at_level(logging.INFO):
        application.main()

    assert startup.mock_calls == [call.initialize_database(), call.register_sensors()]
    reader_factory.assert_called_once_with("DHT_01", 4, 0, driver)
    assert driver.call_args_list == [call(4, 0)] * 4
    lcd.setRGB.assert_called_once_with(0, 128, 255)
    assert lcd.setText.call_args_list == [
        call("Sensor error"),
        call("Temp: 0.0 C\nHum: 65.0 %"),
        call("Temp: 23.5 C\nHum: --"),
        call("Temp: --\nHum: 61.0 %"),
    ]
    assert sleep.call_args_list == [call(application.MEASUREMENT_INTERVAL)] * 4
    assert sum(message.startswith("SensorReading(") for message in caplog.messages) == 3
    application.MeasurementService.assert_called_once_with()
    saved = application.MeasurementService.return_value.save.call_args_list
    assert [len(args[0][0].values) for args in saved] == [2, 1, 1]
    assert any(message.startswith("Measurement error:") and "I2C" in message
               for message in caplog.messages)
    assert "Application was closed by user" in caplog.messages


def test_main_skips_disabled_sensor(app, monkeypatch):
    application, lcd, startup = app
    application.SENSORS["DHT_01"]["enabled"] = False
    monkeypatch.setitem(sys.modules, "grovepi", None)
    reader_factory = Mock()
    monkeypatch.setattr(application, "DHTReader", reader_factory)
    runner_factory = Mock()
    monkeypatch.setattr(application, "MeasurementRunner", runner_factory)

    application.main()

    assert startup.mock_calls == [call.initialize_database(), call.register_sensors()]
    reader_factory.assert_not_called()
    lcd.setRGB.assert_not_called()
    lcd.setText.assert_not_called()
    runner_factory.assert_not_called()
    application.MeasurementService.assert_not_called()


@pytest.mark.parametrize(
    "failing_step, expected_calls",
    [
        ("initialize_database", [call.initialize_database()]),
        ("register_sensors", [call.initialize_database(), call.register_sensors()]),
    ],
)
def test_main_stops_startup_on_database_error(app, monkeypatch, failing_step, expected_calls):
    application, lcd, startup = app
    getattr(startup, failing_step).side_effect = RuntimeError("startup failed")
    monkeypatch.setitem(sys.modules, "grovepi", None)
    reader_factory = Mock()
    runner_factory = Mock()
    monkeypatch.setattr(application, "DHTReader", reader_factory)
    monkeypatch.setattr(application, "MeasurementRunner", runner_factory)

    with pytest.raises(RuntimeError, match="startup failed"):
        application.main()

    assert startup.mock_calls == expected_calls
    reader_factory.assert_not_called()
    runner_factory.assert_not_called()
    lcd.setRGB.assert_not_called()
    lcd.setText.assert_not_called()
    application.MeasurementService.assert_not_called()
