import time
import grovepi

while True:
    value = grovepi.analogRead(0)
    print(value)
    time.sleep(1)