from machine import Pin
import time

led1 = Pin(("ioport4", 7), Pin.OUT)   # LED1 = P407
led2 = Pin(("ioport4", 8), Pin.OUT)   # LED2 = P408

while True:
    led1.value(1); led2.value(0)
    time.sleep(0.3)
    led1.value(0); led2.value(1)
    time.sleep(0.3)

