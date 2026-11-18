from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class MeasurementTypeDefinition:
    code: str
    data_type_code: str
    unit_code: Optional[str]


@dataclass(frozen=True)
class SensorDefinition:
    code: str
    active: bool
    sensor_type_code: str
    measurement_types: Tuple[MeasurementTypeDefinition, ...]
