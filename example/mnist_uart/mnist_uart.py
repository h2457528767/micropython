# 串口手写数字识别
import gc, math, time
from array import array
from machine import UART, Pin
import ujson

WFILE = 'weights_cnn.json'
INV255 = 1.0 / 255.0

# UART config
uart = UART(1, baudrate=115200, tx=Pin(16), rx=Pin(17),
            rxbuf=2048, timeout=200)

HDR0, HDR1 = 0xA5, 0x5A
N_PIX = 784
FRAME_LEN = N_PIX + 2          # 像素 + 2 字节校验


# ---------- 卷积 ----------
def conv(x, ih, iw, ic, oc, w, b, k, s, xf):
    oh, ow = (ih - k) // s + 1, (iw - k) // s + 1
    out = [0.0] * (oh * ow * oc)
    oi = 0
    for y in range(oh):
        for xx in range(ow):
            for o in range(oc):
                wo, acc, idx = w[o], 0.0, 0
                for ky in range(k):
                    p0 = ((y * s + ky) * iw + xx * s) * ic
                    for kx in range(k):
                        p = p0 + kx * ic
                        for ci in range(ic):
                            acc += x[p + ci] * wo[idx]
                            idx += 1
                v = acc * xf + b[o]
                out[oi] = v if v > 0 else 0.0
                oi += 1
    return out, oh, ow


# ---------- 模型 ----------
class Net:
    def __init__(self, path=WFILE):
        gc.collect()
        f = open(path)
        d = ujson.load(f)
        f.close()
        gc.collect()

        self.c = []
        for i in range(3):
            kh, kw, cin, cout = d['s%d' % i]
            fl, st = d['w%d' % i], kh * kw * cin
            self.c.append((kh, cin, cout,
                           [array('f', fl[o * st:(o + 1) * st]) for o in range(cout)],
                           array('f', d['b%d' % i])))
        self.wf = array('f', d['wf'])      # [24][10]
        self.bf = array('f', d['bf'])
        del d
        gc.collect()
        print('权重就绪，空闲 %d' % gc.mem_free())

    def predict(self, px):
        x, h, w = px, 28, 28
        for i, (k, cin, cout, wl, b) in enumerate(self.c):
            x, h, w = conv(x, h, w, cin, cout, wl, b, k, 2,
                           INV255 if i == 0 else 1.0)

        wf, bf = self.wf, self.bf
        o = [bf[k] for k in range(10)]
        for j in range(len(x)):
            xj = x[j]
            if xj:
                for k in range(10):
                    o[k] += xj * wf[j * 10 + k]

        m = max(o)
        e = [math.exp(v - m) for v in o]
        t = sum(e)
        p = [v / t for v in e]
        return p.index(max(p)), max(p), p


# ---------- 串口收发 ----------
def send_line(obj):
    uart.write((ujson.dumps(obj) + '\n').encode())


def read_exact(n, timeout_ms=2000):
    """读满 n 字节，超时返回 None"""
    buf = bytearray()
    t0 = time.ticks_ms()
    while len(buf) < n:
        d = uart.read(n - len(buf))
        if d:
            buf += d
        elif time.ticks_diff(time.ticks_ms(), t0) > timeout_ms:
            return None
    return buf


def read_line(first):
    """first 为已读到的首字节，读到 \n 为止"""
    line = bytearray()
    line.append(first)
    while len(line) < 40:
        d = uart.read(1)
        if not d:
            break
        if d[0] == 10:          # '\n'
            break
        line.append(d[0])
    return bytes(line).strip().decode('utf-8', 'ignore')


def loop(net):
    while True:
        gc.collect()
        b = uart.read(1)
        if not b:
            continue
        c = b[0]

        # ---- 二进制识别帧 ----
        if c == HDR0:
            b2 = uart.read(1)
            if not b2 or b2[0] != HDR1:
                continue
            body = read_exact(FRAME_LEN)
            if body is None:
                send_line({'e': '接收超时'})
                continue
            px = body[:N_PIX]
            chk = (body[N_PIX] << 8) | body[N_PIX + 1]
            if (sum(px) & 0xFFFF) != chk:
                send_line({'e': '校验错误'})
                continue

            t0 = time.ticks_ms()
            d, c2, p = net.predict(px)
            ms = time.ticks_diff(time.ticks_ms(), t0)
            print('  -> %d (%.3f) %dms' % (d, c2, ms))
            send_line({'d': d, 'c': round(c2, 4),
                       'p': [round(v, 4) for v in p], 'ms': ms})
            continue

        # ---- 文本命令 ----
        cmd = read_line(c).upper()
        if cmd == 'PING':
            uart.write(b'PONG\n')
        elif cmd == 'INFO':
            send_line({'ok': 1, 'free': gc.mem_free()})


# ---------- 入口 ----------
def main():
    print('串口手写数字识别')
    gc.collect()
    net = Net()
    gc.collect()
    print('空闲 %d，等待上位机…' % gc.mem_free())
    loop(net)


main()
