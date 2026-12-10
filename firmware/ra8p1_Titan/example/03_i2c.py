# 03_i2c.py - TITAN-RA8P1 硬件 I2C（IIC2）自检
#
# 用法：Thonny 打开本文件，按 F5。
#
# 硬件：SCL = P709 (J18-28)，SDA = P708 (J18-27)，两条线都有板载上拉。
#       实测 Titan 核心板上 IIC2 只挂了一个 IST8310 磁力计（0x0E）；
#       丝印写了 EEPROM_SDA/EEPROM_SCL，但 0x50 没有应答——那颗 EEPROM
#       在部分批次/底板上不存在，或在别的总线上。脚本因此把 EEPROM 段
#       写成"扫到 0x50-0x57 才做"，扫不到属正常。
#
# 说明：
#   * 写 EEPROM 会留下数据，默认关闭（DO_WRITE = False），确认后才改成 True；
#   * 早期日志说 sleep_ms 会卡死；实机复测 tick 正常，这里仍用 ticks_us() 忙等；
#   * I2C 驱动内部用有界忙等做超时，总线被拉死时不会锁住 REPL，而是抛 OSError。

import time
import machine

SCL_PIN = "P709"     # J18-28
SDA_PIN = "P708"     # J18-27
DO_WRITE = False     # 改成 True 才会写 EEPROM（写前会先读回原值）


def delay_us(us):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < us:
        pass


def main():
    print("=" * 62)
    print("TITAN-RA8P1 I2C 自检（IIC2: SCL=%s SDA=%s）" % (SCL_PIN, SDA_PIN))
    print("=" * 62)

    # ---- 1. 两种速率下的扫描 ---------------------------------------------
    found = {}
    for freq in (100_000, 400_000):
        print("\n[1] I2C(2, freq=%d) 扫描总线" % freq)
        try:
            i2c = machine.I2C(2, freq=freq)
            devices = i2c.scan()
            print("  扫描结果：%s" % ([hex(a) for a in devices] or "（无器件）"))
            for a in devices:
                found[a] = freq
        except Exception as e:
            print("  FAIL 扫描异常：%s" % e)
            print("  检查：J18-27/28 是否有外部器件把总线拉死；是否 4.7k 上拉缺失")
            return
        i2c.deinit()

    if not found:
        print("\n未发现任何器件：请确认板载 EEPROM/IMU 是否在本板、总线是否被外部拉低。")
        return

    # ---- 2. 逐个地址试探读 ------------------------------------------------
    print("\n[2] 对扫描到的地址各读 1 字节（验证 ACK/NAK 与波形完整性）")
    i2c = machine.I2C(2, freq=100_000)
    for addr in sorted(found):
        try:
            data = i2c.readfrom(addr, 1)
            print("  0x%02X -> %s" % (addr, data))
        except Exception as e:
            print("  0x%02X -> 读失败：%s" % (addr, e))

    # ---- 3. EEPROM 读写 --------------------------------------------------
    eeprom = None
    for addr in sorted(found):
        if 0x50 <= addr <= 0x57:
            eeprom = addr
            break

    if eeprom is not None:
        print("\n[3] EEPROM @0x%02X（AT24C 类，2 字节地址）" % eeprom)
        try:
            i2c.writeto(eeprom, b"\x00\x00")
            old = i2c.readfrom(eeprom, 8)
            print("  首 8 字节原值：%s" % old)

            if DO_WRITE:
                new = bytearray(old)
                new[7] = (old[7] + 1) & 0xFF      # 只改最后一个字节
                i2c.writeto(eeprom, b"\x00\x00" + bytes(new))
                delay_us(10_000)                  # EEPROM 写周期 ~5 ms
                i2c.writeto(eeprom, b"\x00\x00")
                back = i2c.readfrom(eeprom, 8)
                if bytes(back) == bytes(new):
                    print("  PASS 写入并读回一致：%s" % back)
                else:
                    print("  FAIL 读回 %s != 期望 %s" % (back, new))
                i2c.writeto(eeprom, b"\x00\x00" + bytes(old))   # 复原
            else:
                print("  （DO_WRITE=False，跳过写测试；改成 True 可执行写入+复原）")
        except Exception as e:
            print("  FAIL EEPROM 操作失败：%s" % e)

    # ---- 4. 错误处理 -----------------------------------------------------
    print("\n[4] 错误路径（读一个不存在的地址应抛 OSError，而不是卡死）")
    try:
        i2c.readfrom(0x7E, 1)
        print("  WARN 0x7E 没有报错，检查是否有器件真的应答")
    except OSError as e:
        print("  PASS 按预期抛出 OSError: %s" % e)
    except Exception as e:
        print("  WARN 抛出了非 OSError 的异常：%s" % e)

    i2c.deinit()
    print("\n" + "=" * 62)
    print("I2C 自检结束。器件列表：%s" % [hex(a) for a in sorted(found)])
    print("=" * 62)


main()
