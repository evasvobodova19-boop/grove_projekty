import time
import grovepi

while True:
    value = grovepi.analogRead(2)
    print(value)
    time.sleep(0.25)