# main.py —— ADC 心率监测（2s 细节 + 10s 趋势双波形）
import network, socket, gc, time, os
import ujson, _thread
import machine
from machine import Pin
from array import array

# ============ 配置 ============
SSID, PWD = 'D106-108', 'kobe2016'
ADC_PIN   = 4
WAVE_N    = 1000       # 环形缓冲 10s @100Hz
W2_N      = 200        # 2 秒视图点数（100Hz 全采样）
W10_STEP  = 2          # 10 秒视图降采样步长（→50Hz，500 点）
SAMPLE_MS = 10
AMP_MIN   = 150
REFRA     = 300


# ============ 共享状态 ============
_st = {'bpm': 0, 'q': 0}
_lock = _thread.allocate_lock()

# 环形缓冲：uint16 × 1000 = 2KB
_wave = array('H', bytes(WAVE_N * 2))
_wp = 0
_full = False


def push_wave(v):
    global _wp, _full
    _lock.acquire()
    try:
        _wave[_wp] = v
        _wp += 1
        if _wp >= WAVE_N:
            _wp = 0
            _full = True
    finally:
        _lock.release()


def push_wave(v):
    global _wp, _full
    _lock.acquire()
    try:
        _wave[_wp] = v
        _wp += 1
        if _wp >= WAVE_N:
            _wp = 0
            _full = True
    finally:
        _lock.release()


def get_wave2():
    """最近 2 秒，100Hz，最多 200 点"""
    _lock.acquire()
    try:
        if not _full:
            n = _wp if _wp < W2_N else W2_N
            return list(_wave[_wp - n:_wp]) if n else []

        start = (_wp - W2_N) % WAVE_N
        if start + W2_N <= WAVE_N:
            return list(_wave[start:start + W2_N])
        return list(_wave[start:]) + list(_wave[:W2_N - (WAVE_N - start)])
    finally:
        _lock.release()


def get_wave10():
    """最近 10 秒，降采样到 50Hz，最多 500 点"""
    _lock.acquire()
    try:
        out = []
        if _full:
            for i in range(0, WAVE_N, W10_STEP):
                out.append(_wave[(_wp + i) % WAVE_N])
        else:
            for i in range(0, _wp, W10_STEP):
                out.append(_wave[i])
        return out
    finally:
        _lock.release()


def set_state(**kw):
    _lock.acquire()
    try:
        _st.update(kw)
    finally:
        _lock.release()


def get_state():
    _lock.acquire()
    try:
        return {'bpm': _st['bpm'], 'q': _st['q']}
    finally:
        _lock.release()


# ============ T1：采样 + 心跳检测 ============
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


# ============ Web ============
def reply(cli, ctype, body):
    cli.sendall(('HTTP/1.1 200 OK\r\nContent-Type: %s\r\n'
                 'Content-Length: %d\r\nCache-Control: no-store\r\n'
                 'Connection: close\r\n\r\n' % (ctype, len(body))).encode() + body)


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
        s = get_state()
        s['w2'] = get_wave2()
        s['w10'] = get_wave10()
        reply(cli, 'application/json; charset=utf-8', ujson.dumps(s).encode())
        return

    if path.startswith('/favicon'):
        cli.sendall(b'HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n')
        return

    html = b'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>\xe5\xbf\x83\xe7\x8e\x87\xe7\x9b\x91\xe6\xb5\x8b</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,'Microsoft YaHei',sans-serif;
     background:#ffffff;color:#1e293b;padding:16px;
     display:flex;flex-direction:column;align-items:center}
h1{font-size:17px;margin-bottom:6px}
.bpm{font-size:64px;font-weight:800;color:#e11d48;line-height:1;
     margin:6px 0}
.bpm small{font-size:17px;color:#64748b;font-weight:400;margin-left:4px}
.q{font-size:13px;color:#64748b;margin-bottom:12px}
.q.ok{color:#16a34a}.q.bad{color:#d97706}
.panel{width:100%;max-width:680px;margin-bottom:12px}
.ttl{font-size:12px;color:#64748b;margin-bottom:4px;
     display:flex;justify-content:space-between}
canvas{background:#f8fafc;border-radius:12px;width:100%;
       box-shadow:inset 0 0 0 1px #e2e8f0;display:block}
#c2{height:170px}#c10{height:130px}
</style></head><body>
<h1>\xe5\xbf\x83\xe7\x8e\x87\xe7\x9b\x91\xe6\xb5\x8b</h1>
<div class="bpm"><span id="bpm">--</span><small>BPM</small></div>
<div class="q" id="q">\xe7\xad\x89\xe5\xbe\x85\xe4\xbf\xa1\xe5\x8f\xb7...</div>

<div class="panel">
  <div class="ttl"><span>\xe6\x9c\x80\xe8\xbf\x91 2 \xe7\xa7\x92\xef\xbc\x88\xe7\xbb\x86\xe8\x8a\x82 100Hz\xef\xbc\x89</span><span>-2s \xe2\x86\x92 \xe7\x8e\xb0\xe5\x9c\xa8</span></div>
  <canvas id="c2" width="680" height="170"></canvas>
</div>

<div class="panel">
  <div class="ttl"><span>\xe6\x9c\x80\xe8\xbf\x91 10 \xe7\xa7\x92\xef\xbc\x88\xe8\xb6\x8b\xe5\x8a\xbf 50Hz\xef\xbc\x89</span><span>-10s \xe2\x86\x92 \xe7\x8e\xb0\xe5\x9c\xa8</span></div>
  <canvas id="c10" width="680" height="130"></canvas>
</div>

<script>
function mkDraw(cvId, gridN){
  var cv=document.getElementById(cvId),ctx=cv.getContext('2d');
  var W=cv.width,H=cv.height,PAD=14;

  return function(wave){
    ctx.clearRect(0,0,W,H);
    if(!wave.length)return;

    // 竖网格
    ctx.strokeStyle='#e2e8f0';ctx.lineWidth=1;
    for(var i=1;i<gridN;i++){
      var x=i*W/gridN;
      ctx.beginPath();ctx.moveTo(x,PAD);ctx.lineTo(x,H-PAD);ctx.stroke();
    }
    // 中线
    ctx.strokeStyle='#cbd5e1';ctx.setLineDash([3,3]);
    ctx.beginPath();ctx.moveTo(0,H/2);ctx.lineTo(W,H/2);ctx.stroke();
    ctx.setLineDash([]);

    // 范围
    var mn=4095,mx=0;
    for(var i=0;i<wave.length;i++){
      if(wave[i]<mn)mn=wave[i];
      if(wave[i]>mx)mx=wave[i];
    }
    var rng=mx-mn; if(rng<200)rng=200;

    // 波形
    ctx.strokeStyle='#e11d48';ctx.lineWidth=2;ctx.lineJoin='round';
    ctx.beginPath();
    for(var i=0;i<wave.length;i++){
      var x=i*W/Math.max(1,wave.length-1);
      var y=H-PAD-((wave[i]-mn)/rng)*(H-PAD*2);
      i?ctx.lineTo(x,y):ctx.moveTo(x,y);
    }
    ctx.stroke();

    // 当前值圆点
    var ly=H-PAD-((wave[wave.length-1]-mn)/rng)*(H-PAD*2);
    ctx.fillStyle='#e11d48';
    ctx.beginPath();ctx.arc(W-2,ly,4,0,6.2832);ctx.fill();
  };
}

var draw2=mkDraw('c2',4);      // 2 秒：4 格 = 每格 0.5s
var draw10=mkDraw('c10',10);   // 10 秒：10 格 = 每格 1s

async function tick(){
  try{
    var r=await fetch('/data'),j=await r.json();
    document.getElementById('bpm').textContent=j.bpm||'--';
    var q=document.getElementById('q');
    if(j.q){q.textContent='\xe4\xbf\xa1\xe5\x8f\xb7\xe8\x89\xaf\xe5\xa5\xbd';
            q.className='q ok';}
    else{q.textContent='\xe8\xaf\xb7\xe8\xbd\xbb\xe6\x8c\x89\xe4\xbc\xa0\xe6\x84\x9f\xe5\x99\xa8';
          q.className='q bad';}
    draw2(j.w2);
    draw10(j.w10);
  }catch(e){}
}
tick();setInterval(tick,400);
</script></body></html>'''
    reply(cli, 'text/html; charset=utf-8', html)


def safe_loop(fn, name):
    while True:
        try:
            fn()
        except Exception as e:
            print('%s err: %s' % (name, e))
            time.sleep(1)


# ============ 入口 ============
def main():
    print('ADC 心率监测（2s + 10s 双波形）')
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
    _thread.start_new_thread(safe_loop, (ecg_task, 'ecg'))
    print('采样线程已启动')

    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('', 80))
    srv.listen(5)
    srv.settimeout(10)

    print('=' * 36)
    print('心率页面: http://%s/' % ip)
    print('=' * 36)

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
