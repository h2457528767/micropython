# NUCLEO-H7P5II MicroPython 固件

面向 **NUCLEO-H7P5II / MB2233（STM32H7P5IIK6）** 的 MicroPython 固件，使用
**MicroPython 1.30.0-preview + Zephyr 4.5.99**。目标是在保留 MicroPython
易用性的同时，提供 GPIO、ADC、I2C、SPI、UART、PWM、RTC 和内部
LittleFS 文件系统，并尽量兼容官方 STM32 MicroPython 的用法。

## 1. 固件信息

固件版本信息：

- MicroPython：`v1.30.0-preview`
- Zephyr：`4.5.99+0`
- Zephyr 基线 commit：`1faf2bfd0156ab53a6c75e345ca939f600875b97`
- 构建日期：2026-12-29
- 板名：`nucleo_h7p5ii`，SoC：`stm32h7p5xx`


## 2. 架构说明

这不是官方 STM32 MicroPython port，而是 **MicroPython 的 Zephyr port**
构建出的固件：

```
MicroPython 解释器 / machine 模块
            |
       Zephyr 4.5.99
   （驱动、设备树、调度、文件系统）
            |
      STM32H7P5 硬件
```

之所以采用这条路线，是因为本任务开始时上游 MicroPython 的 STM32 port
对 STM32H7P5/MB2233 的支持并不完整，而 Zephyr 4.5.99 已包含 H7P SoC、
NUCLEO-H7P5II 板以及 ADC/SPI/I2C/UART/RTC 等驱动。项目基于 G564 项目的
Zephyr MicroPython 适配继续开发，而不是重新移植 STM32 原生 port。

在 Zephyr MicroPython port 的基础上，本项目主要增加了：

1. **H7P 外设支持**
   - 在 Zephyr 的 H7P SoC 设备树中补充 ADC1/2/3/4、ADC 公共节点、
     ADC 模拟传感器节点和 I2C 节点默认时钟。
   - 修正 STM32 ADC 校准代码对 H7P 系列 HAL 的适配。
   - 在板级 overlay 中配置 ADC 通道、ADC 时钟、RTC 时钟源和 flash 分区。
2. **Arduino 风格引脚**
   - `Pin("PA5")`、`Pin("A0")`、`Pin("D13")`、`Pin("LED1")` 等名称。
   - `ADC("A0")` 以及 `PWM("LED2")` 等按板级引脚名查找资源。
3. **machine.RTC**
   - 新增 `machine_rtc.c`，将 Zephyr RTC API 暴露为
     `RTC().datetime()` / `RTC().init()`。
4. **STM32 风格数字构造器**
   - `I2C(3)`、`SPI(1)`、`UART(4)` 等整数参数会映射到 Zephyr 的
     `i2c3`、`spi1`、`uart4` 设备。
5. **根文件系统**
   - LittleFS 在 Zephyr 层挂载到 `/flash`，MicroPython 中暴露为根目录 `/`，
     不需要手动 `os.mount()`。
6. **1 MiB 应用分区**
   - 使用 `CONFIG_USE_DT_CODE_PARTITION=y`，镜像链接到
     `application_partition`，不会覆盖 1 MiB 处的 LittleFS 存储分区。
   - 分区节点使用 `zephyr,mapped-partition`（不是已弃用的
     `fixed-partitions`）。在 Zephyr 4.5.99 下，后者会使代码分区地址被
     再次加上 flash 基址，链接到错误的 `0x10000000`；构建后应确认
     链接地址仍为 `0x08000000`。

本固件 **未启用** 网络、Bluetooth、USB device、CAN、WDT、DAC、I2S。
这些不是本任务的必要外设；如需使用，需要继续移植 Zephyr 驱动和
MicroPython 绑定。

---

## 3. 资源占用

最近一次构建结果：

| 项目     |    使用量 | 区域大小 |   占比 |
| -------- | --------: | -------: | -----: |
| FLASH    | 364,756 B |    1 MiB | 34.79% |
| RAM      | 173,356 B |  320 KiB | 52.90% |
| ITCM     |       0 B |  192 KiB |  0.00% |
| DTCM     |       0 B |  128 KiB |  0.00% |
| AHBSRAM  |       0 B |   96 KiB |  0.00% |
| IDT_LIST |       0 B |   32 KiB |  0.00% |

- MicroPython GC heap：`131072` 字节
- 主栈：`8192` 字节
- 系统 workqueue 栈：`2048` 字节
- Zephyr 系统 heap pool：`16384` 字节

链接地址已验证：ELF 入口点为 `0x08007075`，第一个 LOAD 段位于
`0x08000000`，map 中的 FLASH 区域为 `0x08000000..0x080FFFFF`；
`zephyr.hex` 的首条扩展地址记录也是 `0x0800`。因此 `.bin` 应烧录到
`0x08000000`，不会与 `0x08100000` 的 LittleFS 分区重叠。

---

## 4. 引脚与外设

### 4.1 板载 LED 和用户按键

| 名称                  | 引脚 | 说明                             |
| --------------------- | ---- | -------------------------------- |
| LD1 / LED1 / D13      | PG9  | 绿色 LED；同时是 SPI1 SCK        |
| LD2 / LED2            | PF1  | 红色 LED                         |
| LD3 / LED3            | PF4  | 蓝色 LED                         |
| B1 / SW / USER_BUTTON | PC13 | 用户按键，按下为高电平，板载下拉 |

`Pin("LED1")`、`Pin("LED2")`、`Pin("LED3")`、`Pin("SW")` 可用。

> **LD1 的跳线选项**：默认 SB7 导通、SB8 断开时，LD1 由 PG9 驱动。UM3717
> 还给出通过 SB7/SB8 把 LD1 改接到 PB15 的可选配置。本固件的
> `LED1` 固定在 PG9；如果板上改焊了这些跳线，`Pin("LED1")` 不会自动
> 跟随到 PB15。

### 4.2 ST-LINK 虚拟串口（REPL）

| 信号      | 引脚                |
| --------- | ------------------- |
| USART2 TX | PA2                 |
| USART2 RX | PA3                 |
| 波特率    | 115200，8N1，无流控 |

连接板载 STLINK-V3EC 的 USB 接口（CN13/USB1）后，Windows 会枚举出一个
虚拟 COM 口。MicroPython REPL 从该串口输出。**不要把 UART4 的测试接线
接到 PA2/PA3**，它们已被 REPL 占用。

### 4.3 Arduino 引脚和板载资源

| 名称 | 引脚 | 主要复用                         |
| ---- | ---- | -------------------------------- |
| D0   | PD11 | UART4 RX                         |
| D1   | PD12 | UART4 TX                         |
| D2   | PC7  | 普通 GPIO                        |
| D3   | PB3  | GPIO（UM 中的 TIM2_CH2 未启用）  |
| D4   | PA4  | 普通 GPIO                        |
| D5   | PA10 | GPIO（UM 中的 TIM1_CH3 未启用）  |
| D6   | PD7  | GPIO（UM 中的 TIM2_CH3 未启用）  |
| D7   | PC6  | 普通 GPIO                        |
| D8   | PC4  | 普通 GPIO                        |
| D9   | PB15 | GPIO（UM 中的 TIM15_CH2 未启用） |
| D10  | PB7  | SPI1 NSS                         |
| D11  | PB2  | SPI1 MOSI                        |
| D12  | PC11 | SPI1 MISO                        |
| D13  | PG9  | SPI1 SCK / LED1                  |
| D14  | PC9  | I2C3 SDA                         |
| D15  | PC8  | I2C3 SCL                         |
| A0   | PA0  | ADC1 通道 1                      |
| A1   | PA1  | ADC1 通道 2                      |
| A2   | PA5  | ADC2 通道 13                     |
| A3   | PB0  | ADC3 通道 12                     |
| A4   | PE12 | ADC3 通道 16，默认 SB32 连接     |
| A5   | PC1  | ADC1 通道 7                      |

> **A4 的跳线**：UM3717 中 A4 默认通过 SB32 接到 PE12；PB11 是 SB31
> 的备选路径。本固件按默认的 **A4 = PE12** 配置。若板上改焊了 SB31/SB32，
> A4 的物理引脚会变化。
>
> 不存在 A6。

> **D13 的特殊性**：D13/SCK 与 LD1 共用 PG9。使用 SPI1 时 LD1 会随 SCK
> 闪烁；使用 `PWM("D13")` 或 `Pin("LED1")` 时 SPI1 不能再同时使用同一引脚。

### 4.4 I2C / SPI / UART

| 接口 | 实例      | 引脚                                                         | 说明                      |
| ---- | --------- | ------------------------------------------------------------ | ------------------------- |
| I2C  | `I2C(3)`  | SCL=PC8（D15），SDA=PC9（D14）                               | 需外部上拉和设备          |
| SPI  | `SPI(1)`  | SCK=PG9（D13），MISO=PC11（D12），MOSI=PB2（D11），NSS=PB7（D10） | NSS 可直接由 GPIO 控制    |
| UART | `UART(4)` | TX=PD12（D1），RX=PD11（D0）                                 | 用于用户串口，不占用 REPL |
| UART | `UART(2)` | TX=PA2，RX=PA3                                               | 板载 ST-LINK VCP / REPL   |

构造器兼容三种写法：

```python
from machine import I2C, SPI, UART

i2c = I2C(3, freq=100000)
spi = SPI(1, baudrate=1000000)
uart = UART(4, 115200)

# Zephyr 设备名写法仍然可用
i2c = I2C("i2c3", freq=100000)
spi = SPI("spi1", baudrate=1000000)
uart = UART("uart4", 115200)
```

注意：`UART(2)` 对应 REPL 使用的 USART2。在交互调试时不要重新配置或
占用 UART2 的 TX/RX。

### 4.5 ADC

可用引脚为 A0 至 A5，共 6 路 12 位 ADC：

```python
from machine import ADC

adc = ADC("A0")
print(adc.read_u16())   # 0..65535，按 12 位原始值线性扩展到 16 位
print(adc.read_uv())    # 微伏；使用板级 3.3 V 参考
print(adc.read())       # 12 位原始值 0..4095
```

ADC 的参考电压按 Zephyr 的默认值 `3300 mV` 计算。`read_u16()` 只做
分辨率缩放，适合比例测量；`read_uv()` 是电压换算，精度依赖 VDDA 是否
确实为 3.3 V。若需要精密电压，请先测量 VDDA。

A0–A5 不能同时作为普通数字输出/ PWM 使用：一个焊盘在上电后的功能是
模拟输入还是数字复用，需要避免互相冲突。`Pin("A0")` 仍然可以用于数字
输入。

### 4.6 RTC

`machine.RTC` 使用 H7P 的 RTC 和 LSE 32.768 kHz 时钟：

```python
from machine import RTC

rtc = RTC()
print(rtc.datetime())

# (year, month, day, weekday, hour, minute, second, microsecond)
# weekday: 1=Monday ... 7=Sunday
rtc.datetime((2026, 12, 29, 2, 12, 0, 0, 0))
print(rtc.datetime())

rtc.init((2026, 12, 29, 2, 12, 30, 0, 0))
```

支持：

- 无参构造 `RTC()`
- `datetime()` 读取 8 元组
- `datetime(tuple)` 设置日期时间（年份 2000–2099）
- `init(tuple)` 设置日期时间

不支持：

- RTC alarm、wakeup、周期性唤醒
- 通过 MicroPython 访问 RTC 备份寄存器
- RTC 校准寄存器接口

若需掉电保持时间，需要保证 VBAT/备份域供电；具体板载供电方式请以
实物和 UM3717 为准。RTC 的时间精度取决于 LSE 是否起振和晶振精度。

### 4.7 文件系统与 Flash 分区

| 分区        |     起始地址 |  大小 | 用途     |
| ----------- | -----------: | ----: | -------- |
| application | `0x08000000` | 1 MiB | 固件镜像 |
| storage     | `0x08100000` | 1 MiB | LittleFS |

MicroPython 中：

```python
import os

print(os.listdir("/"))

with open("/hello.txt", "w") as f:
    f.write("hello")

print(open("/hello.txt").read())
```

- 文件放在根目录 `/`，例如 `/main.py`、`/test_info.py`。
- **不存在 `/flash` 目录**。Zephyr 内部挂载点是 `/flash`，但
  MicroPython 通过根 VFS 暴露，因此从 REPL 看到的是 `/`。
- 首次启动时 LittleFS 会在 storage 分区自动格式化；此后文件应能在
  复位后保留。
- 没有 FATFS，也不能通过该固件直接访问外部 SD 卡。

---

## 5. MicroPython API 兼容性

### 5.1 可用

- `machine.Pin("PA5", Pin.OUT)`、`Pin("A0", Pin.IN)`、`Pin("D13")`、
  `Pin("LED1")`、`Pin("SW")`
- `Pin.value()`、`Pin.on()`、`Pin.off()`、`Pin.irq()`
- `machine.PWM("LED2", freq=1000, duty_u16=32768)`
- `machine.ADC("A0")` 等 6 路 ADC
- `machine.I2C(3, freq=100000)`、`machine.SPI(1, ...)`、
  `machine.UART(4, ...)` 的 STM32 风格数字构造器
- `machine.RTC()`、`RTC.datetime()`、`RTC.init()`
- `machine.reset()`、`time.sleep()`、`time.sleep_ms()`、
  `time.ticks_ms()`、`time.ticks_diff()`
- `machine.SoftI2C`、`machine.SoftSPI`（Zephyr port 自带）
- LittleFS 根文件系统和 `os` 模块

### 5.2 与官方 STM32 port 的差异

1. **引脚和 ADC/PWM 名称采用字符串**
   - 本固件：`Pin("D13")`、`PWM("LED2")`、`ADC("A0")`
   - 官方 STM32 常见写法：`Pin(Pin.board.D13)`、
     `PWM(Pin.board.D13)`、`ADC(Pin.board.A0)`
   - 目前没有 `Pin.board`，`ADC()`/`PWM()` 也不将 `Pin` 对象作为参数。
     需要按本文档使用名称字符串。
2. **没有 `machine.WDT`**
   - H7P SoC 的 watchdog 节点未在本次 Zephyr 基线中启用，因此
     `CONFIG_WATCHDOG=n`。不要使用 `machine.WDT()`。
3. **没有 RTC alarm/wakeup**
   - 只有时间读写和设置。
4. **没有网络和 USB**
   - 不包含 socket、WiFi、Bluetooth、USB CDC device 等功能。
5. **PWM 只配置了板载 LED**
   - `PWM("LED1")`/`PWM("LED2")`/`PWM("LED3")` 和 `PWM("D13")`
     （D13 与 LED1 是同一引脚 PG9）可用；
     未将 D3、D5、D6、D9 等通用 Arduino 引脚配置为 PWM。
6. **`reset_cause()` 是占位实现**
   - `machine.reset()` 使用 Zephyr 正常复位；
     `machine.reset_cause()` 不能提供可靠的 STM32 复位源。
7. **文件系统不是官方 STM32 的 `/flash`**
   - 见 4.7 节。
8. **构建树是本地修改版**
   - Zephyr 和 MicroPython 均有未提交的本地修改；不要把它当作纯净的
     上游版本直接升级。

---



## 7. 烧录与 Thonny 连接

### 7.1 硬件连接

1. 用 USB-C 线连接板载 **CN13/USB1** 接口到 PC。该口同时提供
   STLINK-V3EC 的调试和虚拟串口。
2. 确认 STLINK-PWR 跳线处于正常 ST-LINK 模式（按 UM3717 的默认设置）。
3. 首次使用时，Windows 可能需要安装 STLINK-V3EC 驱动。设备管理器应出现
   “STLink Virtual COM Port”类串口。

### 7.2 使用 STM32CubeProgrammer 烧录

推荐使用 STM32CubeProgrammer 的 GUI：

1. 连接方式选择 **ST-LINK**，接口选择 **SWD**。
2. 选择 `firmware/nucleo_h7p5ii-micropython.hex`。
3. 确认地址信息正确后执行烧录，并勾选 Verify。
4. 烧录完成后复位板子。

如果使用 `.bin` 文件：

- 文件：`firmware/nucleo_h7p5ii-micropython.bin`
- 起始地址：`0x08000000`

`.hex` 文件自带绝对地址，优先使用它。

如果使用命令行工具且已安装 ST 的 `STM32_Programmer_CLI.exe`，可参考：

```powershell
STM32_Programmer_CLI.exe -c port=SWD -w firmware\nucleo_h7p5ii-micropython.hex -v -rst
```

具体参数以本机安装的 CubeProgrammer 版本为准。

### 7.3 在 Thonny 中打开 REPL

1. 打开 Thonny。
2. `Tools` → `Options` → `Interpreter`。
3. 解释器选择 **MicroPython (generic)**。
4. Port 选择板载 ST-LINK 枚举出的 COM 口，波特率 115200。
5. 点击 OK，再点击右下角的 Stop/Restart，或按 Ctrl-D 进入 REPL。

进入 REPL 后应能看到 MicroPython 版本 banner。可先运行：

```python
import sys, os, machine
print(sys.version)
print(os.uname())
```

文件管理：在 Thonny 的 Files 面板中可以看到根目录 `/`。测试脚本可直接
拖到板子上，或使用 Thonny 的 “Upload current script”。

---

## 8. 板上测试

测试脚本位于 `tests/`。推荐先用 Thonny 将整个 `tests` 目录上传到板子的
根目录（或逐个上传），然后在 REPL 中执行：

```python
exec(open("/tests/test_info.py").read())
```

测试顺序与接线要求：

| 测试脚本                | 需要接线/操作             | 作用                                            |
| ----------------------- | ------------------------- | ----------------------------------------------- |
| `test_info.py`          | 无                        | 打印版本、检查 machine 类、Pin 名称、根文件系统 |
| `test_gpio.py`          | 5 秒内按一下 B1（可选）   | 三颗 LED 闪烁、GPIO 输入、按键中断              |
| `test_pwm.py`           | 无                        | LED2/LED3 PWM 占空比变化                        |
| `test_adc.py`           | 可选：A0→3.3 V，A5→GND    | 读取 A0–A5 的 raw/u16/uv                        |
| `test_rtc.py`           | 无                        | RTC 设置、读回和走时                            |
| `test_filesystem.py`    | 无                        | 根文件系统写入、读取、删除、statvfs             |
| `test_i2c_scan.py`      | 可选：外接 I2C 设备及上拉 | 扫描 I2C3 地址                                  |
| `test_spi_loopback.py`  | **D11 ↔ D12 短接**        | SPI1 主机回环                                   |
| `test_uart_loopback.py` | **D1 ↔ D0 短接**          | UART4 回环                                      |

注意事项：

- **SPI 测试**：D11=PB2（MOSI）接 D12=PC11（MISO）。D13=PG9（SCK）兼
  LD1，所以测试时 LED1 会闪。不要用长线，1 MHz 下短跳线即可。
- **UART 测试**：D1=PD12（TX）接 D0=PD11（RX）。UART4 与 REPL 的 USART2
  是不同外设，不会抢占 REPL。
- **ADC 测试**：用 3.3 V 和 GND 直接接 ADC 输入前，确认引脚和电压范围；
  不要超过 3.3 V。也可以用 10 kΩ 电位器分压。悬空引脚的读数会漂移，这是
  正常现象。A4 的物理引脚取决于 SB31/SB32。
- **I2C 扫描**：仅扫描不会写设备。若没有外接从机，返回空列表是正常的，
  不代表 I2C 控制器故障；需外接上拉和设备进一步验证。
- **RTC**：脚本会把时间设置为 2026-12-29 12:00:00。如果板子有真实时间
  需求，测试后请重新设置。
- **文件系统**：测试会创建并删除 `/_mp_test.txt`，不会改动其他文件。
- **PWM 测试**会改变 LED2/LED3 的显示状态，结束后调用 `deinit()`。
- **GPIO 测试**中的按钮中断只在 5 秒窗口内有效；没按键不会视为程序错误。
- 建议每个测试之间复位一次板子（按 RESET 或在 REPL 执行软复位）。部分测试
  会重新配置共用焊盘，例如 `test_info.py`/`test_gpio.py` 操作 D13/PG9 后，
  后续 SPI1 测试需要重新初始化引脚。

这些脚本的预期结果需要在真实板子上确认；目前仅完成了代码和语法检查，
未做硬件运行验证。

---

## 限制

1. **硬件未验证**：这是最重要的限制。UART/SPI/I2C 的引脚复用、ADC
   时钟和 RTC LSE 起振都需要上板确认。
2. **WDT 未启用**：没有 `machine.WDT`。H7P 的 watchdog 设备树和驱动
   适配需要后续补齐。
3. **RTC 功能有限**：没有 alarm/wakeup、备份寄存器接口。
4. **通用 PWM 不足**：只有 LED 的 3 路 PWM，尚未把 D3/D5/D6/D9 等
   Arduino 引脚映射到定时器通道。
5. **ADC/PWM 构造器不接受 `Pin` 对象**：使用名称字符串形式。
6. **无网络/USB/CAN**：不适合需要这些接口的应用。
7. **未在真实硬件上验证低功耗和掉电保持**。
8. **本地修改**：Zephyr 和 MicroPython 树带有本项目的补丁。如果未来要
   合并上游版本，需要重新审视设备树、ADC 校准、RTC 和文件系统补丁。

