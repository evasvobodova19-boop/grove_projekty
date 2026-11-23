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
    ) -> None:
        self._reader = reader
        self._interval = interval
        self._show_measurement = show_measurement
        self._show_error = show_error
        self._sleep = sleep

    def run(self) -> None:
        while True:
            try:
                measurement = self._reader.read()
                logging.info(measurement)
                self._show_measurement(measurement)
            except Exception as error:
                logging.error("Measurement error: %s", error)
                self._show_error()

            self._sleep(self._interval)
