from machine import Pin, SoftI2C

# I2C 引脚定义
SCL_PIN = "P709"     # J18-28
SDA_PIN = "P708"     # J18-27
# 初始化 I2C
# id=0 使用第一个硬件 I2C 控制器
# scl=Pin(SCL_PIN), sda=Pin(SDA_PIN) 指定引脚
# freq=100000 设置 I2C 频率为 100kHz (标准模式)
i2c = SoftI2C(scl=Pin(SCL_PIN), sda=Pin(SDA_PIN), freq=100000)

print("Scanning I2C bus...")
devices = i2c.scan()  # 扫描总线上的设备

if len(devices) == 0:
    print("No I2C devices found")
else:
    print("I2C devices found:", len(devices))
    for device in devices:
        # 打印十进制和十六进制地址
        print("Decimal address: ", device, " | Hex address: ", hex(device))
