from machine import Pin
import time

led = Pin(6, Pin.OUT)  # GPIO pin number

try:
    while True:
        led.on()  # Turn LED on
        time.sleep(0.2)  # Wait for 1 second
        led.off()  # Turn LED off
        time.sleep(0.2)  # Wait for 1 second
except KeyboardInterrupt:
    led.off()
finally:
    led.off()