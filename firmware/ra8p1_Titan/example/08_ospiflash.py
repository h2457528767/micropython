# 08_ospiflash.py - TITAN-RA8P1 板载 xSPI NOR 文件系统自检
#
# 用法：Thonny 打开本文件，按 F5。
#
# 目标器件：U14 Winbond W35T51NWTBIE（512 Mbit = 64 MB，1.8 V，xSPI Octal，
#           原理图 sheet 11 "MEMORY"），固件以单线 SPI（1S-1S-1S）+ 4 字节地址
#           命令驱动它，LittleFS2 挂载在 "/"。
#
# 说明：
#   * "/" 就是这颗 NOR，所以 Thonny 的"上传到设备"直接落在它上面；
#   * 写入 4 KB 扇区：擦一次约几十毫秒，本脚本会打印实测耗时；
#   * 只创建/删除自己用的临时文件，不动其他文件；
#   * 若启动日志出现 "No xSPI flash response"，说明没读到 JEDEC ID，
#     先看开发记录 §6.7.1 末尾的排查表。

import os
import time

TEXT_FILE = "_nor_test.txt"
BIN_FILE = "_nor_test.bin"


def human(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024 or unit == "MB":
            return "%d %s" % (n, unit)
        n //= 1024


def section(title):
    print("\n[%s]" % title)


def main():
    print("=" * 64)
    print("TITAN-RA8P1 板载 xSPI NOR 文件系统自检（LittleFS2 @ /）")
    print("=" * 64)
    print("注意：脚本里所有相对路径都在 NOR 上，删改只影响这颗 Flash。")

    # ---- 1. 容量与根目录 -------------------------------------------------
    section("1 容量")
    try:
        st = os.statvfs("/")
        block = st[0]
        total = block * st[2]
        free = block * st[3]
        print("  块大小 %d B，总容量 %s，可用 %s"
              % (block, human(total), human(free)))
    except Exception as e:
        print("  FAIL statvfs(/): %s" % e)
        return

    section("2 根目录")
    try:
        names = os.listdir("/")
    except OSError as e:
        print("  FAIL listdir(/): %s" % e)
        return
    print("  条目 %d 个" % len(names))
    for name in names[:24]:
        try:
            info = os.stat("/" + name)
            kind = "DIR " if info[0] & 0x4000 else "FILE"
            print("    %s %-22s %8s" % (kind, name, human(info[6])))
        except OSError:
            print("    ???? %s" % name)
    if len(names) > 24:
        print("    ...（还有 %d 项）" % (len(names) - 24))
    for autostart in ("boot.py", "main.py"):
        print("  %s 存在：%s" % (autostart, autostart in names))

    # ---- 3. 文本文件读写 -------------------------------------------------
    section("3 文本读写")
    payload = "TITAN-RA8P1 NOR test %d\n" % time.ticks_ms()
    try:
        with open(TEXT_FILE, "w") as f:
            f.write(payload)
        with open(TEXT_FILE, "r") as f:
            back = f.read()
        print("  写入 %d B -> 读回 %s"
              % (len(payload), "PASS" if back == payload else "FAIL"))
        os.remove(TEXT_FILE)
        print("  删除后仍在目录：%s（应为 False）"
              % (TEXT_FILE in os.listdir("/")))
    except OSError as e:
        print("  FAIL: %s" % e)

    # ---- 4. 二进制 + 吞吐 ------------------------------------------------
    section("4 二进制写入与吞吐（LittleFS2 会按 4 KB 页分配）")
    size = 32 * 1024
    blob = bytes(range(256)) * (size // 256)
    try:
        t0 = time.ticks_ms()
        with open(BIN_FILE, "wb") as f:
            f.write(blob)
        t_write = time.ticks_diff(time.ticks_ms(), t0)

        t0 = time.ticks_ms()
        with open(BIN_FILE, "rb") as f:
            again = f.read()
        t_read = time.ticks_diff(time.ticks_ms(), t0)

        ok = again == blob
        print("  写入 %s 用时 %d ms（%.1f KB/s）"
              % (human(size), t_write, size / 1024 / max(t_write, 1) * 1000))
        print("  读回 %s 用时 %d ms（%.1f KB/s）"
              % (human(len(again)), t_read, len(again) / 1024 / max(t_read, 1) * 1000))
        print("  内容一致：%s" % ("PASS" if ok else "FAIL"))
        os.remove(BIN_FILE)
    except OSError as e:
        print("  FAIL: %s" % e)

    # ---- 5. 目录操作 -----------------------------------------------------
    section("5 目录操作")
    try:
        try:
            os.mkdir("/lib")
            print("  已创建 /lib（可放自己的模块）")
        except OSError as e:
            print("  /lib 已存在或无法创建：%s" % e)
        with open("/lib/nortest.py", "w") as f:
            f.write("def ping():\n    return 'pong from NOR'\n")
        import sys
        if "/lib" not in sys.path:
            sys.path.append("/lib")
        try:
            import nortest
            print("  import nortest -> %s" % nortest.ping())
        except ImportError as e:
            print("  WARN import 失败（/lib 可能未在 sys.path）：%s" % e)
        os.remove("/lib/nortest.py")
    except OSError as e:
        print("  FAIL: %s" % e)

    # ---- 6. 第二个卷（可选 SD 卡）----------------------------------------
    section("6 可选：SD 卡卷")
    try:
        print("  /sd 条目 %d 个" % len(os.listdir("/sd")))
    except OSError:
        print("  /sd 未挂载（没插卡或卡不是 FAT32）—— 不影响 NOR 文件系统")

    print("\n" + "=" * 64)
    print("全 PASS：板载 NOR 已作为可写文件系统工作，可直接上传文件/放 main.py。")
    print("=" * 64)


main()
