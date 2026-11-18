import sqlite3

from contextlib import contextmanager

from config import DATA_DIR, DATABASE_FILE

def open_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_FILE)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def get_connection():
    connection = open_connection()
    try:
        yield connection
        
        connection.commit()
        
    except Exception:
        connection.rollback()
        raise
    
    finally:
        connection.close()
        
        
def initialize_database():
    with get_connection() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS sensor_types (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS data_types (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS units (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                symbol TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS sensors (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                sensor_type_id INTEGER NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
                    CHECK (active in (0, 1)),
                created_at TEXT NOT NULL,
                
                FOREIGN KEY (sensor_type_id)
                    REFERENCES sensor_types(id)
                    ON DELETE RESTRICT
            );
            
            
            CREATE TABLE IF NOT EXISTS measurement_types (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                data_type_id INTEGER NOT NULL,
                unit_id INTEGER,
                
                FOREIGN KEY (data_type_id)
                    REFERENCES data_types(id)
                    ON DELETE RESTRICT,
                    
                FOREIGN KEY (unit_id)
                    REFERENCES units(id)
                    ON DELETE RESTRICT
            );
            
            CREATE TABLE IF NOT EXISTS sensor_type_measurement_types (
                sensor_type_id INTEGER NOT NULL,
                measurement_type_id INTEGER NOT NULL,
                PRIMARY KEY (sensor_type_id, measurement_type_id),
                FOREIGN KEY (sensor_type_id)
                    REFERENCES sensor_types(id) ON DELETE RESTRICT,
                FOREIGN KEY (measurement_type_id)
                    REFERENCES measurement_types(id) ON DELETE RESTRICT
            );

            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY,
                sensor_id INTEGER NOT NULL,
                measured_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                
                FOREIGN KEY (sensor_id)
                    REFERENCES sensors(id)
                    ON DELETE RESTRICT
            );
             
            
            CREATE TABLE IF NOT EXISTS measurement_values (
                id INTEGER PRIMARY KEY,
                reading_id INTEGER NOT NULL,
                measurement_type_id INTEGER NOT NULL,
                value NOT NULL,
                
                FOREIGN KEY (reading_id)
                    REFERENCES readings(id)
                    ON DELETE RESTRICT,
                    
                FOREIGN KEY (measurement_type_id)
                    REFERENCES measurement_types(id)
                    ON DELETE RESTRICT,
                    
                UNIQUE (reading_id, measurement_type_id)
            );
            
            CREATE INDEX IF NOT EXISTS idx_readings_sensor_id_measured_at
                ON readings(sensor_id, measured_at);
                
            CREATE INDEX IF NOT EXISTS idx_measurement_values_measurement_type_id
                ON measurement_values(measurement_type_id);
                
        """)
        
        
                


