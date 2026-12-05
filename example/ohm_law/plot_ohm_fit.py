#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取 INA219 网页保存的 CSV，做过原点拟合 U = R·I，并弹窗绘图。

使用方法：
    python plot_ohm_fit.py

弹窗选择一个或多个 CSV。
也可通过命令行直接传入：
    python plot_ohm_fit.py data1.csv data2.csv

CSV 格式：
    index,bus_V,current_A,power_W
    1,0.1234,0.001234,0.000152
    ...

依赖：
    pip install matplotlib
"""

import csv
import math
import os
import sys
import tkinter as tk
from tkinter import filedialog

import matplotlib

# 使用 Tk 后端，plt.show() 会弹出独立窗口。
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt


def read_csv(path):
    """读取 CSV，返回电流单位 A 的 (u, i) 列表。"""
    points = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("CSV 没有表头")

        # 兼容网页导出的标准表头。
        required_u = None
        required_i = None
        for name in reader.fieldnames:
            key = name.strip().lower()
            if key in ("bus_v", "u", "voltage", "voltage_v"):
                required_u = name
            if key in ("current_a", "i", "current", "current_ma"):
                required_i = name

        if required_u is None or required_i is None:
            raise ValueError(
                "CSV 缺少电压/电流列。需要 bus_V 和 current_a，"
                "也兼容 U、I、voltage、current 等列名。"
            )

        for line_no, row in enumerate(reader, start=2):
            try:
                u = float(row[required_u])
                i_raw = float(row[required_i])
            except (TypeError, ValueError):
                print(f"跳过第 {line_no} 行：不是有效数字")
                continue

            # 如果电流列名暗示 mA，则转换成 A。
            if required_i.strip().lower() in ("current_ma", "ma"):
                i_raw /= 1000.0

            # 网页已把小于 0.05 mA 的电流置 0，拟合时排除零点。
            if not (math.isfinite(u) and math.isfinite(i_raw)):
                continue
            if i_raw <= 0.00005 or u < 0:
                continue
            points.append((u, i_raw))

    if len(points) < 2:
        raise ValueError(f"{os.path.basename(path)} 有效数据点不足 2 个")
    return points


def fit_through_origin(points):
    """
    过原点最小二乘：U = R * I
    R = Σ(UI) / Σ(I²)
    R² = 1 - Σ(U-RI)² / Σ(U-mean(U))²
    """
    s_ui = sum(u * i for u, i in points)
    s_ii = sum(i * i for _, i in points)
    if s_ii <= 0:
        raise ValueError("电流平方和为零，无法拟合")

    resistance = s_ui / s_ii
    mean_u = sum(u for u, _ in points) / len(points)

    sse = sum((u - resistance * i) ** 2 for u, i in points)
    sst = sum((u - mean_u) ** 2 for u, _ in points)
    r_squared = 1.0 - sse / sst if sst > 0 else 1.0
    rmse = math.sqrt(sse / len(points))
    return resistance, r_squared, rmse


def choose_files():
    """弹出文件选择窗口，可一次选择多个 CSV。"""
    root = tk.Tk()
    root.withdraw()
    files = filedialog.askopenfilenames(
        title="选择 INA219 CSV 数据文件",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
    )
    root.destroy()
    return list(files)


def plot_files(paths):
    """读取所有 CSV，拟合并弹窗显示。"""
    plt.figure(figsize=(9, 6))
    ax = plt.gca()
    colors = plt.cm.tab10.colors

    for idx, path in enumerate(paths):
        points = read_csv(path)
        resistance, r_squared, rmse = fit_through_origin(points)

        us = [u for u, _ in points]
        current_ma = [i * 1000.0 for _, i in points]
        name = os.path.basename(path)
        color = colors[idx % len(colors)]

        ax.scatter(
            current_ma,
            us,
            s=42,
            color=color,
            edgecolors="white",
            linewidths=0.6,
            alpha=0.9,
            label=f"{name} data ({len(points)} pts)",
        )

        # 拟合直线从原点画到数据范围之外一点。
        x_max = max(current_ma) * 1.08
        x_line = [0.0, x_max]
        y_line = [0.0, resistance * x_max / 1000.0]
        ax.plot(
            x_line,
            y_line,
            color=color,
            linewidth=2,
        )

        # 只在拟合直线旁边标注阻值，不显示图例。
        annotate_x = x_max * 0.8
        annotate_y = resistance * annotate_x / 1000.0
        ax.annotate(
            f"R = {resistance:.2f}$\,\Omega$",
            xy=(annotate_x, annotate_y),
            xytext=(12, -12), # offset
            textcoords="offset points",
            color=color,
            fontsize=11,
            fontweight="bold",
            bbox=dict(
                boxstyle="round,pad=0.25",
                facecolor="white",
                edgecolor=color,
                alpha=0.9,
            ),
        )

        print(
            f"{name}: n={len(points)}, "
            f"R={resistance:.4f} ohm, R2={r_squared:.6f}, "
            f"RMSE={rmse * 1000:.4f} mV"
        )

    ax.set_title("Ohm's Law Verification: U = R * I", fontsize=15)
    ax.set_xlabel("Current I (mA)", fontsize=12)
    ax.set_ylabel("Voltage U (V)", fontsize=12)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.margins(x=0.03, y=0.08)

    plt.tight_layout()
    plt.show()


def main():
    paths = sys.argv[1:] if len(sys.argv) > 1 else choose_files()
    if not paths:
        print("未选择 CSV 文件。")
        return

    valid_paths = []
    for path in paths:
        if not os.path.isfile(path):
            print(f"文件不存在：{path}")
            continue
        try:
            # 先检查数据是否有效。
            read_csv(path)
            valid_paths.append(path)
        except Exception as exc:
            print(f"无法读取 {path}：{exc}")

    if not valid_paths:
        print("没有可绘制的有效 CSV 数据。")
        input("按回车键退出...")
        return

    plot_files(valid_paths)


if __name__ == "__main__":
    main()
