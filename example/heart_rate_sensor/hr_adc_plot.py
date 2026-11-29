import machine, time
from machine import Pin
adc = machine.ADC(Pin(4))
adc.atten(machine.ADC.ATTN_11DB)

while True:
    print(adc.read())
    time.sleep_ms(50)
