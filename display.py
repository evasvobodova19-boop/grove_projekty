from grove_rgb_lcd import setText, setRGB
from measurement_models import SensorReading


def initialize_display():
	setRGB(0, 128, 255)

def show_measurement(measurement: SensorReading):
    values = {value.type_code: value.value for value in measurement.values}
    temperature = values.get("TEMPERATURE")
    humidity = values.get("HUMIDITY")

    temperature_text = "--" if temperature is None else "{:.1f} C".format(temperature)
    humidity_text = "--" if humidity is None else "{:.1f} %".format(humidity)
    setText("Temp: {}\nHum: {}".format(temperature_text, humidity_text))

def show_error():
	setText("Sensor error")
