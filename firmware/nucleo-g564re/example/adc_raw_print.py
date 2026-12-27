from machine import Pin, ADC
import time

pins = ["A0", "A1", "A2", "A3", "A4", "A5"]
adcs = [ADC(p) for p in pins]

while True:
    parts = []
    for name, a in zip(pins, adcs):
        parts.append("%s=%d" % (name, a.read()))
    print(" ".join(parts))
    time.sleep_ms(100)
