# Arduino 排针 GPIO 演示：D0..D15 逐个输出方波，A0..A5 作为输入读取
import time
from machine import Pin, ADC

DIGITAL = ["D%d" % i for i in range(16)]
ANALOG = ["A%d" % i for i in range(6)]

print("Arduino digital pins:", DIGITAL)
pins = [Pin(name) for name in DIGITAL]

for rnd in range(3):
    for name, p in zip(DIGITAL, pins):
        p.value(1)
        time.sleep_ms(40)
        p.value(0)
        print("toggled", name, "<->", repr(p))


for name in ANALOG:
    a = ADC(name)
    print("%s = %d  %r" % (name, a.read(), a))
