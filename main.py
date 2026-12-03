import logging

from config import MEASUREMENT_INTERVAL, SENSORS
from sensor_reader import DHTReader
from display import initialize_display, show_measurement, show_error
from database_initializer import initialize_database
from measurement_runner import MeasurementRunner
from measurement_service import MeasurementService
from sensor_registration import register_sensors


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        filename="grove_monitor.log"
    )


def main():
    configure_logging()
    initialize_database()
    register_sensors()

    sensor_code = "DHT_01"
    sensor = SENSORS[sensor_code]
    if not sensor["enabled"]:
        logging.info("Sensor %s is disabled", sensor_code)
        return

    from grovepi import dht

    reader = DHTReader(sensor_code, sensor["port"], sensor["hardware_type"], dht)
    initialize_display()
    service = MeasurementService()
    runner = MeasurementRunner(
        reader, MEASUREMENT_INTERVAL, show_measurement, show_error,
        save_measurement=service.save,
    )

    try:
        runner.run()
    except KeyboardInterrupt:
        logging.info("Application was closed by user")


if __name__ == "__main__":
    main()


