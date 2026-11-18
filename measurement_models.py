from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Tuple, Union


MeasurementData = Union[int, float, str]


def _validate_code(code: str, field_name: str) -> None:
    if not isinstance(code, str):
        raise TypeError("{} must be a string".format(field_name))
    if not code.strip():
        raise ValueError("{} must not be blank".format(field_name))


@dataclass(frozen=True)
class MeasurementValue:
    type_code: str
    value: MeasurementData

    def __post_init__(self) -> None:
        _validate_code(self.type_code, "type_code")
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float, str)):
            raise TypeError("value must be an int, float or str, excluding bool")


@dataclass(frozen=True)
class SensorReading:
    sensor_code: str
    measured_at: datetime
    values: Tuple[MeasurementValue, ...]

    def __post_init__(self) -> None:
        _validate_code(self.sensor_code, "sensor_code")
        if not isinstance(self.measured_at, datetime):
            raise TypeError("measured_at must be a datetime")
        if self.measured_at.utcoffset() is None:
            raise ValueError("measured_at must be timezone-aware")
        if not isinstance(self.values, tuple):
            raise TypeError("values must be a tuple")
        if not self.values:
            raise ValueError("values must contain at least one measurement")

        type_codes = set()
        for measurement in self.values:
            if not isinstance(measurement, MeasurementValue):
                raise TypeError("values must contain MeasurementValue instances")
            if measurement.type_code in type_codes:
                raise ValueError("duplicate type_code: {}".format(measurement.type_code))
            type_codes.add(measurement.type_code)

        object.__setattr__(self, "measured_at", self.measured_at.astimezone(timezone.utc))
