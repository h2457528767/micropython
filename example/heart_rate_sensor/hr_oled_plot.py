# main.py — ADC心率 + SSD1306 OLED 波形（无网页）
import gc, time
import machine
from machine import Pin, I2C
from array import array
from ssd1306 import SSD1306_I2C

# ============ 硬件配置 ============
ADC_PIN   = 4
SDA_PIN   = 23
SCL_PIN   = 22
WAVE_N    = 1000       # 环形缓冲 10s @100Hz
AMP_MIN   = 150
REFRA     = 300
SAMPLE_MS = 10

# OLED
i2c = I2C(0, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN), freq=400000)
oled_width = 128
oled_height = 64
oled = SSD1306_I2C(oled_width, oled_height, i2c)

# OLED绘图缓冲区：128点波形，Y范围映射到 22~62（下方绘图区，上方文字）
SCREEN_W = 128
SCREEN_Y_TOP = 22
SCREEN_Y_BOT = 62
wave_screen = array('H', [32]*SCREEN_W)
scr_ptr = 0

# ============ 共享状态 ============
_st = {'bpm': 0, 'q': 0}
_wave = array('H', bytes(WAVE_N * 2))
_wp = 0
_full = False


def push_wave(v):
    global _wp, _full
    _wave[_wp] = v
    _wp += 1
    if _wp >= WAVE_N:
        _wp = 0
        _full = True


def set_state(**kw):
    _st.update(kw)


def get_state():
    return {'bpm': _st['bpm'], 'q': _st['q']}


def oled_draw(new_val):
    global scr_ptr
    # 填入新采样点
    wave_screen[scr_ptr] = new_val
    scr_ptr += 1
    if scr_ptr >= SCREEN_W:
        scr_ptr = 0

    oled.fill(0)
    s = get_state()
    # 顶部文字
    oled.text(f"BPM:{s['bpm']}", 0, 0)
    oled.text("OK" if s['q'] else "NO", 80, 0)

    # 取窗口做归一化
    mn = 4095
    mx = 0
    for v in wave_screen:
        if v < mn: mn = v
        if v > mx: mx = v
    rng = mx - mn
    if rng < 200:
        rng = 200

    # 绘制滚动折线
    for x in range(SCREEN_W - 1):
        y0 = int(SCREEN_Y_BOT - ((wave_screen[x] - mn) / rng) * (SCREEN_Y_BOT - SCREEN_Y_TOP))
        y1 = int(SCREEN_Y_BOT - ((wave_screen[x+1] - mn) / rng) * (SCREEN_Y_BOT - SCREEN_Y_TOP))
        oled.line(x, y0, x+1, y1, 1)

    oled.show()


# ============ 采样 + 心跳检测 ============
def ecg_task():
    adc = machine.ADC(Pin(ADC_PIN))
    try:
        adc.atten(machine.ADC.ATTN_11DB)
    except Exception:
        pass
    try:
        adc.width(machine.ADC.WIDTH_12BIT)
    except Exception:
        pass

    sig_max = 0
    sig_min = 4095
    prev = 0
    last_beat = 0
    intervals = []
    n = 0
    last_q = -1
    next_t = time.ticks_ms()

    while True:
        v = adc.read()
        now = time.ticks_ms()

        push_wave(v)
        oled_draw(v)

        if v > sig_max:
            sig_max = v
        if v < sig_min:
            sig_min = v
        n += 1
        if n >= 200:
            sig_max = v
            sig_min = v
            n = 0

        amp = sig_max - sig_min
        thr = sig_min + amp * 0.6
        q = 1 if amp > AMP_MIN else 0

        if q and prev < thr <= v and (now - last_beat) > REFRA:
            if last_beat:
                dt = now - last_beat
                if 300 < dt < 2000:
                    intervals.append(dt)
                    if len(intervals) > 5:
                        intervals.pop(0)
                    avg = sum(intervals) / len(intervals)
                    set_state(bpm=int(60000 / avg), q=1)
            last_beat = now

        if last_beat and (now - last_beat) > 3000:
            set_state(bpm=0, q=q)
            intervals = []
            last_beat = 0

        if q != last_q:
            set_state(q=q)
            last_q = q

        prev = v

        next_t = time.ticks_add(next_t, SAMPLE_MS)
        d = time.ticks_diff(next_t, time.ticks_ms())
        if d > 0:
            time.sleep_ms(d)


# ============ 主入口 ============
def main():
    print("OLED 心率波形启动")
    gc.collect()
    try:
        ecg_task()
    except Exception as e:
        print("err:", e)
        oled.fill(0)
        oled.text("Error!", 0, 20)
        oled.show()

main()
