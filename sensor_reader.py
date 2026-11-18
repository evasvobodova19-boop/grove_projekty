import grovepi
from datetime import datetime, timezone

SENSOR_PORT = 7
SENSOR_TYPE = 0 # DHT11

def read_measurement():
	temperature, humidity = grovepi.dht(
		SENSOR_PORT,
		SENSOR_TYPE
	)
	
	return {
		"measured_at": datetime.now(timezone.utc).isoformat(),
		"temperature": temperature,
		"humidity": humidity
	}



