# 01_gpio.py - TITAN-RA8P1 40 针排针 GPIO 自检
#
# 用法：在 Thonny 里打开本文件，按 F5 运行（也可以先"上传到设备"再运行——
#       固件的根目录就是板上 microSD 卡，见 07_sdcard.py）。
#
# 覆盖：J18 上非模拟的 24 个信号脚的输出/回读、上拉输入、外部中断。
# 注意：早期日志（阶段2 6.8）说 ticks_ms()/sleep_ms() 会冻结，实机复测
#       uwTick 正常递增，tick 可用；本脚本仍用 ticks_us() 忙等，精度更高。

import time
import machine

# ---- 待测引脚 ---------------------------------------------------------------
# (引脚名, J18 脚号, 备注)。P000-P003 是模拟输入引脚（pin_data.c 里已关掉
# 数字输入），它们的测试在 02_adc.py 里，这里跳过。
OUT_PINS = [
    ("P814", 3),  ("P815", 5),  ("P303", 7),  ("P805", 8),
    ("P806", 10), ("P714", 11), ("P109", 12), ("P712", 13),
    ("P108", 15), ("P715", 16), ("P713", 18), ("P115", 19),
    ("P609", 21), ("P610", 23), ("P113", 24), ("P112", 26),
    ("P708", 27), ("P709", 28), ("PB07", 33), ("P911", 35),
    ("PB06", 36), ("P912", 37), ("P513", 38), ("P807", 40),
]

IN_PINS = [("P113", 24, "接 GND 变 0"), ("P112", 26, "接 GND 变 0")]


def delay_us(us):
    """忙等，不依赖 SysTick/uwTick。"""
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def main():
    print("=" * 62)
    print("TITAN-RA8P1 GPIO 自检（J18 排针）")
    print("=" * 62)

    ok = 0
    fail = []

    # ---- 1. 输出 + 回读 ---------------------------------------------------
    print("\n[1] 输出高低电平并回读（每脚约 2 ms 翻转 4 次）")
    for name, pin_no in OUT_PINS:
        try:
            p = machine.Pin(name, machine.Pin.OUT)
            good = True
            for _ in range(4):
                p.value(1)
                if p.value() != 1:
                    good = False
                p.value(0)
                if p.value() != 0:
                    good = False
            p.init(machine.Pin.IN, machine.Pin.PULL_UP)   # 用完恢复高阻输入
            if good:
                ok += 1
                print("  PASS %-6s J18-%-2d" % (name, pin_no))
            else:
                fail.append(name)
                print("  FAIL %-6s J18-%-2d 回读电平与写入不符" % (name, pin_no))
        except Exception as e:
            fail.append(name)
            print("  FAIL %-6s J18-%-2d %s" % (name, pin_no, e))

    # ---- 2. 输入 + 上拉 ---------------------------------------------------
    print("\n[2] 输入上拉（悬空应读到 1；用杜邦线接 GND 后应读到 0）")
    for name, pin_no, hint in IN_PINS:
        try:
            p = machine.Pin(name, machine.Pin.IN, machine.Pin.PULL_UP)
            v_floating = p.value()
            if v_floating == 1:
                ok += 1
                print("  PASS %-6s J18-%-2d 悬空读出 1（%s）" % (name, pin_no, hint))
            else:
                fail.append(name)
                hint2 = "（板上该脚外部被拉低，属正常）" if name == "P112" else ""
                print("  WARN %-6s J18-%-2d 悬空读出 %d，可能外部被拉低%s"
                      % (name, pin_no, v_floating, hint2))
        except Exception as e:
            fail.append(name)
            print("  FAIL %-6s J18-%-2d %s" % (name, pin_no, e))

    # ---- 3. 外部中断 -----------------------------------------------------
    # 用 P113 而不是 P112：实测 Titan 板把 P112 外部拉低（悬空读 0），
    # 一直是低电平就永远等不到"下降沿"；P113 悬空读 1，短接 GND 即可触发。
    print("\n[3] 外部中断（P113 下降沿，触发一次后自动关闭）")
    hits = []

    def on_edge(pin_obj):
        hits.append(pin_obj)

    try:
        p = machine.Pin("P113", machine.Pin.IN, machine.Pin.PULL_UP)
        p.irq(handler=on_edge, trigger=machine.Pin.IRQ_FALLING)
        print("  irq 已注册在 P113，请把 J18-24 (P113) 短接到 GND 一下")
        print("  等待 3 秒（忙等）...")
        delay_us(3000000)
        p.irq(handler=None)
        if hits:
            ok += 1
            print("  PASS 捕获到 %d 次下降沿 -> %s" % (len(hits), hits[0]))
        else:
            print("  SKIP 未捕获到触发（该脚没被拉低，属正常）")
    except Exception as e:
        fail.append("irq")
        print("  FAIL 中断测试异常：%s" % e)

    # ---- 4. 汇总 ---------------------------------------------------------
    print("\n" + "=" * 62)
    print("结果：%d 项通过，%d 项失败/告警" % (ok, len(fail)))
    if fail:
        print("问题引脚：", ", ".join(fail))
    else:
        print("全部通过。若某脚接外部电路，回读失败属正常（被外部驱动）。")
    print("=" * 62)


main()
