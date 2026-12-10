# 04_spi.py - TITAN-RA8P1 排针 SPI（RSPI0）自检
#
# 用法：Thonny 打开本文件，按 F5。
#
# 硬件：SCK = P610 (J18-23)，MOSI = P115 (J18-19)，MISO = P609 (J18-21)
#       片选必须自己控制：CE0 = P113 (J18-24)，CE1 = P112 (J18-26)。
#       这三根线是 RSPI0 的 B 组功能（P115 没有 SCI 的 MOSI），所以固件里
#       machine.SPI(0) 走的是专用 RSPI 外设，而不是 SCI 简易 SPI。
#
# 三段测试：
#   1) 回环自检：把 J18-19(MOSI) 与 J18-21(MISO) 用杜邦线短接，
#      脚本发出图样并比对读回值 —— 能立刻区分"驱动没配好"与"从机没接"。
#   2) 速率/模式：500 kHz ~ 8 MHz 四档 + CPOL/CPHA 四种组合。
#   3) 器件读 ID：假设接了一个常见 SPI Flash（可选，失败不算错）。

import time
import machine

SCK = "P610"
MOSI = "P115"
MISO = "P609"
CS0 = "P113"


def delay_us(us):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def loopback(spi, pattern):
    """全双工发送 pattern，返回读回的 bytes。"""
    tx = bytes(pattern)
    rx = bytearray(len(tx))
    spi.write_readinto(tx, rx)
    return bytes(rx)


def check(spi, pattern):
    try:
        rx = loopback(spi, pattern)
        return rx, (rx == pattern)
    except OSError as e:
        return ("OSError: %s" % e), False


def main():
    print("=" * 62)
    print("TITAN-RA8P1 SPI 自检（RSPI0: SCK=%s MOSI=%s MISO=%s）"
          % (SCK, MOSI, MISO))
    print("=" * 62)

    cs = machine.Pin(CS0, machine.Pin.OUT, value=1)

    # ---- 1. 回环 ---------------------------------------------------------
    print("\n[1] 回环自检 @1 MHz")
    print("    请先用杜邦线把 J18-19(MOSI) 与 J18-21(MISO) 短接！")
    try:
        spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0)
        print("  repr:", spi)
    except Exception as e:
        print("  FAIL 打开 SPI(0) 失败：%s" % e)
        print("  若提示 SPI(0) doesn't exist，说明固件没定义 MICROPY_HW_SPI0_SCK。")
        return

    patterns = [
        bytes([0x55]), bytes([0xAA]), bytes([0x00]), bytes([0xFF]),
        bytes([0x5A, 0xA5, 0x0F, 0xF0]),
        bytes(range(8)),
    ]
    good = 0
    for pat in patterns:
        rx, ok = check(spi, pat)
        if ok:
            good += 1
        print("  %s 发 %-24s 收 %s"
              % ("PASS" if ok else "DIFF", pat.hex(),
                 rx.hex() if isinstance(rx, bytes) else rx))

    if good == 0:
        print("\n  全部不一致：要么 J18-19/21 没短接，要么从机把 MISO 拉住了。")
        print("  若已短接仍全 0x00 或全 0xFF，请检查排针焊接与杜邦线。")
    elif good == len(patterns):
        print("\n  回环全部一致：RSPI 通路、位序、时钟相位均正确。")

    # ---- 2. 速率档位 -----------------------------------------------------
    print("\n[2] 速率档位（同样需要回环短接）")
    for baud in (500_000, 1_000_000, 4_000_000, 8_000_000):
        try:
            spi.deinit()
            spi = machine.SPI(0, baudrate=baud, polarity=0, phase=0)
            rx, ok = check(spi, bytes([0xA5]))
            print("  %8d Hz -> %-6s %s" % (baud, rx.hex() if isinstance(rx, bytes) else rx,
                                           "PASS" if ok else "（回环未接或不一致）"))
        except Exception as e:
            print("  %8d Hz -> FAIL %s" % (baud, e))

    # ---- 3. 模式组合 -----------------------------------------------------
    print("\n[3] CPOL/CPHA 四种模式（回环下都应一致）")
    for pol in (0, 1):
        for pha in (0, 1):
            try:
                spi.deinit()
                spi = machine.SPI(0, baudrate=1_000_000, polarity=pol, phase=pha)
                rx, ok = check(spi, bytes([0x3C]))
                print("  mode %d%d -> %-6s %s" % (pol, pha,
                                                  rx.hex() if isinstance(rx, bytes) else rx,
                                                  "PASS" if ok else "DIFF"))
            except Exception as e:
                print("  mode %d%d -> FAIL %s" % (pol, pha, e))

    # ---- 4. 器件读 ID（可选） --------------------------------------------
    print("\n[4] 尝试读 SPI Flash JEDEC ID（CS=J18-24，接有 Flash 才有意义）")
    try:
        spi.deinit()
        spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0)
        cs(0)
        spi.write(b"\x9f")
        jedec = spi.read(3)
        cs(1)
        print("  JEDEC ID = %s" % jedec.hex())
        if jedec in (b"\x00\x00\x00", b"\xff\xff\xff"):
            print("  （全 0/全 FF 表示没有从机应答，未接 Flash 时属正常）")
    except Exception as e:
        print("  FAIL 读 ID 异常：%s" % e)
    finally:
        cs(1)

    # ---- 5. 错误可见性 ---------------------------------------------------
    print("\n[5] 传输失败时的报错（总线被拉死应抛 OSError，而不是卡住）")
    print("  RSPI 的等待用固定迭代预算，失败时报 OSError: SPI transfer error -2")
    try:
        spi.deinit()
        spi = machine.SPI(0, baudrate=8_000_000, polarity=0, phase=0)
        spi.write(b"\x00" * 32)
        print("  32 字节发送完成（未接从机也应正常返回）")
    except OSError as e:
        print("  OSError（属预期的一种结果）：%s" % e)
    except Exception as e:
        print("  其它异常：%s" % e)

    spi.deinit()
    print("\n" + "=" * 62)
    print("SPI 自检结束（%d/%d 回环通过）" % (good, len(patterns)))
    print("=" * 62)


main()
