from machine import Pin, I2C
import time
from bmp280 import *
import ahtx0

# ================= I2C 初始化 =================
# AHT20 最高支持 400kHz
i2c = I2C(0, sda=Pin(1), scl=Pin(2), freq=400000)

# 扫描总线
devices = i2c.scan()
print("I2C scan result:", [hex(d) for d in devices])
# 预期看到：0x38 (AHT20)、0x76 或 0x77 (BMP280)

if 0x38 not in devices:
    print("警告: 未发现 AHT20 (0x38)")
if not (0x76 in devices or 0x77 in devices):
    print("警告: 未发现 BMP280 (0x76/0x77)")

# ================= BMP280 初始化 =================
ERROR = -8.4          # hPa，气压校准偏移；
SEA_LEVEL = 1013.25   # hPa，海平面标准气压

bmp_addr = 0x77 if 0x77 in devices else 0x76

bmp = BMP280(i2c,
             addr=bmp_addr,
             use_case=BMP280_CASE_WEATHER)

bmp.power_mode = BMP280_POWER_NORMAL
bmp.oversample = BMP280_OS_HIGH
bmp.temp_os    = BMP280_TEMP_OS_8
bmp.press_os = BMP280_TEMP_OS_4
bmp.standby    = BMP280_STANDBY_250
bmp.iir        = BMP280_IIR_FILTER_2

print("BMP280 初始化完成, addr =", hex(bmp_addr))

# ================= AHT20 初始化 =================
aht = ahtx0.AHT20(i2c)
print("AHT20 初始化完成")

time.sleep(2)   # 等传感器稳定

# ================= 海拔计算函数 =================
def altitude_HYP(hPa, temperature_k):
    """Hypsometric 公式，适用海拔 < 11km，temperature 用开尔文"""
    pressure_ratio = SEA_LEVEL / hPa
    h = (((pressure_ratio ** (1 / 5.257)) - 1) * temperature_k) / 0.0065
    return h

def altitude_IBF(hPa):
    """国际气压高度公式（BMP180 datasheet）"""
    pressure_ratio = hPa / SEA_LEVEL
    return 44330 * (1 - (pressure_ratio ** (1 / 5.255)))

# ================= 主循环 =================
print("\n开始采集，Ctrl-C 退出\n")

try:
    while True:
        # ---- BMP280 ----
        temp_c = bmp.temperature            # °C
        press_pa = bmp.pressure             # Pa
        press_hpa = press_pa * 0.01 + ERROR # hPa
        temp_k = temp_c + 273.15

        h_hyp = altitude_HYP(press_hpa, temp_k)
        h_ibf = altitude_IBF(press_hpa)

        # ---- AHT20 ----
        humi = aht.relative_humidity
        temp_aht = aht.temperature

        # ---- 输出 ----
        print("--------- 环境数据 ---------")
        print("BMP280  温度 : {:.2f} °C".format(temp_c))
        print("BMP280  气压 : {:.2f} Pa  /  {:.2f} hPa".format(press_pa, press_hpa))
        print("海拔 (Hypsometric) : {:.2f} m".format(h_hyp))
        print("海拔 (IBF)         : {:.2f} m".format(h_ibf))
        print("AHT20   温度 : {:.2f} °C".format(temp_aht))
        print("AHT20   湿度 : {:.2f} %".format(humi))
        print("两传感器温差 : {:.2f} °C".format(temp_aht - temp_c))
        print()

        time.sleep(1.5)

except KeyboardInterrupt:
    print("已停止采集")

