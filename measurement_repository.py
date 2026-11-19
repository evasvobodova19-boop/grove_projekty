import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from measurement_models import SensorReading


class MeasurementRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, reading: SensorReading) -> int:
        """Save a reading in the caller's transaction and return its ID."""
        with closing(self._connection.cursor()) as cursor:
            cursor.row_factory = sqlite3.Row
            sensor = cursor.execute(
                "SELECT id FROM sensors WHERE code = ?", (reading.sensor_code,)
            ).fetchone()
            if sensor is None:
                raise LookupError("Unknown sensor code: {!r}".format(reading.sensor_code))

            values = []
            for measurement in reading.values:
                measurement_type = cursor.execute(
                    "SELECT id FROM measurement_types WHERE code = ?",
                    (measurement.type_code,),
                ).fetchone()
                if measurement_type is None:
                    raise LookupError(
                        "Unknown measurement type code: {!r}".format(measurement.type_code)
                    )
                values.append((measurement_type["id"], measurement.value))

            cursor.execute(
                "INSERT INTO readings (sensor_id, measured_at, created_at) VALUES (?, ?, ?)",
                (
                    sensor["id"],
                    reading.measured_at.isoformat(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            reading_id = cursor.lastrowid
            cursor.executemany(
                "INSERT INTO measurement_values (reading_id, measurement_type_id, value) "
                "VALUES (?, ?, ?)",
                [(reading_id, measurement_type_id, value) for measurement_type_id, value in values],
            )
            return reading_id
