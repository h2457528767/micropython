# TITAN-RA8P1 测试脚本

这 7 个脚本覆盖 40 针排针（J18）的全部已使能外设，外加板载 microSD 卡。
全部只用 `machine` / `time` / `os` 标准模块，可以直接在 Thonny 里打开、按
**F5** 运行，也可以"上传到设备"——固件的根目录就是板上那张卡。

| 脚本 | 覆盖外设 | 需要外部接线 |
| --- | --- | --- |
| `01_gpio.py` | 24 个数字脚输出/回读、上拉输入、`Pin.irq()` | 中断测试需把 J18-24 (P113) 短接到 GND |
| `02_adc.py` | P000/P001/P002/P003、P805/P806、P513（AN000-AN003、AN016-AN018） | 可选：接 3V3/GND 看读数变化 |
| `03_i2c.py` | `I2C(2)`：扫描 + 读器件 + 错误路径（EEPROM 段扫到才做） | 不需要（实测只有 IST8310 0x0E 应答） |
| `04_spi.py` | `SPI(0)`（RSPI0）：回环、速率、四种模式、读 JEDEC ID | **必须**把 J18-19(MOSI) 与 J18-21(MISO) 短接 |
| `05_pwm.py` | 13 路 GTIOC 的 `freq` / `duty_u16` / `duty_ns` / 共用频率 | 可选：LED+电阻、舵机、蜂鸣器 |
| `06_console.py` | 固件版本、时钟、`machine` 能力清单、控制台约束 | 不需要 |
| `07_sdcard.py` | 根目录列表、容量、文本/二进制读写、删除；Thonny 上传走的就是这条路径 | 需要插一张 FAT32 卡 |

建议顺序：`06_console.py` → `07_sdcard.py` → `01_gpio.py` → `02_adc.py` →
`03_i2c.py` → `04_spi.py` → `05_pwm.py`。

## 两个必须知道的固件特性

1. **时间基准**：`time.ticks_us()` / `time.ticks_ms()` 实机实测正常推进
   （20 ms 忙等 = 20 003 µs，系统时钟 1 GHz）。脚本仍统一用 `ticks_us()` 忙等，
   精度更高，也不依赖 tick 状态。早期日志曾记录 `sleep_ms()` 卡死，现已判定为
   误判：连读两次 `ticks_ms()` 本该相等，那不是冻结的证据。

2. **文件系统在 microSD 卡上**：固件把 SDHIMMC0（板载 CN1 卡座）挂到 `/`，
   所以 `os.listdir("/")`、`open("x.py","w")`、Thonny 的"上传到设备"都直接落在
   卡上；往卡里放 `main.py` 上电就会自动执行。卡没插或不是 FAT 时固件不会格式化，
   `open(...,"w")` 会抛 `OSError: [Errno 19] ENODEV`——这就是"上传失败"的唯一原因。

3. **控制台占用 SCI8**：`machine.UART(8)` 被保留（抛 `ValueError`），
   所以没有可用的 `machine.UART`；排针 P805/P806 是 SCI8 的 A 组，只能当
   GPIO/ADC。

## 端口能力速查

```
GPIO : 全部 J18 信号脚（P814 P815 P303 P805 P806 P714 P109 P712 P108 P715
       P713 P115 P609 P001 P610 P113 P112 P708 P709 P000 P002 P003 PB07
       P911 PB06 P912 P513 P807）
ADC  : P000 P001 P002 P003 P805 P806 P513
I2C  : I2C(2)  SCL=P709  SDA=P708
SPI  : SPI(0)  SCK=P610  MOSI=P115  MISO=P609   CS 用 P113 / P112
PWM  : P713 P712 (GPT2) P912 P911 (GPT3) P303 (GPT7) PB06 PB07 (GPT9)
       P109 P108 (GPT10) P715 P714 (GPT12) P807 P513 (GPT13)
```
