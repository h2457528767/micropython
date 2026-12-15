# 固件与系统信息：版本、堆、模块、machine 可用类等。
import sys, gc
import os

_np = 0
_nf = []

def chk(cond, msg):
    global _np
    if cond:
        _np += 1
        print("  [PASS] " + msg)
    else:
        _nf.append(msg)
        print("  [FAIL] " + msg)
    return bool(cond)


print("===== 固件与系统信息 =====")
print("  sys.version            : " + sys.version.replace("\n", " / "))
print("  implementation         : %s %s" % (sys.implementation.name, sys.implementation.version))

gc.collect()
free, alloc = gc.mem_free(), gc.mem_alloc()
print("  MicroPython 堆          : free %d B / alloc %d B / 合计 %d B" % (free, alloc, free + alloc))
chk(free > 4096, "堆可用 > 4 KB（当前 %d B）" % free)

mods = sorted(sys.modules)
print("  已注册模块              : " + ", ".join(mods))

import machine
have = dir(machine)
print("  machine 内容            : " + ", ".join(have))

for cls in ("Pin", "ADC", "I2C", "Timer"):
    chk(cls in have, "machine.%s 存在" % cls)

print("\n----- 通过 %d，失败 %d -----" % (_np, len(_nf)))
for m in _nf:
    print("  失败: " + m)
