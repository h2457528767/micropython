from machine import ADC
import time

names = {0: "P000", 1: "P001", 2: "P002", 3: "P003", 4: "P004", 8: "P008"}
adcs = {}
for ch in names:
    adcs[ch] = ADC(("adc0", ch))

while True:
    for ch in sorted(names):
        raw = adcs[ch].read_u16()
        volt = raw * 3.3 / 65520
        print("%s: %.3f V" % (names[ch], volt), end=" ")
    print('\r')
    time.sleep_ms(100)
