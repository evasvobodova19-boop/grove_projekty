import time
import grovepi

while True:
    value = grovepi.ultrasonicRead(3)
    print(value, "cm")
    time.sleep(0.25)