import grovepi
import time

led = 4

grovepi.pinMode(led, "OUTOUT")

grovepi.digitalWrite(led, 1)
print("LED sviti")

time.sleep(2)

grovepi.digitalWrite(led, 0)
print("LED zhaslas")

