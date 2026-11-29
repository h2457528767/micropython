# FPB-RA6E1 ADC 测试：A0-A5，打印原始值与电压
from machine import ADC
import time

# Arduino A0-A5 -> adc0 通道号（A5 是 AN008，不是 5！）
CH = [("A0", 0), ("A1", 1), ("A2", 2),
      ("A3", 3), ("A4", 4), ("A5", 8)]

adcs = [(name, ADC(("adc0", ch))) for name, ch in CH]

while True:
    for name, a in adcs:
        raw = a.read()          # 原始值 0-4095 (12bit)
        uv  = a.read_uv()       # 微伏（按内部基准 3300mV 换算）
        print("%s: %4d"
              % (name, raw), end="  ")
    print('\r')
    time.sleep_ms(100)

