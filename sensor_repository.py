import sqlite3
from contextlib import closing
from typing import Optional

from sensor_models import MeasurementTypeDefinition, SensorDefinition


class SensorRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get_by_code(self, sensor_code: str) -> Optional[SensorDefinition]:
        with closing(self._connection.cursor()) as cursor:
            cursor.row_factory = sqlite3.Row
            rows = cursor.execute(
                """
                SELECT s.code AS sensor_code,
                       s.active AS sensor_active,
                       st.code AS sensor_type_code,
                       mt.code AS measurement_type_code,
                       dt.code AS data_type_code,
                       u.code AS unit_code
                FROM sensors AS s
                JOIN sensor_types AS st ON st.id = s.sensor_type_id
                LEFT JOIN sensor_type_measurement_types AS stm ON stm.sensor_type_id = st.id
                LEFT JOIN measurement_types AS mt ON mt.id = stm.measurement_type_id
                LEFT JOIN data_types AS dt ON dt.id = mt.data_type_id
                LEFT JOIN units AS u ON u.id = mt.unit_id
                WHERE s.code = ?
                ORDER BY mt.code
                """,
                (sensor_code,),
            ).fetchall()

        if not rows:
            return None

        sensor = rows[0]
        return SensorDefinition(
            code=sensor["sensor_code"],
            active=bool(sensor["sensor_active"]),
            sensor_type_code=sensor["sensor_type_code"],
            measurement_types=tuple(
                MeasurementTypeDefinition(
                    code=row["measurement_type_code"],
                    data_type_code=row["data_type_code"],
                    unit_code=row["unit_code"],
                )
                for row in rows
                if row["measurement_type_code"] is not None
            ),
        )

    def register(self, code: str, name: str, type_code: str, created_at: str) -> None:
        existing_sensor = self._connection.execute(
            "SELECT 1 FROM sensors WHERE code = ?", (code,)
        ).fetchone()
        if existing_sensor is not None:
            return

        sensor_type = self._connection.execute(
            "SELECT id FROM sensor_types WHERE code = ?", (type_code,)
        ).fetchone()
        if sensor_type is None:
            raise ValueError(
                "Unknown sensor type {!r} for sensor {!r}".format(type_code, code)
            )

        self._connection.execute(
            """
            INSERT INTO sensors (code, name, sensor_type_id, active, created_at)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(code) DO NOTHING
            """,
            (
                code,
                name,
                sensor_type[0],
                created_at,
            ),
        )
