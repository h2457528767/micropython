# GPIO + interrupt smoke test.
# LD1 = PG9, LD2 = PF1, LD3 = PF4, B1 = PC13 (pressed = high).

import time
from machine import Pin

try:
    leds = [Pin("LED1", Pin.OUT), Pin("LED2", Pin.OUT), Pin("LED3", Pin.OUT)]
    for led in leds:
        led.value(0)

    print("Blinking LD1, LD2 and LD3 ...")
    for _ in range(3):
        for led in leds:
            led.value(1)
        time.sleep(0.15)
        for led in leds:
            led.value(0)
        time.sleep(0.15)

    # Test Arduino/D0.. names as ordinary GPIO inputs.  A0..A5 are analogue
    # capable, but they can still be used as digital inputs.
    for name in ("A0", "A2", "D2", "D13"):
        p = Pin(name, Pin.IN)
        print("  digital input", name, "=", p.value())

    button = Pin("SW", Pin.IN, Pin.PULL_DOWN)
    presses = [0]

    def on_press(pin):
        presses[0] += 1
        print("  SW interrupt, value =", pin.value())

    button.irq(trigger=Pin.IRQ_RISING, handler=on_press)
    print("Press the blue user button (B1) during the next 5 seconds ...")
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 5000:
        time.sleep(0.05)
    button.irq(handler=None)

    if presses[0]:
        print("PASS: button interrupt detected %d time(s)" % presses[0])
    else:
        print("INFO: no button press detected (wiring/test procedure not completed)")
    print("PASS: GPIO output and input construction")
except Exception as e:
    print("FAIL: GPIO test:", e)
    raise
