# Basic firmware / API inventory.  Run this first in the Thonny REPL:
#     exec(open("/tests/test_info.py").read())

import os
import sys
import machine

print("=" * 48)
print("MicroPython firmware information")
print("=" * 48)
print("sys.version :", sys.version)
#print("os.uname()  :", os.uname())

print("\nmachine peripherals:")
for name in ("Pin", "ADC", "I2C", "SPI", "UART", "RTC", "PWM", "Timer"):
    print("  %-8s %s" % (name, "available" if hasattr(machine, name) else "MISSING"))

print("\nPin names (constructing an input, high impedance):")
for name in ("PA5", "PC13", "A0", "A1", "A2", "A3", "A4", "A5",
             "D0", "D1", "D2", "D3", "D13", "LED1", "LED2", "LED3",
             "SW", "USER_BUTTON"):
    try:
        p = machine.Pin(name, machine.Pin.IN)
        print("  %-12s -> %s" % (name, p))
    except Exception as e:
        print("  %-12s -> ERROR: %s" % (name, e))

print("\nFilesystem root:")
try:
    print("  / contains:", os.listdir("/"))
except Exception as e:
    print("  cannot list /:", e)

print("\nDone.  No pass/fail is implied for floating analog inputs.")
