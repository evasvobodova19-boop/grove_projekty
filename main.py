import logging

from config import MEASUREMENT_INTERVAL, SENSORS
from sensor_reader import DHTReader
from display import initialize_display, show_measurement, show_error
from database import initialize_database
from database_seed import seed_database
from measurement_runner import MeasurementRunner

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    filename="grove_monitor.log"
)


def main():
    initialize_database()
    seed_database()

    sensor_code = "DHT_01"
    sensor = SENSORS[sensor_code]
    if not sensor["enabled"]:
        logging.info("Sensor %s is disabled", sensor_code)
        return

    from grovepi import dht

    reader = DHTReader(sensor_code, sensor["port"], sensor["hardware_type"], dht)
    initialize_display()
    runner = MeasurementRunner(reader, MEASUREMENT_INTERVAL, show_measurement, show_error)

    try:
        runner.run()
    except KeyboardInterrupt:
        logging.info("Application was closed by user")


if __name__ == "__main__":
    main()


