"""LM75 软件 I2C：SCL=P100 SDA=P101 ADDR=0x48"""
from machine import Pin
from time import sleep_ms

for i in (0, 1):
    Pin(("ioport4", i), Pin.OUT, value=1)        # 使能板上 I2C 上拉

SCK, DAT, ADDR = ("ioport1", 0), ("ioport1", 1), 0x48

def scl(v):
    Pin(SCK, Pin.IN, Pin.PULL_UP) if v else Pin(SCK, Pin.OUT, value=0)

def sda(v):
    Pin(DAT, Pin.IN, Pin.PULL_UP) if v else Pin(DAT, Pin.OUT, value=0)

def rd():
    return Pin(DAT, Pin.IN, Pin.PULL_UP).value()

def tx(b):
    for i in range(7, -1, -1):
        scl(0); sda((b >> i) & 1); scl(1)
    scl(0); sda(1); scl(1); n = rd(); scl(0)
    return n

def rx(ack):
    sda(1); v = 0
    for _ in range(8):
        scl(1); v = (v << 1) | rd(); scl(0)
    sda(0 if ack else 1); scl(1); scl(0)
    return v

def start():
    sda(1); scl(1); sda(0); scl(0)

def stop():
    sda(0); scl(1); sda(1)

def temp():
    start(); tx(ADDR << 1); tx(0x00)        # 指针指向温度寄存器
    start(); tx((ADDR << 1) | 1)            # 重复起始 + 读
    b = rx(1) << 8 | rx(0)
    stop()
    return (b - 65536 if b & 0x8000 else b) / 256.0

while True:
    print("%.3f C" % temp())
    sleep_ms(500)
