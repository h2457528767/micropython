
# FPB-RA6E1 MicroPython 固件使用说明

板卡：Renesas FPB-RA6E1（R7FA6E10F2CFP，Cortex-M33 @200 MHz，1 MB Flash / 256 KB RAM / 8 KB 数据闪）
固件：MicroPython v1.29.0（Zephyr port） + Zephyr RTOS v4.4.2，板型 `fpb_ra6e1`
烧录：板载 J-Link OB，`west flash -r jlink`（或 J-Link 烧 zephyr.hex/zephyr.bin @0x0）
REPL：外接 USB-TTL 接 **D1(TX)/D0(RX)/GND**，115200-8N1（REPL 默认在 uart9，见 §4）

---

## Arduino 引脚总表（依据原理图）

### J1（数字 D8–D13 / SDA / SCL / AREF / RESET / 5V / 3V3）

| Arduino 引脚 | MCU 引脚 | MicroPython 用法 |
|---|---|---|
| D8  | P402 | `Pin(("ioport4", 2), Pin.OUT)`（兼 ACREF，建议仅作高阻输入） |
| D9  | P302 | GPIO / **PWM** `PWM(("pwm4", 0), 1000, duty_u16=32768)` |
| D10/SS   | P103 | GPIO；SPI-B 变体下为 SS |
| D11/MOSI | P101 | GPIO / `UART("uart0")` 发送（uart0 经板载 J-Link OB 虚拟串口引出，见 §4）；SPI-B 变体下 MOSI |
| D12/MISO | P100 | GPIO / `UART("uart0")` 接收；SPI-B 变体下 MISO |
| D13/SCK  | P102 | GPIO；SPI-B 变体下 SCK |
| SDA | P401 | `I2C("i2c0")` |
| SCL | P400 | `I2C("i2c0")` |
| AREF | VREFH0 | ADC 参考电压输入（外部基准时接入，否则悬空=内部 3.3V） |

### J5（D0–D7 / RESET / 3V3 / 5V）

| Arduino 引脚 | MCU 引脚 | MicroPython 用法 |
|---|---|---|
| D0/RX | P110 | **默认 REPL/控制台接收**（`zephyr,console = &uart9`） |
| D1/TX | P109 | **默认 REPL/控制台发送** |
| D2/INT0 | P409 | GPIO，支持中断 `irq()`（IRQ6） |
| D3/INT1 | P104 | GPIO / **PWM** `PWM(("pwm1", 1), ...)` |
| D4  | P107 | GPIO |
| D5  | P105 | GPIO / **PWM** `PWM(("pwm1", 0), ...)` |
| D6  | P303 | GPIO（原理图标注 GTIOC7B，本固件未开对应 PWM 节点） |
| D7  | P113 | GPIO |

### J6（模拟 A0–A5，ADC0，12 bit，0–3.3 V）

| Arduino 引脚 | MCU 引脚 | ADC 通道 | MicroPython |
|---|---|---|---|
| A0 | P000 | AN000 | `ADC(("adc0", 0))` |
| A1 | P001 | AN001 | `ADC(("adc0", 1))` |
| A2 | P002 | AN002 | `ADC(("adc0", 2))` |
| A3 | P003 | AN003 | `ADC(("adc0", 3))` |
| A4 | P004 | AN004 | `ADC(("adc0", 4))` |
| A5 | P008 | AN008 | `ADC(("adc0", 8))` |

---

## 外设 Python 示例

### GPIO
```python
from machine import Pin

led = Pin(("ioport4", 7), Pin.OUT)      # 板载 LED1 = P407
led.value(1)

btn = Pin(("ioport2", 5), Pin.IN, Pin.PULL_UP)   # 板载按键 S2 = P205
print(btn.value())

d4 = Pin(("ioport1", 7), Pin.OUT)       # Arduino D4 = P107
```

外部中断（Arduino D2 = P409 = IRQ6）：
```python
d2 = Pin(("ioport4", 9), Pin.IN, Pin.PULL_UP)
d2.irq(trigger=Pin.IRQ_RISING, handler=lambda p: print("edge!"))
```

### UART
```python
from machine import UART

# 注意：默认固件中 uart9（D0/D1）是 REPL 控制台，用户串口建议用 uart0：
u0 = UART("uart0", baudrate=115200)      # TX=P101(D11) RX=P100(D12)
#                 板载 USB 口（J-Link OB 虚拟串口）也接在这两脚上
u0.write(b"hello\n")
if u0.any():
    print(u0.read())

# 同一 UART 通道不能被控制台和外设驱动同时占用：默认固件 D0/D1 即控制台，
# 若要把 D0/D1 让给外设，删掉 fpb_ra6e1.overlay 中的 chosen 节点重新编译，
# 控制台即回到 uart0（D11/D12，USB 虚拟串口）。
```

### I2C（Arduino SCL/SDA）
```python
from machine import I2C
i2c = I2C("i2c0", baudrate=100000)       # SCL=P400, SDA=P401（旧名 "iic0" 亦可）
print(i2c.scan())                        # 扫描总线上的从机地址
# 例：0x48 温度传感器读温度寄存器
data = i2c.readfrom(0x48, 2)
```
baudrate 支持 100000/400000/1000000 三档（取 ≤ 该值的速率标准，运行时生效）；
总线卡死（无上拉/接线错误）时传输约 1 s 后抛 `OSError(5)` 并自动恢复驱动，不再挂死 REPL。

### ADC（A0–A5）
```python
from machine import ADC
a0 = ADC(("adc0", 0))                    # A0 = P000 / AN000
print(a0.read_u16())                     # 0..65535 对应 0..3.3 V
# a1..a5: 通道号 1, 2, 3, 4, 8
```

### PWM（D3 / D5 / D9）
```python
from machine import PWM
p5 = PWM(("pwm1", 0), freq=1000, duty_u16=65535 // 4)  # D5 = GTIOC1A
p3 = PWM(("pwm1", 1), freq=1000, duty_u16=65535 // 2)  # D3 = GTIOC1B
p9 = PWM(("pwm4", 0), freq=20000, duty_u16=49152)      # D9 = GTIOC4A
p5.duty_u16(0); p5.deinit()
```

### 温湿度传感器 DHT11 / DHT22
本固件在 `machine` 模块中内置了 C 实现的 `DHT11`/`DHT22`（单总线时序用 C 忙等
采样；纯 Python 逐位读取约 20 µs/次，无法分辨 26/70 µs 码型，勿再自写位敲）。
DATA 可接任意 GPIO（推荐 D7=P113）；裸元件需 4.7 kΩ DATA→VCC 上拉。
```python
from machine import Pin, DHT11      # DHT22/AM2302 用 DHT22
dht = DHT11(Pin(("ioport1", 13)))   # Arduino D7
while True:
    dht.measure()                   # 失败抛 OSError
    print(dht.temperature(), dht.humidity())
    time.sleep_ms(1500)             # 采样周期 >=1s
```
### 板载 LED / 按键
```python
from machine import Pin
led1 = Pin(("ioport4", 7), Pin.OUT)      # LED1 = P407
led2 = Pin(("ioport4", 8), Pin.OUT)      # LED2 = P408
s2   = Pin(("ioport2", 5), Pin.IN, Pin.PULL_UP)   # S2 = P205
```
---

## 引脚号换算（Arduino ↔ MicroPython）

`machine.Pin(("ioportN", n))` 中 `Pabc → ("ioporta", bc)`：

| Arduino | D8 | D9 | D10 | D11 | D12 | D13 | SDA | SCL | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MCU | P402 | P302 | P103 | P101 | P100 | P102 | P401 | P400 | P110 | P109 | P409 | P104 | P107 | P105 | P303 | P113 |
| Pin() | (4,2) | (3,2) | (1,3) | (1,1) | (1,0) | (1,2) | (4,1) | (4,0) | (1,10) | (1,9) | (4,9) | (1,4) | (1,7) | (1,5) | (3,3) | (1,13) |

---

## REPL 控制台：默认在 Arduino D0/D1（uart9）

本固件已把控制台从上游默认的 uart0（D11/D12）改到 **uart9：D1=TX(P109)、D0=RX(P110)**，
与 Arduino UNO 的串口位置一致。用 USB-TTL 模块接 D1→模块RX、D0→模块TX、GND↔GND，
**115200-8N1**，按板子 RESET 即可看到 MicroPython 启动信息。

- uart0（TX=P101/D11、RX=P100/D12）仍使能，可在程序中作普通串口 `UART("uart0")`；
  板载 USB 口的 J-Link OB 虚拟串口也并接在这对引脚上（观察 uart0 数据很方便），
  但默认固件下它不再有 REPL 输出。



## 资源占用

```
FLASH: 344132 B / 1 MB   (32.8 %)
RAM:   115216 B / 256 KB (44.0 %)
```

