# main.py —— 环境监测站（AHT20 + BMP280 + TEMT6000）
import network, socket, gc, time, os
import ujson, _thread
import machine
from machine import Pin, I2C
from bmp280 import *
import ahtx0

# ============ 配置 ============
SSID, PWD   = 'D106-108', 'kobe2016'
SEA_LEVEL   = 1013.25      # 海平面气压 hPa
PRESS_ERR   = -8.4         # 气压校准偏移 hPa
MAXN        = 60           # 历史点数（60 × 2s = 2 分钟）
PERIOD_S    = 2
ADC_PIN     = 3            # TEMT6000 AOUT


# ============ I2C + 传感器 ============
i2c = I2C(0, sda=Pin(1), scl=Pin(2), freq=400000)
devs = i2c.scan()
print('I2C:', [hex(d) for d in devs])

bmp = None
aht = None

try:
    addr = 0x77 if 0x77 in devs else 0x76
    bmp = BMP280(i2c, addr=addr, use_case=BMP280_CASE_WEATHER)
    bmp.power_mode = BMP280_POWER_NORMAL
    bmp.oversample = BMP280_OS_HIGH
    bmp.temp_os    = BMP280_TEMP_OS_8
    bmp.press_os   = BMP280_TEMP_OS_4
    bmp.standby    = BMP280_STANDBY_250
    bmp.iir        = BMP280_IIR_FILTER_2
    print('BMP280 ok, addr=%s' % hex(addr))
except Exception as e:
    print('BMP280 初始化失败:', e)

try:
    aht = ahtx0.AHT20(i2c)
    print('AHT20 ok')
except Exception as e:
    print('AHT20 初始化失败:', e)

adc = machine.ADC(Pin(ADC_PIN))
try:
    adc.atten(machine.ADC.ATTN_11DB)      # 0~3.3V
except Exception:
    pass
try:
    adc.width(machine.ADC.WIDTH_12BIT)    # 0~4095
except Exception:
    pass

time.sleep(2)      # 等传感器稳定


# ============ 历史缓冲 ============
# 每条：[ts, t_aht, humi, press, lux, alt, t_bmp]
_hist = []
_lock = _thread.allocate_lock()


def push(rec):
    _lock.acquire()
    try:
        _hist.append(rec)
        if len(_hist) > MAXN:
            _hist.pop(0)
    finally:
        _lock.release()


def snap():
    _lock.acquire()
    try:
        return list(_hist)
    finally:
        _lock.release()


# ============ 线程 T1：采样 ============
def sensor_task():
    while True:
        t0 = time.ticks_ms()
        t = h = p = lux = alt = tb = None

        try:
            if aht:
                t = round(aht.temperature, 2)
                h = round(aht.relative_humidity, 2)

            if bmp:
                tb = round(bmp.temperature, 2)
                p  = round(bmp.pressure * 0.01 + PRESS_ERR, 2)
                alt = round(44330 * (1 - (p / SEA_LEVEL) ** (1 / 5.255)), 1)

            raw = adc.read()
            lux = round(raw / 4095.0 * 3.3 / 0.002, 0)   # 2mV/lux

        except Exception as e:
            print('sensor err:', e)

        push([int(time.time()), t, h, p, lux, alt, tb])
        print('T=%s H=%s P=%s Lux=%s Alt=%s Tb=%s' % (t, h, p, lux, alt, tb))

        d = PERIOD_S * 1000 - time.ticks_diff(time.ticks_ms(), t0)
        if d > 0:
            time.sleep_ms(d)


# ============ 主线程：Web ============
def reply(cli, ctype, body):
    cli.sendall(('HTTP/1.1 200 OK\r\nContent-Type: %s\r\n'
                 'Content-Length: %d\r\nCache-Control: no-store\r\n'
                 'Connection: close\r\n\r\n' % (ctype, len(body))).encode() + body)


HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f4f6f9">
<title>环境监测站</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#f4f6f9; --card:#ffffff; --line:#e6ebf2;
  --t1:#1e293b; --t2:#64748b; --t3:#94a3b8;
  --c-t:#ef4444; --c-h:#3b82f6; --c-p:#8b5cf6;
  --c-a:#14b8a6; --c-l:#f59e0b; --c-tb:#94a3b8;
}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',
     'Microsoft YaHei',sans-serif;background:var(--bg);color:var(--t1);
     padding:18px 14px 32px;display:flex;flex-direction:column;
     align-items:center;min-height:100vh;-webkit-font-smoothing:antialiased}

.wrap{width:100%;max-width:760px}

/* ---------- 页头 ---------- */
.head{display:flex;align-items:baseline;justify-content:space-between;
      margin-bottom:16px;padding:0 2px}
h1{font-size:19px;font-weight:700;letter-spacing:.2px}
.meta{font-size:11px;color:var(--t3);display:flex;align-items:center;gap:6px}
.dot{width:6px;height:6px;border-radius:50%;background:#22c55e;
     box-shadow:0 0 0 3px rgba(34,197,94,.15)}
.dot.off{background:#ef4444;box-shadow:0 0 0 3px rgba(239,68,68,.15)}

/* ---------- 数值卡片 ---------- */
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(148px,1fr));
      gap:10px;margin-bottom:18px}
.card{background:var(--card);border-radius:14px;padding:14px 15px;
      border:1px solid var(--line);
      box-shadow:0 1px 2px rgba(16,24,40,.04),0 4px 12px rgba(16,24,40,.03);
      position:relative;overflow:hidden}
.card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;
              background:currentColor;opacity:.85}
.lbl{font-size:11px;color:var(--t2);margin-bottom:7px;font-weight:500;
     display:flex;align-items:center;gap:5px}
.lbl i{width:5px;height:5px;border-radius:50%;background:currentColor;
       display:inline-block;flex:none}
.val{font-size:27px;font-weight:700;line-height:1;letter-spacing:-.5px;
     font-variant-numeric:tabular-nums}
.val small{font-size:12px;font-weight:500;color:var(--t3);margin-left:3px;
           letter-spacing:0}

.c-t{color:var(--c-t)}  .c-h{color:var(--c-h)}  .c-p{color:var(--c-p)}
.c-a{color:var(--c-a)}  .c-l{color:var(--c-l)}  .c-tb{color:var(--c-tb)}

/* ---------- 图表 ---------- */
.panel{background:var(--card);border-radius:14px;padding:14px 15px 10px;
       margin-bottom:10px;border:1px solid var(--line);
       box-shadow:0 1px 2px rgba(16,24,40,.04),0 4px 12px rgba(16,24,40,.03)}
.ttl{display:flex;justify-content:space-between;align-items:baseline;
     margin-bottom:8px}
.ttl span:first-child{font-size:12px;font-weight:600;color:var(--t2)}
.ttl span:last-child{font-size:11px;color:var(--t3);
                     font-variant-numeric:tabular-nums}
canvas{display:block;width:100%;height:96px}

@media(max-width:420px){
  .grid{grid-template-columns:repeat(2,1fr);gap:8px}
  .val{font-size:23px}
  canvas{height:80px}
}
</style></head><body>
<div class="wrap">

  <div class="head">
    <h1>环境监测站</h1>
    <div class="meta"><span class="dot" id="dot"></span><span id="upd">连接中…</span></div>
  </div>

  <div class="grid">
    <div class="card c-t"><div class="lbl"><i></i>温度 AHT20</div>
      <div class="val"><span id="v_t">--</span><small>°C</small></div></div>
    <div class="card c-h"><div class="lbl"><i></i>湿度</div>
      <div class="val"><span id="v_h">--</span><small>%</small></div></div>
    <div class="card c-p"><div class="lbl"><i></i>气压</div>
      <div class="val"><span id="v_p">--</span><small>hPa</small></div></div>
    <div class="card c-a"><div class="lbl"><i></i>海拔</div>
      <div class="val"><span id="v_a">--</span><small>m</small></div></div>
    <div class="card c-l"><div class="lbl"><i></i>光照</div>
      <div class="val"><span id="v_l">--</span><small>lux</small></div></div>
    <div class="card c-tb"><div class="lbl"><i></i>温度 BMP280</div>
      <div class="val"><span id="v_tb">--</span><small>°C</small></div></div>
  </div>

  <div class="panel">
    <div class="ttl"><span>温度趋势</span><span id="s_t">--</span></div>
    <canvas id="c_t"></canvas></div>
  <div class="panel">
    <div class="ttl"><span>湿度趋势</span><span id="s_h">--</span></div>
    <canvas id="c_h"></canvas></div>
  <div class="panel">
    <div class="ttl"><span>气压趋势</span><span id="s_p">--</span></div>
    <canvas id="c_p"></canvas></div>
  <div class="panel">
    <div class="ttl"><span>光照趋势</span><span id="s_l">--</span></div>
    <canvas id="c_l"></canvas></div>

</div>

<script>
/* ---------- 画布自适应（高清屏不糊） ---------- */
function fit(cv){
  var dpr=window.devicePixelRatio||1;
  var w=cv.clientWidth,h=cv.clientHeight;
  if(!w||!h)return false;
  var nw=Math.round(w*dpr),nh=Math.round(h*dpr);
  if(cv.width!==nw||cv.height!==nh){cv.width=nw;cv.height=nh;}
  return true;
}

function mkChart(id,color,unit,dec){
  var cv=document.getElementById(id);
  var ctx=cv.getContext('2d');
  var PAD=10;

  return function(vals){
    if(!fit(cv))return;
    var W=cv.width,H=cv.height,dpr=window.devicePixelRatio||1;
    ctx.clearRect(0,0,W,H);
    if(!vals.length){
      ctx.fillStyle='#cbd5e1';ctx.font=(11*dpr)+'px sans-serif';
      ctx.textAlign='center';ctx.textBaseline='middle';
      ctx.fillText('等待数据…',W/2,H/2);
      return;
    }

    // 横向网格
    ctx.strokeStyle='#eef2f7';ctx.lineWidth=1*dpr;
    for(var i=1;i<4;i++){
      var gy=H*i/4;
      ctx.beginPath();ctx.moveTo(0,gy);ctx.lineTo(W,gy);ctx.stroke();
    }

    // 范围（留 12% 边距）
    var mn=vals[0],mx=vals[0];
    for(var i=1;i<vals.length;i++){
      if(vals[i]<mn)mn=vals[i];
      if(vals[i]>mx)mx=vals[i];
    }
    var rng=mx-mn;
    if(rng<0.4){var mid=(mx+mn)/2;mn=mid-0.2;mx=mid+0.2;rng=0.4;}
    mn-=rng*0.12;mx+=rng*0.12;rng=mx-mn;

    function px(i){return i*W/Math.max(1,vals.length-1);}
    function py(v){return H-PAD*dpr-((v-mn)/rng)*(H-PAD*2*dpr);}

    // 渐变填充
    var g=ctx.createLinearGradient(0,0,0,H);
    g.addColorStop(0,color+'33');
    g.addColorStop(1,color+'00');
    ctx.beginPath();
    ctx.moveTo(px(0),py(vals[0]));
    for(var i=1;i<vals.length;i++)ctx.lineTo(px(i),py(vals[i]));
    ctx.lineTo(px(vals.length-1),H);
    ctx.lineTo(px(0),H);
    ctx.closePath();
    ctx.fillStyle=g;ctx.fill();

    // 曲线
    ctx.beginPath();
    ctx.moveTo(px(0),py(vals[0]));
    for(var i=1;i<vals.length;i++)ctx.lineTo(px(i),py(vals[i]));
    ctx.strokeStyle=color;ctx.lineWidth=2*dpr;
    ctx.lineJoin='round';ctx.lineCap='round';
    ctx.stroke();

    // 当前点
    var lx=px(vals.length-1),ly=py(vals[vals.length-1]);
    ctx.beginPath();ctx.arc(lx,ly,3.5*dpr,0,6.2832);
    ctx.fillStyle=color;ctx.fill();
    ctx.strokeStyle='#fff';ctx.lineWidth=1.5*dpr;ctx.stroke();
  };
}

var dT=mkChart('c_t','#ef4444');
var dH=mkChart('c_h','#3b82f6');
var dP=mkChart('c_p','#8b5cf6');
var dL=mkChart('c_l','#f59e0b');

/* ---------- 数值渲染 ---------- */
function setVal(id,v,dec){
  document.getElementById(id).textContent =
    (v===null||v===undefined) ? '--' : Number(v).toFixed(dec);
}
function setSum(id,vals,dec,unit){
  var el=document.getElementById(id);
  if(!vals.length){el.textContent='--';return;}
  var mn=Math.min.apply(null,vals),mx=Math.max.apply(null,vals);
  el.textContent=mn.toFixed(dec)+' ~ '+mx.toFixed(dec)+' '+unit;
}

/* ---------- 主循环 ---------- */
var fails=0;

async function tick(){
  try{
    var r=await fetch('/data',{cache:'no-store'});
    var j=await r.json();
    fails=0;
    document.getElementById('dot').className='dot';
    document.getElementById('upd').textContent='已连接';

    var c=j.cur;
    if(c){
      setVal('v_t',c.t,2);  setVal('v_h',c.h,1);
      setVal('v_p',c.p,1);  setVal('v_a',c.alt,1);
      setVal('v_l',c.lux,0);setVal('v_tb',c.tb,2);
    }

    var h=j.hist||[];
    var a=[],b=[],d=[],e=[];
    for(var i=0;i<h.length;i++){
      if(h[i][1]!==null)a.push(h[i][1]);
      if(h[i][2]!==null)b.push(h[i][2]);
      if(h[i][3]!==null)d.push(h[i][3]);
      if(h[i][4]!==null)e.push(h[i][4]);
    }
    dT(a);dH(b);dP(d);dL(e);
    setSum('s_t',a,1,'°C');
    setSum('s_h',b,1,'%');
    setSum('s_p',d,1,'hPa');
    setSum('s_l',e,0,'lux');

  }catch(err){
    fails++;
    if(fails>=2){
      document.getElementById('dot').className='dot off';
      document.getElementById('upd').textContent='连接断开';
    }
  }
}

/* 窗口尺寸变化时重绘 */
var rt;
window.addEventListener('resize',function(){
  clearTimeout(rt);
  rt=setTimeout(tick,200);
});

tick();
setInterval(tick,2000);
</script></body></html>"""



def handle(cli):
    buf = b''
    while b'\r\n\r\n' not in buf:
        d = cli.recv(256)
        if not d:
            return
        buf += d
        if len(buf) > 2048:
            break
    path = buf.split(b' ')[1].decode() if b' ' in buf else '/'

    if path.startswith('/data'):
        h = snap()
        cur = h[-1] if h else [0, None, None, None, None, None, None]
        obj = {
            'cur': {'t': cur[1], 'h': cur[2], 'p': cur[3],
                    'lux': cur[4], 'alt': cur[5], 'tb': cur[6]},
            'hist': h,
        }
        reply(cli, 'application/json; charset=utf-8', ujson.dumps(obj).encode())
        return

    if path.startswith('/favicon'):
        cli.sendall(b'HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n')
        return

    reply(cli, 'text/html; charset=utf-8', HTML.encode())


# ============ 入口 ============
def safe_loop(fn, name):
    while True:
        try:
            fn()
        except Exception as e:
            print('%s err: %s' % (name, e))
            time.sleep(1)


def main():
    print('环境监测站启动')
    gc.collect()
    print('空闲 %d' % gc.mem_free())

    w = network.WLAN(network.STA_IF)
    w.active(True)
    try:
        w.config(pm=network.WLAN.PM_NONE)
    except Exception:
        pass
    if not w.isconnected():
        print('连接 WiFi...')
        w.connect(SSID, PWD)
        for _ in range(40):
            if w.isconnected():
                break
            time.sleep(0.5)
    if not w.isconnected():
        print('WiFi 失败')
        return
    ip = w.ifconfig()[0]
    print('IP:', ip)

    _thread.stack_size(4096)
    _thread.start_new_thread(safe_loop, (sensor_task, 'sensor'))
    print('采样线程已启动')

    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('', 80))
    srv.listen(5)
    srv.settimeout(10)
    print('http://%s/' % ip)

    while True:
        try:
            gc.collect()
            cli, _ = srv.accept()
        except OSError:
            continue
        cli.settimeout(10)
        try:
            handle(cli)
        except Exception as e:
            print('err:', e)
        finally:
            try:
                cli.close()
            except Exception:
                pass


main()

