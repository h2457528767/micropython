# UART4 loopback test.
#
# Required jumper: D1 (TX, PD12) <-> D0 (RX, PD11).
# USART2 (the ST-LINK VCP) is left alone so the REPL remains usable.

import time
from machine import UART

try:
    uart = UART(4, 115200, txbuf=256, rxbuf=256, timeout=1000)
    tx = b"UART4 loopback"
    uart.write(tx)
    time.sleep(0.1)
    rx = uart.read(len(tx))

    print("TX:", tx)
    print("RX:", rx)
    if rx == tx:
        print("PASS: UART4 loopback")
    else:
        print("FAIL: UART4 loopback (check D0<->D1 jumper and GND)")
    uart.deinit()
except Exception as e:
    print("FAIL: UART loopback test:", e)
    raise
