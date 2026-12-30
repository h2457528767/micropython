# Read all six Arduino analogue inputs A0..A5.
# Connect A0 to 3.3 V and A5 to GND for a quick full-scale / zero-scale check.

import time
from machine import ADC

try:
    print("Reading A0..A5 (12-bit, read_u16 and read_uv):")
    for name in ("A0", "A1", "A2", "A3", "A4", "A5"):
        adc = ADC(name)
        raw = adc.read_u16()
        try:
            uv = adc.read_uv()
        except Exception as e:
            uv = "unavailable (%s)" % e
        print("  %-3s raw=%5d  u16=%5d  uv=%s" % (name, adc.read(), raw, uv))
        time.sleep(0.1)

    print("DONE: ADC reads completed.  Floating inputs are expected to vary;")
    print("      A0=3.3V should read near 65535 and A5=GND near 0.")
except Exception as e:
    print("FAIL: ADC test:", e)
    raise
