# NUCLEO-G564RE MicroPython 固件（Zephyr 版）——Arduino 引脚功能说明

目标板：ST Nucleo-G564RE（STM32G564RET6，LQFP64，板号 MB2067B）
原理图依据：`mb2067-schematic.pdf`
固件来源：MicroPython master 分支 `ports/zephyr` + Zephyr `main`（4.5.99）
板级定义：上游 `zephyr/boards/st/nucleo_g564re`

> **更新**：Zephyr 树升到 `1faf2bfd`，据此
> ① 打开了 **ADC**，A0–A5 可直接 `ADC("A0")`；
> ② 启用 **`/flash` 文件系统**，开机自动挂载；
> ③ **A0–A5** 模拟输入；
> 硬件 I2C/SPI 上游仍然缺节点，继续用 `SoftI2C`/`SoftSPI`。

---

## 1. 编译产物


体积（链接器 Memory Region 报告 + `arm-none-eabi-size -A`，已验证）：

| 资源 | 占用 | 可用 | 备注 |
| --- | --- | --- | --- |
| Flash | 321,584 B（314.0 KiB） | 384 KiB 应用分区 / 512 KiB 全片 | text 244,136 + rodata 71,404 + data 初值 2,936 + 向量表/设备表/ISR 表；距应用分区上界还有 71 KiB |
| SRAM 静态 | 104,224 B（101.8 KiB，90.9%） | 112 KiB | bss 5,475 + noinit 95,600 + data 2,936 + 内核小结构 |
| └ MicroPython 堆 | 64 KiB | — | `CONFIG_MICROPY_HEAP_SIZE=65536` |
| └ 主线程栈 | 8 KiB | — | `CONFIG_MAIN_STACK_SIZE=8192` |
| └ 系统堆 | 16 KiB | — | `CONFIG_HEAP_MEM_POOL_SIZE=16384` |


Flash 分区

| 分区 | 地址 | 大小 | 用途 |
| --- | --- | --- | --- |
| `application` | `0x08000000` | 384 KiB | MicroPython 固件 |
| `storage` | `0x08060000` | 128 KiB | littlefs，挂载为 `/flash`（见 §4.6） |

## 2. 烧录与 REPL

使用 STM32CubeProgrammer 软件，上传 hex 固件即可。

REPL：串口 **115200 8N1**，走 ST-Link 虚拟串口（LPUART1，PA2/PA3）。
`Ctrl-A` 进入 REPL 原始模式可粘贴代码，`Ctrl-D` 软复位。

## 3. Arduino Uno V3 引脚映射与功能

全部 20 个引脚都能用 **Arduino 名字**直接访问（与官方 STM32 端口写法一致）：

| Arduino | MCU 引脚 | GPIO | ADC | PWM | 备注 |
| --- | --- | :-: | :-: | :-: | --- |
| A0 | PA0 | ✔ | ✔ `adc1` ch1 | ✘（让给 ADC） | |
| A1 | PA1 | ✔ | ✔ `adc1` ch2 | ✘（让给 ADC） | |
| A2 | PA5 | ✔ | ✔ `adc2` ch13 | ✘（让给 ADC） | PA5 只在 ADC2 上有输入 |
| A3 | PB0 | ✔ | ✔ `adc1` ch15 | ✘（让给 ADC） | 原 `pwm17` 互补输出 |
| A4 | PB11 | ✔ | ✔ `adc1` ch14 | ✘（让给 ADC） | 原 `pwm2` ch4 |
| A5 | PC1 | ✔ | ✔ `adc1` ch7 | ✘（让给 ADC） | 原 `pwm14` ch1 |
| D0 | PD11 | ✔ | — | ✔ `pwm4` ch2 | UART4_RX、I2C2_SDA |
| D1 | PD12 | ✔ | — | ✔ `pwm4` ch3 | UART4_TX、I2C2_SCL |
| D2 | PC7 | ✔ | — | ✔ `pwm3` ch2 | I2C2_SDA(alt) |
| D3 | PB3 | ✔ | — | ✔ `pwm2` ch2 | SPI3/SPI1 alt |
| D4 | PC12 | ✔ | — | ✔ `pwm13` ch1 | SPI2_MOSI |
| D5 | PA10 | ✔ | — | ✔ `pwm2` ch1 | USART1_RX |
| D6 | PA9 | ✔ | — | ✔ `pwm2` ch3 | USART1_TX |
| D7 | PC6 | ✔ | — | ✔ `pwm3` ch1 | |
| D8 | PB6 | ✔ | — | ✔ `pwm4` ch4 | I2C1_SCL |
| D9 | PB15 | ✔ | — | ✔ `pwm15` ch2 | SPI2_MOSI |
| D10 | PB7 | ✔ | — | ✔ `pwm12` ch2 | SPI1_NSS（默认不占用，见 §4.5） |
| D11 | PB2 | ✔ | — | ✔ `pwm3` ch4 | SPI1_MOSI |
| D12 | PC11 | ✔ | — | ✔ `pwm4` ch1 | SPI1_MISO |
| D13 | PG3 | ✔ | — | ✔ `pwm20` ch4（互补输出） | **板载 LD1 绿灯**、SPI1_SCK |
| D14 | PB9 | ✔ | — | ✘ | I2C1_SDA（Arduino SDA） |
| D15 | PA15 | ✔ | — | ✘ | I2C1_SCL（Arduino SCL） |

ADC 通道号即 STM32 的单端输入编号（INPn），与 `adc1_inpN_pXY` 引脚表一致。

**A0–A5 模拟输入**


板上另有别名：`LED` = PG3（同 D13），`USER_BUTTON` = PC13（板载 USER 按键）。

## 4. Python 用法

### 4.1 数字 I/O

```python
from machine import Pin

led = Pin("D13", Pin.OUT)          # 板载 LD1
key = Pin("USER_BUTTON", Pin.IN, Pin.PULL_UP)
led.value(not key.value())

# 中断
btn = Pin("USER_BUTTON", Pin.IN, Pin.PULL_UP)
btn.irq(trigger=Pin.IRQ_FALLING, handler=lambda p: print("press"))
```

`Pin` 支持的方法只有：`init(mode, pull=None, value=…)`、`value([x])`、`on()`、`off()`、
`irq(handler=…, trigger=…, hard=…)`；常量 `IN`/`OUT`/`INOUT`/`OPEN_DRAIN`/`PULL_UP`/
`PULL_DOWN`/`IRQ_RISING`/`IRQ_FALLING`/`IRQ_LOW_LEVEL`/`IRQ_HIGH_LEVEL`。
可用引脚名固定为 overlay 中声明的 20 个 Arduino 名 + `LED`、`USER_BUTTON`（端口没有
“列出全部引脚”的 API，可参考 §3 的表格）。

两个与 STM32 端口不同、容易踩的点：

引脚名大小写敏感，必须是 `"D13"`/`"A0"` 这种 Arduino 名称；
`Pin(13)` 这类纯整数在本端口不支持（Zephyr 端口的编号规则不同）。

### 4.2 PWM

```python
from machine import PWM

p = PWM("D3", freq=1000, duty_u16=8000)   # 字符串引脚名
q = PWM(5, freq=20000, duty_ns=12000)     # 整数 = Arduino 数字号（5 → "D5"）
p.duty_u16(32768)
p.deinit()

# 仍然支持上游写法：直接指定定时器与通道（通道号从 1 开始）
a = PWM(("pwm2", 2), freq=1000, duty_u16=65535 // 2)
```



与 STM32 端口的差异（自检用例逐条验证）：

- **没有浮点 `duty=` 参数**。本端口的参数表只有 `freq`、`duty_u16`、`duty_ns`、`invert`
  （`MICROPY_PY_MACHINE_PWM_DUTY` 只有 nrf/esp*/renesas-ra 打开），
  `PWM("D3", freq=1000, duty=0.5)` 会 `TypeError`。占空比百分比请自己换算。
- 构造时 `freq` 与 duty 必须同时给，否则 `ValueError: Frequency and duty values must be set`；
  之后可以单独改 `p.freq(400)` 或 `p.duty_u16(...)`。
- 用 `duty_ns()` 设过之后 `duty_u16()` 会返回 `-1`（内部两者互斥，只保留最近设置的那个）。
- 通道号越界（如 `PWM(("pwm2", 9))`）**不报错也不输出**——端口没有检查 `pwm_set()` 的返回值，
  别依赖异常来发现写错的通道。
- 计数时钟 = 160 MHz / (`st,prescaler`+1) = **1 MHz**（overlay 里给 TIM2/3/4/12/13/15/20
  都设了 `st,prescaler=<159>`），所以 `duty_ns` 的分辨率是 1 µs，最低频率约 1 Hz 量级。

### 4.3 串口

```python
from machine import UART

console = UART("lpuart1")        # 与 REPL 同一个口，慎用
serial  = UART("uart4", baudrate=115200)   # Arduino D0=RX(PD11), D1=TX(PD12)
serial.write(b"hello\n")
serial.flush()
print(serial.read(6))
serial.deinit()
```

参数：`baudrate=115200, bits=8, parity=None, stop=1, txbuf, rxbuf, timeout=0,
timeout_char=0, flow=0`（`flow` 取 `UART.RTS`/`UART.CTS` 组合，需硬件支持）。
方法：`init(**kw)`、`deinit()`、`read([n])`、`readinto(buf)`、`readline()`、`write(buf)`、
`any()`、`txdone()`、`flush()`。

**没有 `baudrate()` 这个读回方法**（STM32 端口的习惯写法在这里会 `AttributeError`）；
要看当前配置就打印 `repr(u)`，形如
`UART("uart@40004c00", baudrate=115200, data_bits=8, parity_bits=…, stop_bits=…, timeout=…)`。
改波特率用 `u.init(baudrate=9600)` 或重新构造。

### 4.4 ADC

```python
from machine import ADC

a0 = ADC("A0")                # 按 Arduino 名字（本次新增，推荐）
a2 = ADC("A2")                # 内部自动走 adc2 的通道 13
raw = a0.read()               # 12 位原始值 0..4095
u16 = a0.read_u16()           # 定标到 16 位
uv  = a0.read_uv()            # 按基准电压折算的微伏

# 也支持上游 Zephyr 端口的写法：ADC((设备名, 通道号))
b0 = ADC(("adc1", 1))         # 与 ADC("A0") 等价
b2 = ADC(("adc2", 13))        # 与 ADC("A2") 等价
```

要点：

- 六个通道为 A0=`adc1` ch1(PA0)、A1=`adc1` ch2(PA1)、A2=`adc2` ch13(PA5)、
  A3=`adc1` ch15(PB0)、A4=`adc1` ch14(PB11)、A5=`adc1` ch7(PC1)；
  通道号就是 STM32 的单端输入编号 INPn，与 `adc1_inpN_pXY` 引脚表一致。
- 设备名只能是 **`adc1` / `adc2`**（overlay 中 `&adc1`/`&adc2` 的节点标签）。
  G5 的公共节点 `adc12_common` 与实例节点同名 `adc@42020000`，
  用 `ADC(("adc", 0))`（STM32 端口的写法）或 `("adc@42020000", 1)` 都取不到设备。
- 分辨率 12 位（G5 支持 12/10/8/6 位，overlay 固定 12），
  参考电压按 VDDA = 3.3 V（`vref-mv = <3300>`，MB2067B 的 VDDA 由 ST-Link 的 3V3 供给，
  未接外部基准），故 `read_uv()` 满量程约 3 300 000 µV；
  实际精度取决于板上 VDDA 的真实值。
- ADC 与 PWM 互斥（同一引脚二选一，见 §3）；同名引脚也不要再配成
  `Pin("A0", Pin.OUT)`，pad 离开模拟模式后读数会失真，但不报错。
- `ADC("A0")` 依赖 overlay 里 `micropython-arduino` 节点的 `io-channels` 与
  `zephyr,user` 的 `io-channels` 两处一致，改表时两边都要改。

### 4.5 I2C / SPI（软件模拟）

```python
from machine import Pin, SoftI2C, SoftSPI

i2c = SoftI2C(scl=Pin("D15"), sda=Pin("D14"), freq=100000)
print(i2c.scan())
i2c.writeto(0x50, b"\x00\x00")
print(i2c.readfrom(0x50, 8))
print(i2c.readfrom_mem(0x50, 0x0000, 8, addrsize=16))

spi = SoftSPI(baudrate=1000000, polarity=0, phase=0, bits=8,
              firstbit=SoftSPI.MSB,
              sck=Pin("D13"), mosi=Pin("D11"), miso=Pin("D12"))
out, inn = bytearray(b"\xaa"), bytearray(1)
spi.write_readinto(out, inn)          # 没有 readwrite()，同时收发用这个
# 需要硬件片选时自行控制 D10
cs = Pin("D10", Pin.OUT, value=1)
```


### 4.6 文件系统与存储

本固件打开了 Flash 驱动 + `flash_map` + littlefs，
挂载点为 **`/flash`**：

```python
import os

print(os.uname())            # sysname/nodename = zephyr, machine = 板名 + MCU
print(os.listdir("/"))       # ['flash']
with open("/flash/main.py", "w") as f:
    f.write("print('hello G5')\n")
print(os.listdir("/flash"))  # ['main.py']
```


### 4.7 单总线外设示例：DHT11 温湿度

DHT11/DHT22 这类单总线器件是**时序敏感**的，正好用来检验这个端口的位带能力。

```python
from dht11 import DHT11, DHT22, DHTError

d = DHT11("D2")                     # 也可以传 Pin 对象；D2 = PC7
hum, temp = d.read()                # -> (45.0, 24.5)
print(d.read_raw())                 # -> (45, 0, 24, 5, 74) 五个原始字节
raw, widths, info = d.measure()     # 调试：原始字节 + 40 个高电平宽度 + 时序统计
print(info)                         # {'lo':(48,51), 'hi':(24,142), 'ones':11, 'sum':74,
                                    #  'cksum':74, 'threshold':45, 'ambiguous':1, 'lastbit':1}
d.release()                         # 用完把脚还给系统（本端口没有 Pin.deinit()）
```




## 5. 已知限制

1. **硬件 I2C / SPI 不可用** 当前 Zephyr `main` 里 STM32G5 系列还缺：
   - 设备树节点：`dts/arm/st/g5/stm32g5.dtsi` 里有 ADC、USART、LPUART、定时器，
     但没有任何 `i2cN` / `spiN` 节点；
   - 驱动支持：`drivers/i2c/Kconfig.stm32` 与 `drivers/spi/Kconfig.stm32` 的系列
     列表里都没有 `SOC_SERIES_STM32G5X`。
     所以 `machine.I2C("i2c1")`、`machine.SPI("spi1")` 仍不能用，请用 §4.5 的
     `SoftI2C`/`SoftSPI`。上游补上 G5 的 I2C/SPI 节点后，在 overlay 里取消注释即可启用。
2. **A0–A5 只有 ADC，没有 PWM**（一个引脚不能同时是模拟输入和定时器输出），
   与 Arduino Uno 的用法一致。
3. **`read_uv()` 基准电压 3.3 V**：板上 VDDA 由 ST-Link 的 3V3 供给，
   overlay 固定 `vref-mv = <3300>`，没有启用 VREFINT 自校准
   （G5 的设备树里没有 VREFINT/温度传感器通道节点）。
4. USB 设备（PA11/PA12，含 SB7/SB9）、CAN、DAC、摄像头、RTC 备份域等均未启用；
   REPL 只通过 ST-Link 虚拟串口提供。
5. `Pin("D13")` 与 LD1、SPI1_SCK 共用 PG3：使用软件 SPI 时板灯会随 SCK 翻转。


