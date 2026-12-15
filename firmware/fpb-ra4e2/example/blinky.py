""" GPIO output test (official machine.Pin API).

Wiring:
  * LED1 (P207) and LED2 (P206) are on-board green LEDs, active HIGH.

Each output is toggled BLINKS times and then switched off in a finally block,
so the board is left in a safe state even on Ctrl-C.
"""

import time

from machine import Pin
try:
    import pinmap
except ImportError:
    # This trimmed firmware has no mounted filesystem, so tests/lib/pinmap.py
    # cannot be stored on the device.  Use an inline copy of the same pin
    # table.  On a port with a filesystem, delete this block and keep the
    # plain "import pinmap" instead (tests/lib/pinmap.py).
    from machine import Pin as _Pin

    class _InlinePinMap:
        def __init__(self):
            def p(port, bit):
                return ("ioport%d" % port, bit)
            self.BOARD, self.PORT, self.MCU = (
                "FPB-RA4E2 v1", "zephyr", "R7FA4E2B93CFM")
            self.DIGITAL = {
                "D0": p(4, 10), "D1": p(4, 11), "D2": p(1, 5), "D3": p(4, 8),
                "D4": p(5, 0), "D5": p(4, 9), "D6": p(1, 13), "D7": p(0, 8),
                "D8": p(0, 6), "D9": p(4, 3), "D10": p(3, 1), "D11": p(1, 9),
                "D12": p(1, 10), "D13": p(1, 11),
                "SCL": p(1, 0), "SDA": p(1, 1),
            }
            self.ANALOG = {
                "A0": p(0, 0), "A1": p(0, 1), "A2": p(0, 2),
                "A3": p(0, 4), "A4": p(0, 3), "A5": p(0, 13),
            }
            self.ADC_CH = {"A0": 0, "A1": 1, "A2": 2,
                           "A3": 4, "A4": 7, "A5": 11}
            self.LED1, self.LED2, self.SW1 = p(2, 7), p(2, 6), p(3, 4)
            self.NAMED = {"LED1": self.LED1, "LED2": self.LED2, "S1": self.SW1}
            self.I2C_PULLUP_SCL, self.I2C_PULLUP_SDA = p(4, 0), p(4, 1)
            self.ADC_ID, self.SPI_ID = "adc0", "spi0"
            self.PWM_ID, self.UART_ID = "pwm1", "uart9"
            self._pins = {}
            self._pins.update(self.DIGITAL)
            self._pins.update(self.ANALOG)
            self._pins.update(self.NAMED)
            self._pullups = None

        def pin_id(self, name):
            return self._pins[name]

        def pin(self, name, mode=_Pin.IN, *args, **kwargs):
            return _Pin(self._pins[name], mode, *args, **kwargs)

        def adc_channel(self, name):
            return (self.ADC_ID, self.ADC_CH[name])

        def i2c_enable_pullups(self):
            self._pullups = (
                _Pin(self.I2C_PULLUP_SCL, _Pin.OUT, value=1),
                _Pin(self.I2C_PULLUP_SDA, _Pin.OUT, value=1),
            )
            return self._pullups

        def i2c_disable_pullups(self):
            self._pullups = (
                _Pin(self.I2C_PULLUP_SCL, _Pin.IN),
                _Pin(self.I2C_PULLUP_SDA, _Pin.IN),
            )
            return self._pullups

    pinmap = _InlinePinMap()

BLINKS = 2
PERIOD_MS = 500


def blink(name, count=BLINKS, period_ms=PERIOD_MS):
    p = pinmap.pin(name, Pin.OUT, value=0)
    try:
        for _ in range(count * 2):
            p.value(not p.value())
            time.sleep_ms(period_ms // 2)
    finally:
        p.off()
    print("%-5s blinked %d times" % (name, count))


def main():
    for name in ("LED1", "LED2"):
        blink(name)
    print("GPIO_LED: OK")


if __name__ == "__main__":
    main()
