import grovepi
import time
from grove_rgb_lcd import *

SENSOR_PORT = 7
SENSOR_TYPE = 0 # blue DHT11

while True:
	temperature, humidity = grovepi.dht(SENSOR_PORT, SENSOR_TYPE)
	
	text = "Temp: {:.1f} C\nHum:  {:.1f} %".format(
		temperature,
		humidity
	)
	
	setText(text)
	print(text)
	
	time.sleep(5)
