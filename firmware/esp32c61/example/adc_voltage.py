import machine, time

adc = machine.ADC(machine.Pin(1))    # 引脚
adc.atten(machine.ADC.ATTN_11DB)      # 量程 0~3.3V（必设）
adc.width(machine.ADC.WIDTH_12BIT)    # 12 位，0~4095

while True:
    raw = adc.read()
    volt = raw / 3330 * 3.3
    print("raw={:4d}  vol={:.3f} V".format(raw, volt))
    time.sleep(0.05)
