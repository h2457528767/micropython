"""
IST8310 磁力计测试主程序
运行后: 扫描 I2C -> 校验芯片 -> 循环输出磁场强度与航向角
"""

import time
from machine import SoftI2C, Pin
from ist8310 import IST8310, IST8310Error


# ============ 按你的板子改这里 ============
I2C_ID   = 0          # 总线编号
I2C_FREQ = 400_000    # 400 kHz (IST8310 支持到 400k)
SCL_PIN = "P709"     # J18-28
SDA_PIN = "P708"     # J18-27
# =========================================


def make_i2c():
    if SCL_PIN is None and SDA_PIN is None:
        return I2C(I2C_ID, freq=I2C_FREQ)
    return SoftI2C(scl=Pin(SCL_PIN), sda=Pin(SDA_PIN), freq=I2C_FREQ)


def scan_bus(i2c):
    """扫描 I2C 总线上的设备"""
    found = i2c.scan()
    print("I2C 扫描结果:", [hex(a) for a in found] if found else "无设备")
    return found


def main():
    print("=" * 46)
    print(" IST8310 磁力计驱动测试")
    print("=" * 46)

    i2c = make_i2c()
    devs = scan_bus(i2c)

    if 0x0E not in devs:
        print("!! 未在总线上发现 0x0E 设备")
        print("   检查: VCC(3.3V) / GND / SCL / SDA / 上拉电阻(4.7k)")
        return

    # 初始化驱动
    try:
        mag = IST8310(i2c)
    except IST8310Error as e:
        print("初始化失败:", e)
        return

    print("WHO_AM_I = 0x%02X  (正确)" % mag.whoami())
    mag.configure(avgcntl=0x24, pdcntl=0x0C)   # 16 次平均 + 脉冲消除
    print("配置完成, 开始采样...\n")

    print("%-6s %-10s %-10s %-10s %-9s %s" %
          ("#", "X(uT)", "Y(uT)", "Z(uT)", "|B|(uT)", "Heading"))
    print("-" * 62)

    n = 0
    while True:
        try:
            x, y, z = mag.read()
            b = (x * x + y * y + z * z) ** 0.5
            hdg = mag.read_heading()
            n += 1
            print("%-6d %-10.2f %-10.2f %-10.2f %-9.2f %.1f°" %
                  (n, x, y, z, b, hdg))
        except IST8310Error as e:
            print("读取异常:", e)
        except OSError as e:
            print("I2C 通信错误:", e)

        time.sleep_ms(200)   # 5 Hz 输出


if __name__ == "__main__":
    main()
