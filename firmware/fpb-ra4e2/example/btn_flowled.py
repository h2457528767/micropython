from machine import Pin
from time import sleep_ms
import time

LED1 = Pin(("ioport2", 7), Pin.OUT, value=0)     # P207 板载 LED1
LED2 = Pin(("ioport2", 6), Pin.OUT, value=0)     # P206 板载 LED2
try:
    SW1 = Pin(("ioport3", 4), Pin.IN, Pin.PULL_UP)   # 内部上拉
except OSError:
    SW1 = Pin(("ioport3", 4), Pin.IN)                # 上拉不支持时退化为普通输入

leds = [
    LED1,   # P207
    LED2    # P206
]
btn = SW1

speeds = [300, 200, 100, 50]            # 每档流水间隔 ms
idx = 0
pos = 0
last_val = btn.value()                  # 上一轮按键电平
last_ms = time.ticks_ms()               # 消抖时间戳

print("速度档位", idx, "间隔", speeds[idx], "ms")

while True:
    # ---- 按键：主循环轮询 + 下降沿检测 + 200 ms 消抖 ----
    v = btn.value()
    if v == 0 and last_val == 1 and time.ticks_diff(time.ticks_ms(), last_ms) > 200:
        last_ms = time.ticks_ms()
        idx = (idx + 1) % len(speeds)
        print("速度档位", idx, "间隔", speeds[idx], "ms")
    last_val = v

    # ---- 流水 ----
    for i, led in enumerate(leds):
        led.value(1 if i == pos else 0)
    pos = (pos + 1) % len(leds)

    sleep_ms(speeds[idx])
