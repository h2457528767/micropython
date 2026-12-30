# PWM on the three on-board LEDs.
# LED1/D13 = TIM5_CH4, LED2 = TIM16_CH1, LED3 = TIM10_CH1.
# LED1 is also SPI1 SCK; do not use both at the same time.

import time
from machine import PWM

try:
    pwm2 = PWM("LED2", freq=1000, duty_u16=32768)
    pwm3 = PWM("LED3", freq=2000, duty_u16=16384)

    print("LED2 and LED3 are now PWM driven at about 50% and 25% duty.")
    time.sleep(2)

    pwm2.duty_u16(65535)
    pwm3.duty_u16(0)
    time.sleep(1)

    pwm2.deinit()
    pwm3.deinit()
    print("PASS: PWM duty changes completed")
except Exception as e:
    print("FAIL: PWM test:", e)
    raise
