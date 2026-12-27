import time
from machine import ADC, Pin

PINS = ("A0", "A1", "A2", "A3", "A4", "A5")
TUPLES = (("adc1", 1, "A0"), ("adc1", 2, "A1"), ("adc2", 13, "A2"),
          ("adc1", 15, "A3"), ("adc1", 14, "A4"), ("adc1", 7, "A5"))
VREF_MV = 3300
SAMPLES = 4

def sample(adc):
    s = 0
    for _ in range(SAMPLES):
        s += adc.read()
        time.sleep_ms(2)
    return s // SAMPLES

print("=== ADC SIMPLE TEST START ===")

# 1. 引脚名方式读取
print("\n[NAME MODE]")
for n in PINS:
    try:
        adc = ADC(n)
        val = sample(adc)
        print("%s = %d" % (n, val))
    except Exception as e:
        print("%s ERR: %s" % (n, e))

# 2. (dev, chan) 元组方式读取
print("\n[TUPLE MODE]")
for dev, ch, n in TUPLES:
    try:
        adc = ADC((dev, ch))
        val = sample(adc)
        print("%s (%s,%d) = %d" % (n, dev, ch, val))
    except Exception as e:
        print("%s (%s,%d) ERR: %s" % (n, dev, ch, e))

# 3. read_u16 / read_uv 单路测试
print("\n[U16 / UV TEST A4]")
try:
    adc = ADC("A4")
    r = adc.read()
    u16 = adc.read_u16()
    uv = adc.read_uv()
    print("raw=%d, u16=%d, uv=%d, vref=%dmV" % (r, u16, uv, VREF_MV))
except Exception as e:
    print("ERR: %s" % e)

# 4. 同时多个ADC对象
print("\n[MULTIPLE ADC INSTANCES]")
try:
    adc_list = [ADC(p) for p in PINS]
    out = [str(a.read()) for a in adc_list]
    print("vals: " + " ".join(out))
except Exception as e:
    print("ERR: %s" % e)

print("\n=== ADC TEST END ===")

