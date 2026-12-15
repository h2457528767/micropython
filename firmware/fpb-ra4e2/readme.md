# FPB-RA4E2 MicroPython 固件说明

> 板卡：**FPB-RA4E2 Fast Prototyping Board**（Renesas R7FA4E2B93CFM，LQFP-64）
> 固件：MicroPython **v1.29.0**（Zephyr port）+ Zephyr RTOS **v4.4.2**
> 依据：FPB-RA4E2 V1 原理图、RA4E2 硬件手册
> 固件版本：**v2.1**

---

## 芯片与固件总体情况

| 项目      | 参数                                                         |
| --------- | ------------------------------------------------------------ |
| MCU       | R7FA4E2B93CFM：Arm Cortex-M33 @ **100 MHz** |
| 代码闪存  | **128 KB**                                   |
| 数据闪存  | 4 KB                             |
| SRAM      | **40 KB**                                                    |
| FPU       | 单精度，MicroPython 使用 `MICROPY_FLOAT_IMPL_FLOAT`          |
| 调试/串口 | 板载 J-Link OB（USB-C），虚拟串口 = REPL 控制台              |


- 删除网络协议栈
- 裁剪 MicroPython 标准库模块；


```
Memory region         Used Size  Region Size  %age Used
         FLASH:      126156 B       128 KB     96.25%
           RAM:       38360 B        40 KB     93.65%
```

RAM 38.4 KB 中含 MicroPython GC 堆 16 KB、
Zephyr kheap 8 KB、主线程栈 6 KB、工作队列栈 2 KB。

---


### 连接 REPL

板上电，PC 打开 **J-Link OB 虚拟串口**（115200 8N1）即得 MicroPython REPL。
该串口与 **Arduino D0/D1（P410/P411）** 同网络。


---

## 引脚分配表


### Arduino 数字排针 D0–D13

| 排针 | 芯片脚 | GPIO 地址（MicroPython 元组） | 复用功能（本固件已启用）           |
| ---- | ------ | ----------------------------- | ---------------------------------- |
| D0   | P410   | `("ioport4",10)`              | **UART0 RX**（控制台）  |
| D1   | P411   | `("ioport4",11)`              | **UART0 TX**（控制台）  |
| D2   | P105   | `("ioport1",5)`               | GPIO（GTIOC1A 未映射） |
| D3   | P408   | `("ioport4",8)`               | GPIO（PWM 已裁剪）           |
| D4   | P500   | `("ioport5",0)`               | GPIO / ADC ch16（可 A6）         |
| D5   | P409   | `("ioport4",9)`               | GPIO（PWM 已裁剪）           |
| D6   | P113   | `("ioport1",13)`              | GPIO                               |
| D7   | P406   | `("ioport4",6)`               | GPIO                               |
| D8   | P405   | `("ioport4",5)`               | GPIO                               |
| D9   | P403   | `("ioport4",3)`               | GPIO                               |
| D10  | P301   | `("ioport3",1)`               | GPIO                               |
| D11  | P109   | `("ioport1",9)`               | GPIO（SPI 已裁剪）           |
| D12  | P110   | `("ioport1",10)`              | GPIO（SPI 已裁剪）           |
| D13  | P111   | `("ioport1",11)`              | GPIO（SPI 已裁剪）           |
| SCL  | P100   | `("ioport1",0)`               | **I2C SCL**（软件 I2C）   |
| SDA  | P101   | `("ioport1",1)`               | **I2C SDA**                        |

### 模拟输入 A0–A5(+A6)

| 排针 | 芯片脚   | ADC 通道 | MicroPython        |
| ---- | -------- | -------- | ------------------ |
| A0   | P000     | 0        | `ADC(("adc0",0))`  |
| A1   | P001     | 1        | `ADC(("adc0",1))`  |
| A2   | P002     | 2        | `ADC(("adc0",2))`  |
| A3   | **P004** | 4        | `ADC(("adc0",4))`  |
| A4   | **P003** | 7        | `ADC(("adc0",7))`  |
| A5   | P013     | 11       | `ADC(("adc0",11))` |
| A6   | P500(D4) | 16       | `ADC(("adc0",16))` |

参考电压 AREF/IREF 板上接 3V3 → 满量程 3.3 V，12 位，`read_u16()` 归一化到 16 位。

### 板载器件

| 器件   | 芯片脚 | GPIO 地址       | 备注                                |
| ------ | ------ | --------------- | ----------------------------------- |
| LED1   | P207   | `("ioport2",7)` | 跳线 JP E8                          |
| LED2   | P206   | `("ioport2",6)` | 跳线 JP E7                          |
| SW1    | P304   | `("ioport3",4)` | 跳线 JP E24                         |
| RESET# | P208   | —               | 复位网络                            |


---

测试详见：[https://bbs.eeworld.com.cn/thread-1380945-1-1.html](https://bbs.eeworld.com.cn/thread-1380945-1-1.html) . 
