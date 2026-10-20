from grove_rgb_lcd import setText, setRGB


def initialize_display():
	setRGB(0, 128, 255)

def show_measurement(measurement):
	text = "Temp: {:.1f} C\nHum: {:.1f} %".format(
		measurement["temperature"],
		measurement["humidity"]
	)
	
	setText(text)

def show_error():
	setText("Sensor error")
