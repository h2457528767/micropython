# machine.RTC set/read test.  weekday: 1=Monday .. 7=Sunday.

import time
from machine import RTC

try:
    rtc = RTC()
    print("RTC before:", rtc.datetime())

    # 2026-12-29 is a Tuesday (weekday 2).
    wanted = (2026, 12, 29, 2, 12, 0, 0, 0)
    rtc.init(wanted)
    print("RTC set   :", wanted)

    time.sleep(1.2)
    got = rtc.datetime()
    print("RTC after :", got)

    # The clock should have advanced by approximately one second.
    set_sec = wanted[6]
    got_sec = got[6]
    delta = (got_sec - set_sec) % 60
    ok = (got[:4] == wanted[:4]) and (delta in (1, 2))
    if ok:
        print("PASS: RTC set/read and ticking")
    else:
        print("FAIL: RTC value did not advance as expected")
except Exception as e:
    print("FAIL: RTC test:", e)
    raise
