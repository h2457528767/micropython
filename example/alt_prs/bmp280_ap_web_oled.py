"""ESP32-C6 BMP280 web meter. Board files: main.py + bmp280.py only."""
import time
import json
import network
try:
    import usocket as socket
except ImportError:
    import socket
from machine import I2C, Pin
from bmp280 import BMP280

# ------------------------- USER SETTINGS -------------------------
AP_SSID = "BMP280-Meter"
AP_PASSWORD = "12345678"
AP_IP = "192.168.4.1"
I2C_SCL = 22                  # Same pins as your INA219 reference code.
I2C_SDA = 23                  # Change here if your BMP280 uses other pins.
BMP280_ADDR = 0x77
SEA_LEVEL_HPA = 1013.25
# ---------------------------------------------------------------

sensor = None
i2c_bus = None
oled = None

PAGE_HTML = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>气压海拔实验 · BMP280 实时采集</title>
<style>
:root{--bg:#f5f7fa;--card:#fff;--ink:#1f2937;--mut:#6b7280;--red:#d92626;--green:#0a8f4d;--line:#e5e7eb;--acc:#2563eb}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:"Microsoft YaHei",system-ui,sans-serif;padding:16px;max-width:860px;margin:0 auto}
h1{font-size:20px;margin-bottom:4px}
.sub{color:var(--mut);font-size:13px;margin-bottom:14px;line-height:1.6}
.cards{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
.card{flex:1;min-width:130px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card .lab{font-size:12px;color:var(--mut)}
.card .val{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}
.card .unit{font-size:13px;color:var(--mut);margin-left:2px}
#status{font-size:12px;margin-bottom:10px;line-height:1.6}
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
.fit{margin-top:10px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:10px 14px;font-size:14px;line-height:1.7}
.fit b{color:var(--acc)}
.tip{color:var(--mut);font-size:12px;margin:0 0 10px}
</style>
</head>
<body>
<h1>气压—海拔关系测量</h1>
<div class="sub">ESP32-C6 + BMP280 · 横坐标气压，纵坐标海拔 · 数值稳定后点击“记录数据点”</div>

<div class="cards">
  <div class="card"><div class="lab">温度 T</div><div><span class="val" id="temp">--</span><span class="unit">°C</span></div></div>
  <div class="card"><div class="lab">气压 p</div><div><span class="val" id="pressure">--</span><span class="unit">hPa</span></div></div>
  <div class="card"><div class="lab">海拔 h</div><div><span class="val" id="altitude">--</span><span class="unit">m</span></div></div>
</div>
<div id="status" class="bad">正在连接设备…</div>

<div class="chartbox"><canvas id="cv" width="820" height="520"></canvas></div>
<div class="tip">蓝圈：当前实时读数　红点：已记录数据点　红线：海拔—气压拟合</div>

<div class="btns">
  <button class="rec" onclick="addPoint()">● 记录数据点</button>
  <button class="gray" onclick="undo()">撤销</button>
  <button class="gray" onclick="clearAll()">清空</button>
  <button class="green" onclick="saveCsv()">⬇ 保存数据 (CSV)</button>
</div>

<div class="fit" id="fitbox">至少记录 2 个点后自动做线性拟合 h = k·p + b。</div>

<table>
<thead><tr><th>#</th><th>温度 / °C</th><th>气压 / hPa</th><th>海拔 / m</th></tr></thead>
<tbody id="tb"><tr><td colspan="4">尚未记录数据点</td></tr></tbody>
</table>

<script>
var pts=[];
var last=null;
var sea=1013.25;
function fmt(v,d){return v==null?"--":Number(v).toFixed(d);}
function clock(s){s=Math.floor(s||0);return[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(function(v){return String(v).padStart(2,"0");}).join(":");}

function poll(){
  fetch("/api",{cache:"no-store"}).then(function(r){return r.json();})
  .then(function(j){
    sea=j.sea||sea;
    if(j.latest){
      last=j.latest;
      document.getElementById("temp").textContent=fmt(last.temperature_c,1);
      document.getElementById("pressure").textContent=fmt(last.pressure_hpa,2);
      document.getElementById("altitude").textContent=fmt(last.altitude_m,2);
    }
    var st=document.getElementById("status");
    if(j.error){
      st.textContent="● 传感器离线："+j.error+"（网页服务仍正常）";
      st.className="bad";
    }else if(last){
      st.textContent="● 设备在线（运行时间 "+clock(last.uptime_s)+" s，海平面基准 "+fmt(sea,2)+" hPa）";
      st.className="ok";
    }else{
      st.textContent="● 等待传感器数据…";
      st.className="bad";
    }
    draw();
  })
  .catch(function(e){
    var st=document.getElementById("status");
    st.textContent="● 与设备断开："+e.message;
    st.className="bad";
  });
}
setInterval(poll,500);poll();

function addPoint(){
  if(!last){alert("还没有收到实时数据");return;}
  pts.push({temp:last.temperature_c,p:last.pressure_hpa,h:last.altitude_m,t:last.uptime_s,sea:sea});
  renderTable();draw();
}
function undo(){pts.pop();renderTable();draw();}
function clearAll(){
  if(pts.length&&confirm("确定清空全部 "+pts.length+" 个数据点？")){pts=[];renderTable();draw();}
}
function renderTable(){
  var h="";
  for(var k=0;k<pts.length;k++){
    h+="<tr><td>"+(k+1)+"</td><td>"+fmt(pts[k].temp,2)+"</td><td>"+
       fmt(pts[k].p,2)+"</td><td>"+fmt(pts[k].h,2)+"</td></tr>";
  }
  document.getElementById("tb").innerHTML=h||'<tr><td colspan="4">尚未记录数据点</td></tr>';
}

function fit(){
  var n=pts.length;if(n<2)return null;
  var sx=0,sy=0,sxx=0,sxy=0;
  for(var k=0;k<n;k++){var x=pts[k].p,y=pts[k].h;sx+=x;sy+=y;sxx+=x*x;sxy+=x*y;}
  var den=n*sxx-sx*sx;if(Math.abs(den)<1e-9)return null;
  var slope=(n*sxy-sx*sy)/den,intercept=(sy-slope*sx)/n;
  var mean=sy/n,ssr=0,sst=0;
  for(k=0;k<n;k++){var e=pts[k].h-(slope*pts[k].p+intercept);ssr+=e*e;var dy=pts[k].h-mean;sst+=dy*dy;}
  return {k:slope,b:intercept,r2:sst>0?1-ssr/sst:1};
}

function draw(){
  var cv=document.getElementById("cv"),g=cv.getContext("2d");
  var W=cv.width,H=cv.height,L=76,R=26,T=28,B=62;
  g.clearRect(0,0,W,H);
  var xs=[],ys=[];
  for(var n=0;n<pts.length;n++){xs.push(pts[n].p);ys.push(pts[n].h);}
  if(last){xs.push(last.pressure_hpa);ys.push(last.altitude_m);}
  if(!xs.length){
    g.fillStyle="#6b7280";g.font="14px sans-serif";g.textAlign="center";
    g.fillText("等待 BMP280 数据…",W/2,H/2);return;
  }
  var xmin=Math.min.apply(null,xs),xmax=Math.max.apply(null,xs);
  var ymin=Math.min.apply(null,ys),ymax=Math.max.apply(null,ys);
  var px=Math.max((xmax-xmin)*0.15,0.1),py=Math.max((ymax-ymin)*0.2,1);
  xmin-=px;xmax+=px;ymin-=py;ymax+=py;
  function X(x){return L+(W-L-R)*(x-xmin)/(xmax-xmin);}
  function Y(y){return H-B-(H-T-B)*(y-ymin)/(ymax-ymin);}
  g.strokeStyle="#e5e7eb";g.fillStyle="#6b7280";g.font="13px sans-serif";g.lineWidth=1;
  for(var s=0;s<=5;s++){
    var vx=xmin+(xmax-xmin)*s/5,vy=ymin+(ymax-ymin)*s/5;
    g.beginPath();g.moveTo(X(vx),T);g.lineTo(X(vx),H-B);g.stroke();
    g.beginPath();g.moveTo(L,Y(vy));g.lineTo(W-R,Y(vy));g.stroke();
    g.textAlign="center";g.fillText(vx.toFixed(2),X(vx),H-B+20);
    g.textAlign="right";g.fillText(vy.toFixed(1),L-9,Y(vy)+4);
  }
  g.textAlign="center";g.fillText("气压 p / hPa",(L+W-R)/2,H-16);
  g.save();g.translate(20,(T+H-B)/2);g.rotate(-Math.PI/2);
  g.fillText("海拔 h / m",0,0);g.restore();

  var f=fit();
  if(f){
    g.strokeStyle="#d92626";g.lineWidth=2.5;g.beginPath();
    g.moveTo(X(xmin),Y(f.k*xmin+f.b));g.lineTo(X(xmax),Y(f.k*xmax+f.b));g.stroke();
    document.getElementById("fitbox").innerHTML=
      "线性拟合 h = k·p + b ： <b>k = "+f.k.toFixed(2)+" m/hPa</b> ， <b>b = "+f.b.toFixed(2)+" m</b> ， <b>R² = "+f.r2.toFixed(4)+"</b>";
  }else{
    document.getElementById("fitbox").textContent=pts.length<2?
      "至少记录 2 个点后自动做线性拟合 h = k·p + b。":"气压数据过于接近，无法拟合，请改变高度后继续记录。";
  }
  if(last){
    g.strokeStyle="#2563eb";g.lineWidth=2;g.beginPath();
    g.arc(X(last.pressure_hpa),Y(last.altitude_m),7,0,Math.PI*2);g.stroke();
  }
  g.fillStyle="#d92626";
  for(n=0;n<pts.length;n++){g.beginPath();g.arc(X(pts[n].p),Y(pts[n].h),5,0,Math.PI*2);g.fill();}
}

function saveCsv(){
  if(!pts.length){alert("请先记录至少 1 个数据点");return;}
  var txt="index,uptime_s,temperature_c,pressure_hpa,altitude_m,sea_level_hpa\n";
  for(var k=0;k<pts.length;k++){
    txt+=(k+1)+","+pts[k].t.toFixed(2)+","+pts[k].temp.toFixed(2)+","+
         pts[k].p.toFixed(2)+","+pts[k].h.toFixed(2)+","+pts[k].sea.toFixed(2)+"\n";
  }
  var a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([txt],{type:"text/csv;charset=utf-8"}));
  a.download="bmp280_pressure_altitude.csv";a.click();
  setTimeout(function(){URL.revokeObjectURL(a.href);},1000);
}
renderTable();draw();
</script>
</body>
</html>
'''

def start_ap():
    if AP_PASSWORD and len(AP_PASSWORD) < 8:
        raise ValueError("Password must be empty or at least 8 characters")
    ap = network.WLAN(network.AP_IF)
    ap.active(False)
    time.sleep_ms(100)
    opts = {"essid": AP_SSID, "max_clients": 4}
    if AP_PASSWORD:
        opts.update(password=AP_PASSWORD, authmode=network.AUTH_WPA2_PSK)
    else:
        opts["authmode"] = network.AUTH_OPEN
    ap.config(**opts)
    ap.ifconfig((AP_IP, "255.255.255.0", AP_IP, AP_IP))
    ap.active(True)
    if not ap.active():
        raise RuntimeError("Could not start Wi-Fi AP")
    print("AP ready:", AP_SSID)
    print("AP config:", ap.ifconfig())
    print("Open http://" + AP_IP)
    return ap


def driver_value(obj, name):
    """Return a property or zero-argument method value, or None."""
    try:
        value = getattr(obj, name)
    except Exception:
        return None
    if callable(value):
        try:
            value = value()
        except Exception:
            return None
    return value


def read_driver_values(dev):
    """Adapt the common MicroPython BMP280 driver APIs."""
    reading = driver_value(dev, "read")
    if reading is not None:
        if isinstance(reading, dict):
            temp = reading.get("temperature", reading.get("temperature_c"))
            pressure = reading.get("pressure", reading.get("pressure_hpa"))
            if temp is not None and pressure is not None:
                return float(temp), float(pressure)
        else:
            try:
                return float(reading[0]), float(reading[1])
            except Exception:
                pass

    temp = driver_value(dev, "temperature")
    pressure = driver_value(dev, "pressure")
    if temp is None:
        temp = driver_value(dev, "read_temperature")
    if temp is None:
        temp = driver_value(dev, "get_temperature")
    if pressure is None:
        pressure = driver_value(dev, "read_pressure")
    if pressure is None:
        pressure = driver_value(dev, "get_pressure")
    if temp is None or pressure is None:
        raise AttributeError("Unsupported BMP280 driver API; available: " +
                             ", ".join(x for x in dir(dev) if not x.startswith("_")))
    return float(temp), float(pressure)


def update_oled(temp, pressure, altitude):
    """OLED is optional; display errors never stop the web server."""
    if oled is None:
        return
    try:
        oled.fill(0)
        oled.text(AP_IP, 0, 0)
        oled.text("T: %.1f C" % temp, 0, 16)
        oled.text("P: %.1f hPa" % pressure, 0, 32)
        oled.text("H: %.1f m" % altitude, 0, 48)
        oled.show()
    except Exception as exc:
        print("OLED update failed:", exc)


def read_sensor():
    """Read on demand. Sensor failure never stops the web server."""
    global sensor, i2c_bus, oled
    if sensor is None:
        i2c_bus = I2C(0, scl=Pin(I2C_SCL), sda=Pin(I2C_SDA), freq=400000)
        devices = []
        try:
            devices = i2c_bus.scan()
            print("I2C scan:", [hex(x) for x in devices])
        except Exception as exc:
            print("I2C scan failed:", exc)
        if 0x3C in devices:
            try:
                import ssd1306
                oled = ssd1306.SSD1306_I2C(128, 64, i2c_bus)
                print("SSD1306 OLED ready at 0x3C")
            except Exception as exc:
                oled = None
                print("OLED init failed:", exc)
        addresses = [BMP280_ADDR] + [a for a in (0x77, 0x76) if a != BMP280_ADDR]
        last_exc = OSError(19, "No BMP280 found; check SDA/SCL, power and address")
        for addr in addresses:
            try:
                sensor = BMP280(i2c_bus, addr=addr)
                print("BMP280 ready at", hex(addr))
                #print("BMP280 API:", ", ".join(x for x in dir(sensor) if not x.startswith("_")))
                break
            except Exception as exc:
                last_exc = exc
        if sensor is None:
            raise last_exc
    temp, pressure = read_driver_values(sensor)
    # Some drivers return Pa, others hPa.
    if pressure > 2000:
        pressure /= 100.0
    altitude = 44330.0 * (1.0 - (pressure / SEA_LEVEL_HPA) ** 0.1903)
    update_oled(temp, pressure, altitude)
    return {"temperature_c": round(temp, 2), "pressure_hpa": round(pressure, 2),
            "altitude_m": round(altitude, 2), "uptime_s": round(time.ticks_ms() / 1000, 2)}


def get_api():
    try:
        data = read_sensor()
        return {"latest": data, "error": None, "sea": SEA_LEVEL_HPA, "ssid": AP_SSID}
    except Exception as exc:
        print("BMP280:", exc)
        return {"latest": None, "error": str(exc), "sea": SEA_LEVEL_HPA, "ssid": AP_SSID}


def serve():
    ap = start_ap()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 80))
    server.listen(4)
    print("HTTP server listening on", AP_IP)
    old_stations = -1
    while True:
        try:
            client, addr = server.accept()
        except OSError:
            # Some firmware exposes connected station count through status().
            try:
                stations = len(ap.status("stations"))
                if stations != old_stations:
                    print("Connected stations:", stations)
                    old_stations = stations
            except Exception:
                pass
            continue
        #print("HTTP client:", addr)
        try:
            client.settimeout(5)
            head = client.readline()
            if not head:
                continue
            # Read all request headers to avoid TCP reset on close.
            while True:
                line = client.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
            parts = head.decode("utf-8", "replace").split()
            if len(parts) < 2:
                continue
            path = parts[1].partition("?")[0]
            if path == "/api":
                body = json.dumps(get_api(), separators=(",", ":")).encode("utf-8")
                ctype = "application/json; charset=utf-8"
            else:
                body = PAGE_HTML.encode("utf-8")
                ctype = "text/html; charset=utf-8"
            response = ("HTTP/1.0 200 OK\r\nContent-Type: " + ctype +
                        "\r\nContent-Length: %d\r\nConnection: close\r\n"
                        "Cache-Control: no-store\r\n\r\n" % len(body)).encode()
            client.write(response)
            # Send the page in small pieces; JSON is already small.
            for i in range(0, len(body), 512):
                client.write(body[i:i + 512])
        except Exception as exc:
            print("HTTP error:", exc)
        finally:
            try:
                client.close()
            except Exception:
                pass


if __name__ == "__main__":
    serve()
