# -*- coding: utf-8 -*-
"""
J-5 · 90 格四分类地图（证据强度）
================================
落点   : §5.5（主网格结果）
数据源 : results/tab_x1_delta_full_grid.csv（脚本导出）
分类   : 结构零 18 / 显著 40 / 仅 CI 排除 0 的 24 / 近零 8 = 90
面板   : 1 行 × 3 列（sparse / medium / dense），每面板 6×5
轴     : y = c_ceil ∈ {0,4,6,8,12,20}，x = z_t ∈ {0.3,2,5,10,15}
格内    : n_pos（该格 40 个场景中 Δ>0 的个数）

红线落实
--------
1. 四类**判据必须可复现**：结构零 = Δ≡0（全场景）；显著 = 单侧符号检验 p<0.05；
   仅 CI = bootstrap CI 排除 0 但不显著；近零 = 其余。脚本内置复现校验。
2. **"不显著 ≠ 欠功效"**：结构零与近零语义完全不同，配色/hatch 必须分开
   （前者是退化、仅列完备性；后者是样本不足以分辨符号）。
3. 结构零格必须显式标 "completeness only"，不能被读成有效实证。
"""

import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle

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
OUT = os.path.join(ROOT, "figures", "fig_x1_grid_categories")

CEILS = [0.0, 4.0, 6.0, 8.0, 12.0, 20.0]
ZTS = [0.3, 2.0, 5.0, 10.0, 15.0]
DENS = ["sparse", "medium", "dense"]

# 四类（顺序即图例顺序）
K_SZ, K_SIG, K_CI, K_NULL = 0, 1, 2, 3
CLS_NAME = {K_SZ: "structural zero (completeness only)",
            K_SIG: "sign test significant ($p<0.05$)",
            K_CI: "bootstrap CI excludes 0 only",
            K_NULL: "near-zero, sign unresolved"}
CLS_COL = {K_SZ: "#AEB6BF", K_SIG: "#2E6B34", K_CI: "#F0A868", K_NULL: "#FFFFFF"}
CLS_HAT = {K_SZ: "////", K_SIG: "", K_CI: "", K_NULL: ""}

REF = {"n": 90, "sz": 18, "sig": 40, "ci_only": 24, "null": 8,
       "ci_total": 64, "sig_p": 0.05}
FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-40s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def load():
    with open(CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["D"] = float(r["Delta_geom_mean"])
        r["np"] = int(r["n_pos"])
        r["p"] = float(r["p_one_sided"])
        r["ci"] = int(r["ci_excludes_zero"])
    return rows


def classify(r):
    if r["D"] == 0.0:
        return K_SZ
    if r["p"] < REF["sig_p"]:
        return K_SIG
    if r["ci"] == 1:
        return K_CI
    return K_NULL


def self_check(rows):
    print("=" * 74)
    print("J-5 自校验（四分类判据复现）")
    print("=" * 74)
    cls = [classify(r) for r in rows]
    n = {k: cls.count(k) for k in (K_SZ, K_SIG, K_CI, K_NULL)}
    ck("总格数 = 90", len(rows) == REF["n"], "n=%d" % len(rows))
    ck("结构零 = 18", n[K_SZ] == REF["sz"], "n=%d" % n[K_SZ])
    ck("显著(p<0.05) = 40", n[K_SIG] == REF["sig"], "n=%d" % n[K_SIG])
    ck("仅 CI 排除 0 = 24", n[K_CI] == REF["ci_only"], "n=%d" % n[K_CI])
    ck("近零 = 8", n[K_NULL] == REF["null"], "n=%d" % n[K_NULL])
    ck("四类之和 = 90", sum(n.values()) == 90, "sum=%d" % sum(n.values()))

    ci_tot = len([r for r in rows if r["ci"] == 1])
    ck("CI 排除 0 总数 = 64", ci_tot == REF["ci_total"], "n=%d" % ci_tot)
    ck("显著 ⊂ CI",
       all(r["ci"] == 1 for r in rows if classify(r) == K_SIG))
    ck("显著 ∩ 结构零 = 空",
       not any(classify(r) == K_SZ and r["p"] < REF["sig_p"] for r in rows))
    ck("不显著集合 = 结构零 + 近零 = 26",
       n[K_SZ] + n[K_NULL] == 26, "%d" % (n[K_SZ] + n[K_NULL]))
    print("=" * 74)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 74)
    return cls


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"


def cell_of(rows):
    m = {}
    for r in rows:
        m[(r["density"], float(r["ceiling"]), float(r["z_t_m"]))] = (classify(r), r["np"])
    return m


def main():
    rows = load()
    self_check(rows)
    M = cell_of(rows)

    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.5))
    fig.patch.set_facecolor("white")

    for j, d in enumerate(DENS):
        ax = axes[j]
        for iy, c in enumerate(CEILS):
            for ix, z in enumerate(ZTS):
                k, np_ = M[(d, c, z)]
                ax.add_patch(Rectangle((ix - 0.5, iy - 0.5), 1, 1,
                                       facecolor=CLS_COL[k],
                                       edgecolor="#FFFFFF", linewidth=0.8,
                                       hatch=CLS_HAT[k], zorder=2))
                tc = "#FFFFFF" if k == K_SIG else AX_TXT
                ax.text(ix, iy, str(np_), ha="center", va="center",
                        fontsize=7.6, color=tc, zorder=4)
        ax.set_xlim(-0.5, len(ZTS) - 0.5)
        ax.set_ylim(-0.5, len(CEILS) - 0.5)
        ax.set_xticks(range(len(ZTS)))
        ax.set_xticklabels(["%.1f" % z if z < 1 else "%d" % z for z in ZTS],
                           fontsize=8.4, color=AX_SUB)
        ax.set_yticks(range(len(CEILS)))
        ax.set_yticklabels(["%d" % c for c in CEILS], fontsize=8.4, color=AX_SUB)
        ax.set_title(d, fontsize=10.4, color=AX_TXT, pad=6)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_color("#C3CBD3")
            s.set_linewidth(0.7)
        if j == 0:
            ax.set_ylabel(r"ceiling $c_{\rm ceil}$ (m)", fontsize=9.2, color=AX_SUB)
        ax.set_xlabel(r"target height $z_t$ (m)", fontsize=9.2, color=AX_SUB)

    handles = [Patch(facecolor=CLS_COL[k], edgecolor="#8A94A0", hatch=CLS_HAT[k],
                     label=CLS_NAME[k]) for k in (K_SIG, K_CI, K_NULL, K_SZ)]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False,
               fontsize=8.8, bbox_to_anchor=(0.5, 0.045))

    fig.suptitle("Evidence strength per cell: cell label = number of the $40$ scenes with "
                 "$\\Delta>0$", fontsize=11.2, color=AX_TXT, y=0.97)
    fig.text(0.5, -0.075,
             "Non-significance here is a property of the estimand, not a shortage of power: "
             "the $18$ structural zeros return $\\Delta=0$ on every scene, so a median-based "
             "test cannot reject at any sample size (verified at $N=200$). The $8$ near-zero "
             "cells are a different case — few positive signs out of $40$. Both are listed "
             "for completeness; neither supports a universality claim.",
             ha="center", va="center", fontsize=7.9, color=AX_SUB, wrap=True)

    fig.subplots_adjust(left=0.062, right=0.985, top=0.845, bottom=0.235, wspace=0.22)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
