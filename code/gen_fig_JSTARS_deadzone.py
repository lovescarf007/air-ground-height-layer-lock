# -*- coding: utf-8 -*-
"""
gen_fig_JSTARS_deadzone.py — 稿① JSTARS 双栏版「符号匹配死区与朝向锁」(C2)

原图 gen_fig_J3_deadzone.py 的画布是 10.6 x 4.0 in，bbox 紧裁后实际 8.57 x 3.28 in，
挂在双栏通栏（\\textwidth = 7.16 in）下缩放系数 0.836 ⇒ 图内 8.4 pt 字只印出 7.0 pt。

本脚本改用「按目标显示宽度直出」的通用解法：figsize = (7.16, 2.60)，
subplots_adjust 拉到接近 0 让 axes 吃满画布，savefig **不套 bbox_inches**，
⇒ 输出画布严格 = 7.16 in，缩放系数 ≈ 1.0，图内字号就等于印出字号。

三格并排，只改一件事：观察站相对目标顶的高度（h2 vs z_t）。
  (a) h2 > z_t  -> 俯视锥有效
  (b) h2 ≈ z_t  -> 两个朝向同时失效（height-layer coincident dead zone，半宽 Δh* ≈ 2 m, A2）
  (c) h2 < z_t  -> 仰视锥有效

红线遵守：
  - 全图 schematic（不画实测曲线），图内标 "schematic"；
  - 图内不引入新数字：半宽 ±2 m 取自骨架 A2 登记表（coincident dead zone,
    half-width Δh* ≈ 2 m）；z_t = 10 m 为示意取值，**不是实测值**；
  - 图内所有字号 >= 8.0 pt，缩放系数 ≈ 1.0 ⇒ 印出即 >= 8 pt（IEEE 下限）。
"""
import os
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import matplotlib as mpl
mpl.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "mathtext.fontset": "cm",
    "figure.dpi": 150,
    "savefig.dpi": 300,
})

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

# ---------- 画布：严格等于通栏显示宽度，使缩放系数 = 1.0 ----------
FIG_W, FIG_H = 7.16, 2.60

# ---------- 字号：全部 >= 8.0 pt ----------
FS_TITLE = 9.0    # (a)(b)(c) 标题
FS_STAT1 = 8.5    # first line of the status stack
FS_STAT2 = 9.5    # verdict word (effective / fail)
FS_STAT3 = 8.0    # third line
FS_NOTE  = 8.0    # 脚注、"schematic"、z_t
FS_SUB   = 8.0    # 次要说明
FS_AXIS  = 8.0    # 目标高度标注

# ---------- 配色 ----------
C_OK   = "#C0DD97"   # 目标可见段
C_BAD  = "#F09595"   # 目标不可见段
C_UP   = "#85B7EB"   # 仰视锥
C_DOWN = "#EF9F27"   # 俯视锥
C_DEAD = "#F7C1C1"   # 死区带
C_GREEN = "#3B6D11"
C_RED  = "#A32D2D"
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"

Z_T = 10.0      # 示意目标高度（非实测）
DH_STAR = 2.0   # A2 登记：死区半宽 Δh* ≈ 2 m


def _cone(ax, apex, half_deg, length, color, up, alpha=0.45):
    """手动画锥（三角形），避免自动纵横比下 Wedge 被拉扁成椭圆。"""
    x0, y0 = apex
    s = 1.0 if up else -1.0
    dx = length * math.cos(math.radians(90 - half_deg))
    dy = length * math.sin(math.radians(90 - half_deg)) * s
    ax.fill([x0, x0 + dx, x0 - dx], [y0, y0 + dy, y0 + dy],
            facecolor=color, edgecolor="none", alpha=alpha, zorder=2)


def _scene(ax, title):
    ax.set_xlim(-3.5, 3.5)
    ax.set_ylim(-2.05, 16.55)
    ax.axis("off")
    ax.plot([-3.5, 3.5], [0, 0], color="#5F5E5A", linewidth=1.2)
    ax.text(0, 15.4, title, ha="center", va="center", fontsize=FS_TITLE,
            color=AX_TXT)


def _bar(ax, top_seg=None):
    """目标竖条。top_seg=(y_lo, color) 时上段另着色。"""
    if top_seg is None:
        ax.add_patch(Rectangle((-0.32, 0), 0.64, Z_T, facecolor=C_OK,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))
    else:
        y_lo, col = top_seg
        y_lo = min(max(y_lo, 0.0), Z_T)
        if y_lo > 0:
            ax.add_patch(Rectangle((-0.32, 0), 0.64, y_lo, facecolor=C_OK,
                                   edgecolor=AX_TXT, linewidth=0.8, zorder=5))
        ax.add_patch(Rectangle((-0.32, y_lo), 0.64, Z_T - y_lo, facecolor=col,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))


def _platform(ax, xy, label):
    ax.plot([xy[0]], [xy[1]], marker="o", markersize=5.0,
            markerfacecolor="#F1EFE8", markeredgecolor=AX_TXT,
            markeredgewidth=0.9, zorder=6)
    ax.text(xy[0], xy[1] + 0.62, label, ha="center", va="bottom",
            fontsize=FS_SUB, color=AX_TXT)


def _zt(ax):
    ax.text(0.0, -1.20, r"$z_t=10$ m (schematic)", ha="center", va="center",
            fontsize=FS_AXIS, color=AX_TXT)


def _stack(ax, x, ha, l1, l2, l3, color):
    """三行状态说明，堆叠在空白带（ y = 6.4 / 5.2 / 3.7 ）。

    每行都必须短到装进「目标竖条一侧」的空白带：通栏面板宽只有 2.33 in，
    8.5 pt 一行也就约 17 个字符，长句一律进 caption。
    """
    ax.text(x, 6.4, l1, ha=ha, va="center", fontsize=FS_STAT1, color=color)
    ax.text(x, 5.2, l2, ha=ha, va="center", fontsize=FS_STAT2, color=color)
    ax.text(x, 3.7, l3, ha=ha, va="center", fontsize=FS_STAT3, color=AX_SUB)


def main():
    fig, axes = plt.subplots(1, 3, figsize=(FIG_W, FIG_H))
    for ax, ti in zip(axes, [r"(a) $h_2>z_t$", r"(b) $h_2\approx z_t$",
                             r"(c) $h_2<z_t$"]):
        _scene(ax, ti)
        _zt(ax)

    # -------- (a) h2 > z_t：俯视锥有效 --------
    axA = axes[0]
    axA.text(-3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center")
    _cone(axA, (1.55, 13.2), 30, 4.6, C_DOWN, up=False)
    _platform(axA, (1.55, 13.2), "station")
    _bar(axA)
    _stack(axA, -3.2, "left", "down-looking", "effective",
           "above the top", C_GREEN)

    # -------- (b) h2 ≈ z_t：两个朝向同时失效 --------
    axB = axes[1]
    axB.text(-3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center")
    axB.add_patch(Rectangle((-3.5, Z_T - DH_STAR), 7.0, 2 * DH_STAR,
                            facecolor=C_DEAD, edgecolor=C_RED,
                            linewidth=0.7, linestyle=(0, (4, 2)),
                            alpha=0.9, zorder=1))
    axB.text(-3.25, 11.25, r"dead zone ($\pm2$ m)", ha="left", va="center",
             fontsize=FS_NOTE, color=C_RED)
    _cone(axB, (1.55, Z_T), 30, 4.2, C_DOWN, up=False, alpha=0.35)
    _cone(axB, (1.55, Z_T), 30, 4.2, C_UP, up=True, alpha=0.30)
    _platform(axB, (1.55, Z_T), "station")
    _bar(axB, top_seg=(0.0, C_BAD))
    _stack(axB, -3.2, "left", "both cones", "fail",
           "at the top", C_RED)

    # -------- (c) h2 < z_t：仰视锥有效 --------
    axC = axes[2]
    axC.text(3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center", ha="right")
    _cone(axC, (-2.35, 6.2), 34, 6.4, C_UP, up=True)
    _platform(axC, (-2.35, 6.2), "station")
    _bar(axC)
    _stack(axC, 0.62, "left", "up-looking", "effective",
           "below the top", C_GREEN)

    # ★ axes 吃满画布：这样 savefig 不套 bbox_inches 时输出严格 = figsize
    fig.subplots_adjust(left=0.002, right=0.998, top=0.985, bottom=0.015,
                        wspace=0.03)

    pdf = os.path.join(OUT, "fig_jstars_deadzone.pdf")
    png = os.path.join(OUT, "fig_jstars_deadzone.png")
    # 不套 bbox_inches：套了会把 figsize 裁小，缩放系数就不再是 1.0
    fig.savefig(pdf)
    fig.savefig(png, dpi=170)
    plt.close(fig)

    import subprocess
    # ★ 只用纯 ASCII 断言画布尺寸：本机 pdfinfo 走 GBK 控制台，直接读会
    #   UnicodeDecodeError（这不是图的问题，是 Windows 编码，别被它带偏）。
    try:
        with open(pdf, "rb") as fh:
            raw = fh.read()
        i = raw.find(b"/MediaBox")
        box = raw[i:i + 80].split(b"]")[0].decode("ascii", "replace")
        print("[JSTARS-deadzone] MediaBox:", box.replace("/MediaBox", "").strip())
    except Exception as exc:                                  # noqa: BLE001
        print("[JSTARS-deadzone] MediaBox check skipped:", exc)
    print("[JSTARS-deadzone] ->", pdf)
    print("[JSTARS-deadzone] ->", png)


if __name__ == "__main__":
    main()
