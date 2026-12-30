# LittleFS root filesystem test.  Files live directly at "/"; there is no
# "/flash" directory in the MicroPython namespace.

import os

try:
    name = "/_mp_test.txt"
    data = b"MicroPython NUCLEO-H7P5II filesystem test\n"

    with open(name, "wb") as f:
        f.write(data)

    with open(name, "rb") as f:
        got = f.read()

    print("root listing:", os.listdir("/"))
    print("file contents:", got)

    if got != data:
        raise OSError("read-back mismatch")

    try:
        s = os.statvfs("/")
        print("statvfs:", s)
    except Exception as e:
        print("statvfs unavailable:", e)

    os.remove(name)
    print("PASS: LittleFS root is writable and readable")
    print("      (run the script again after a reset to check persistence)")
except Exception as e:
    print("FAIL: filesystem test:", e)
    raise
