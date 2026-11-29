# FPB-RA6E1 I2C 扫描测试（Arduino SCL/SDA = P400/P401，i2c0）

from machine import I2C

i2c = I2C("i2c0", baudrate=100000)     # SCL=P400, SDA=P401


addrs = i2c.scan()
if addrs:
    print("发现 %d 个从机:" % len(addrs),
              ", ".join("0x%02X" % a for a in addrs))
else:
    print("总线上没有从机（检查接线/上拉/供电）")

