'''
Name: Stepper Motor rotate custom angle from serial and OLED display
Version: v1.0
Date: 2025.05
Author: ljl
Other: Rotate stepper motor (28byj-48) for custom angle from UART, and OLED display the motor state in moving or steady.
Hardware connect:
21 ---- IN1 (ULN2003)
7 ---- IN2 (ULN2003)
20 ---- IN3 (ULN2003)
19 ---- IN4 (ULN2003)
16 ---- RXD (CH340)
17 ---- TXD (CH340)
23 ---- SDA (OLED_SSD1306)
22 ---- SCL (OLED_SSD1306)
Serial send style: {"angle": 40}
'''

from machine import Pin, UART, I2C
import ssd1306 # OLED
import ujson # read uart string
import time

# ==== Initialized IIC OLED ====
i2c = I2C(0, scl=Pin(22), sda=Pin(23))
oled_width = 128
oled_height = 64
oled = ssd1306.SSD1306_I2C(oled_width, oled_height, i2c)

# display the motor state
def display_motor(angle,state):
    oled.fill(0)  # 清屏
    oled.text("Rotate Angle: ", 0, 0)
    oled.text("{:.1f} deg".format(angle), 20, 15)
    oled.text("State: ", 0, 35)
    if state == 1:
        oled.text("Rotating ...", 20, 50)
    elif state == 0:
        oled.text("Reset", 20, 50)
    else:
        oled.text("Error", 20, 50)
    oled.rotate(0) # rotate the screen display for a more comfortable position
    oled.show()

# 电机控制引脚
coils = [
    Pin(21, Pin.OUT),  # A相 (IN1)
    Pin( 7, Pin.OUT),  # B相 (IN2)
    Pin(20, Pin.OUT),  # C相 (IN3)
    Pin(19, Pin.OUT)   # D相 (IN4)
]

# 四相八拍步进电机的相序
STEP_SEQ = [
    [1, 0, 0, 1],  # AB'
    [1, 0, 0, 0],  # A
    [1, 1, 0, 0],  # AB
    [0, 1, 0, 0],  # B
    [0, 1, 1, 0],  # BC
    [0, 0, 1, 0],  # C
    [0, 0, 1, 1],  # CD
    [0, 0, 0, 1]   # D
]

# 驱动电机旋转指定步数；delay_ms 步间延时(ms)，控制转速
def step_motor(steps, delay_ms=1):
    direction = 1 if steps >=0 else -1
    for _ in range(abs(steps)):
        for phase in range(8)[::direction]:  # 方向控制
            for coil, state in zip(coils, STEP_SEQ[phase]):
                coil.value(state)
            time.sleep_ms(delay_ms)

# 角度控制
def rotate_angle(angle):
    steps_per_rev = 509  # 64步/拍 × 8拍 × 8相位
    steps = int(angle * (steps_per_rev / 360))
    step_motor(steps)

# 释放电机扭矩
def release():
    for coil in coils:
        coil.value(0)

# 串口控制旋转角度
def uart_control():
    uart = UART(1, baudrate=115200, tx=Pin(16), rx=Pin(17))
    while True:
        if uart.any():
            cmd = uart.read()
            try:
                data = ujson.loads(cmd)
                ra = float(data['angle']) # rotate angle 
                display_motor(ra,1)
                rotate_angle(ra)
                release()
                display_motor(ra,0)
                uart.write('OK\r\n')
            except:
                uart.write('Invalid command\r\n')
                release()
        else:
            release()
            #display_motor(0,0)
        time.sleep_ms(100)

# main loop
display_motor(0,0) # initialize OLED display
while True:
    uart_control()
