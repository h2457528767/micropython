# 09_imu.py - TITAN-RA8P1 板载 6 轴 IMU 自检（BMI088，SPI0）
#
# 用法：Thonny 打开本文件，按 F5。
#
# 为什么不再是 I2C/LSM6DS3TR-C：
#   原理图 sheet 12（IMU & MAG，HW:V1.1）上只有两颗器件——
#     U17 = BMI088（3 轴加速度 + 3 轴陀螺，Bosch）
#     U16 = IST8310（3 轴磁力计，见 10_mag_ist8310.py）
#   全图检索 LSM6DS3TR-C / LSM6DS3 / LSM6DSL 都没有结果。BMI088 在这块板子上
#   走的是 SPI：RSPCK0=P610、MOSI0=P115、MISO0=P609（正是 J18-23/19/21 那一路
#   RSPI0 组 B 的同一组线），两片的片选单独引到
#     CSB1（加速度）= P612（原理图 net SSLA0）
#     CSB2（陀螺）  = P300（原理图 net SSLA3）
#   PS（pin 7，只决定陀螺的接口）在板上接地 -> 陀螺选 SPI；
#   加速度计上电永远是 I2C 模式，必须在 CSB1 上制造一次上升沿才切到 SPI ——
#   所以本脚本第一步先做一次"读 ACC_CHIP_ID 的假事务"并把结果丢掉。
#   另外：加速度计读寄存器要先收 1 个 dummy 字节，陀螺不用（Bosch 数据手册）。
#
# 注意：板载 IMU 和 J18 排针共用同一路 RSPI0。如果之前跑 04_spi.py 时在
#       J18-19(MOSI) 与 J18-21(MISO) 之间插了回环短接线，请先拔掉——那条线会
#       把 MOSI 直连到 MISO，读回来的数据全是自己发出去的内容，ID 自然不对。
#
# 如果看到 "SPI transfer error -3 / -4 / -5"，那是 RSPI0 驱动层的自检报错，
# 与 BMI088 无关：
#   -3  SPTEF 一直不置位  -> RSPI 模块时钟 / SPE 没使能
#   -4  SPRF 一直不置位   -> SCK 没有输出（引脚复用/PSEL 不对）
#   -5  MODF/PERF/OVRF    -> 帧格式不对（SPCMD 配置）
# 这三个码由 polled 版本驱动直接给出，看到就把整段日志发我。
#
# 如果 SPI 读不到 ID，脚本会自动去 I2C 上找，并把结论打印出来：
#   0x6A / 0x6B -> 你的板子确实装了 LSM6DS3TR-C（不是 BMI088），会直接跑 LSM6DS3TR-C 的读法
#   0x18 / 0x19 -> BMI088 加速度计还在 I2C 模式（CSB1 没切过去）
#   0x68 / 0x69 -> BMI088 陀螺还在 I2C 模式（PS 没拉低）
#   0x0E        -> IST8310 磁力计（正常）

import time
import machine

SPI_ID = 0
PIN_SCK = "P610"      # J18-23
PIN_MOSI = "P115"     # J18-19
PIN_MISO = "P609"     # J18-21
PIN_ACC_CS = "P612"   # BMI088 CSB1
PIN_GYR_CS = "P300"   # BMI088 CSB2

BMI088_ACC_ID = 0x1E
BMI088_GYR_ID = 0x0F

# 量程 -> 每个 LSB 对应的物理量
ACC_LSB_PER_G = {0x00: 10920.0, 0x01: 5460.0, 0x02: 2730.0, 0x03: 1365.0}
GYR_LSB_PER_DPS = {0x00: 16.384, 0x01: 32.768, 0x02: 65.536,
                   0x03: 131.072, 0x04: 262.144}


def delay_ms(ms):
    # 与其它测试脚本一致：用 ticks_us 忙等，不依赖 sleep
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < ms * 1000:
        pass


def s16(lo, hi):
    v = lo | (hi << 8)
    return v - 0x10000 if v & 0x8000 else v


class Bmi088:
    """BMI088 的 SPI 访问：两片共一条 SPI，各自一个片选。"""

    def __init__(self, spi, acc_cs, gyr_cs):
        self.spi = spi
        self.acc_cs = acc_cs
        self.gyr_cs = gyr_cs
        self.acc_range = 0x00
        self.gyr_range = 0x00

    # --- 底层 ---
    def _read(self, cs, reg, n, dummy):
        # SPI 读：地址最高位置 1；(加速度计还要多收 1 个 dummy 字节)
        tx = bytes([reg | 0x80]) + bytes(n + dummy)
        rx = bytearray(len(tx))
        cs.value(0)
        self.spi.write_readinto(tx, rx)
        cs.value(1)
        return rx[1 + dummy:]

    def _write(self, cs, reg, val):
        cs.value(0)
        self.spi.write(bytes([reg & 0x7F, val]))
        cs.value(1)

    # --- 初始化 ---
    def acc_chip_id(self, switch=True):
        if switch:
            # 加速度计上电默认 I2C；读一次（丢弃）制造 CSB1 上升沿，切到 SPI
            self._read(self.acc_cs, 0x00, 1, 1)
            delay_ms(1)
        return self._read(self.acc_cs, 0x00, 1, 1)[0]

    def gyr_chip_id(self):
        return self._read(self.gyr_cs, 0x00, 1, 0)[0]

    def acc_init(self, acc_range=0x00, odr=0x0A, bw=0x02):
        # 0x7E 软复位 -> 0xB6，等 50 ms
        self._write(self.acc_cs, 0x7E, 0xB6)
        delay_ms(50)
        # 复位后再打一次"假读"，确保这颗 die 仍停在 SPI 模式（保险动作，结果丢掉）
        self._read(self.acc_cs, 0x00, 1, 1)
        # 0x7C ACC_PWR_CONF: 0x00 = 正常工作（复位后是 0x03 suspend）
        self._write(self.acc_cs, 0x7C, 0x00)
        delay_ms(5)
        # 0x7D ACC_PWR_CTRL: 0x04 = 打开加速度计
        self._write(self.acc_cs, 0x7D, 0x04)
        delay_ms(10)
        # 0x41 ACC_RANGE: 0x00=±3g 0x01=±6g 0x02=±12g 0x03=±24g
        self._write(self.acc_cs, 0x41, acc_range)
        # 0x40 ACC_CONF: bit6:4=带宽(0x02 normal) bit3:0=ODR(0x0A=400Hz)
        self._write(self.acc_cs, 0x40, (bw << 4) | odr)
        delay_ms(10)
        self.acc_range = acc_range
        # 回读确认写入生效
        conf = self._read(self.acc_cs, 0x40, 1, 1)[0]
        rng = self._read(self.acc_cs, 0x41, 1, 1)[0]
        pwr = self._read(self.acc_cs, 0x7D, 1, 1)[0]
        return conf, rng, pwr

    def gyr_init(self, gyr_range=0x00, bw=0x00):
        # 0x14 软复位 -> 0xB6，等 50 ms
        self._write(self.gyr_cs, 0x14, 0xB6)
        delay_ms(50)
        # 0x0F GYRO_RANGE: 0x00=±2000dps … 0x04=±125dps
        self._write(self.gyr_cs, 0x0F, gyr_range)
        # 0x10 GYRO_BANDWIDTH: 0x00=532Hz/2000Hz ODR
        self._write(self.gyr_cs, 0x10, bw)
        # 0x11 GYRO_LPM1: 0x00 = 正常模式
        self._write(self.gyr_cs, 0x11, 0x00)
        delay_ms(50)
        self.gyr_range = gyr_range
        rng = self._read(self.gyr_cs, 0x0F, 1, 0)[0]
        lpm = self._read(self.gyr_cs, 0x11, 1, 0)[0]
        return rng, lpm

    # --- 读数 ---
    def acc_raw(self):
        d = self._read(self.acc_cs, 0x12, 6, 1)   # 0x12..0x17
        return s16(d[0], d[1]), s16(d[2], d[3]), s16(d[4], d[5])

    def acc_g(self):
        s = ACC_LSB_PER_G.get(self.acc_range, 10920.0)
        x, y, z = self.acc_raw()
        return x / s, y / s, z / s

    def gyr_raw(self):
        d = self._read(self.gyr_cs, 0x02, 6, 0)   # 0x02..0x07
        return s16(d[0], d[1]), s16(d[2], d[3]), s16(d[4], d[5])

    def gyr_dps(self):
        s = GYR_LSB_PER_DPS.get(self.gyr_range, 16.384)
        x, y, z = self.gyr_raw()
        return x / s, y / s, z / s

    def temp_c(self):
        # 加速度计侧的 0x22/0x23，值 >>5 * 0.125 + 23
        d = self._read(self.acc_cs, 0x22, 2, 1)
        return (s16(d[0], d[1]) >> 5) * 0.125 + 23.0


def bmi088_demo():
    print("\n[1] BMI088（SPI0：SCK=%s MOSI=%s MISO=%s，CS 加速度=%s 陀螺=%s）"
          % (PIN_SCK, PIN_MOSI, PIN_MISO, PIN_ACC_CS, PIN_GYR_CS))
    acc_cs = machine.Pin(PIN_ACC_CS, machine.Pin.OUT, value=1)
    gyr_cs = machine.Pin(PIN_GYR_CS, machine.Pin.OUT, value=1)
    # BMI088 支持 SPI 模式 0 和 3，最高 10 MHz。
    # 先试硬件 RSPI0；如果固件的硬件 SPI 还没修好（抛 OSError），自动退回
    # machine.SoftSPI 软件模拟：BMI088 对时钟下限没有要求，慢一点照样能读。
    # 注意：硬件 SPI 的失败是在**第一次传输**时抛出的（构造 SPI 对象不会报错），
    # 所以"打开 + 读 ID"要整体放在 try 里，失败了再整体换 SoftSPI 重来一次。
    try:
        spi = machine.SPI(SPI_ID, baudrate=5_000_000, polarity=1, phase=1)
        dev = Bmi088(spi, acc_cs, gyr_cs)
        acc_id = dev.acc_chip_id()
        gyr_id = dev.gyr_chip_id()
        mode = "硬件 RSPI0（5 MHz，模式 3）"
    except OSError as e:
        print("  硬件 RSPI0 不可用：%s" % e)
        print("  改用 machine.SoftSPI 软件模拟（约 200 kHz，只验证器件是否在位）")
        try:
            spi.deinit()
        except Exception:
            pass
        spi = machine.SoftSPI(
            sck=machine.Pin(PIN_SCK), mosi=machine.Pin(PIN_MOSI),
            miso=machine.Pin(PIN_MISO), baudrate=200_000, polarity=1, phase=1)
        dev = Bmi088(spi, acc_cs, gyr_cs)
        acc_id = dev.acc_chip_id()
        gyr_id = dev.gyr_chip_id()
        mode = "软件 SoftSPI（200 kHz，模式 3）"
    print("  实际使用：%s" % mode)

    print("  加速度计 CHIP_ID(0x00) = 0x%02X（应为 0x1E）" % acc_id)
    print("  陀螺    CHIP_ID(0x00) = 0x%02X（应为 0x0F）" % gyr_id)

    if acc_id != BMI088_ACC_ID or gyr_id != BMI088_GYR_ID:
        print("  FAIL 两颗 die 的 ID 都不对，BMI088 没有应答")
        spi.deinit()
        return False

    conf, rng, pwr = dev.acc_init()
    print("  加速度计 ACC_CONF=0x%02X ACC_RANGE=0x%02X PWR_CTRL=0x%02X"
          % (conf, rng, pwr))
    grng, glpm = dev.gyr_init()
    print("  陀螺     GYRO_RANGE=0x%02X GYRO_LPM1=0x%02X" % (grng, glpm))

    print("\n[2] 连续读数（各轴 单位 g / dps，静止时 Z 轴应≈1g）")
    print("     #   ax      ay      az      gx      gy      gz     T/C")
    for i in range(10):
        ax, ay, az = dev.acc_g()
        gx, gy, gz = dev.gyr_dps()
        print("  %3d %+7.3f %+7.3f %+7.3f %+8.2f %+8.2f %+8.2f %6.2f"
              % (i, ax, ay, az, gx, gy, gz, dev.temp_c()))
        delay_ms(100)

    spi.deinit()
    return True


# ---------------- 备选：如果这块板真的装的是 LSM6DS3TR-C（I2C 0x6A/0x6B）---------
LSM_WHO_AM_I = 0x0F
LSM_ACC_OUT = 0x28     # 0x28..0x2D
LSM_GYR_OUT = 0x22     # 0x22..0x27


def lsm6ds3_demo(i2c, addr):
    print("\n[!] 在 I2C 0x%02X 上找到了 LSM6DS3TR-C 类的器件，按它的寄存器读：" % addr)
    who = i2c.readfrom_mem(addr, LSM_WHO_AM_I, 1)[0]
    print("    WHO_AM_I(0x0F) = 0x%02X（LSM6DS3TR-C 为 0x6A，LSM6DS3 为 0x69）" % who)
    # CTRL3_C: BDU=1(bit6) + IF_INC=1(bit2)，保证多字节读不撕裂
    i2c.writeto_mem(addr, 0x12, b"\x44")
    # CTRL1_XL: ODR=416Hz(0x6)，FS=±2g(0)  -> 0x60
    i2c.writeto_mem(addr, 0x10, b"\x60")
    # CTRL2_G:  ODR=416Hz(0x6)，FS=±245dps(0) -> 0x60（要 ±2000dps 用 0x6C）
    i2c.writeto_mem(addr, 0x11, b"\x60")
    delay_ms(100)
    print("     #   ax[g]   ay[g]   az[g]   gx[dps] gy[dps] gz[dps]")
    for i in range(10):
        a = i2c.readfrom_mem(addr, LSM_ACC_OUT, 6)
        g = i2c.readfrom_mem(addr, LSM_GYR_OUT, 6)
        ax = s16(a[0], a[1]) * 0.061 / 1000.0     # ±2g: 0.061 mg/LSB
        ay = s16(a[2], a[3]) * 0.061 / 1000.0
        az = s16(a[4], a[5]) * 0.061 / 1000.0
        gx = s16(g[0], g[1]) * 8.75 / 1000.0      # ±245dps: 8.75 mdps/LSB
        gy = s16(g[2], g[3]) * 8.75 / 1000.0
        gz = s16(g[4], g[5]) * 8.75 / 1000.0
        print("  %3d %+7.3f %+7.3f %+7.3f %+8.2f %+8.2f %+8.2f"
              % (i, ax, ay, az, gx, gy, gz))
        delay_ms(100)
    return True


def i2c_probe():
    """SPI 不通时，把 I2C 上的器件身份查清楚。"""
    print("\n[3] SPI 没有应答，检查 I2C 总线上的器件身份")
    try:
        i2c = machine.I2C(2, freq=400_000)
        found = i2c.scan()
    except Exception as e:
        print("  I2C 扫描失败：%s" % e)
        return False
    print("  I2C(2) 扫描：%s" % ([hex(a) for a in found] or "（无）"))

    lsm = None
    for addr in found:
        if addr == 0x0E:
            print("    0x0E  IST8310 磁力计（正常，见 10_mag_ist8310.py）")
        elif addr in (0x18, 0x19):
            print("    0x%02X  BMI088 加速度计仍在 I2C 模式"
                  " —— CSB1(P612) 没切到 SPI，或板上 CS 没接" % addr)
        elif addr in (0x68, 0x69):
            print("    0x%02X  BMI088 陀螺仍在 I2C 模式"
                  " —— PS(pin7) 没接地？或板上接线不同" % addr)
        elif addr in (0x6A, 0x6B):
            print("    0x%02X  LSM6DS3TR-C（你手上这块板是意法 IMU 版本）" % addr)
            lsm = addr
        else:
            print("    0x%02X  未知器件" % addr)

    ok = False
    if lsm is not None:
        try:
            ok = lsm6ds3_demo(i2c, lsm)
        except Exception as e:
            print("  LSM6DS3TR-C 读失败：%s" % e)
    i2c.deinit()
    return ok


def main():
    print("=" * 68)
    print("TITAN-RA8P1 板载 IMU 自检（BMI088 @ SPI0，备选 LSM6DS3TR-C @ I2C）")
    print("=" * 68)
    ok = False
    try:
        ok = bmi088_demo()
    except Exception as e:
        print("  BMI088 访问异常：%s" % e)

    if not ok:
        ok = i2c_probe()

    print("\n" + "=" * 68)
    if ok:
        print("PASS：板载 IMU 已读出数据（BMI088 走 SPI0，CS=P612/P300）。")
        print("静止放置时加速度 Z 轴约 +1.0 g（板子朝上）或 -1.0 g（朝下）。")
    else:
        print("FAIL：两种接口都没读到 IMU。请把上面的输出整段发我。")
        print("常见原因：CS 脚被别的东西占用 / SPI0 引脚被 J18 外部器件拉死 / 供电异常。")
    print("=" * 68)


main()