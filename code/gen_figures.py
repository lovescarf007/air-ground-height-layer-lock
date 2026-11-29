# -*- coding: utf-8 -*-
"""
gen_figures.py  —  R3+R10 稿①「结构裂缝」出图（matplotlib，Agg 后端，纯几何 L1 数据）

读取 round6 本机证据：
  - results/compare_baselines/{coverage_vs_step,l2_vs_zt,delta_vs_ceiling}.csv
  - results/structcrack/{structcrack_evidence.json, critical_ceiling_zt10.csv, invariance.csv}
输出 4 张图（PDF 矢量 + PNG 预览）到：
  - 工作区 figures/            （供 R3_R10_结构裂缝_骨架.tex 编译）
  - round6/results/figures/ （随包交付，4090 / 协作者取用）
所有标签用英文，避免 CJK 字体缺失；数字全部来自已验证 L1 证据，不外推。
"""
import os, csv, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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
EVD = _D()
CB = os.path.join(EVD, "compare_baselines")
SC = os.path.join(EVD, "structcrack")
# 2026-10-19 修正：原为上次会话的临时工作区绝对路径
#   C:\Users\15993\WorkBuddy\2026-09-01-02-31-17\figures
# ⇒ 图会画到别处，而正文 \graphicspath{{figures/}} 仍读 round6/figures/ 的旧文件，
#   造成"图已重出、正文仍用旧图"的静默失配。改为相对定位到 round6/figures/。
OUT_WS = os.path.join(HERE, "..", "figures")
OUT_PKG = os.path.join(EVD, "figures")
os.makedirs(OUT_WS, exist_ok=True)
os.makedirs(OUT_PKG, exist_ok=True)

plt.rcParams.update({
    "font.size": 10, "axes.grid": True, "grid.alpha": 0.3,
    "figure.dpi": 150, "savefig.dpi": 150, "axes.axisbelow": True,
})

BLUE, RED, GREY = "#1f77b4", "#d62728", "#7f7f7f"


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def savefig(fig, name):
    for d in (OUT_WS, OUT_PKG):
        fig.savefig(os.path.join(d, name + ".pdf"), bbox_inches="tight")
        fig.savefig(os.path.join(d, name + ".png"), bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Fig (a): coverage vs planning step (ours vs naive proxy)
# --------------------------------------------------------------------------- #
def fig_a():
    rows = _read_csv(os.path.join(CB, "coverage_vs_step.csv"))
    step = [int(r["step"]) for r in rows]
    ours = [float(r["ours_mean"]) for r in rows]
    ours_s = [float(r["ours_std"]) for r in rows]
    naive = [float(r["naive_mean"]) for r in rows]
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.plot(step, ours, "-o", color=BLUE, ms=3, lw=1.6, label="ours (dead-zone + ceiling)")
    ax.fill_between(step, [o - s for o, s in zip(ours, ours_s)],
                    [o + s for o, s in zip(ours, ours_s)], color=BLUE, alpha=0.15)
    ax.plot(step, naive, "--s", color=RED, ms=3, lw=1.6, label="naïve proxy (occlusion-aware SOTA)")
    # 数字一律从 CSV 现算（2026-10-19：UGV 接线修复后 ours 终值 0.8750 → 0.8859，
    # 高估 +11.65 pp → +10.56 pp）。图内硬编码曾与正文脱节，故此处禁写死数。
    _o_end = ours[-1]; _n_end = naive[-1]
    _rel = (_n_end - _o_end) / _o_end * 100.0
    ax.axhline(_o_end, color=BLUE, ls=":", lw=1)
    ax.axhline(_n_end, color=RED, ls=":", lw=1)
    ax.annotate("ours %.3f" % _o_end, (step[-1], _o_end),
                color=BLUE, fontsize=8, va="bottom", ha="right")
    ax.annotate("naive %.3f (+%.1f pct)" % (_n_end, _rel), (step[-1], _n_end),
                color=RED, fontsize=8, va="bottom", ha="right")
    ax.set_xlabel("planning step")
    ax.set_ylabel("converged coverage")
    ax.set_ylim(0, 1.05)
    ax.set_title("(a) Coverage vs steps (ceiling 8 m)")
    ax.legend(fontsize=7, loc="lower right")
    savefig(fig, "fig_curve_a_coverage")


# --------------------------------------------------------------------------- #
# Fig (e): ★ 精确双盲 L2 = 1 - U（真实 N=40 envelope，限高 8 m 最优可行站位）
#          勘误后的主曲线；与 harness 的 (b) 分表陈述，不可互证
# --------------------------------------------------------------------------- #
def fig_e():
    XJ = os.path.join(EVD, "structcrack", "l2_exact.json")
    JJ = os.path.join(EVD, "joint", "joint_evidence.json")
    d = json.load(open(XJ, encoding="utf-8"))
    zs = [float(z) for z in d["heights"]]
    by_c = {(r["ceiling"], r["z_t"]): r for r in d["by_ceiling"]}
    feas = [by_c[(8.0, z)]["L2_bestFeasible"] for z in zs]
    open_ = [by_c[(8.0, z)]["L2_bestOpen"] for z in zs]
    bar = [r["L2_bar_open"] for r in d["main_curve"]]
    cov = []
    if os.path.isfile(JJ):
        j = json.load(open(JJ, encoding="utf-8"))
        jm = {r["z_t"]: r for r in j["rows"]
              if r["density"] == "medium" and abs(r["ceiling"] - 8.0) < 1e-9}
        cov = [jm[z]["L2_typology_frac"]["cov"] for z in zs]

    fig, ax = plt.subplots(figsize=(4.6, 3.1))
    ax.plot(zs, feas, "-o", color=RED, ms=5, lw=2.0,
            label=r"best feasible station, 8 m ceiling")
    ax.plot(zs, open_, "--s", color=BLUE, ms=4, lw=1.6,
            label=r"best station, open airspace")
    ax.plot(zs, bar, ":^", color=GREY, ms=4, lw=1.6,
            label="no station selection (mean over all h_u)")
    if cov:
        ax2 = ax.twinx()
        ax2.plot(zs, cov, "-.d", color="#2ca02c", ms=4, lw=1.2, alpha=0.8)
        ax2.set_ylabel("cov-type share of blind set", fontsize=8, color="#2ca02c")
        ax2.set_ylim(0, 1.05)
        ax2.tick_params(labelsize=7, colors="#2ca02c")
        ax2.grid(False)
    ax.set_ylim(-0.03, 1.05)
    ax.set_xlabel(r"target height $z_t$ (m)")
    ax.set_ylabel(r"double-blind fraction $L_2=1-U$")
    ax.set_title(r"(e) exact $L_2$ identity: lock at 1.000 for $z_t\geq10$ m", fontsize=9)
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    savefig(fig, "fig_e_L2_exact_vs_zt")


# --------------------------------------------------------------------------- #
# Fig (b): L2 double-blind vs target height (compare harness, binned)
# --------------------------------------------------------------------------- #
def fig_b():
    rows = _read_csv(os.path.join(CB, "l2_vs_zt.csv"))
    bins = [r["zt_bin"] for r in rows]
    ours = [float(r["ours_blind_frac"]) for r in rows]
    naive = [float(r["naive_blind_frac"]) for r in rows]
    x = range(len(bins))
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.plot(x, ours, "-o", color=BLUE, ms=4, lw=1.8, label="ours (structural L2)")
    ax.plot(x, naive, "--s", color=RED, ms=4, lw=1.6, label="naïve proxy")
    ax.set_xticks(list(x))
    ax.set_xticklabels(bins, fontsize=8)
    ax.set_xlabel(r"target height $z_t$ (m, binned)")
    ax.set_ylabel("L2 double-blind fraction")
    _mono = all(ours[i + 1] >= ours[i] - 1e-12 for i in range(len(ours) - 1))
    ax.set_title(r"(b) L2 vs $z_t$ (%s, %.2f$\to$%.2f)"
                 % ("monotone" if _mono else "non-monotone", ours[0], ours[-1]))
    ax.legend(fontsize=7, loc="upper left")
    savefig(fig, "fig_curve_b_L2vszt")


# --------------------------------------------------------------------------- #
# Fig (c): coverage overestimate Δ vs limit height
# --------------------------------------------------------------------------- #
def fig_c():
    rows = _read_csv(os.path.join(CB, "delta_vs_ceiling.csv"))
    ceil = [float(r["ceiling"]) for r in rows]
    d_ours = [float(r["ours_delta_mean"]) for r in rows]
    d_ours_s = [float(r["ours_delta_std"]) for r in rows]
    d_naive = [float(r["naive_delta"]) for r in rows]
    xlab = ["open" if c == 0 else f"{c:g}" for c in ceil]
    x = range(len(ceil))
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.errorbar(x, d_ours, yerr=d_ours_s, fmt="-o", color=BLUE, ms=4, lw=1.8,
                capsize=3, label=r"ours $\Delta$")
    ax.plot(x, d_naive, "--s", color=RED, ms=4, lw=1.6, label=r"naïve $\Delta$")
    ax.set_xticks(list(x))
    ax.set_xticklabels(xlab, fontsize=8)
    ax.set_xlabel("flight ceiling (m)")
    ax.set_ylabel(r"coverage overestimate $\Delta$")
    ax.set_title(r"(c) $\Delta$ vs limit height (jump at $C\!=4$ m)")
    _ip = max(range(len(d_ours)), key=lambda i: d_ours[i])   # 峰值位置随数据走，不写死
    ax.annotate(r"$\Delta$=%.2f" % d_ours[_ip], (_ip, d_ours[_ip]),
                color=BLUE, fontsize=8, va="bottom")
    ax.legend(fontsize=7, loc="upper right")
    savefig(fig, "fig_curve_c_Deltavsceil")


# --------------------------------------------------------------------------- #
# Fig (d): height-layer invariant criterion (C3/R10) — ceiling mechanism + invariance
# --------------------------------------------------------------------------- #
def fig_d():
    cc = _read_csv(os.path.join(SC, "critical_ceiling_zt10.csv"))
    ceil = [float(r["ceiling"]) for r in cc]
    frac = [float(r["feasible_hu_frac"]) for r in cc]
    inv = _read_csv(os.path.join(SC, "invariance.csv"))
    inv_d = {r["metric"]: float(r["value"]) for r in inv}

    fig, (axL, axR) = plt.subplots(1, 2, figsize=(8.4, 3.0))
    # left: feasible UAV-station fraction vs ceiling (z_t=10) -> mechanism (i)
    xlab = ["open" if c == 0 else f"{c:g}" for c in ceil]
    x = range(len(ceil))
    axL.plot(x, frac, "-o", color=BLUE, ms=4, lw=1.8)
    axL.set_xticks(list(x)); axL.set_xticklabels(xlab, fontsize=8)
    axL.axvline(0.5, color=GREY, ls=":", lw=1)  # ceiling 0 ("open") sits leftmost
    axL.set_xlabel("flight ceiling (m), $z_t$=10 m")
    axL.set_ylabel("feasible UAV-station fraction")
    axL.set_title(r"(d-L) ceiling cuts $h_u^*$: feasible frac 0.985$\to$0.0775", fontsize=9)
    axL.annotate(r"$h_u^*$=13.3–20 m", (1.2, 0.6), fontsize=8, color=RED)

    # right: cross-layer invariance (R10)
    maxabs = inv_d["max_abs"]; mean = inv_d["mean_L1-L25"]; p1 = inv_d["frac_within_1pct"]
    axR.barh([0], [maxabs], color=BLUE, height=0.4)
    axR.axvline(0.01, color=RED, ls="--", lw=1.2, label="1% threshold")
    axR.set_xlim(0, 0.06)
    axR.set_yticks([])
    axR.set_xlabel(r"$|\text{cross\_layer}(L1\!-\!L25)|$")
    axR.set_title("(d-R) height-layer invariance (R10)", fontsize=9)
    axR.text(maxabs, 0.0, f" max={maxabs:.3f}", va="center", fontsize=8, color=BLUE)
    axR.text(0.05, 0.35, f"mean={mean:.3f}\n90% $\\leq$ 1%\nn=90", fontsize=8, ha="right", color=GREY)
    axR.legend(fontsize=7, loc="upper right")
    fig.tight_layout()
    savefig(fig, "fig_invariance_beta")


if __name__ == "__main__":
    fig_a(); fig_b(); fig_c(); fig_d(); fig_e()
    print("figures written to:")
    for d in (OUT_WS, OUT_PKG):
        print("  ", d, "->", sorted(f for f in os.listdir(d) if f.startswith("fig_")))
