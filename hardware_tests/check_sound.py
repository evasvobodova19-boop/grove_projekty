import time
import grovepi

while True:
    value = grovepi.analogRead(1)
    print(value)
    time.sleep(1)