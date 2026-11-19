import math
from typing import Callable

from measurement_models import MeasurementValue, SensorReading
from unit_of_work import UnitOfWork


class MeasurementValidationError(ValueError):
    """The reading does not meet the sensor's measurement rules."""


class MeasurementConfigurationError(RuntimeError):
    """A measurement definition uses an unsupported data type."""


class MeasurementService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork] = UnitOfWork) -> None:
        self._uow_factory = uow_factory

    def save(self, reading: SensorReading) -> int:
        with self._uow_factory() as uow:
            sensor = uow.sensors.get_by_code(reading.sensor_code)
            if sensor is None:
                raise MeasurementValidationError("Unknown sensor: {!r}".format(reading.sensor_code))
            if not sensor.active:
                raise MeasurementValidationError("Inactive sensor: {!r}".format(sensor.code))

            definitions = {definition.code: definition for definition in sensor.measurement_types}
            for measurement in reading.values:
                definition = definitions.get(measurement.type_code)
                if definition is None:
                    raise MeasurementValidationError(
                        "Sensor {!r} does not support measurement {!r}".format(
                            sensor.code, measurement.type_code
                        )
                    )
                self._validate_value(measurement, definition.data_type_code)

            reading_id = uow.measurements.save(reading)
            uow.commit()
            return reading_id

    @staticmethod
    def _validate_value(measurement: MeasurementValue, data_type_code: str) -> None:
        value = measurement.value
        if data_type_code == "REAL":
            valid_type = isinstance(value, (int, float))
            if isinstance(value, float) and not math.isfinite(value):
                raise MeasurementValidationError(
                    "Measurement {!r} requires a finite number".format(measurement.type_code)
                )
        elif data_type_code == "INTEGER":
            valid_type = isinstance(value, int)
        elif data_type_code == "TEXT":
            valid_type = isinstance(value, str)
        else:
            raise MeasurementConfigurationError(
                "Measurement {!r} has unknown data type {!r}".format(
                    measurement.type_code, data_type_code
                )
            )

        if not valid_type:
            raise MeasurementValidationError(
                "Measurement {!r} requires data type {}".format(
                    measurement.type_code, data_type_code
                )
            )
