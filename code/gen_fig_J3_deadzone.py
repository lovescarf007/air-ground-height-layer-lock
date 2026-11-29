# -*- coding: utf-8 -*-
"""
J-3 · 符号匹配死区与朝向锁  ->  §4.2 (C2)

三格并排，只改一件事：观察站相对目标顶的高度（h2 vs z_t）。
  (a) h2 > z_t  -> 俯视锥有效
  (b) h2 ~ z_t  -> **两个朝向同时失效**（height-layer coincident dead zone，半宽 ~2 m, A2）
  (c) h2 < z_t  -> 仰视锥有效

要点（朝向锁）：判据是相对朝向的**符号**，不是孔径大小 ⇒ 把 FOV 开大救不回来
（正文：俯角 35-75 deg 扫过、FOV 45-90 deg，L2 仍 = 1.0；只有 120 deg UGV FOV 才降到 ~0.90）。

红线遵守：
  - 全图 schematic（不画实测曲线）；
  - 图内不引入新数字：±2 m / 37 deg / 7.44 m 均在正文有登记（A2 / A3 / A5）；z_t = 10 m 为示意取值；
  - X2（1440 场景）的实测值写进 caption，不进图面，避免与示意混淆。
"""
import os
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

Z_T = 10.0          # 示意用目标高度
DH_STAR = 2.0       # A2: dead-zone half-width

C_OK = "#C0DD97"
C_BAD = "#F09595"
C_UP = "#85B7EB"
C_DOWN = "#EF9F27"
C_DEAD = "#F7C1C1"
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"


def _cone(ax, apex, half_deg, length, color, up, alpha=0.45):
    """手动画锥（三角形），避免 auto aspect 下 Wedge 被拉成椭圆。"""
    ax0, ay0 = apex
    s = 1.0 if up else -1.0
    dx = length * math.cos(math.radians(90 - half_deg))
    dy = length * math.sin(math.radians(90 - half_deg)) * s
    ax.fill([ax0, ax0 + dx, ax0 - dx], [ay0, ay0 + dy, ay0 + dy],
            facecolor=color, edgecolor="none", alpha=alpha, zorder=2)


def _scene(ax, title):
    ax.set_xlim(-3.5, 3.5)
    ax.set_ylim(-1.9, 16.6)
    ax.axis("off")
    ax.plot([-3.5, 3.5], [0, 0], color="#5F5E5A", linewidth=1.4)
    ax.text(0, 15.6, title, ha="center", va="center", fontsize=11.5, color=AX_TXT)
    ax.text(0.0, -1.25, r"$z_t=10$ m (schematic)", ha="center", va="center",
            fontsize=8.6, color=AX_TXT)


def _bar(ax, top_seg=None):
    """目标竖条。top_seg=(y_lo, color) 时上段另着色。"""
    if top_seg is None:
        ax.add_patch(Rectangle((-0.28, 0), 0.56, Z_T, facecolor=C_OK,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))
    else:
        y_lo, col = top_seg
        y_lo = min(max(y_lo, 0.0), Z_T)
        if y_lo > 0:
            ax.add_patch(Rectangle((-0.28, 0), 0.56, y_lo, facecolor=C_OK,
                                   edgecolor=AX_TXT, linewidth=0.8, zorder=5))
        ax.add_patch(Rectangle((-0.28, y_lo), 0.56, Z_T - y_lo, facecolor=col,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))


def _platform(ax, xy, label):
    ax.plot([xy[0]], [xy[1]], marker="o", markersize=5.5,
            markerfacecolor="#F1EFE8", markeredgecolor=AX_TXT,
            markeredgewidth=0.9, zorder=6)
    ax.text(xy[0], xy[1] + 0.85, label, ha="center", va="bottom",
            fontsize=9.2, color=AX_TXT)


def main():
    fig, axes = plt.subplots(1, 3, figsize=(10.6, 4.0))
    for ax, ti in zip(axes, [r"(a) $h_2>z_t$", r"(b) $h_2\approx z_t$",
                             r"(c) $h_2<z_t$"]):
        _scene(ax, ti)

    # -------- (a) h2 > z_t：俯视有效 --------
    axA = axes[0]
    axA.text(-3.3, 14.4, "schematic", fontsize=8.4, color=AX_SUB, style="italic")
    _cone(axA, (1.55, 13.2), 30, 4.6, C_DOWN, up=False)
    _platform(axA, (1.55, 13.2), "observer")
    _bar(axA)
    axA.text(-3.2, 6.4, "down-looking", ha="left", fontsize=9.2, color="#3B6D11")
    axA.text(-3.2, 5.2, "effective", ha="left", fontsize=10.5, color="#3B6D11")
    axA.text(-3.2, 3.6, "cone above top", ha="left", fontsize=8.4, color=AX_SUB)

    # -------- (b) h2 ~ z_t：两朝向同时失效 --------
    axB = axes[1]
    axB.add_patch(Rectangle((-3.5, Z_T - DH_STAR), 7.0, 2 * DH_STAR,
                            facecolor=C_DEAD, edgecolor="#A32D2D",
                            linewidth=0.7, linestyle=(0, (4, 2)),
                            alpha=0.9, zorder=1))
    axB.text(0, Z_T + DH_STAR + 1.0, r"dead zone ($\pm2$ m, A2)",
             ha="center", fontsize=8.8, color="#A32D2D")
    _cone(axB, (1.55, Z_T), 30, 4.2, C_DOWN, up=False, alpha=0.35)
    _cone(axB, (1.55, Z_T), 30, 4.2, C_UP, up=True, alpha=0.30)
    _platform(axB, (1.55, Z_T), "observer")
    _bar(axB, top_seg=(0.0, C_BAD))
    axB.text(-3.2, 6.4, "both orientations", ha="left", fontsize=9.2, color="#A32D2D")
    axB.text(-3.2, 5.2, "fail", ha="left", fontsize=10.5, color="#A32D2D")
    axB.text(-3.2, 3.4, "at the top edge", ha="left", fontsize=8.4, color=AX_SUB)

    # -------- (c) h2 < z_t：仰视有效 --------
    axC = axes[2]
    axC.text(-3.3, 14.4, "schematic", fontsize=8.4, color=AX_SUB, style="italic")
    _cone(axC, (-2.35, 6.2), 34, 6.4, C_UP, up=True)
    _platform(axC, (-2.35, 6.2), "observer")
    _bar(axC)
    axC.text(1.55, 6.4, "up-looking", ha="left", fontsize=9.2, color="#3B6D11")
    axC.text(1.55, 5.2, "effective", ha="left", fontsize=10.5, color="#3B6D11")
    axC.text(1.55, 3.6, "cone below top", ha="left", fontsize=8.4, color=AX_SUB)

    fig.subplots_adjust(wspace=0.05)
    pdf = os.path.join(OUT, "fig_deadzone_orientation.pdf")
    png = os.path.join(OUT, "fig_deadzone_orientation.png")
    fig.savefig(pdf, bbox_inches="tight")
    fig.savefig(png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("[J-3] -> %s" % pdf)
    print("[J-3] -> %s" % png)


if __name__ == "__main__":
    main()
