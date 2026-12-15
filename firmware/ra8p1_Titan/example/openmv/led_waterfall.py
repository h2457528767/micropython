import time
from machine import Pin

LED_B = Pin("P012", Pin.OUT)
LED_G = Pin("P613", Pin.OUT)
LED_R = Pin("P013", Pin.OUT)

leds = [LED_B, LED_G, LED_R]

while True:
    for led in leds:
        led.value(0)
        time.sleep_ms(200)
        led.value(1)
