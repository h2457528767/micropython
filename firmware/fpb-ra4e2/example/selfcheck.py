"""Firmware - board smoke test.

Run first.  Verifies the REPL, the Python runtime, the pin-map module and a
basic GPIO write on the on-board LED1.  No external wiring required.

"""

import gc
import sys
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


def main():
    print("platform   :", sys.platform)
    try:
        import os
        print("uname      :", os.uname())
    except (ImportError, AttributeError, OSError):
        pass
    print("board      : %s / %s / %s" % (pinmap.BOARD, pinmap.PORT, pinmap.MCU))
    print("heap free  :", gc.mem_free(), "bytes")
    print("digital pins:", len(pinmap.DIGITAL), " analog pins:", len(pinmap.ANALOG))
    print("ADC channels:", pinmap.ADC_CH)

    # Basic GPIO write.  LED1 (P207) is active high on FPB-RA4E2.
    led = pinmap.pin("LED1", Pin.OUT, value=0)
    try:
        for i in range(6):
            led.value(i & 1)
            time.sleep_ms(120)
    finally:
        led.off()

    print("SelfCheck: OK")


if __name__ == "__main__":
    main()
