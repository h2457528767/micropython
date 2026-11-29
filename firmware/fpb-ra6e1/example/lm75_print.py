# LM75 温度传感器 · 串口打印
# I2C0: P400=SCL, P401=SDA   LM75@0x48~0x4F
import time
from machine import I2C

I2C_BUS = "i2c0"
I2C_FREQ = 100000

REG_TEMP = 0x00
REG_CONF = 0x01
REG_THYST = 0x02
REG_TOS = 0x03


class LM75:
    def __init__(self, i2c, addr):
        self._i2c = i2c
        self._addr = addr
        time.sleep_ms(20)
        # 配置寄存器写 0x00：正常模式、OS 比较器模式、9 位分辨率
        # 兼容 LM75 / LM75A / LM75B / TMP75，写 0 都是安全值
        self._wr(REG_CONF, 0x00)
        time.sleep_ms(10)

    def _rd(self, reg, n):
        self._i2c.writeto(self._addr, bytes([reg]))
        return self._i2c.readfrom(self._addr, n)

    def _wr(self, reg, val):
        self._i2c.writeto(self._addr, bytes([reg, val & 0xFF]))

    def read(self):
        """返回温度 °C"""
        d = self._rd(REG_TEMP, 2)
        raw = (d[0] << 8) | d[1]
        if raw & 0x8000:              # 负温度：转有符号
            raw -= 65536
        return (raw >> 5) * 0.125     # 11 位有效，分辨率 0.125°C

    def read_conf(self):
        return self._rd(REG_CONF, 1)[0]


def main():
    i2c = I2C(I2C_BUS, freq=I2C_FREQ)
    found = i2c.scan()
    print("I2C scan:", [hex(a) for a in found])

    addr = None
    for a in range(0x48, 0x50):        # 0x48~0x4F 逐个探测
        if a in found:
            addr = a
            break

    if addr is None:
        print("未找到 LM75 (0x48~0x4F)")
        return

    print("LM75 addr =", hex(addr))
    try:
        s = LM75(i2c, addr)
        print("LM75 OK, conf=0x%02X" % s.read_conf())
    except Exception as e:
        print("LM75 初始化失败:", e)
        return

    while True:
        try:
            t = s.read()
            print("T=%.3f C" % t)
        except Exception as e:
            print("LM75 err:%s" % e)
        time.sleep(1)


main()
