""" FPB-RA4E2 LED 流水灯

板载 LED 有 2 只（均为高电平点亮）：
    LED1 = P207 = ("ioport2", 7)   跳线 JP E8
    LED2 = P206 = ("ioport2", 6)   跳线 JP E7

运行 Ctrl-C 退出（熄灭 LED）。
"""

import time

from machine import Pin

# ---------- 板载 2 只 LED ----------

LED1 = Pin(("ioport2", 7), Pin.OUT)  # 板载 LED1
LED2 = Pin(("ioport2", 6), Pin.OUT)  # 板载 LED2
onboard = [LED1, LED2]


def off_all(leds):
    for led in leds:
        led.value(0)


def mode_alternate(leds, rounds=12, ms=150):
    """双灯交替流水（2 只灯的最小'流水'单元）。"""
    for _ in range(rounds):
        for led in leds:                      # 逐个点亮
            off_all(leds)
            led.value(1)
            time.sleep_ms(ms)


def mode_both(leds, rounds=6, ms=250):
    """同亮同灭闪烁。"""
    for _ in range(rounds):
        for led in leds:
            led.value(1)
        time.sleep_ms(ms)
        off_all(leds)
        time.sleep_ms(ms)


def mode_breathe(leds, steps=24, ms=30):
    """准呼吸灯：用软件 PWM（计数比较）在近 1s 内渐变。

    固件 machine.PWM 已裁剪（128 KB 预算）
    """
    for level in list(range(1, steps)) + list(range(steps, 0, -1)):
        t_end = time.ticks_add(time.ticks_ms(), ms)
        on_us = int(1000 * level / steps)     # 1ms 周期内的导通微秒数
        n = 40                                # 每档重复 40 个 1ms 周期
        for _ in range(n):
            for led in leds:
                led.value(1)
            time.sleep_us(on_us)
            for led in leds:
                led.value(0)
            time.sleep_us(1000 - on_us)
        while time.ticks_diff(t_end, time.ticks_ms()) > 0:
            pass

if __name__ == "__main__":
    print("板载 LED 流水灯：LED1=P207(JP E8)  LED2=P206(JP E7)")
    print("Ctrl-C 退出。")
    try:
        mode_alternate(onboard)
        mode_both(onboard)
        mode_breathe(onboard)
        print("板载演示完成。")
    except KeyboardInterrupt:
        pass
    finally:
        off_all(onboard)
        try:
            off_all(leds)
        except NameError:
            pass
        print("已熄灭全部 LED。")
