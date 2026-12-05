# -*- coding: utf-8 -*-
# =====================================================================
# 实验：电位器 + INA219 验证欧姆定律
#
# 功能：
#   ESP32-C6 连接 WiFi，搭建小型 HTTP 服务。
#   浏览器打开 http://<ESP32的IP> 
#     - 实时显示 INA219 的电压 U、电流 I、功率 P
#     - 「记录数据点」按钮：当前 (U, I) 加入坐标图
#     - 坐标图实时绘制所有已记录的点，并做「过原点拟合」
#     - 「保存数据」按钮：下载为 CSV 文件
#     - 「撤销 / 清空」按钮：删掉最后一个点 / 清空重测
#
# 接线：
#   P1（调压）：A→3V3，B→GND，滑臂 W→INA219 VIN+
#   P2（被测电阻）：INA219 VIN−，B→GND
#   INA219：VCC→3V3，GND→GND，SDA→GPIO23，SCL→GPIO22
#   OLED（SSD1306）：与 INA219 共用 I2C0，SDA→GPIO23，SCL→GPIO22
#
# 使用步骤：
#   1. 修改 WiFi 账号密码
#   2. 将 ina219.py 上传到 ESP32
#   3. 运行本脚本
#   4. 串口打印 IP 地址，浏览器输入 IP
#   5. 缓慢转动 P1 改变电压 → 数值稳定「记录数据点」
#      → 采 50 个点 → 「保存数据」下载 CSV
# =====================================================================
import time
import network
import usocket as socket
from machine import I2C, Pin
from ina219 import INA219
import ssd1306

# ------------------- WiFi 信息 -------------------
WIFI_SSID = "D106-108"    # WiFi 名称
WIFI_PASS = "kobe2016"    # WiFi 密码
# ----------------------------------------------------

HTTP_PORT = 80

# 页面 HTML
PAGE = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>欧姆定律实验 · INA219 实时采集</title>
<style>
:root{--bg:#f5f7fa;--card:#ffffff;--ink:#1f2937;--mut:#6b7280;--red:#d92626;--green:#0a8f4d;--line:#e5e7eb;--acc:#2563eb}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:"Microsoft YaHei",system-ui,sans-serif;padding:16px;max-width:860px;margin:0 auto}
h1{font-size:20px;margin-bottom:4px}
.sub{color:var(--mut);font-size:13px;margin-bottom:14px}
.cards{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
.card{flex:1;min-width:130px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card .lab{font-size:12px;color:var(--mut)}
.card .val{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}
.card .unit{font-size:13px;color:var(--mut);margin-left:2px}
#status{font-size:12px;margin-bottom:10px}
.ok{color:var(--green)}.bad{color:var(--red)}
.chartbox{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px;margin-bottom:14px}
canvas{width:100%;height:auto;display:block}
.btns{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
button{border:0;border-radius:8px;padding:12px 18px;font-size:15px;cursor:pointer;color:#fff;background:var(--acc)}
button.rec{background:var(--red);flex:1;font-weight:700}
button.gray{background:#64748b}
button.green{background:var(--green)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13px}
th,td{padding:6px 10px;text-align:right;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
th{background:#f1f5f9;color:var(--mut);font-weight:600}
td:first-child,th:first-child{text-align:center}
.fit{margin-top:10px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:10px 14px;font-size:14px}
.fit b{color:var(--acc)}
</style>
</head>
<body>
<h1>验证欧姆定律 U = I·R</h1>
<div class="sub">ESP32-C6 + INA219 · 两个电位器（P1 调压，P2 被测）· 转 P1，稳定后点记录</div>

<div class="cards">
  <div class="card"><div class="lab">电压 U（P2 两端）</div><div><span class="val" id="u">--</span><span class="unit">V</span></div></div>
  <div class="card"><div class="lab">电流 I（流过 P2）</div><div><span class="val" id="i">--</span><span class="unit">mA</span></div></div>
  <div class="card"><div class="lab">瞬时功率 P</div><div><span class="val" id="p">--</span><span class="unit">mW</span></div></div>
</div>
<div id="status" class="bad">正在连接设备…</div>

<div class="chartbox"><canvas id="cv" width="820" height="520"></canvas></div>

<div class="btns">
  <button class="rec" onclick="addPoint()">● 记录数据点</button>
  <button class="gray" onclick="undo()">撤销</button>
  <button class="gray" onclick="clearAll()">清空</button>
  <button class="green" onclick="saveCsv()">⬇ 保存数据 (CSV)</button>
</div>

<div class="fit" id="fitbox">至少记录 2 个点后自动做过原点拟合 y = k·x。</div>

<table>
<thead><tr><th>#</th><th>U / V</th><th>I / mA</th><th>U/I ≈ R / Ω</th></tr></thead>
<tbody id="tb"></tbody>
</table>

<script>
var pts=[];          // 已记录的点 [{u,i}]
var last=null;       // 最近一次实时读数 {u,i,p}

function fmt(v,d){return v==null?"--":v.toFixed(d);}

// ---------- 轮询设备实时数据 ----------
function poll(){
  fetch("/api/read").then(function(r){return r.json();})
  .then(function(j){
    if(j.err){throw new Error(j.err);}
    last=j;
    document.getElementById("u").textContent=fmt(j.u,3);
    document.getElementById("i").textContent=fmt(j.i*1000,2);
    document.getElementById("p").textContent=fmt(j.p*1000,2);
    var st=document.getElementById("status");
    st.textContent="● 设备在线（采样时间 "+j.t+" s）";
    st.className="ok";
    draw();
  })
  .catch(function(e){
    var st=document.getElementById("status");
    st.textContent="● 与设备断开："+e.message;
    st.className="bad";
  });
}
setInterval(poll,500);poll();

// ---------- 记录 / 撤销 / 清空 ----------
function addPoint(){
  if(!last){alert("还没有收到实时数据");return;}
  pts.push({u:last.u,i:last.i});
  renderTable();draw();
}
function undo(){pts.pop();renderTable();draw();}
function clearAll(){if(confirm("确定清空全部 "+pts.length+" 个数据点？")){pts=[];renderTable();draw();}}

// ---------- 表格 ----------
function renderTable(){
  var h="";
  for(var k=0;k<pts.length;k++){
    var r=(pts[k].i>0.00005)?(pts[k].u/pts[k].i):null;
    h+="<tr><td>"+(k+1)+"</td><td>"+pts[k].u.toFixed(3)+"</td><td>"+
       (pts[k].i*1000).toFixed(2)+"</td><td>"+(r==null?"--":r.toFixed(1))+"</td></tr>";
  }
  document.getElementById("tb").innerHTML=h;
}

// ---------- 过原点最小二乘：I 为横轴，U 为纵轴，R = Σ(UI)/Σ(I²) ----------
function fitO(){
  var sxy=0,sxx=0;
  for(var k=0;k<pts.length;k++){sxy+=pts[k].i*pts[k].u;sxx+=pts[k].i*pts[k].i;}
  if(sxx<=0)return null;
  var R=sxy/sxx;
  var my=0;for(k=0;k<pts.length;k++)my+=pts[k].u;my/=pts.length;
  var ssr=0,sss=0;
  for(k=0;k<pts.length;k++){var pr=R*pts[k].i;ssr+=(pts[k].u-pr)*(pts[k].u-pr);
    var dy=pts[k].u-my;sss+=dy*dy;}
  var r2=sss>0?(1-ssr/sss):1;
  return {R:R,r2:r2};
}

// ---------- Canvas 坐标图 ----------
function niceMax(m){var p=Math.pow(10,Math.floor(Math.log(m)/Math.LN10));
  var n=m/p;return (n<=1?1:n<=2?2:n<=5?5:10)*p;}
function draw(){
  var cv=document.getElementById("cv"),g=cv.getContext("2d");
  var W=cv.width,H=cv.height,L=70,Rr=24,T=26,B=56;
  g.clearRect(0,0,W,H);
  // 数据源：已记录的点 + 当前实时点（浅色跟随光标）
  var xs=[],ys=[];
  for(var k=0;k<pts.length;k++){xs.push(pts[k].i*1000);ys.push(pts[k].u);}
  if(last){xs.push(last.i*1000);ys.push(last.u);}
  var xmax=niceMax(Math.max(1,Math.max.apply(null,xs))*1.15);
  var ymax=niceMax(Math.max(0.5,Math.max.apply(null,ys))*1.15);
  function px(x){return L+(W-L-Rr)*x/xmax;}
  function py(y){return H-B-(H-T-B)*y/ymax;}
  // 网格与刻度
  g.strokeStyle="#e5e7eb";g.fillStyle="#6b7280";g.font="13px sans-serif";g.lineWidth=1;
  for(var s=0;s<=5;s++){
    var vx=xmax*s/5,vy=ymax*s/5;
    g.beginPath();g.moveTo(px(vx),T);g.lineTo(px(vx),H-B);g.stroke();
    g.beginPath();g.moveTo(L,py(vy));g.lineTo(W-Rr,py(vy));g.stroke();
    g.textAlign="center";g.fillText(vx.toFixed(vx<10?1:0),px(vx),H-B+18);
    g.textAlign="right";g.fillText(vy.toFixed(vy<10?2:1),L-8,py(vy)+4);
  }
  g.textAlign="center";g.fillText("电流 I / mA",(L+W-Rr)/2,H-12);
  g.save();g.translate(18,(T+H-B)/2);g.rotate(-Math.PI/2);
  g.fillText("电压 U / V",0,0);g.restore();
  // 拟合直线
  var f=fitO();
  if(f){g.strokeStyle="#d92626";g.lineWidth=2.5;g.beginPath();
    g.moveTo(px(0),py(0));g.lineTo(px(xmax),py(Math.min(ymax,f.R*xmax)));g.stroke();
    document.getElementById("fitbox").innerHTML=
      "过原点拟合 U = R·I ： <b>R = "+f.R.toFixed(1)+" Ω</b> ， <b>R² = "+f.r2.toFixed(4)+"</b>"+
      (f.r2>0.99?" ✅ 线性极好，欧姆定律成立":" —— 点数少或有坏点，继续采集/检查接触");
  }else{
    document.getElementById("fitbox").textContent=
      pts.length<2?"至少记录 2 个点后自动做过原点拟合 y = k·x。":"数据异常（电流全为 0？）";
  }
  // 实时点（空心，跟随最新读数）
  if(last){g.strokeStyle="#2563eb";g.lineWidth=2;g.beginPath();
    g.arc(px(last.i*1000),py(last.u),6,0,7);g.stroke();}
  // 已记录点（实心红）
  g.fillStyle="#d92626";
  for(k=0;k<pts.length;k++){g.beginPath();
    g.arc(px(pts[k].i*1000),py(pts[k].u),5,0,7);g.fill();}
}
draw();

// ---------- 保存 CSV ----------
function saveCsv(){
  if(pts.length<2){alert("先记录至少 2 个数据点再保存");return;}
  var txt="index,bus_V,current_A,power_W\\n";
  for(var k=0;k<pts.length;k++){
    txt+=(k+1)+","+pts[k].u.toFixed(4)+","+pts[k].i.toFixed(6)+
         ","+(pts[k].u*pts[k].i).toFixed(6)+"\\n";
  }
  var a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([txt],{type:"text/csv"}));
  a.download="ohm_two_pots.csv";a.click();
}
</script>
</body>
</html>"""


def connect_wifi():
    """连接 WiFi，成功后返回 IP 字符串。"""
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    if not sta.isconnected():
        print("正在连接 WiFi:", WIFI_SSID)
        sta.connect(WIFI_SSID, WIFI_PASS)
        timeout = 30
        while not sta.isconnected() and timeout > 0:
            time.sleep(1)
            timeout -= 1
    if not sta.isconnected():
        raise RuntimeError("WiFi 连接失败，请检查 SSID/PASS")
    ip = sta.ifconfig()[0]
    print("=" * 52)
    print("WiFi 已连接。浏览器打开：  http://%s" % ip)
    print("=" * 52)
    return ip


def show_oled(oled, ip, voltage, current, power):
    """在 128×64 OLED 上显示 IP 和实时 U、I、P。"""
    oled.fill(0)
    oled.text(ip, 0, 0)
    oled.text("U: %.2f V" % voltage, 0, 16)
    oled.text("I: %.1f mA" % (current * 1000.0), 0, 32)
    oled.text("P: %.1f mW" % (power * 1000.0), 0, 48)
    oled.show()


def json_read(ina, oled=None, ip=""):
    """读一次 INA219，返回 JSON，并同步刷新 OLED"""
    try:
        voltage = float(ina.bus_voltage)
        # 配套 ina219 库的 current 属性单位是 mA，网页/CSV 使用 A。
        current = float(ina.current) / 1000.0
        if current <= 0.00005:
            current = 0.0
        if voltage <= 0.05:
            voltage = 0.0
        power = voltage * current
        # time.time() 是浮点数，需要转 int
        stamp = int(time.time()) % 100000
        if oled is not None:
            show_oled(oled, ip, voltage, current, power)
        return '{"u":%.4f,"i":%.6f,"p":%.6f,"t":%d}' % (
            voltage, current, power, stamp)
    except Exception as e:
        # 不直接把异常文本拼进 JSON，避免引号等字符破坏 JSON。
        print("INA219 read error:", repr(e))
        if oled is not None:
            oled.fill(0)
            oled.text(ip, 0, 0)
            oled.text("INA219 error", 0, 32)
            oled.show()
        return '{"err":"INA219 read failed"}'


def serve():
    # INA219 与 OLED 共用 I2C0：SDA→GPIO23，SCL→GPIO22。
    i2c = I2C(0, scl=Pin(22), sda=Pin(23), freq=400000)
    devices = i2c.scan()
    if devices:
        print("I2C devices found:", [hex(device) for device in devices])
    else:
        print("No I2C devices found. Check connections!")
        while True:
            pass

    ina = INA219(i2c)
    ina.set_calibration_32V_1A()

    # OLED 与 INA219 共用上面的 I2C0；OLED 默认地址为 0x3C。
    oled = ssd1306.SSD1306_I2C(128, 64, i2c)
    oled.fill(0)
    oled.text("Connecting...", 0, 16)
    oled.show()

    ip = connect_wifi()

    # 启动时先读一次：串口打印读数，同时 OLED 显示 IP 和实时数据。
    print("INA219 startup reading:", json_read(ina, oled, ip))
    addr = socket.socket()
    addr.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    addr.bind(("", HTTP_PORT))
    addr.listen(4)
    print("等待连接……（Ctrl-C 退出）")
    while True:
        cli, _ = addr.accept()
        try:
            cli.settimeout(5)
            head = cli.readline()
            # 必须把浏览器发来的请求头读完。否则关闭 socket 时，
            # 未读取的数据可能造成 TCP reset，导致 fetch() 丢弃响应。
            while True:
                header = cli.readline()
                if not header or header in (b"\r\n", b"\n"):
                    break
            parts = head.decode().split()  # 例如 ["GET", "/api/read", "HTTP/1.1"]
            if len(parts) < 2:
                continue
            path = parts[1]
            if path.startswith("/api/read"):
                body = json_read(ina, oled, ip)
                ctype = "application/json"
            else:
                body = PAGE
                ctype = "text/html; charset=utf-8"
            b = body.encode() if isinstance(body, str) else body
            resp = ("HTTP/1.0 %d OK\r\nContent-Type: %s\r\n"
                    "Content-Length: %d\r\nConnection: close\r\n"
                    "Cache-Control: no-store\r\n\r\n"
                    % (200, ctype, len(b))).encode()
            cli.write(resp)
            cli.write(b)
        except Exception as e:
            print("请求异常：", e)
        finally:
            try:
                cli.close()
            except Exception:
                pass


serve()
