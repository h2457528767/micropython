#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取气压—海拔 .dat 数据，做线性拟合 h = k·p + b，并弹窗绘图。

使用方法：
    python plot_pressure_fit.py
弹窗选择一个或多个 .dat 文件；也可命令行传入：
    python plot_pressure_fit.py data1.dat data2.dat

.dat 格式（两列，制表符/空格/逗号分隔，可含表头）：
    p	h
    1010.844	22
    1010.246	17.6
    ...

依赖：
    pip install matplotlib
"""

import math
import os
import sys
import tkinter as tk
from tkinter import filedialog

import matplotlib

matplotlib.use("TkAgg")
import matplotlib.pyplot as plt

G = 9.80665      # 重力加速度 m/s²
R_AIR = 287.05   # 干空气比气体常数 J/(kg·K)


# ---------------- 读取 .dat ----------------
def read_dat(path):
    """读取 .dat，返回 [(p_hPa, h_m), ...]。"""
    points = []
    with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
        for line_no, line in enumerate(f, start=1):
            s = line.strip().replace(",", " ").replace("\t", " ").replace(";", " ")
            if not s or s.startswith("#"):
                continue
            try:
                vals = [float(t) for t in s.split()]
            except ValueError:
                print(f"  跳过第 {line_no} 行（非数值）：{line.strip()}")
                continue
            if len(vals) < 2:
                continue
            p, h = vals[0], vals[1]
            if not (math.isfinite(p) and math.isfinite(h)):
                continue
            points.append((p, h))

    if len(points) < 2:
        raise ValueError(f"{os.path.basename(path)} 有效数据点不足 2 个")
    return points


# ---------------- 线性最小二乘 h = k·p + b ----------------
def fit_linear(points):
    """
    k = Σ(dp·dh) / Σ(dp²)
    b = h̄ - k·p̄
    返回 (k, b, R², RMSE, k 的标准误差)
    """
    n = len(points)
    p_bar = sum(p for p, _ in points) / n
    h_bar = sum(h for _, h in points) / n

    sxx = sum((p - p_bar) ** 2 for p, _ in points)
    sxy = sum((p - p_bar) * (h - h_bar) for p, h in points)
    if sxx <= 0:
        raise ValueError("气压数据全部相同，无法拟合")

    k = sxy / sxx
    b = h_bar - k * p_bar

    sse = sum((h - (k * p + b)) ** 2 for p, h in points)
    sst = sum((h - h_bar) ** 2 for _, h in points)
    r_squared = 1.0 - sse / sst if sst > 0 else 1.0
    rmse = math.sqrt(sse / n)
    se_k = math.sqrt(sse / (n - 2) / sxx) if n > 2 else float("nan")
    return k, b, r_squared, rmse, se_k


# ---------------- 弹窗选文件 ----------------
def choose_files():
    root = tk.Tk()
    root.withdraw()
    files = filedialog.askopenfilenames(
        title="选择海拔—气压 .dat 数据文件",
        filetypes=[("DAT files", "*.dat"),
                   ("Text files", "*.txt *.csv"),
                   ("All files", "*.*")],
    )
    root.destroy()
    return list(files)


# ---------------- 拟合并绘图 ----------------
def plot_files(paths):
    plt.figure(figsize=(9, 6))
    ax = plt.gca()
    colors = plt.cm.tab10.colors

    for idx, path in enumerate(paths):
        points = read_dat(path)
        k, b, r2, rmse, se_k = fit_linear(points)

        ps = [p for p, _ in points]
        hs = [h for _, h in points]
        name = os.path.basename(path)
        color = colors[idx % len(colors)]

        ax.scatter(ps, hs, s=46, color=color, edgecolors="white",
                   linewidths=0.6, alpha=0.9,
                   label=f"{name}")

        # 拟合直线，向两端各延伸 6%
        span = max(ps) - min(ps)
        x0, x1 = min(ps) - 0.06 * span, max(ps) + 0.06 * span
        ax.plot([x0, x1], [k * x0 + b, k * x1 + b],
                color=color, linewidth=2)

        # 在直线中部标注方程（锚点按序号错开，避开直线左端与彼此重叠）
        fracs = (0.7, 0.46, 0.70)            # 第一个值避开左端，其余保持原位
        frac = fracs[idx % len(fracs)]
        xa = min(ps) + frac * span
        ya = k * xa + b
        ax.annotate(
            f"h = {k:.3f}·p {b:+.2f}\nR$^2$ = {r2:.5f}",
            xy=(xa, ya),
            xytext=(10, 45 + 26 * (idx % 4)),
            textcoords="offset points",
            ha="center", va="bottom",
            color=color,
            fontsize=10,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                      edgecolor=color, alpha=0.9),
        )


        print(f"\n{name}")
        print(f"  数据点 n = {len(points)}")
        print(f"  拟合结果：h = {k:.4f}·p {b:+.4f}")
        print(f"  斜率 k = {k:.4f} ± {se_k:.4f} m/hPa")
        print(f"  截距 b = {b:.4f} m")
        print(f"  R² = {r2:.6f}   RMSE = {rmse:.4f} m")

        # 与标准大气理论值比较（15 ℃，海平面）
        k_theory = R_AIR * 288.15 / (G * 1013.25)   # m/hPa，正值表示 h 随 p 增大而减小
        print(f"  理论 |dh/dp| ≈ {k_theory:.3f} m/hPa（15 ℃ 标准大气）")
        print(f"  实测 |k| = {abs(k):.3f} m/hPa，"
              f"相对偏差 {abs(abs(k) - k_theory) / k_theory * 100:.1f}%")
        if k > 0:
            print("  ⚠ 斜率符号为正：气压随海拔升高而增大，"
                  "与物理规律相反，请检查 h 的正方向或数据配对顺序。")

    ax.set_title("Altitude - Pressure Relation", fontsize=15)
    ax.set_xlabel("Pressure p (hPa)", fontsize=12)
    ax.set_ylabel("Altitude h (m)", fontsize=12)
    ax.ticklabel_format(useOffset=False, style="plain")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.margins(x=0.05, y=0.12)
    ax.legend(loc="best", fontsize=9)

    plt.tight_layout()
    plt.show()


def main():
    paths = sys.argv[1:] if len(sys.argv) > 1 else choose_files()
    if not paths:
        print("未选择文件。")
        return

    valid = []
    for path in paths:
        if not os.path.isfile(path):
            print(f"文件不存在：{path}")
            continue
        try:
            read_dat(path)
            valid.append(path)
        except Exception as exc:
            print(f"无法读取 {path}：{exc}")

    if not valid:
        print("没有可绘制的有效数据。")
        input("按回车键退出...")
        return

    plot_files(valid)


if __name__ == "__main__":
    main()
