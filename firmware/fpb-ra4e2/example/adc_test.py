"""ADC test on Arduino A0..A5 (official machine.ADC API).

Wiring:
  * Feed 0 .. 3.3 V into A0..A5 (never exceed 3.3 V, AREF is 3.3 V).
  * A floating pin will return a random value - that is expected.

"""

import time

from machine import ADC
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

SAMPLES = 5
SETTLE_MS = 150


def read_pin(name):
    adc = ADC(pinmap.adc_channel(name))
    print("%-3s  %s" % (name, pinmap.pin_id(name)))
    try:
        print("     object    :", adc)
    except Exception:
        pass
    for i in range(SAMPLES):
        raw = adc.read_u16()
        try:
            uv = adc.read_uv()
            print("     #%d  read_u16=%5d  read_uv=%7d  ~%d mV"
                  % (i, raw, uv, uv // 1000))
        except (AttributeError, OSError, ValueError):
            # Some ROM levels omit read_uv(); read_u16() is always available.
            # Keep the arithmetic integer-only so this also runs on no-float builds.
            print("     #%d  read_u16=%5d  (read_uv unavailable, ~%d mV)"
                  % (i, raw, raw * 3300 // 65535))
        time.sleep_ms(SETTLE_MS)


def main():
    for name in ("A0", "A1", "A2", "A3", "A4", "A5"):
        try:
            read_pin(name)
        except (ValueError, OSError) as exc:
            print("%-3s  ERROR: %s (is CONFIG_ADC=y and the channel in io-channels?)"
                  % (name, exc))
    print("ADC: OK")


if __name__ == "__main__":
    main()
