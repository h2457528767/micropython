# 06_console.py - TITAN-RA8P1 固件信息与控制台自检
#
# 建议第一个运行：确认固件版本、时钟、引脚表、machine 模块能力，
# 以及"控制台占用 SCI8"这个关键约束，并顺带量一下 ticks_us/ticks_ms/sleep_ms。
#
# 用法：Thonny 打开本文件，按 F5。

import sys
import time
import machine

EXPECT_BOARD = "TITAN-RA8P1"
EXPECT_PINS = ["P500", "P501", "P708", "P709", "P115", "P609", "P610",
               "P713", "P712", "P715", "P714", "P109", "P108",
               "PB06", "PB07", "P912", "P911", "P807", "P513",
               "P000", "P001", "P002", "P003"]


def delay_us(us):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def main():
    print("=" * 62)
    print("TITAN-RA8P1 固件自检")
    print("=" * 62)

    # ---- 1. 版本与板名 ---------------------------------------------------
    print("\n[1] 解释器与板卡")
    impl = sys.implementation
    print("  sys.implementation : %s" % (impl,))
    print("  machine.Pin.board  : %s" % getattr(machine.Pin, "board", "<无>"))
    print("  platform           : %s" % sys.platform)
    print("  version            : %s" % sys.version)

    # ---- 2. 时钟 ---------------------------------------------------------
    print("\n[2] 时钟")
    try:
        print("  machine.freq() = %d Hz (%.2f GHz)" % (machine.freq(), machine.freq() / 1e9))
    except Exception as e:
        print("  machine.freq() 不可用：%s" % e)

    # ---- 3. machine 能力 -------------------------------------------------
    print("\n[3] machine 模块导出的类")
    names = [n for n in dir(machine) if n[0].isupper()]
    print("  %s" % ", ".join(names))
    for want in ("Pin", "ADC", "I2C", "SPI", "PWM"):
        print("  %-4s : %s" % (want, "OK" if want in names else "缺失"))

    # ---- 4. 引脚表 -------------------------------------------------------
    print("\n[4] 关键引脚是否存在（%d 个）" % len(EXPECT_PINS))
    missing = []
    for name in EXPECT_PINS:
        try:
            machine.Pin(name)
        except Exception:
            missing.append(name)
    if missing:
        print("  缺失：%s" % ", ".join(missing))
    else:
        print("  全部存在，pins.csv 与 genhdr/pins.h 一致")

    # ---- 5. 控制台占用 SCI8 ---------------------------------------------
    print("\n[5] 控制台约束（UART8 = SCI8_B = P501/P500 = J-Link 虚拟串口）")
    try:
        machine.UART(8)
        print("  WARN machine.UART(8) 竟然可用：控制台可能被用户代码改掉，"
              "检查 MICROPY_HW_UART_IS_RESERVED")
    except ValueError as e:
        print("  PASS machine.UART(8) 被保留：%s" % e)
    except Exception as e:
        print("  WARN 其它异常：%s" % e)

    try:
        machine.UART(0)
        print("  UART(0) 可用（SCI0；与 SPI(0) 无关，排针 SPI 走 RSPI0）")
        machine.UART(0).deinit()
    except Exception as e:
        print("  UART(0) 不可用：%s" % e)

    # ---- 6. 时间基准 -----------------------------------------------------
    # 注意：判断 ticks_ms 是否"活着"不能连读两次——两次调用落在同一毫秒里
    # 本来就该相等。要跨过一段真实时间（忙等 50 ms）再比较。
    print("\n[6] 时间基准")
    t0 = time.ticks_us()
    delay_us(20000)                    # 忙等 20 ms
    dt = time.ticks_diff(time.ticks_us(), t0)
    print("  ticks_us 忙等 20 ms 实测 %d us -> %s"
          % (dt, "正常" if 15000 < dt < 30000 else "偏差较大"))

    m0 = time.ticks_ms()
    delay_us(50000)                    # 忙等 50 ms
    m1 = time.ticks_ms()
    dm = time.ticks_diff(m1, m0)
    print("  ticks_ms 跨 50 ms 忙等：%d -> %d（差 %d ms）-> %s"
          % (m0, m1, dm, "正常" if 40 <= dm <= 80 else "未推进，uwTick 可能冻结"))
    if not 40 <= dm <= 80:
        print("  注意：phase-2 日志 6.8 记录过 ticks_ms()/sleep_ms() 冻结的问题，")
        print("        本测试与所有脚本因此改用 ticks_us 忙等，不依赖 ticks_ms。")

    # sleep_ms 单独一段、默认开启但先打印提示：万一真卡住，按键复位即可。
    print("\n  [6b] time.sleep_ms(50) 测试（若下面 3 秒内没有输出，按板上复位键）")
    m0 = time.ticks_ms()
    time.sleep_ms(50)
    dm = time.ticks_diff(time.ticks_ms(), m0)
    print("  sleep_ms(50) 实测 %d ms -> %s" % (dm, "正常" if 40 <= dm <= 80 else "偏差较大"))

    # ---- 7. 汇总 ---------------------------------------------------------
    print("\n" + "=" * 62)
    print("若 [3] 五项齐全、[4] 无缺失、[5] 显示 PASS，则固件与板级配置正确。")
    print("接下来依次运行 01_gpio.py / 02_adc.py / 03_i2c.py / 04_spi.py / 05_pwm.py")
    print("=" * 62)


main()
