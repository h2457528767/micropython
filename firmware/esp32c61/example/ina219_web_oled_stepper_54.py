'''
Name: 28BYJ-48 Serial Stepper + INA219 Web Power Monitor
Version: v1.1
Date: 2026.11
Author: ljl
Other:
- Thread0: Main asyncio: WiFi + INA219 + Web Server
- Thread1: _thread: UART + 28BYJ-48 + SSD1306 OLED
Hardware connect:
21 ---- IN1 (ULN2003)
7  ---- IN2 (ULN2003)
20 ---- IN3 (ULN2003)
19 ---- IN4 (ULN2003)
16 ---- RXD (CH340)
17 ---- TXD (CH340)
23 ---- SDA (OLED_SSD1306 / INA219)
22 ---- SCL (OLED_SSD1306 / INA219)
Serial send style: {"angle": 40}
'''
from machine import Pin, UART, I2C
import ssd1306
import ujson
import time
import gc
import json
import network
import asyncio
import _thread

# ====================== 配置区 ======================
WIFI_SSID = "D106-108"
WIFI_PASS = "kobe2016"
PORT = 80
SAMPLE_MS = 250
POINTS = 120
I2C_ID   = 0
I2C_SCL  = 22
I2C_SDA  = 23
I2C_FREQ = 400000

# 步进电机参数
STEPS_PER_REV = 509
STEP_SEQ = [
    [1, 0, 0, 1],
    [1, 0, 0, 0],
    [1, 1, 0, 0],
    [0, 1, 0, 0],
    [0, 1, 1, 0],
    [0, 0, 1, 0],
    [0, 0, 1, 1],
    [0, 0, 0, 1]
]

# ====================== 线程锁 & 共享变量 ======================
lock_i2c = _thread.allocate_lock()
lock_motor = _thread.allocate_lock()
motor_angle = 0.0
motor_state = 0  # 0:stop 1:rotating -1:error

# ====================== 硬件初始化 ======================
# I2C 总线（OLED + INA219共用）
i2c = I2C(I2C_ID, scl=Pin(I2C_SCL), sda=Pin(I2C_SDA), freq=I2C_FREQ)

# OLED
oled_width = 128
oled_height = 64
with lock_i2c:
    oled = ssd1306.SSD1306_I2C(oled_width, oled_height, i2c)

# 电机引脚
coils = [
    Pin(21, Pin.OUT),
    Pin(7, Pin.OUT),
    Pin(20, Pin.OUT),
    Pin(19, Pin.OUT)
]

# INA219
from ina219 import INA219
with lock_i2c:
    devs = i2c.scan()
print("I2C devices:", [hex(d) for d in devs])
ina = INA219(i2c)
ina.set_calibration_32V_1A()
hist = []

# ====================== OLED 显示函数（带I2C锁） ======================
def display_motor(angle, state):
    with lock_i2c:
        oled.fill(0)
        oled.text("Rotate Angle: ", 0, 0)
        oled.text("{:.1f} deg".format(angle), 20, 15)
        oled.text("State: ", 0, 35)
        if state == 1:
            oled.text("Rotating ...", 20, 50)
        elif state == 0:
            oled.text("Reset", 20, 50)
        else:
            oled.text("Error", 20, 50)
        oled.rotate(0)
        oled.show()

# ====================== 步进电机驱动 ======================
def step_motor(steps, delay_ms=1):
    direction = 1 if steps >=0 else -1
    for _ in range(abs(steps)):
        for phase in range(8)[::direction]:
            for coil, state in zip(coils, STEP_SEQ[phase]):
                coil.value(state)
            time.sleep_ms(delay_ms)

def rotate_angle(angle):
    steps = int(angle * (STEPS_PER_REV / 360))
    step_motor(steps)

def release():
    for coil in coils:
        coil.value(0)

# ====================== 子线程：串口 + 电机 + OLED ======================
def motor_thread():
    global motor_angle, motor_state
    uart = UART(1, baudrate=115200, tx=Pin(16), rx=Pin(17))
    display_motor(0, 0)
    while True:
        if uart.any():
            cmd = uart.read()
            try:
                data = ujson.loads(cmd)
                ra = float(data['angle'])
                with lock_motor:
                    motor_angle = ra
                    motor_state = 1
                display_motor(ra, 1)
                rotate_angle(ra)
                release()
                with lock_motor:
                    motor_state = 0
                display_motor(ra, 0)
                uart.write('OK\r\n')
            except Exception as e:
                print("uart err:", e)
                uart.write('Invalid command\r\n')
                release()
                with lock_motor:
                    motor_state = -1
                display_motor(0, -1)
        else:
            release()
        time.sleep_ms(100)

# ====================== INA219 采样 & 网页部分 ======================
def sample_once():
    with lock_i2c:
        v = ina.bus_voltage
        i = ina.current
    if i <= 0.05:
        i = 0.0
    if v <= 0.05:
        v = 0.0
    p = v * i
    hist.append((v, i, p))
    if len(hist) > POINTS:
        hist.pop(0)

def snapshot():
    if not hist:
        return {"v": 0, "i": 0, "p": 0, "pmax": 0, "dt": SAMPLE_MS / 1000.0, "pts": []}
    v, i, p = hist[-1]
    pmax = max(h[2] for h in hist)
    return {
        "v": round(v, 3),
        "i": round(i, 3),
        "p": round(p, 3),
        "pmax": round(pmax, 3),
        "dt": SAMPLE_MS / 1000.0,
        "pts": [round(h[2], 2) for h in hist],
    }

async def sampler():
    while True:
        try:
            sample_once()
        except Exception as e:
            print("INA219 read fail:", e)
        await asyncio.sleep_ms(SAMPLE_MS)

PAGE = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>INA219 功率监测</title>
<style>
:root{--bg:#f5f7fa;--fg:#1f2933;--line:#d9e2ec;--dim:#61707d}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
     font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans SC",sans-serif}
header{display:flex;align-items:center;gap:12px;flex-wrap:wrap;
       padding:14px 18px;border-bottom:1px solid var(--line)}
h1{margin:0;font-size:15px;font-weight:600;letter-spacing:.4px}
.dot{width:9px;height:9px;border-radius:50%;background:#f72585;transition:background .3s}
.dot.ok{background:#2ec4b6}
#state{font-size:12px;color:var(--dim)}
main{padding:16px;max-width:1100px;margin:0 auto}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));
       gap:10px;margin-bottom:14px}
.card{background:#ffffff;border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card .k{font-size:12px;color:var(--dim)}
.card .v{margin-top:6px;font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.card .u{font-size:12px;color:var(--dim);font-weight:400;margin-left:3px}
.box{background:#ffffff;border:1px solid var(--line);border-radius:10px;padding:10px}
canvas{display:block;width:100%;height:360px}
</style>
</head>
<body>
<header>
  <h1>INA219 实时功率监测</h1>
  <span class="dot" id="dot"></span>
  <span id="state">连接中…</span>
</header>
<main>
  <div class="cards">
    <div class="card"><div class="k">总线电压</div><div class="v"><span id="v">--</span><span class="u">V</span></div></div>
    <div class="card"><div class="k">电流</div><div class="v"><span id="i">--</span><span class="u">mA</span></div></div>
    <div class="card"><div class="k">功率</div><div class="v"><span id="p">--</span><span class="u">mW</span></div></div>
    <div class="card"><div class="k">峰值功率</div><div class="v"><span id="pm">--</span><span class="u">mW</span></div></div>
  </div>
  <div class="box"><canvas id="cv"></canvas></div>
</main>
<script>
const cv=document.getElementById('cv'),ctx=cv.getContext('2d');
const $=id=>document.getElementById(id);
let data=[],dt=0.25;

function fit(){
  const r=cv.getBoundingClientRect(),dpr=window.devicePixelRatio||1;
  cv.width=Math.max(1,Math.round(r.width*dpr));
  cv.height=Math.max(1,Math.round(r.height*dpr));
  ctx.setTransform(dpr,0,0,dpr,0,0);
  draw();
}
window.addEventListener('resize',fit);

function nice(range,n){
  const raw=range/n,mag=Math.pow(10,Math.floor(Math.log10(raw))),r=raw/mag;
  return (r<=1?1:r<=2?2:r<=5?5:10)*mag;
}
function fmt(v){
  const a=Math.abs(v);
  if(a>=1000)return v.toFixed(0);
  if(a>=10)return v.toFixed(1);
  if(a>=1)return v.toFixed(2);
  return v.toFixed(3);
}

function draw(){
  const W=cv.clientWidth,H=cv.clientHeight;
  ctx.clearRect(0,0,W,H);
  const P={l:70,r:16,t:16,b:45};
  const iw=W-P.l-P.r,ih=H-P.t-P.b;
  if(iw<=10||ih<=10)return;

  let lo=0,hi=1;
  if(data.length>1){
    lo=Math.min.apply(null,data);hi=Math.max.apply(null,data);
    if(hi-lo<1e-9)hi=lo+Math.max(1,Math.abs(lo)*0.1);
    const m=(hi-lo)*0.18;lo-=m;hi+=m;
    if(lo<0)lo=0;
  }
  const step=nice(hi-lo,5),y0=Math.floor(lo/step)*step;

  ctx.font='14px system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans SC",sans-serif';
  ctx.textAlign='right';ctx.textBaseline='middle';
  for(let y=y0;y<=hi+step*1e-3;y+=step){
    const py=P.t+ih-(y-lo)/(hi-lo)*ih;
    if(py<P.t-1||py>P.t+ih+1)continue;
    ctx.strokeStyle='#d9e2ec';ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(P.l,py);ctx.lineTo(P.l+iw,py);ctx.stroke();
    ctx.fillStyle='#61707d';ctx.fillText(fmt(y),P.l-8,py);
  }

  const N=Math.max(data.length,2);
  ctx.textAlign='center';ctx.textBaseline='top';ctx.fillStyle='#61707d';
  for(let k=0;k<=4;k++){
    const idx=k/4*(N-1),px=P.l+idx/(N-1)*iw;
    ctx.fillText((-(N-1-idx)*dt).toFixed(0),px,P.t+ih+8);
  }

  ctx.font='18px system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans SC",sans-serif';
  ctx.fillStyle='#61707d';
  ctx.textAlign='center';ctx.textBaseline='bottom';
  ctx.fillText('Time (s)',P.l+iw/2,H);
  ctx.save();
  ctx.translate(12,P.t+ih/2);
  ctx.rotate(-Math.PI/2);
  ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillText('Power (mW)',0,0);
  ctx.restore();

  if(data.length<2)return;
  const X=i=>P.l+i/(N-1)*iw, Y=v=>P.t+ih-(v-lo)/(hi-lo)*ih;

  const g=ctx.createLinearGradient(0,P.t,0,P.t+ih);
  g.addColorStop(0,'rgba(76,201,240,0.35)');
  g.addColorStop(1,'rgba(76,201,240,0.02)');
  ctx.beginPath();ctx.moveTo(X(0),Y(data[0]));
  for(let i=1;i<data.length;i++)ctx.lineTo(X(i),Y(data[i]));
  ctx.lineTo(X(data.length-1),P.t+ih);ctx.lineTo(X(0),P.t+ih);
  ctx.closePath();ctx.fillStyle=g;ctx.fill();

  ctx.beginPath();ctx.moveTo(X(0),Y(data[0]));
  for(let i=1;i<data.length;i++)ctx.lineTo(X(i),Y(data[i]));
  ctx.strokeStyle='#4cc9f0';ctx.lineWidth=2;ctx.lineJoin='round';ctx.stroke();

  const lx=X(data.length-1),ly=Y(data[data.length-1]);
  ctx.beginPath();ctx.arc(lx,ly,3.5,0,Math.PI*2);ctx.fillStyle='#4cc9f0';ctx.fill();
}

async function poll(){
  try{
    const r=await fetch('/data',{cache:'no-store'});
    const j=await r.json();
    data=j.pts||[];dt=j.dt||0.25;
    $('v').textContent=j.v.toFixed(2);
    $('i').textContent=j.i.toFixed(1);
    $('p').textContent=j.p.toFixed(1);
    $('pm').textContent=j.pmax.toFixed(1);
    $('dot').className='dot ok';
    $('state').textContent='已连接 · '+data.length+' 点 · 窗口 '+(data.length*dt).toFixed(0)+'s';
    draw();
  }catch(e){
    $('dot').className='dot';
    $('state').textContent='连接中断，重试中…';
  }
  setTimeout(poll,500);
}

fit();
poll();
</script>
</body>
</html>
"""

async def handle(reader, writer):
    try:
        req = await reader.readline()
        while True:
            line = await reader.readline()
            if not line or line == b"\r\n":
                break
        path = "/"
        try:
            path = req.decode().split(" ")[1]
        except Exception:
            pass
        if path.startswith("/data"):
            body = json.dumps(snapshot()).encode()
            ctype = "application/json"
        elif path == "/" or path.startswith("/index"):
            body = PAGE.encode()
            ctype = "text/html; charset=utf-8"
        else:
            body = b"404"
            ctype = "text/plain"
        head = ("HTTP/1.1 200 OK\r\nContent-Type: %s\r\n"
                "Content-Length: %d\r\nConnection: close\r\n"
                "Cache-Control: no-store\r\n\r\n" % (ctype, len(body)))
        writer.write(head.encode())
        writer.write(body)
        await writer.drain()
    except Exception as e:
        print("http err:", e)
    finally:
        try:
            await writer.wait_closed()
        except Exception:
            pass

def wifi_up():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("连接 WiFi:", WIFI_SSID)
        wlan.connect(WIFI_SSID, WIFI_PASS)
        for _ in range(40):
            if wlan.isconnected():
                break
            time.sleep_ms(500)
    if wlan.isconnected():
        ip = wlan.ifconfig()[0]
        print("STA IP:", ip)
        return ip
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid="INA219-Monitor", password="12345678")
    ip = ap.ifconfig()[0]
    print("AP 模式，SSID=INA219-Monitor PASS=12345678  IP:", ip)
    return ip

async def amain():
    ip = wifi_up()
    await asyncio.start_server(handle, "0.0.0.0", PORT)
    asyncio.create_task(sampler())
    print("打开浏览器访问: http://%s/" % ip)
    while True:
        await asyncio.sleep(30)
        gc.collect()

# ====================== 启动 ======================
_thread.start_new_thread(motor_thread, ())

try:
    asyncio.run(amain())
except KeyboardInterrupt:
    print("stopped")
    release()
