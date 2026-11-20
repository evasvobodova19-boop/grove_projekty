from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Callable, Sequence

from measurement_models import MeasurementValue, SensorReading


class SensorReadError(RuntimeError):
    """An expected hardware failure or invalid sensor response."""


class SensorCommunicationError(SensorReadError):
    """The hardware driver reported a communication failure."""


class InvalidSensorReadingError(SensorReadError):
    """The hardware response contains no usable measurement."""


class SensorReader(ABC):
    @abstractmethod
    def read(self) -> SensorReading:
        """Read one physical sensor or raise SensorReadError on a read failure."""


class DHTReader(SensorReader):
    """Read a Grove DHT11 using an injected driver."""

    def __init__(
        self,
        sensor_code: str,
        port: int,
        hardware_type: int,
        read_dht: Callable[[int, int], Sequence[object]],
    ) -> None:
        self._sensor_code = sensor_code
        self._port = port
        self._hardware_type = hardware_type
        self._read_dht = read_dht

    def read(self) -> SensorReading:
        try:
            response = self._read_dht(self._port, self._hardware_type)
        except OSError as error:
            raise SensorCommunicationError(
                "Could not read DHT sensor {!r}: {}".format(self._sensor_code, error)
            ) from error

        if not isinstance(response, (list, tuple)) or len(response) != 2:
            raise InvalidSensorReadingError(
                "Invalid response from DHT sensor {!r}: expected two values".format(
                    self._sensor_code
                )
            )

        temperature, humidity = response
        values = []
        # Measuring ranges from Seeed Studio's Grove DHT11 specifications.
        for code, value, minimum, maximum in (
            ("TEMPERATURE", temperature, 0, 50),
            ("HUMIDITY", humidity, 20, 90),
        ):
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and minimum <= value <= maximum
            ):
                values.append(MeasurementValue(code, value))

        if not values:
            raise InvalidSensorReadingError(
                "No valid measurements from DHT sensor {!r}: "
                "temperature={!r}, humidity={!r}".format(
                    self._sensor_code, temperature, humidity
                )
            )

        return SensorReading(
            self._sensor_code,
            datetime.now(timezone.utc),
            tuple(values),
        )


SENSOR_PORT = 7
SENSOR_TYPE = 0 # DHT11

def read_measurement():
	import grovepi

	temperature, humidity = grovepi.dht(
		SENSOR_PORT,
		SENSOR_TYPE
	)
	
	return {
		"measured_at": datetime.now(timezone.utc).isoformat(),
		"temperature": temperature,
		"humidity": humidity
	}



