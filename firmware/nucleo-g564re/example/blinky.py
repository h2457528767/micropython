# NUCLEO-G564RE (MB2067) 板载 LD1 绿色 LED，与 Arduino D13 共用 PG3
import time
from machine import Pin

led = Pin("LED", Pin.OUT)   # 等价于 Pin("D13", Pin.OUT) / Pin("LED1")
while True:
    led.value(not led.value())
    time.sleep_ms(100)
