# FPB-RA6E1 MicroPython — DHT11 温湿度采集（固件内置 machine.DHT11）
# 接线：VCC->3V3  GND->GND  DATA->Arduino D7(P113)
# DHT22/AM2302 传感器改用 machine.DHT22 即可。
from machine import Pin, DHT11
import time

dht = DHT11(Pin(("ioport1", 13)))      # Arduino D7 = P113

while True:
    try:
        dht.measure()
        print("温度 %.1f °C   湿度 %.1f %%" % (dht.temperature(), dht.humidity()))
    except OSError as e:
        print("读取失败:", e)
    time.sleep_ms(1500)       # DHT11 采样周期
