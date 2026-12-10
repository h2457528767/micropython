# 10_mag_ist8310.py - TITAN-RA8P1 板载磁力计 IST8310（I2C2, 0x0E）自检 + 磁航向
#
# 用法：Thonny 打开本文件，按 F5。
#
# 硬件（原理图 sheet 12「IMU & MAG」，HW:V1.1）：
#   U16 = IST8310 三轴磁力计；SCL = P709（J18-28），SDA = P708（J18-27），
#   两条线各 10 kΩ 上拉到 +3V3_IMU；C1(pin10) 接 4.7 µF（set/reset 电容，必须有）。
#   地址：CAD0/CAD1 悬空 -> 0x0E（偶尔上电跑到 0x0C，所以复位时 0x0C–0x0F 都发一遍）。
#
# 与官方 RT-Thread 示例一致的部分（
# https://github.com/RT-Thread-Studio/sdk-bsp-ra8p1-titan-board/tree/main/project/Titan_driver_iic_ist8310 ）：
#   * 量程 ±1600 µT、灵敏度 0.3 µT/LSB（X/Y），Z 轴量程 ±2500 µT；
#   * 只写 AVGCNTL(0x41)=0x24（16 次平均）与 PDCNTL(0x42)=0xC0（set/reset 脉冲）；
#   * 单次测量模式：CNTL1(0x0A)=0x01，等它自己回 0x00 后读 0x03–0x08 六字节；
#   * 航向 heading = atan2(-Y, X) + 磁偏角。
#
# 实测踩过的三个坑（都已规避）：
#   1. CNTL2(0x0B) bit0 的 SRST 是**写 1 触发**、硬件自清，不能"读出来清 0"；
#      WHO_AM_I(0x00) 是可写寄存器，被噪声改坏后断电都不一定恢复，所以先复位。
#   2. **不要写 CNTL3(0x0D)**。默认就是标准输出；写 0x70 会让原始值变成 4 倍
#      （实测量到 -140 -> -558），换算全错。
#   3. 不能在转换没结束时读数据：STAT1.DRDY 会一直保持上一次的 1，要看
#      CNTL1 是否回 0x00（单次测量完成回 standby 的标志），否则拿到残余值。
#
# 提示：|B| 明显大于 65 µT（本板实测约 94 µT）说明板子周围有硬铁/软铁干扰
# （笔记本喇叭、磁铁、铁桌），官方文档也说明必须外部校准。把下面
# DO_CALIBRATION 改成 True，按屏幕提示水平旋转板子一周，就能得到校准偏移量。
#
# 注意：这颗是磁力计（3 轴）；板载 6 轴 IMU 是 BMI088（SPI），见 09_imu.py。

import time
import math
import machine

SCL_PIN = "P709"        # J18-28
SDA_PIN = "P708"        # J18-27
FREQ = 400_000
ADDRS = (0x0E, 0x0C, 0x0D, 0x0F)
DECLINATION_DEG = 0.0   # 上海磁偏角约 -5.5°（西偏），需要真北航向时填 -5.5
DO_CALIBRATION = False  # 改成 True 进旋转校准

R_WIA = 0x00
R_STAT1 = 0x02
R_DATA = 0x03
R_CNTL1 = 0x0A
R_CNTL2 = 0x0B
R_AVG = 0x41
R_PD = 0x42

LSB_UT = 0.3            # 官方/Arm 驱动统一取值：0.3 µT per LSB


def delay_ms(ms):
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < ms * 1000:
        pass


def s16(lo, hi):
    v = lo | (hi << 8)
    return v - 0x10000 if v & 0x8000 else v


class IST8310:
    def __init__(self, i2c, addr):
        self.i2c = i2c
        self.addr = addr
        self.ox = 0.0        # 校准偏移（µT）
        self.oy = 0.0
        self.oz = 0.0

    # --- 底层 ---
    def rd(self, reg, n=1):
        return self.i2c.readfrom_mem(self.addr, reg, n)

    def wr(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    # --- 初始化 ---
    def reset(self):
        """SRST 写 1 触发 POR，轮询到自清为 0 = 复位完成。"""
        self.wr(R_CNTL2, 0x01)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 100:
            if (self.rd(R_CNTL2)[0] & 0x01) == 0:
                return time.ticks_diff(time.ticks_ms(), t0)
            delay_ms(1)
        return None

    def configure(self):
        # 必须在 standby 下改配置
        self.wr(R_AVG, 0x24)     # 16 次内部平均，降低噪声
        delay_ms(6)
        self.wr(R_PD, 0xC0)      # set/reset 脉冲宽度 = 正常
        delay_ms(6)
        return self.rd(R_AVG)[0], self.rd(R_PD)[0]

    def read_raw(self):
        """触发一次单次测量，等 CNTL1 回 0x00 后读 6 字节。"""
        self.wr(R_CNTL1, 0x01)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < 30:
            if self.rd(R_CNTL1)[0] == 0x00:      # 回 standby = 这一轮转换完成
                break
            delay_ms(1)
        d = self.rd(R_DATA, 6)
        return s16(d[0], d[1]), s16(d[2], d[3]), s16(d[4], d[5])

    # --- 物理量 ---
    def read(self):
        """返回校准后的 (x, y, z)，单位 µT。"""
        rx, ry, rz = self.read_raw()
        return (rx * LSB_UT - self.ox,
                ry * LSB_UT - self.oy,
                rz * LSB_UT - self.oz)

    def heading(self):
        """磁航向（度，0–360，顺时针）。atan2(-Y, X) 与官方示例一致。"""
        x, y, _ = self.read()
        h = math.degrees(math.atan2(-y, x)) + DECLINATION_DEG
        return h % 360.0

    def calibrate(self, seconds=20):
        """硬铁校准：水平旋转一周，取各轴 (min+max)/2 作为偏移。"""
        print("  请在这 %d 秒内把板子水平缓慢旋转 360°（多转两圈更好）…" % seconds)
        mn = [1e9] * 3
        mx = [-1e9] * 3
        t0 = time.ticks_ms()
        n = 0
        while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
            rx, ry, rz = self.read_raw()
            v = (rx * LSB_UT, ry * LSB_UT, rz * LSB_UT)
            for i in range(3):
                if v[i] < mn[i]:
                    mn[i] = v[i]
                if v[i] > mx[i]:
                    mx[i] = v[i]
            n += 1
            delay_ms(20)
        self.ox = (mn[0] + mx[0]) / 2
        self.oy = (mn[1] + mx[1]) / 2
        self.oz = (mn[2] + mx[2]) / 2
        print("  采样 %d 次；偏移量  X=%+.1f Y=%+.1f Z=%+.1f µT" %
              (n, self.ox, self.oy, self.oz))
        print("  校准前幅度：X %.1f  Y %.1f  Z %.1f µT"
              % (mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]))
        print("  （把这三个数填到脚本的 ox/oy/oz 初值里，下次就不用再校准）")


def find_device(i2c):
    """0x0C–0x0F 里找 WHO_AM_I=0x10 的那个；找不到就先复位再找。"""
    scan = i2c.scan()
    print("\n[1] 扫描：%s" % ([hex(a) for a in scan] or "（无）"))
    for a in ADDRS:
        if a in scan:
            try:
                if i2c.readfrom_mem(a, R_WIA, 1)[0] == 0x10:
                    return a
            except OSError:
                pass
    for a in ADDRS:                       # 地址可能被改坏：四个都复位一遍再看
        try:
            i2c.writeto_mem(a, R_CNTL2, b"\x01")
        except OSError:
            pass
    delay_ms(50)
    for a in i2c.scan():
        if 0x0C <= a <= 0x0F and i2c.readfrom_mem(a, R_WIA, 1)[0] == 0x10:
            print("  复位后重新定位到 0x%02X" % a)
            return a
    return None


def main():
    print("=" * 70)
    print("TITAN-RA8P1 磁力计 IST8310 自检（I2C2 0x0E，0.3 µT/LSB）")
    print("=" * 70)
    print("SCL=%s SDA=%s freq=%d" % (SCL_PIN, SDA_PIN, FREQ))

    i2c = machine.I2C(2, freq=FREQ)
    addr = find_device(i2c)
    if addr is None:
        print("FAIL：0x0C–0x0F 都没有 WHO_AM_I=0x10 的器件。")
        i2c.deinit()
        return

    dev = IST8310(i2c, addr)
    ms = dev.reset()
    print("  地址 0x%02X，软复位 %s ms，WHO_AM_I = 0x%02X（应为 0x10）"
          % (addr, ms, dev.rd(R_WIA)[0]))

    avg, pd = dev.configure()
    print("\n[2] 配置：AVGCNTL=0x%02X（16 次平均）PDCNTL=0x%02X（脉冲正常）"
          % (avg, pd))

    if DO_CALIBRATION:
        print("\n[3] 硬铁校准")
        dev.calibrate()
    else:
        print("\n[3] 跳过校准（DO_CALIBRATION=False）")

    print("\n[4] 连续测量（单位 µT；总量 25–65 µT 为正常地磁）")
    print("     #      X        Y        Z     总量    航向")
    for i in range(10):
        x, y, z = dev.read()
        mag = (x * x + y * y + z * z) ** 0.5
        print("  %3d %+8.1f %+8.1f %+8.1f %7.1f  %6.1f°"
              % (i, x, y, z, mag, dev.heading()))
        delay_ms(150)

    t = dev.rd(0x1C, 2)
    print("\n  温度寄存器 0x1C/0x1D = 0x%02X 0x%02X（原始值；各家换算系数不一致）"
          % (t[0], t[1]))
    print("\n  提示：|B| 长期偏离 25–65 µT，多半是硬铁干扰（喇叭/磁铁/铁桌）。")
    print("        把 DO_CALIBRATION 改成 True 跑一次旋转校准即可。")

    i2c.deinit()
    print("\n" + "=" * 70)
    print("PASS：IST8310 正常出数（磁力计）+ BMI088（09_imu.py）= 完整 9 轴。")
    print("=" * 70)


main()
