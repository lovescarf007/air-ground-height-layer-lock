#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""gen_fig_overview.py —— Fig.1 建模示意总览图（R3+R10 稿①「结构裂缝」）

定位
----
与既有出图脚本的分工：

  gen_figures.py     L1 几何级数据图（curve a/b/c/e + invariance_beta）
  gen_l3_figures.py  L3 图像级数据图（X1/X2 + l3_11/06/05/12）
  本脚本            **唯一的示意图**：Fig.1 建模总览（无任何实测曲线）

为什么需要它：此前 14 张图全是数据图，读者在没有几何直觉的情况下直接看
$L_2$ 曲线会误读为"传感器调参问题"。Fig.1 用一张高度层视图把
「目标高度层 / 平台可达层 / 限高 / 临界站位点」四者摆在一起。

★ 口径红线（本项目反复出现的"聚合层级/口径"事故，本图必须遵守）
------------------------------------------------------------------
1) 本图是 **schematic**：不画任何实测曲线、不标任何实测刻度。图中出现的
   每个数字都必须在正文中已出现且可回溯（见 CONSTANTS 的出处注释），
   本脚本**不产生新数字、不外推、不做拟合**。
2) panel (a) 的 L0/L1/L2 分段是**定义示意**（Definition 1 的三分类），
   不是某个格的实测分层 —— 图内与 caption 都必须写明；同一配置下的实测值
   $L_2^{\rm feas}=1.0000$（$z_t\ge10$ m / $8$ m 限高，Theorem 1）另行标注，
   两者不得混读。
3) panel (b) 的覆盖曲线是**定性示意**（logistic，无刻度），纵轴只标 0/1，
   不得被当成 harness 曲线（harness 曲线非单调，见审计「开放问题 F」）。
4) 标签一律英文（沿用既有脚本约定，规避 CJK 字体缺失）。

输出
----
  ../figures/fig_overview_model.pdf / .png      （\graphicspath 指向，供 tex 编译）
  ../results/figures/                        （随包交付）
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
# CONSTANTS —— 每个值都必须能在正文里找到出处（禁止凭印象填写）
# ===========================================================================
Z_T        = 15.0    # 目标高度：§1 的 15 m street lamp 例子
H_CIEL     = 8.0     # 限高：Theorem 1 / A4(i)（主网格 c_ceil 档位之一）
Z_UGV      = 0.6     # UGV 高度：§3.2 "degenerate envelope (z_ugv = 0.6 m)"
TH_PITCH   = 7.0     # UGV 相机 pitch：Corollary 4 / Eq (eq:ugv)
TH_HALF    = 30.0    # FOV/2 = 60°/2：Corollary 4
TH_MAX     = TH_PITCH + TH_HALF          # 37°，Corollary 4
D_ACH_MAX  = 9.08    # 场景最大 standoff：Eq (eq:ugv) 边界段
Z_UGV_MAX  = 7.44    # UGV 救援上限：A3（= D_ACH_MAX*tan37° + 0.6，scene-scale bound）
BETA_LO    = 0.50    # β 下界：A5 / Prop. 3
BETA_HI    = 0.75    # β 上界（开区间）：A5 / Prop. 3
HUSTAR_LO  = Z_T / BETA_HI    # 20.0 m
HUSTAR_HI  = Z_T / BETA_LO    # 30.0 m
DEAD_HALF  = 2.0     # 死区半宽 Δh* ≈ 2 m：A2
H_ADM      = 6.0     # 一个限高下的可达站位示例（仅用于说明，无实测含义）

BLUE, RED, GREY = "#1f77b4", "#d62728", "#7f7f7f"
ORANGE, PURPLE, GOLD, GREEN = "#ff7f0e", "#9467bd", "#e6b800", "#2ca02c"

plt.rcParams.update({
    "font.size": 8.5, "axes.grid": False,
    "figure.dpi": 150, "savefig.dpi": 300, "axes.axisbelow": True,
    "mathtext.fontset": "dejavusans",
})


def _tri(ax, x, y, color, size=0.42, lw=1.2):
    ax.add_patch(Polygon(
        [(x, y + size), (x - size * 0.72, y - size * 0.55), (x + size * 0.72, y - size * 0.55)],
        closed=True, facecolor="white", edgecolor=color, lw=lw, zorder=6))


def _cross(ax, x, y, color, s=0.45):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=1.8, zorder=6)
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=1.8, zorder=6)


def _lab(ax, x, y, s, color, **kw):
    kw.setdefault("fontsize", 7.2)
    ax.text(x, y, s, color=color, zorder=7, va="center", **kw)


# ===========================================================================
# panel (a) —— 高度层视图：哪一层的高度上还有可用的站位
# ===========================================================================
def panel_a(ax):
    ax.set_xlim(-1.2, 12.4)
    ax.set_ylim(-1.6, 32.5)
    ax.set_xticks([0, 3, 6, 9, 12])
    ax.set_xticklabels([])
    ax.set_ylabel("height (m)")
    ax.set_xlabel("horizontal standoff $d$ (m)   [schematic]", fontsize=8)

    # --- 地面 ---
    ax.axhline(0.0, color="k", lw=1.1)
    ax.fill_between([-1.2, 12.4], -1.6, 0.0, color="#e8e8e8", zorder=0)

    # --- UGV 上视锥（pitch 7° ± 30° ⇒ 上边界 37°） ---
    tan37 = np.tan(np.deg2rad(TH_MAX))
    tan23 = np.tan(np.deg2rad(TH_HALF - TH_PITCH))
    x_hi = 10.6
    z_hi = Z_UGV + x_hi * tan37
    x_gnd = Z_UGV / tan23
    ax.add_patch(Polygon(
        [(0.0, Z_UGV), (x_gnd, 0.0), (x_hi, 0.0), (x_hi, z_hi)],
        closed=True, facecolor=BLUE, alpha=0.13, edgecolor="none", zorder=1))
    ax.plot([0.0, x_hi], [Z_UGV, z_hi], color=BLUE, lw=1.4, zorder=3)
    _lab(ax, 0.15, 2.1, r"UGV cone: $\theta_{\max}=7^\circ+30^\circ=37^\circ$",
         BLUE, ha="left", fontsize=7.2)

    # --- UGV 救援上限 7.44 m（scene-scale bound） ---
    ax.axhline(Z_UGV_MAX, color=BLUE, lw=1.0, ls=":", alpha=0.9, zorder=3)
    _lab(ax, 0.15, 3.9, r"$z_t^{\max}\approx7.44$ m  (scene-scale, A3)",
         BLUE, ha="left", fontsize=7.2)

    # --- 目标竖条 + L0/L1/L2 定义示意 ---
    x0, x1 = D_ACH_MAX - 0.22, D_ACH_MAX + 0.22
    for za, zb, col in ((0.0, 2.5, BLUE), (2.5, Z_UGV_MAX, ORANGE), (Z_UGV_MAX, Z_T, RED)):
        ax.add_patch(Rectangle((x0, za), x1 - x0, zb - za,
                               facecolor=col, alpha=0.9, edgecolor="k", lw=0.6, zorder=5))
    for zc, lab, col in ((1.25, r"$L_0$", BLUE), (5.0, r"$L_1$", ORANGE),
                         (11.2, r"$L_2$", RED)):
        _lab(ax, 9.55, zc, lab, col, ha="left", fontsize=8)
    ax.annotate("", xy=(D_ACH_MAX, Z_T + 1.5), xytext=(D_ACH_MAX, Z_T + 0.15),
                arrowprops=dict(arrowstyle="->", color="k", lw=0.8))
    ax.text(D_ACH_MAX, Z_T + 1.9, r"bar target, $z_t=15$ m", fontsize=7.4,
            ha="center", color="k", zorder=7,
            bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.85))

    # --- 限高 ---
    ax.axhline(H_CIEL, color=RED, lw=1.4, ls="--", zorder=4)
    ax.fill_between([-1.2, 12.4], H_CIEL, 32.5, color=GREY, alpha=0.13, zorder=1)
    _lab(ax, 0.15, 8.9, r"ceiling $h_{\rm ciel}=8$ m", RED, ha="left", fontsize=7.4)

    # --- 死区带 h_2 ≈ z_t ---
    ax.axhspan(Z_T - DEAD_HALF, Z_T + DEAD_HALF, facecolor=GOLD, alpha=0.35, zorder=2)

    # --- 临界站位带 h_u* = z_t/β ---
    ax.axhspan(HUSTAR_LO, HUSTAR_HI, facecolor=PURPLE, alpha=0.28, zorder=2)
    _lab(ax, 12.2, 28.2,
         r"required station band" "\n" r"$h_u^*=z_t/\beta\in[20,30]$ m" "\n"
         r"($\beta\in[0.50,0.75)$, A5)", PURPLE, ha="right", fontsize=7.2)

    # --- 三个候选站位（详细解释在 caption，避免图内文字互相压） ---
    _tri(ax, 5.8, H_ADM, GREEN)
    _lab(ax, 5.2, H_ADM, r"(i) $h_2=6$ m: admissible", GREEN, ha="right", fontsize=7.0)
    _cross(ax, 5.8, Z_T, "#8a6d00")
    _lab(ax, 5.2, Z_T, r"(ii) $h_2\approx z_t$: dead zone", "#8a6d00", ha="right", fontsize=7.0)
    _cross(ax, 5.8, 23.0, PURPLE)
    _lab(ax, 5.2, 23.0, r"(iii) $h_u^*$: removed by ceiling", PURPLE, ha="right", fontsize=7.0)

    # --- 顶部说明 ---
    ax.text(0.0, 1.035,
            r"$L_0$ both $\cdot$ $L_1$ exactly one $\cdot$ $L_2$ neither",
            transform=ax.transAxes, fontsize=7.2, color="k", ha="left")
    ax.text(1.0, 1.035, "(a)  schematic", transform=ax.transAxes,
            fontsize=7.2, color=GREY, ha="right", style="italic")
    ax.text(0.0, -0.155,
            "Layering is the definition (Definition 1), not a measured cell; "
            "measured $L_2^{\\rm feas}=1.0000$"
            "\n" r"for $z_t\geq10$ m under this ceiling (Theorem 1).",
            transform=ax.transAxes, fontsize=6.8, color=GREY, ha="left", va="top")


# ===========================================================================
# panel (b) —— 可行性门与 Δ：Route A vs Route B（定性示意）
# ===========================================================================
def panel_b(ax):
    ax.set_xlim(0, 32)
    ax.set_ylim(-0.06, 1.16)
    ax.set_xlabel("UAV station height $h_u$ (m)   [schematic, no scale]")
    ax.set_ylabel(r"coverage  $C(h_u)=1-L_2$")
    ax.set_yticks([0.0, 1.0])
    ax.set_yticklabels(["0", "1"])

    hh = np.linspace(0, 32, 600)
    CC = 1.0 / (1.0 + np.exp(-(hh - 23.0) / 2.0))

    ax.axvspan(H_CIEL, 32, facecolor=GREY, alpha=0.13, zorder=0)
    ax.axvline(H_CIEL, color=RED, lw=1.4, ls="--", zorder=3)
    _lab(ax, H_CIEL + 0.6, 1.08, r"ceiling $h_{\rm ciel}=8$ m", RED, ha="left", fontsize=7.4)
    _lab(ax, 31.4, 0.42, "removed by\nthe gate", GREY, ha="right", fontsize=7.2,
         style="italic")

    ax.axvspan(HUSTAR_LO, HUSTAR_HI, facecolor=PURPLE, alpha=0.25, zorder=1)
    _lab(ax, 25.0, 0.26, r"$h_u^*=z_t/\beta\in[20,30]$ m", PURPLE, ha="center", fontsize=7.2)

    ax.plot(hh, CC, color=BLUE, lw=1.6, zorder=4)

    h_a = 30.0
    c_a = 1.0 / (1.0 + np.exp(-(h_a - 23.0) / 2.0))
    c_b = 1.0 / (1.0 + np.exp(-(H_CIEL - 23.0) / 2.0))
    ax.plot([h_a], [c_a], marker="o", ms=5.5, mfc="white", mec=RED, mew=1.4, zorder=6)
    ax.plot([H_CIEL], [c_b], marker="o", ms=5.5, mfc=RED, mec=RED, zorder=6)
    _lab(ax, h_a - 0.8, c_a + 0.08, r"Route A: $\max_{h_u\in H}C=C^{\rm A}_{\rm best}$",
         RED, ha="right", fontsize=7.2)
    _lab(ax, H_CIEL + 0.8, c_b + 0.13,
         r"Route B: $\max_{h_u\in H\cap F}C=C^{\rm B}_{\rm best}$", RED, ha="left", fontsize=7.2)

    ax.annotate("", xy=(H_CIEL, c_a), xytext=(H_CIEL, c_b),
                arrowprops=dict(arrowstyle="<->", color="k", lw=1.2))
    _lab(ax, H_CIEL - 0.7, 0.5 * (c_a + c_b),
         r"$\Delta=C^{\rm A}_{\rm best}-C^{\rm B}_{\rm best}\ \geq0$", "k",
         ha="right", fontsize=7.6)

    ax.text(1.0, 1.035, "(b)  schematic", transform=ax.transAxes,
            fontsize=7.2, color=GREY, ha="right", style="italic")
    ax.text(0.0, -0.20,
            "Qualitative profile only: the vertical axis carries no measured scale, "
            "and the shape is not"
            "\n" "the harness curve of Sec. 5.2 (which is non-monotone).",
            transform=ax.transAxes, fontsize=6.8, color=GREY, ha="left", va="top")


def main():
    fig, axes = plt.subplots(2, 1, figsize=(4.85, 6.15))
    fig.subplots_adjust(left=0.115, right=0.965, top=0.945, bottom=0.075, hspace=0.68)
    panel_a(axes[0])
    panel_b(axes[1])
    name = "fig_overview_model"
    for d in (OUT_TEX, OUT_PKG):
        fig.savefig(os.path.join(d, name + ".pdf"), bbox_inches="tight")
        fig.savefig(os.path.join(d, name + ".png"), bbox_inches="tight")
        print("out:", os.path.join(d, name + ".pdf"))
    plt.close(fig)

    chk = [
        ("z_ugv_max", abs((D_ACH_MAX * np.tan(np.deg2rad(TH_MAX)) + Z_UGV) - Z_UGV_MAX) < 5e-3),
        ("hustar_lo", abs(HUSTAR_LO - 20.0) < 1e-9),
        ("hustar_hi", abs(HUSTAR_HI - 30.0) < 1e-9),
    ]
    for k, ok in chk:
        print("check", k, "PASS" if ok else "FAIL")
    assert all(ok for _, ok in chk), "constant self-check failed"


if __name__ == "__main__":
    main()
