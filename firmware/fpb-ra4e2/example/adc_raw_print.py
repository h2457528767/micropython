from machine import Pin, ADC
import time

ADC_CH = {
    "A0": 0,    # P000 AN000
    "A1": 1,    # P001 AN001
    "A2": 2,    # P002 AN002
    "A3": 4,    # P004 AN004
    "A4": 7,    # P003 AN007（I2C SDA 复用脚）
    "A5": 11,   # P013 AN011（I2C SCL 复用脚）
}

pins = sorted(ADC_CH)
adcs = [ADC(("adc0", ADC_CH[p])) for p in pins]

while True:
    parts = []
    for name, a in zip(pins, adcs):
        parts.append("%s=%d" % (name, a.read_u16()))
    print(" ".join(parts))
    time.sleep_ms(100)
