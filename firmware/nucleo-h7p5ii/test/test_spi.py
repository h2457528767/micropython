# SPI1 loopback test.
#
# Required jumper: D11 (MOSI, PB2) <-> D12 (MISO, PC11).
# D13 (SCK) is shared with LD1, so the green LED may flicker during the test.
# D10 (NSS) is not required for this controller-based loopback.

from machine import SPI

try:
    spi = SPI(1, baudrate=1000000, polarity=0, phase=0,
              bits=8, firstbit=SPI.MSB)

    tx = bytearray([0x55, 0xAA, 0x12, 0x34, 0x00, 0xFF])
    rx = bytearray(len(tx))
    spi.write_readinto(tx, rx)

    print("TX:", bytes(tx))
    print("RX:", bytes(rx))
    if bytes(rx) == bytes(tx):
        print("PASS: SPI loopback")
    else:
        print("FAIL: SPI loopback mismatch")
except Exception as e:
    print("FAIL: SPI loopback test:", e)
    raise
