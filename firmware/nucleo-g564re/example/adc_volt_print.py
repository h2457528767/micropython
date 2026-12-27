from machine import Pin, ADC
import time

adc = ADC("A0")   # adc = ADC(("adc1", 1))  # Pin = PA0
#adc = ADC("A1")  # adc = ADC(("adc1", 2))  # Pin = PA1
#adc = ADC("A2")  # adc = ADC(("adc2", 13))  # Pin = PA5
#adc = ADC("A3")  # adc = ADC(("adc1", 15))  # Pin = PB0
#adc = ADC("A4")  # adc = ADC(("adc1", 14))  # Pin = PB11
#adc = ADC("A5")  # adc = ADC(("adc1", 7))  # Pin = PC1

while True:

    # Read ADC and convert to voltage
    val = adc.read()
    val = val * (3.3 / 4095)
    print(round(val, 3), "V") # Keep only 2 digits

    # Wait a bit before taking another reading
    time.sleep_ms(100)
