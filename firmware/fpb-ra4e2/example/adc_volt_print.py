"""ADC_Volt.py — FPB-RA4E2 ADC 循环打印电压（官方 MicroPython 格式）

每 500 ms 打印一次 A0–A6 全部通道的实际电压。
基准：AREF 板上接 3V3 → 满量程 3.3 V；read_uv() 直接给出微伏，
read_u16() 为 12 位结果左对齐到 16 位的原始值。

接法建议：
  - 某通道短接 GND        → 应读 ~0.00 V
  - 某通道短接 3V3        → 应读 ~3.30 V
  - 电位器抽头（串 1 kΩ） → 电压随旋钮连续变化
  - 悬空通道读数会漂移，属正常。

运行：  mpremote run test_adc_volt.py      Ctrl-C 停止
"""

import time

from machine import ADC

# 与 board_pins.py 中 ADC_CH 一致（此处内联，脚本可独立运行）
ADC_CH = {
    "A0": 0,    # P000 AN000
    "A1": 1,    # P001 AN001
    "A2": 2,    # P002 AN002
    "A3": 4,    # P004 AN004
    "A4": 7,    # P003 AN007（I2C SDA 复用脚）
    "A5": 11,   # P013 AN011（I2C SCL 复用脚）
    "A6": 16,   # P500 AN016（与 D4 复用）
}

PERIOD_MS = 500          # 打印周期
AVG_N = 4                # 每通道每次采样取平均的次数（抗噪）

adcs = {name: ADC(("adc0", ch)) for name, ch in ADC_CH.items()}
names = sorted(adcs)

print("ADC 电压表：满量程 3.30 V（12 位），周期 %d ms，Ctrl-C 停止" % PERIOD_MS)
print("    raw = 16 位原始值（12 位左对齐）")

next_t = time.ticks_ms()
try:
    while True:
        cols = []
        for name in names:
            adc = adcs[name]
            uv = 0
            raw = 0
            for _ in range(AVG_N):          # 简单均值滤波
                uv += adc.read_uv()
                raw += adc.read_u16()
            cols.append("%s %5d %6.3fV" % (name, raw // AVG_N,
                                           uv / AVG_N / 1000.0))
        print(" | ".join(cols))
        # 漂移补偿的定时：处理耗时不会让周期越走越慢
        next_t = time.ticks_add(next_t, PERIOD_MS)
        dt = time.ticks_diff(next_t, time.ticks_ms())
        if dt > 0:
            time.sleep_ms(dt)
except KeyboardInterrupt:
    pass
print("\n已停止。")
