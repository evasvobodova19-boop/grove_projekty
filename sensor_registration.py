from datetime import datetime, timezone

import config
from database import get_connection


def register_sensors():
    """Register configured sensors after the database has been seeded."""
    with get_connection() as connection:
        for code, sensor in config.SENSORS.items():
            existing_sensor = connection.execute(
                "SELECT 1 FROM sensors WHERE code = ?", (code,)
            ).fetchone()
            if existing_sensor is not None:
                continue

            type_code = sensor["type_code"]
            sensor_type = connection.execute(
                "SELECT id FROM sensor_types WHERE code = ?", (type_code,)
            ).fetchone()
            if sensor_type is None:
                raise ValueError(
                    "Unknown sensor type {!r} for sensor {!r}".format(type_code, code)
                )

            connection.execute(
                """
                INSERT INTO sensors (code, name, sensor_type_id, active, created_at)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(code) DO NOTHING
                """,
                (
                    code,
                    sensor["name"],
                    sensor_type[0],
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
