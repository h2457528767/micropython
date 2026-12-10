# 02_adc.py - TITAN-RA8P1 ADC_B（12 bit）自检
#
# 用法：Thonny 打开本文件，按 F5。会读 7 个模拟脚若干次并打印统计。
# 说明：
#   * ADC_B 单元 0，12 bit 分辨率，参考电压约 3.3 V；
#   * P000-P003 由 ra_gen/pin_data.c 配成模拟输入（关数字输入缓冲）；
#   * P805/P806 (AN017/AN018) 与 P513 (AN016) 由 ADC 驱动在打开时才切模拟；
#   * 早期日志说 sleep_ms 会卡死；实机复测 tick 正常，但本脚本仍不调用 sleep。

import time
import machine

# (引脚名, J18 脚号, ADC 通道, 说明)
PINS = [
    ("P000", 29, 0,  "AN000"),
    ("P001", 22, 1,  "AN001"),
    ("P002", 31, 2,  "AN002"),
    ("P003", 32, 3,  "AN003"),
    ("P805", 8,  17, "AN017"),
    ("P806", 10, 18, "AN018"),
    ("P513", 38, 16, "AN016"),
]

SAMPLES = 8


def delay_us(us):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def stats(adc, n=SAMPLES):
    vals = []
    for _ in range(n):
        vals.append(adc.read_u16())
        delay_us(200)
    lo, hi = min(vals), max(vals)
    avg = sum(vals) // len(vals)
    return lo, hi, avg


def main():
    print("=" * 62)
    print("TITAN-RA8P1 ADC 自检（ADC_B, 12 bit）")
    print("=" * 62)

    ok = 0
    bad = []

    # ---- 按引脚名 --------------------------------------------------------
    print("\n[1] ADC(Pin(...)) 读取")
    for name, pin_no, ch, note in PINS:
        try:
            adc = machine.ADC(machine.Pin(name))
            lo, hi, avg = stats(adc)
            try:
                uv = adc.read_uv()
                volts = "%5.3f V" % (uv / 1e6)
            except Exception:
                volts = " read_uv 不可用"
            print("  %-5s J18-%-2d %-6s ch=%-2d raw12 avg=%-4d  u16: lo=%-5d hi=%-5d avg=%-5d  %s  span=%d"
                  % (name, pin_no, note, ch, avg >> 4, lo, hi, avg, volts, hi - lo))
            if hi - lo < 8:
                print("        ^ 读数几乎不动（悬空会这样）：接 GND 应约 0，接 3V3 应约 4095")
            ok += 1
        except Exception as e:
            bad.append(name)
            print("  FAIL %-5s J18-%-2d %s" % (name, pin_no, e))

    # ---- 按通道号 --------------------------------------------------------
    print("\n[2] ADC(channel) 读取，验证通道号 <-> 引脚映射")
    for ch in (0, 1, 2, 3, 16, 17, 18):
        try:
            a = machine.ADC(ch)
            v = a.read_u16()
            print("  channel %-2d -> %d" % (ch, v))
        except Exception as e:
            bad.append("ch%d" % ch)
            print("  FAIL channel %-2d %s" % (ch, e))

    # ---- 分辨率 / 属性 ---------------------------------------------------
    print("\n[3] 设备属性")
    a = machine.ADC(machine.Pin("P000"))
    for attr in ("read_u16", "read_uv"):
        print("  ADC.%s 存在：%s" % (attr, hasattr(a, attr)))
    print("  repr:", a)

    print("\n" + "=" * 62)
    print("结果：%d 路可用，%d 路异常" % (ok, len(bad)))
    if bad:
        print("异常：", ", ".join(bad))
    print("=" * 62)


def span_is_floating(span, hi=0):
    # 12 bit 值左移 4 位后约 0..65535；跳动小于 8 视为"几乎不动"
    return span < 8


main()
