from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
DATABASE_FILE = DATA_DIR / "monitoring.db"

MEASUREMENT_INTERVAL = 5

