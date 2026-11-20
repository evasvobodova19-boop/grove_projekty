from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
DATABASE_FILE = DATA_DIR / "monitoring.db"

MEASUREMENT_INTERVAL = 5

SENSORS = {
    "DHT_01": {
        "name": "Main temperature and humidity sensor",
        "type_code": "DHT",
        "port": 7,
        "hardware_type": 0,
        "enabled": True,
    }
}