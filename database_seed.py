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