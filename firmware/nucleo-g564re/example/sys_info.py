# 固件信息 / 模块清单（无接线，纯软件自检）
#
# 运行:  mpremote connect COMx run sys_info.py
# 期望:  RESULT: PASS
import sys
import gc

R = []


class Skip(Exception):
    pass


def chk(name, fn):
    try:
        info = fn()
        R.append((name, True, info))
        print("PASS  %-30s %s" % (name, info))
        return True
    except Skip as e:
        R.append((name, None, str(e)))
        print("SKIP  %-30s %s" % (name, e))
        return None
    except Exception as e:
        info = "%s: %s" % (type(e).__name__, e)
        R.append((name, False, info))
        print("FAIL  %-30s %s" % (name, info))
        return False


def done(suite):
    bad = [r for r in R if r[1] is False]
    print("\n---- %s: %d passed, %d failed, %d skipped ----" %
          (suite, sum(1 for r in R if r[1] is True), len(bad),
           sum(1 for r in R if r[1] is None)))
    print("RESULT:", "FAIL" if bad else "PASS")
    sys.exit(1 if bad else 0)


def t_platform():
    assert sys.platform == "zephyr", "sys.platform = %r" % sys.platform
    return "%s / %s" % (sys.platform, sys.implementation.name)


def t_version():
    return sys.version


def t_heap():
    free = gc.mem_free()
    assert free > 20000, "heap free only %d bytes" % free
    gc.collect()
    return "free=%d allocated=%d" % (gc.mem_free(), gc.mem_alloc())


def t_machine_classes():
    import machine
    want = ["Pin", "PWM", "UART", "Timer", "SoftI2C", "SoftSPI"]
    have = [n for n in want if hasattr(machine, n)]
    missing = [n for n in want if n not in have]
    assert not missing, "missing machine.%s" % ",".join(missing)
    return "machine: " + ",".join(have)


def t_machine_reset():
    import machine
    assert hasattr(machine, "reset"), "machine.reset missing (CONFIG_REBOOT=n?)"
    assert hasattr(machine, "reset_cause"), "machine.reset_cause missing"
    return "reset/reset_cause present"


def t_zephyr_module():
    import zephyr
    out = []
    if hasattr(zephyr, "is_preempt_thread"):
        out.append("preempt=%s" % zephyr.is_preempt_thread())
    if hasattr(zephyr, "list_devices"):
        devs = zephyr.list_devices()
        out.append("devices=%d" % len(devs))
    else:
        out.append("list_devices=n/a")
    assert out, "zephyr module empty"
    return " ".join(out)


def t_key_devices():
    import zephyr
    if not hasattr(zephyr, "list_devices"):
        raise Skip("CONFIG_MICROPY_DYNAMIC_DEVICE_INFOS=n")
    names = set()
    for entry in zephyr.list_devices():
        # (name, api) 或 (name, api, (labels...))
        try:
            names.add(entry[0])
        except Exception:
            pass
    need = ["usart1", "lpuart1", "pwm20", "gpioa", "gpiog"]
    found = [n for n in need if any(n in str(x) for x in names)]
    assert len(found) >= 4, "only found %s of %s" % (found, need)
    return "found " + ",".join(found)


def t_time():
    import time
    t0 = time.ticks_ms()
    time.sleep_ms(100)
    dt = time.ticks_diff(time.ticks_ms(), t0)
    assert 80 <= dt <= 200, "sleep_ms(100) measured %d ms" % dt
    return "sleep_ms accuracy %d ms/100" % dt


def t_qstr_pin_names():
    # 引脚名字表是否编进固件：用不存在/存在的名字各探一次
    from machine import Pin
    p = Pin("D13")
    r = repr(p)
    assert "gpiog" in r and "3" in r, "D13 -> %s" % r
    return "D13 -> %s" % r


chk("sys.platform", t_platform)
chk("firmware version", t_version)
chk("heap", t_heap)
chk("machine classes", t_machine_classes)
chk("machine.reset", t_machine_reset)
chk("zephyr module", t_zephyr_module)
chk("key devices", t_key_devices)
chk("time.sleep_ms", t_time)
chk("pin name table", t_qstr_pin_names)
done("System Information")
