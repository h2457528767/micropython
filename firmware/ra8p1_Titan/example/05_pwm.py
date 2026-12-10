# 05_pwm.py - TITAN-RA8P1 PWM（GPT）自检
#
# 用法：Thonny 打开本文件，按 F5。逐路打开 J18 上的 GTIOC 输出，
#       打印实际频率/占空比，最后做一次"同一 GPT 单元共用频率"的验证。
#
# 可选观察方式（无需示波器）：
#   * 接 LED + 1k 限流电阻到 GND，占空比变化时亮度应变化；
#   * 接舵机：freq=50、duty_ns 在 500_000..2_500_000 之间变化；
#   * 接无源蜂鸣器：freq 改到 2 kHz 附近能听到声音。
#
# 注意：PWM 频率属于 GPT 单元 —— 同一单元的 A/B 两脚共用频率、独立占空比。

import time
import machine

# (引脚名, J18 脚号, GPT 单元, 相位)
PWM_PINS = [
    ("P713", 18, 2,  "A"),
    ("P712", 13, 2,  "B"),
    ("P912", 37, 3,  "A"),
    ("P911", 35, 3,  "B"),
    ("P303", 7,  7,  "B"),
    ("PB06", 36, 9,  "A"),
    ("PB07", 33, 9,  "B"),
    ("P109", 12, 10, "A"),
    ("P108", 15, 10, "B"),
    ("P715", 16, 12, "A"),
    ("P714", 11, 12, "B"),
    ("P807", 40, 13, "A"),
    ("P513", 38, 13, "B"),
]


def delay_us(us):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def main():
    print("=" * 62)
    print("TITAN-RA8P1 PWM 自检（GPT，13 路 GTIOC 输出）")
    print("=" * 62)

    ok = 0
    bad = []

    # ---- 1. 逐路打开 -----------------------------------------------------
    print("\n[1] 每路 1 kHz / 25% / 50% / 75% 占空比")
    for name, pin_no, unit, phase in PWM_PINS:
        try:
            p = machine.PWM(machine.Pin(name), freq=1000, duty_u16=0)
            line = "  %-5s J18-%-2d GPT%-2d%s" % (name, pin_no, unit, phase)
            for d in (25, 50, 75):
                p.duty_u16(d * 65535 // 100)
                got = p.duty_u16()
                line += "  %d%%->%5.1f%%" % (d, got * 100.0 / 65535)
            line += "  freq=%d" % p.freq()
            print(line)
            ok += 1
            p.deinit()
        except Exception as e:
            bad.append(name)
            print("  FAIL %-5s J18-%-2d %s" % (name, pin_no, e))

    # ---- 2. duty / duty_ns ----------------------------------------------
    print("\n[2] duty（百分比）与 duty_ns 接口（P713，50 Hz 舵机时序）")
    try:
        p = machine.PWM(machine.Pin("P713"), freq=50, duty_u16=0)
        for ns in (500_000, 1_000_000, 1_500_000, 2_000_000, 2_500_000):
            p.duty_ns(ns)
            delay_us(1000)
            print("  duty_ns(%7d) -> 读回 %7d ns，duty=%d%%，duty_u16=%d"
                  % (ns, p.duty_ns(), p.duty(), p.duty_u16()))
        p.duty(0)
        print("  duty(0) -> duty_u16=%d（0 = 输出常低）" % p.duty_u16())
        print("  freq 读回 %d Hz" % p.freq())
        p.deinit()
    except Exception as e:
        bad.append("duty_ns")
        print("  FAIL %s" % e)

    # ---- 3. 同一单元共用频率 ---------------------------------------------
    print("\n[3] GPT2 共用频率验证：P713(A) 与 P712(B)")
    try:
        a = machine.PWM(machine.Pin("P713"), freq=1000, duty_u16=1000)
        b = machine.PWM(machine.Pin("P712"), freq=1000, duty_u16=60000)
        print("  初始：A.freq=%d  B.freq=%d" % (a.freq(), b.freq()))
        a.freq(2000)
        print("  改 A.freq(2000) 后：A.freq=%d  B.freq=%d（应同为 2000）"
              % (a.freq(), b.freq()))
        print("  占空比仍独立：A.duty_u16=%d  B.duty_u16=%d"
              % (a.duty_u16(), b.duty_u16()))
        a.deinit()
        b.deinit()
    except Exception as e:
        bad.append("shared-freq")
        print("  FAIL %s" % e)

    # ---- 4. 非法参数 -----------------------------------------------------
    print("\n[4] 错误路径")
    try:
        machine.PWM(machine.Pin("P501"))      # 控制台 TX，没有 GTIOC
        print("  WARN P501 竟然能开 PWM，检查 ra_gpt_pin_map")
    except ValueError as e:
        print("  PASS 非 PWM 引脚按预期报错：%s" % e)
    except Exception as e:
        print("  WARN 抛出了其它异常：%s" % e)

    # ---- 5. 释放 ---------------------------------------------------------
    for name, pin_no, unit, phase in PWM_PINS:
        try:
            machine.PWM(machine.Pin(name)).deinit()
        except Exception:
            pass

    print("\n" + "=" * 62)
    print("结果：%d 路通过，%d 项异常" % (ok, len(bad)))
    if bad:
        print("异常：", ", ".join(bad))
    print("=" * 62)


main()
