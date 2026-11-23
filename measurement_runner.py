import logging
import time
from typing import Callable

from measurement_models import SensorReading
from sensor_reader import SensorReader


class MeasurementRunner:
    def __init__(
        self,
        reader: SensorReader,
        interval: float,
        show_measurement: Callable[[SensorReading], None],
        show_error: Callable[[], None],
        sleep: Callable[[float], None] = time.sleep,
        *,
        save_measurement: Callable[[SensorReading], int],
    ) -> None:
        self._reader = reader
        self._interval = interval
        self._show_measurement = show_measurement
        self._show_error = show_error
        self._sleep = sleep
        self._save_measurement = save_measurement

    def run(self) -> None:
        while True:
            try:
                measurement = self._reader.read()
            except Exception as error:
                logging.error("Measurement error: %s", error)
                self._show_error_safely()
            else:
                logging.info(measurement)
                try:
                    self._show_measurement(measurement)
                except Exception as error:
                    logging.error("Display error: %s", error)
                    self._show_error_safely()

                try:
                    self._save_measurement(measurement)
                except Exception as error:
                    logging.error("Measurement save error for %s: %s", measurement.sensor_code, error)

            self._sleep(self._interval)

    def _show_error_safely(self) -> None:
        try:
            self._show_error()
        except Exception as error:
            logging.error("Error displaying sensor error: %s", error)
