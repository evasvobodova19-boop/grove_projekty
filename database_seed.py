from database import get_connection


def seed_database():
    with get_connection() as connection:
        connection.executemany(
            """
            INSERT OR IGNORE INTO sensor_types (code, name)
            VALUES (?, ?)
            """,
            [
                ("DHT", "Temperature and humidity sensor")
            ]
        )

        connection.executemany(
            """
            INSERT OR IGNORE INTO data_types (code, name)
            VALUES (?, ?)
            """,
            [
                ("REAL", "Real number"),
                ("TEXT", "Text")
            ]
        )

        connection.executemany(
            """
            INSERT OR IGNORE INTO units (code, name, symbol)
            VALUES (?, ?, ?)
            """,
            [
                ("CELSIUS", "Degree Celsius", "°C"),
                ("PERCENT", "Percent", "%")
            ]
        )

        connection.executemany(
            """
            INSERT OR IGNORE INTO measurement_types
                (code, name, data_type_id, unit_id)
            VALUES (
                ?, ?,
                (SELECT id FROM data_types WHERE code = ?),
                (SELECT id FROM units WHERE code = ?)
            )
            """,
            [
                ("TEMPERATURE", "Temperature", "REAL", "CELSIUS"),
                ("HUMIDITY", "Relative humidity", "REAL", "PERCENT")
            ]
        )

        for measurement_code in ("TEMPERATURE", "HUMIDITY"):
            ids = connection.execute(
                "SELECT sensor_types.id, measurement_types.id "
                "FROM sensor_types CROSS JOIN measurement_types "
                "WHERE sensor_types.code = ? AND measurement_types.code = ?",
                ("DHT", measurement_code),
            ).fetchone()
            if ids is None:
                raise ValueError("Cannot seed DHT mapping for {}".format(measurement_code))

            connection.execute(
                "INSERT OR IGNORE INTO sensor_type_measurement_types "
                "(sensor_type_id, measurement_type_id) VALUES (?, ?)",
                ids,
            )
