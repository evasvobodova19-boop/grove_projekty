import time
import logging

from config import MEASUREMENT_INTERVAL
from sensor_reader import read_measurement
from display import initialize_display, show_measurement, show_error
from database import initialize_database
from database_seed import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    filename="grove_monitor.log"
)


def main():
    initialize_database()
    seed_database()
    initialize_display()
    
    try:
    
        while True:
            try:
                measurement = read_measurement()

                logging.info(measurement)

                show_measurement(measurement)

            except Exception as error:
                logging.error("Measurement error: %s", error)
                show_error()

            time.sleep(MEASUREMENT_INTERVAL)
            
    except KeyboardInterrupt:
        logging.info("Application was closed by user")
    
if __name__ == "__main__":
    main()


