import grovepi
import time

sensor_port = 7
sensor_type = 0 # blue DHT11

while True:
	temperature, humidity = grovepi.dht(sensor_port, sensor_type)

	print("Temperature:", temperature, "C")
	print("Humidity:", humidity, "%")
	print()

	time.sleep(5)
