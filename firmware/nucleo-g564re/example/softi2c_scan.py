# Arduino 排针 I2C 扫描（软件 I2C：Zephyr 目前还没有 STM32G5 的硬件 I2C 节点）
#   SDA = D14 (PB9)，SCL = D15 (PA15)
from machine import Pin, SoftI2C

i2c = SoftI2C(scl=Pin("D15"), sda=Pin("D14"), freq=100_000)
found = i2c.scan()
print("I2C devices:", [hex(a) for a in found])

if found:
    dev = found[0]
    try:
        print("first device register dump:", bytes(i2c.readfrom_mem(dev, 0x00, 8)))
    except OSError as e:
        print("read failed:", e)
