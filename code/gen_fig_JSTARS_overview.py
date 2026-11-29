# -*- coding: utf-8 -*-
r"""
gen_fig_JSTARS_overview.py —— 稿① JSTARS 双栏单栏宽版「建模总览」图

与 03_structcrack/gen_fig_overview.py 的分工
-------------------------------------------
  旧脚本 → figures/fig_overview_model.pdf   49 页单栏骨架用，画布 4.85x6.15 in
  本脚本 → figures/fig_jstars_overview.pdf  JSTARS 双栏压缩版用，画布 3.455x4.25 in

  两版并存，互不覆盖（49 页骨架仍是真源，压缩版不得反向污染骨架的图）。

★ 双栏出图通用解法（项目红线 §5 / §6.2）
----------------------------------------
按**目标显示宽度**出图，使 tex 里的缩放系数 ≈ 1.0，
则图内 fontsize 即最终印出字号。
旧脚本 4.85 in 的画布塞进 JSTARS 单栏 3.455 in ⇒ 缩放 0.71
⇒ 6.8 pt 印成 4.8 pt，低于 IEEE 的 8 pt 下限。

★ 本图额外的改动：图内长句全部移出
------------------------------------
旧脚本在两幅面板下方各挂两行灰色小注（6.8 pt）。在 3.455 in 宽、
且字号必须 >=8 pt 的约束下，这些长句会撑爆画布（红线 §5：
图注单行长文本撑爆 bbox_inches）。故一律移入 caption，
图内只留不超过 13 个字符的短标签。

★ 口径红线（沿用旧脚本，逐条不改）
----------------------------------
1) 本图是 schematic：不画实测曲线、不标实测刻度、不产生新数字。
2) panel (a) 的 L0/L1/L2 分段是**定义示意**（Definition 1 的三分类），
   不是某个格的实测分层；实测 $L_2^{\rm feas}=1.0000$ 另在 caption 标注。
3) panel (b) 的覆盖曲线是定性示意（logistic，无刻度），
   不得被当成 harness 曲线（harness 曲线非单调）。
4) 三个候选站位 (i)(ii)(iii) 在图内只留符号与极短标签，
   完整解释放在 caption。
"""
from __future__ import annotations

import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)


HERE = os.path.dirname(os.path.abspath(__file__))
OUT_TEX = os.path.join(HERE, "..", "figures")
OUT_PKG = _D("figures")
os.makedirs(OUT_TEX, exist_ok=True)
os.makedirs(OUT_PKG, exist_ok=True)

# ===========================================================================
# CONSTANTS —— 与 gen_fig_overview.py 逐字一致，一个数字都不改
#   （项目红线 §2：脚本不产生新数字、不外推；出处见旧脚本的注释）
# ===========================================================================
Z_T        = 15.0    # 目标高度：§1 的 15 m 路灯例
H_CIEL     = 8.0     # 限高：Theorem 1 / A4(i)
Z_UGV      = 0.6     # UGV 相机高
TH_PITCH   = 7.0     # UGV 相机 pitch：Corollary 4
TH_HALF    = 30.0    # FOV/2：Corollary 4
TH_MAX     = TH_PITCH + TH_HALF          # 37°
D_ACH_MAX  = 9.08    # 场景最大 standoff：Eq (eq:ugv) 边界段
Z_UGV_MAX  = 7.44    # UGV 救援上限：A3
BETA_LO    = 0.50    # β 下界：A5 / Prop. 3
BETA_HI    = 0.75    # β 上界（开区间）：A5 / Prop. 3
HUSTAR_LO  = Z_T / BETA_HI    # 20.0 m
HUSTAR_HI  = Z_T / BETA_LO    # 30.0 m
DEAD_HALF  = 2.0     # 死区半宽：A2
H_ADM      = 6.0     # 一个限高下的可达站位示例

BLUE, RED, GREY = "#1f77b4", "#d62728", "#7f7f7f"
ORANGE, PURPLE, GOLD, GREEN = "#ff7f0e", "#9467bd", "#e6b800", "#2ca02c"

# ---- 画布与字号（JSTARS 单栏 3.455 in 直出 ⇒ 缩放系数 1.0）----
FIG_W, FIG_H = 3.455, 4.25
FS   = 8.5   # 图内主字号 == 印出字号
FS_S = 8.0   # 图内次要字号（下限 8 pt，IEEE 要求）

plt.rcParams.update({
    "font.size": FS, "axes.grid": False,
    "figure.dpi": 150, "savefig.dpi": 300, "axes.axisbelow": True,
    "mathtext.fontset": "dejavusans",
})


def _tri(ax, x, y, color, size=0.42, lw=1.2):
    ax.add_patch(Polygon(
        [(x, y + size), (x - size * 0.72, y - size * 0.55),
         (x + size * 0.72, y - size * 0.55)],
        closed=True, facecolor="white", edgecolor=color, lw=lw, zorder=6))


def _cross(ax, x, y, color, s=0.45):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=1.8, zorder=6)
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=1.8, zorder=6)


def _lab(ax, x, y, s, color, fs=FS_S, **kw):
    ax.text(x, y, s, color=color, zorder=7, va="center", fontsize=fs, **kw)


# ===========================================================================
# panel (a) —— 高度层视图：哪一层的高度上还有可用的站位
# ===========================================================================
def panel_a(ax):
    # x 范围由旧脚本的 (-1.2, 12.4) 收窄到 (-1.0, 11.2)：
    # 右侧 1.2 个单位是纯空白，收窄后每数据单位拿到更多英寸，竖条才够粗。
    XL, XR = -1.0, 11.2
    ax.set_xlim(XL, XR)
    ax.set_ylim(-1.6, 32.5)
    ax.set_xticks([0, 3, 6, 9])
    ax.set_xticklabels(["0", "3", "6", "9"], fontsize=FS_S)
    ax.set_yticks([0, 8, 15, 20, 25, 30])
    ax.set_yticklabels(["0", "8", "15", "20", "25", "30"], fontsize=FS_S)
    ax.set_ylabel("height (m)", fontsize=FS)
    ax.set_xlabel("standoff $d$ (m)", fontsize=FS)

    # --- 地面 ---
    ax.axhline(0.0, color="k", lw=1.0)
    ax.fill_between([XL, XR], -1.6, 0.0, color="#e8e8e8", zorder=0)

    # --- UGV 上视锥（pitch 7° ± 30° ⇒ 上边界 37°） ---
    tan37 = np.tan(np.deg2rad(TH_MAX))
    tan23 = np.tan(np.deg2rad(TH_HALF - TH_PITCH))
    x_hi = 10.2
    z_hi = Z_UGV + x_hi * tan37
    x_gnd = Z_UGV / tan23
    ax.add_patch(Polygon(
        [(0.0, Z_UGV), (x_gnd, 0.0), (x_hi, 0.0), (x_hi, z_hi)],
        closed=True, facecolor=BLUE, alpha=0.13, edgecolor="none", zorder=1))
    ax.plot([0.0, x_hi], [Z_UGV, z_hi], color=BLUE, lw=1.3, zorder=3)
    _lab(ax, 0.2, 1.5, r"UGV cone, $37^\circ$", BLUE, ha="left")

    # --- UGV 救援上限 7.44 m（scene-scale bound, A3） ---
    ax.axhline(Z_UGV_MAX, color=BLUE, lw=0.9, ls=":", alpha=0.9, zorder=3)
    _lab(ax, 0.2, 5.5, r"$7.44$ m (A3)", BLUE, ha="left")

    # --- 目标竖条 + L0/L1/L2 定义示意（加宽到 0.9，小画布下才看得见） ---
    x0, x1 = D_ACH_MAX - 0.45, D_ACH_MAX + 0.45
    for za, zb, col in ((0.0, 2.5, BLUE), (2.5, Z_UGV_MAX, ORANGE),
                        (Z_UGV_MAX, Z_T, RED)):
        ax.add_patch(Rectangle((x0, za), x1 - x0, zb - za,
                               facecolor=col, alpha=0.9, edgecolor="k",
                               lw=0.55, zorder=5))
    for zc, lab, col in ((1.25, r"$L_0$", BLUE), (5.0, r"$L_1$", ORANGE),
                         (11.2, r"$L_2$", RED)):
        _lab(ax, 9.75, zc, lab, col, ha="left", fs=FS)
    ax.text(D_ACH_MAX, Z_T + 1.6, r"$z_t=15$ m", fontsize=FS_S,
            ha="center", color="k", zorder=7)

    # --- 限高 ---
    ax.axhline(H_CIEL, color=RED, lw=1.4, ls="--", zorder=4)
    ax.fill_between([XL, XR], H_CIEL, 32.5, color=GREY, alpha=0.13, zorder=1)
    _lab(ax, 0.2, 9.0, r"ceiling $8$ m", RED, ha="left")

    # --- 死区带 h_2 ≈ z_t ---
    ax.axhspan(Z_T - DEAD_HALF, Z_T + DEAD_HALF, facecolor=GOLD, alpha=0.35,
               zorder=2)

    # --- 临界站位带 h_u* = z_t/β ---
    ax.axhspan(HUSTAR_LO, HUSTAR_HI, facecolor=PURPLE, alpha=0.28, zorder=2)
    _lab(ax, 11.1, 27.6, r"$h_u^\star\in[20,30]$ m", PURPLE, ha="right")

    # --- 三个候选站位：图内只留符号 + 极短标签，完整解释在 caption ---
    _tri(ax, 5.8, H_ADM, GREEN)
    _lab(ax, 5.1, H_ADM, "(i) ok", GREEN, ha="right")
    _cross(ax, 5.8, Z_T, "#8a6d00")
    _lab(ax, 5.1, Z_T, "(ii) dead", "#8a6d00", ha="right")
    _cross(ax, 5.8, 23.0, PURPLE)
    _lab(ax, 5.1, 23.0, "(iii) gone", PURPLE, ha="right")

    # --- 顶部图例（短，图内放得下） ---
    ax.text(0.0, 1.04, r"$L_0$ both $\cdot$ $L_1$ one $\cdot$ $L_2$ neither",
            transform=ax.transAxes, fontsize=FS_S, color="k", ha="left")
    ax.text(1.0, 1.04, "(a)", transform=ax.transAxes, fontsize=FS_S,
            color=GREY, ha="right", style="italic")


# ===========================================================================
# panel (b) —— 可行性门与 Δ：Route A vs Route B（定性示意，纵轴 0/1 无刻度）
# ===========================================================================
def panel_b(ax):
    ax.set_xlim(0, 32)
    ax.set_ylim(-0.06, 1.16)
    ax.set_xlabel("UAV station height $h_u$ (m)", fontsize=FS)
    ax.set_ylabel(r"coverage  $C=1-L_2$", fontsize=FS)
    ax.set_xticks([0, 8, 16, 24, 32])
    ax.set_xticklabels(["0", "8", "16", "24", "32"], fontsize=FS_S)
    ax.set_yticks([0.0, 1.0])
    ax.set_yticklabels(["0", "1"], fontsize=FS_S)

    hh = np.linspace(0, 32, 600)
    CC = 1.0 / (1.0 + np.exp(-(hh - 23.0) / 2.0))

    ax.axvspan(H_CIEL, 32, facecolor=GREY, alpha=0.13, zorder=0)
    ax.axvline(H_CIEL, color=RED, lw=1.4, ls="--", zorder=3)
    _lab(ax, 8.9, 1.06, r"ceiling $8$ m", RED, ha="left")
    _lab(ax, 31.3, 0.68, "removed by\nthe gate", GREY, ha="right",
         style="italic")

    ax.axvspan(HUSTAR_LO, HUSTAR_HI, facecolor=PURPLE, alpha=0.25, zorder=1)
    _lab(ax, 25.0, 0.24, r"$h_u^\star\in[20,30]$ m", PURPLE, ha="center")

    ax.plot(hh, CC, color=BLUE, lw=1.5, zorder=4)

    h_a = 30.0
    c_a = 1.0 / (1.0 + np.exp(-(h_a - 23.0) / 2.0))
    c_b = 1.0 / (1.0 + np.exp(-(H_CIEL - 23.0) / 2.0))
    ax.plot([h_a], [c_a], marker="o", ms=5.0, mfc="white", mec=RED, mew=1.3,
            zorder=6)
    ax.plot([H_CIEL], [c_b], marker="o", ms=5.0, mfc=RED, mec=RED, zorder=6)
    _lab(ax, 29.0, c_a + 0.10, "Route A", RED, ha="right")
    _lab(ax, 9.0, c_b + 0.15, "Route B", RED, ha="left")

    ax.annotate("", xy=(H_CIEL, c_a), xytext=(H_CIEL, c_b),
                arrowprops=dict(arrowstyle="<->", color="k", lw=1.1))
    _lab(ax, 7.4, 0.5 * (c_a + c_b), r"$\Delta\geq0$", "k", ha="right")

    ax.text(1.0, 1.04, "(b)", transform=ax.transAxes, fontsize=FS_S,
            color=GREY, ha="right", style="italic")


def main():
    fig, axes = plt.subplots(2, 1, figsize=(FIG_W, FIG_H))
    fig.subplots_adjust(left=0.165, right=0.955, top=0.905, bottom=0.095,
                        hspace=0.62)
    panel_a(axes[0])
    panel_b(axes[1])
    name = "fig_jstars_overview"
    for d in (OUT_TEX, OUT_PKG):
        fig.savefig(os.path.join(d, name + ".pdf"))
        fig.savefig(os.path.join(d, name + ".png"), dpi=170)
    plt.close(fig)
    print("[JSTARS-overview] wrote %s.pdf / .png  (%.2f x %.2f in)"
          % (name, FIG_W, FIG_H))

    # ---- 常量自检（与旧脚本同款，FAIL 即 exit(1)）----
    chk = [
        ("A3 几何: 0.6+9.08*tan37 = 7.44",
         abs((D_ACH_MAX * np.tan(np.deg2rad(TH_MAX)) + Z_UGV)
             - Z_UGV_MAX) < 5e-3),
        ("hustar_lo = 20.0", abs(HUSTAR_LO - 20.0) < 1e-9),
        ("hustar_hi = 30.0", abs(HUSTAR_HI - 30.0) < 1e-9),
        ("图内字号下限 >= 8 pt", min(FS, FS_S) >= 8.0),
    ]
    for k, ok in chk:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", k))
    if not all(ok for _, ok in chk):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
