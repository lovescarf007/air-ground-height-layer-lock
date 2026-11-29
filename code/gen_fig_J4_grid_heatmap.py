# -*- coding: utf-8 -*-
"""
J-4 · Δ / Δ̄ 空间热力图（2 行 × 3 列 = 6 个 6×5 面板）
=====================================================
落点   : §5.5（主网格结果）
数据源 : results/tab_x1_delta_full_grid.csv（90 格，脚本导出）
面板   : 行 = extremal Δ / non-extremal Δ̄；列 = sparse / medium / dense
轴     : y = c_ceil ∈ {0,4,6,8,12,20}，x = z_t ∈ {0.3,2,5,10,15}

红线落实（画错即失效，脚本内置自校验 EXIT≠0）
---------------------------------------------
1. Δ ≠ Δ̄ 不可互换：两个是不同的测量，分两行画，标题/色标各自独立标注。
2. 零值有**两种成因**，必须分开：
     · c_ceil = 0  → 结构零（UAV 无空域，两条 Route 的可行集退化相同），实线框；
     · c_ceil = 20 → 门控不生效（限高高于临界高度，Route A = Route B），虚线框。
   成因不同，若统一标成"结构零"会让读者误读为全是退化。
3. Δ̄ 有 15 个负值格（全在 c_ceil=0），必须用发散色标且 0 居中，不能当 0 画。
4. Δ 越大越坏（规划器高估量），不是"越大越好"。
"""

import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle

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
ROOT = os.path.dirname(HERE)
CSV = _D("tab_x1_delta_full_grid.csv")
OUT = os.path.join(ROOT, "figures", "fig_x1_grid_heatmap")

CEILS = [0.0, 4.0, 6.0, 8.0, 12.0, 20.0]
ZTS = [0.3, 2.0, 5.0, 10.0, 15.0]
DENS = ["sparse", "medium", "dense"]

# --------------------------------------------------------------------------- #
# 自校验锚点（正文定稿值 / 脚本导出值；任一不符即拒绝出图）
# --------------------------------------------------------------------------- #
REF = {
    "n_cells": 90,
    "grid_mean_delta": 0.419892,     # 正文 0.4199
    "grid_mean_dbar": 0.203585,      # 正文 0.2036
    "dbar_neg": 15,                  # 全在 c_ceil = 0
    "delta_zero": 18,                # 14 在 c0 + 4 在 c20
    "delta_zero_c0": 14,
    "delta_zero_c20": 4,
    "saturated": 21,                 # Δ = 1
    "ci_excludes_zero": 64,          # 正文 64/90
    "zt_mean_0p3": 0.0775,           # 正文 0.0775
    "zt_mean_15": 0.8208,            # 正文 0.8208
    "ceil_mean_4": 0.7760,           # 正文 0.776（达峰）
    "dbar_zt_mean_5": 0.3481,        # 正文 0.3481
    "dbar_zt_mean_15": 0.1795,       # 正文 0.1795
}

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-42s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


# --------------------------------------------------------------------------- #
# 读数据
# --------------------------------------------------------------------------- #
def load():
    with open(CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["D"] = float(r["Delta_geom_mean"])
        r["DB"] = float(r["DeltaBar_geom_mean"])
        r["zt"] = float(r["z_t_m"])
        r["c"] = float(r["ceiling"])
    return rows


def grid(rows, key):
    """返回 M[iy][ix]，iy = ceiling 索引，ix = z_t 索引。"""
    m = {}
    for r in rows:
        m[(r["density"], r["c"], r["zt"])] = r[key]
    out = {}
    for d in DENS:
        mat = [[m[(d, c, z)] for z in ZTS] for c in CEILS]
        out[d] = mat
    return out


def self_check(rows):
    print("=" * 74)
    print("J-4 自校验（数据源 = tab_x1_delta_full_grid.csv）")
    print("=" * 74)
    ck("格数 = 90", len(rows) == REF["n_cells"], "n=%d" % len(rows))

    md = sum(r["D"] for r in rows) / len(rows)
    mb = sum(r["DB"] for r in rows) / len(rows)
    ck("grid 均值 Δ = 0.419892", abs(md - REF["grid_mean_delta"]) < 5e-6, "%.6f" % md)
    ck("grid 均值 Δ̄ = 0.203585", abs(mb - REF["grid_mean_dbar"]) < 5e-6, "%.6f" % mb)

    neg = [r for r in rows if r["DB"] < 0]
    ck("Δ̄ 负格 = 15 且全在 c_ceil=0",
       len(neg) == REF["dbar_neg"] and all(r["c"] == 0.0 for r in neg),
       "n=%d" % len(neg))

    z = [r for r in rows if r["D"] == 0.0]
    n0 = len([r for r in z if r["c"] == 0.0])
    n20 = len([r for r in z if r["c"] == 20.0])
    ck("Δ 零格 = 18（14 @ c0 + 4 @ c20）",
       len(z) == REF["delta_zero"] and n0 == REF["delta_zero_c0"]
       and n20 == REF["delta_zero_c20"],
       "总=%d  c0=%d  c20=%d" % (len(z), n0, n20))

    ck("逐格 Δ ≠ Δ̄（不可互换）",
       all(r["D"] != r["DB"] for r in rows),
       "违例=%d" % len([r for r in rows if r["D"] == r["DB"]]))

    ck("saturated(Δ=1) = 21",
       len([r for r in rows if r["saturated"] == "1"]) == REF["saturated"])
    ck("CI 排除 0 = 64",
       len([r for r in rows if r["ci_excludes_zero"] == "1"]) == REF["ci_excludes_zero"])

    def bmean(pred, val):
        s = [r["D"] if val == "D" else r["DB"] for r in rows if pred(r)]
        return sum(s) / len(s)

    ck("Δ @ z_t=0.3 = 0.0775",
       abs(bmean(lambda r: r["zt"] == 0.3, "D") - REF["zt_mean_0p3"]) < 5e-5,
       "%.4f" % bmean(lambda r: r["zt"] == 0.3, "D"))
    ck("Δ @ z_t=15 = 0.8208",
       abs(bmean(lambda r: r["zt"] == 15.0, "D") - REF["zt_mean_15"]) < 5e-5,
       "%.4f" % bmean(lambda r: r["zt"] == 15.0, "D"))
    ck("Δ @ c_ceil=4 达峰 0.7760",
       abs(bmean(lambda r: r["c"] == 4.0, "D") - REF["ceil_mean_4"]) < 5e-5,
       "%.4f" % bmean(lambda r: r["c"] == 4.0, "D"))
    ck("Δ̄ @ z_t=5 = 0.3481",
       abs(bmean(lambda r: r["zt"] == 5.0, "DB") - REF["dbar_zt_mean_5"]) < 5e-5,
       "%.4f" % bmean(lambda r: r["zt"] == 5.0, "DB"))
    ck("Δ̄ @ z_t=15 = 0.1795",
       abs(bmean(lambda r: r["zt"] == 15.0, "DB") - REF["dbar_zt_mean_15"]) < 5e-5,
       "%.4f" % bmean(lambda r: r["zt"] == 15.0, "DB"))
    print("=" * 74)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 74)


# --------------------------------------------------------------------------- #
# 绘图
# --------------------------------------------------------------------------- #
AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
C_SZ = "#3E4C59"      # 结构零边框
C_NB = "#8A94A0"      # 门控不生效边框

CMAP_D = LinearSegmentedColormap.from_list(
    "delta", ["#FFFFFF", "#FBE7C6", "#F5B26B", "#D2601A", "#8F2E0C"])


def draw(ax, mat, cmap, norm, title, zero_box=True):
    ax.imshow(mat, origin="lower", aspect="auto", cmap=cmap, norm=norm,
              extent=(-0.5, len(ZTS) - 0.5, -0.5, len(CEILS) - 0.5))

    for iy in range(len(CEILS)):
        for ix in range(len(ZTS)):
            v = mat[iy][ix]
            # 格线（浅色，保证白格也能看清边界）
            ax.add_patch(Rectangle((ix - 0.5, iy - 0.5), 1, 1, fill=False,
                                   edgecolor="#D8DEE5", linewidth=0.6, zorder=3))
            if zero_box and abs(v) < 5e-7:
                c = CEILS[iy]
                if abs(c) < 1e-9:      # c_ceil = 0 → 结构零
                    ax.add_patch(Rectangle((ix - 0.5, iy - 0.5), 1, 1, fill=False,
                                           edgecolor=C_SZ, linewidth=2.0, zorder=5))
                elif abs(c - 20.0) < 1e-9:   # c_ceil = 20 → 门控不生效
                    ax.add_patch(Rectangle((ix - 0.5, iy - 0.5), 1, 1, fill=False,
                                           edgecolor=C_NB, linewidth=1.6,
                                           linestyle="--", zorder=5))
            txt = "%.3f" % v
            if abs(v) < 5e-7:
                txt = "0"
            ax.text(ix, iy, txt, ha="center", va="center", fontsize=6.6,
                    color=AX_TXT, zorder=6)

    ax.set_xticks(range(len(ZTS)))
    ax.set_xticklabels(["%.1f" % z if z < 1 else "%d" % z for z in ZTS],
                       fontsize=8.6, color=AX_SUB)
    ax.set_yticks(range(len(CEILS)))
    ax.set_yticklabels(["%d" % c for c in CEILS], fontsize=8.6, color=AX_SUB)
    ax.set_title(title, fontsize=10.2, color=AX_TXT, pad=7)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_color("#C3CBD3")
        s.set_linewidth(0.7)


def main():
    rows = load()
    self_check(rows)
    gd = grid(rows, "D")
    gb = grid(rows, "DB")

    fig, axes = plt.subplots(2, 3, figsize=(11.4, 7.0))
    fig.patch.set_facecolor("white")

    norm_d = matplotlib.colors.Normalize(vmin=0.0, vmax=1.0)
    norm_b = TwoSlopeNorm(vcenter=0.0, vmin=-0.06, vmax=0.70)

    for j, d in enumerate(DENS):
        draw(axes[0][j], gd[d], CMAP_D, norm_d,
             r"$\Delta$ (extremal) · " + d)
        draw(axes[1][j], gb[d], plt.cm.RdBu_r, norm_b,
             r"$\bar\Delta$ (non-extremal) · " + d)

    for j in range(3):
        axes[1][j].set_xlabel(r"target height $z_t$ (m)", fontsize=9.2,
                              color=AX_SUB)
    for i in range(2):
        axes[i][0].set_ylabel(r"ceiling $c_{\rm ceil}$ (m)", fontsize=9.2,
                              color=AX_SUB)

    fig.subplots_adjust(left=0.075, right=0.878, top=0.925, bottom=0.135,
                        wspace=0.30, hspace=0.34)

    # 色标（手动定位，避免压住第三列面板）
    cax1 = fig.add_axes([0.895, 0.575, 0.012, 0.30])
    cb1 = fig.colorbar(plt.cm.ScalarMappable(norm=norm_d, cmap=CMAP_D), cax=cax1)
    cb1.set_label(r"$\Delta$: larger = worse", fontsize=8.6, color=AX_SUB)
    cb1.ax.tick_params(labelsize=8)
    cax2 = fig.add_axes([0.895, 0.165, 0.012, 0.30])
    cb2 = fig.colorbar(plt.cm.ScalarMappable(norm=norm_b, cmap=plt.cm.RdBu_r),
                       cax=cax2)
    cb2.set_label(r"$\bar\Delta$: 0-centred", fontsize=8.6, color=AX_SUB)
    cb2.ax.tick_params(labelsize=8)

    fig.text(0.5, 0.045,
             "Boxes mark the two distinct causes of a zero, which must not be conflated:   "
             "solid = $\\Delta\\equiv0$ at $c_{\\rm ceil}=0$ (structural zero: both routes "
             "share a degenerate feasible set, completeness only);   "
             "dashed = $\\Delta\\equiv0$ at $c_{\\rm ceil}=20$ (the gate is non-binding).   "
             "$\\Delta$ and $\\bar\\Delta$ are different measurements and are never "
             "substituted for one another.",
             ha="center", va="center", fontsize=7.8, color=AX_SUB, wrap=True)

    fig.suptitle(r"The $6\times3\times5$ grid in full: every one of the $90$ cells "
                 r"($N=40$ scenes each, $3600$ scenes total)",
                 fontsize=11.4, color=AX_TXT, y=0.985)

    fig.subplots_adjust(left=0.075, right=0.878, top=0.925, bottom=0.135,
                        wspace=0.30, hspace=0.34)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
