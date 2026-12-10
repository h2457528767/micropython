# 07_sdcard.py - TITAN-RA8P1 microSD 卡 / FAT 文件系统自检
#
# 用法：Thonny 打开本文件，按 F5。卡要在板上（CN1 插槽），并在电脑上格式化成
#       FAT32 / exFAT 不需要（固件只支持 FAT）——建议 FAT32。
#
# 说明：
#   * 固件把板载 microSD 卡挂在 "/sd"（根目录 "/" 是板载 xSPI NOR 的
#     LittleFS2，见 08_ospiflash.py），所以本脚本所有路径都带 "/sd" 前缀；
#   * 卡是 FAT 卷，固件不会自动格式化（避免误删数据）；没插卡或不是 FAT32 时
#     "/sd" 不出现，根目录照常可用；
#   * 本脚本只写一个临时文件 /sd/_sd_test.txt 并删掉，不动其他文件。

import os
import time

MOUNT = "/sd"
TEST_FILE = MOUNT + "/_sd_test.txt"
DETAIL = 40  # 最多打印多少条目录项


def human(n):
    # 把字节数换成易读形式
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%d %s" % (n, unit)
        n //= 1024


def main():
    print("=" * 62)
    print("TITAN-RA8P1 microSD 卡自检（SDHIMMC0 -> FAT at /sd）")
    print("=" * 62)

    # ---- 1. 文件系统是否挂载 ---------------------------------------------
    print("\n[1] 卡根目录 %s" % MOUNT)
    try:
        names = os.listdir(MOUNT)
    except OSError as e:
        print("  FAIL 读 %s 失败：%s" % (MOUNT, e))
        print("  检查：卡是否插好；是否 FAT32 格式化（exFAT/NTFS 不支持）")
        print("  注意：没插卡时这是正常现象，根目录 / 仍是板载 NOR，可以正常用。")
        return

    print("  条目 %d 个：" % len(names))
    for name in names[:DETAIL]:
        try:
            st = os.stat(MOUNT + "/" + name)
            kind = "DIR " if st[0] & 0x4000 else "FILE"
            print("    %s %-24s %8s" % (kind, name, human(st[6])))
        except OSError:
            print("    ???? %s" % name)
    if len(names) > DETAIL:
        print("    ...（还有 %d 项未显示）" % (len(names) - DETAIL))

    # ---- 2. 容量 ---------------------------------------------------------
    print("\n[2] 容量")
    try:
        st = os.statvfs(MOUNT)
        total = st[0] * st[2]
        free = st[0] * st[3]
        print("  簇大小 %d B，共 %s，可用 %s"
              % (st[0], human(total), human(free)))
    except Exception as e:
        print("  WARN statvfs 不可用：%s" % e)

    # ---- 3. 写 / 读 / 目录项 / 删除 --------------------------------------
    print("\n[3] 文件读写")
    payload = "TITAN-RA8P1 SD test %d\n" % time.ticks_ms()
    try:
        with open(TEST_FILE, "w") as f:
            f.write(payload)
        written = True
    except OSError as e:
        print("  FAIL 写入失败：%s" % e)
        return

    if written:
        try:
            with open(TEST_FILE, "r") as f:
                back = f.read()
            ok = (back == payload)
            print("  写入 %d B，读回 %d B -> %s"
                  % (len(payload), len(back), "PASS 内容一致" if ok else "FAIL 内容不一致"))
        except OSError as e:
            print("  FAIL 读回失败：%s" % e)

        print("  目录项出现：%s" % ("_sd_test.txt" in os.listdir(MOUNT)))

        try:
            os.remove(TEST_FILE)
            print("  删除后仍在目录里：%s（应为 False）"
                  % ("_sd_test.txt" in os.listdir(MOUNT)))
        except OSError as e:
            print("  FAIL 删除失败：%s" % e)

    # ---- 4. 二进制写入（模拟 Thonny 上传）--------------------------------
    print("\n[4] 二进制写入")
    blob = bytes(range(64))
    try:
        with open(MOUNT + "/_sd_blob.bin", "wb") as f:
            f.write(blob)
        with open(MOUNT + "/_sd_blob.bin", "rb") as f:
            again = f.read()
        print("  64 字节二进制：%s" % ("PASS 一致" if again == blob else "FAIL 不一致"))
        os.remove(MOUNT + "/_sd_blob.bin")
    except OSError as e:
        print("  FAIL：%s" % e)

    # ---- 5. 说明 ---------------------------------------------------------
    print("\n" + "=" * 62)
    print("若 [1]-[4] 全 PASS：卡已可用，可以当第二个卷放数据（/sd/...）。")
    print("上电自动执行的 boot.py / main.py 只从根目录（板载 NOR）里找。")
    print("=" * 62)


main()
