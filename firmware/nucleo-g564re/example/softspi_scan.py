# Arduino排针 SPI 回环扫描（软件SoftSPI，STM32G5无硬件SPI节点）
#   SCK = D13(PG3), MOSI = D11(PB2), MISO = D12(PC11), CS=D10(PB7)
# 使用方式：D11 (MOSI) 杜邦线接 D12 (MISO) 做回环；读到 `b'\xa5'` 说明收发正常。
from machine import Pin, SoftSPI

spi = SoftSPI(sck=Pin("D13"), mosi=Pin("D11"), miso=Pin("D12"), baudrate=1000000)
tx = b'\xA5'
rx = bytearray(1)
spi.write_readinto(tx, rx)
print("SPI loopback tx:", tx, "rx:", rx)
spi.deinit()
