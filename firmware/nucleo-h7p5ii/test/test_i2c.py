# Scan the Arduino I2C bus: SCL=PC8 (D15), SDA=PC9 (D14), instance I2C3.
# An empty result does not mean the bus is broken; it only means no device
# acknowledged its address.

from machine import I2C

try:
    i2c = I2C(3, freq=100000)
    devices = i2c.scan()
    print("I2C3 scan result (7-bit addresses):", [hex(a) for a in devices])
    if devices:
        print("PASS: at least one I2C device acknowledged")
    else:
        print("INFO: no I2C device found; connect a sensor/pull-ups and retry")
except Exception as e:
    print("FAIL: I2C scan:", e)
    raise
