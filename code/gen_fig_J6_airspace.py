# -*- coding: utf-8 -*-
"""
J-6 · 可行域地图与空域需求 h*(z_t) 边界
=======================================
落点   : §4.4（或 §5.5）
数据源 : results/airspace_fine/airspace_evidence.json   (N=60 细网格，τ=0.05)
         results/airspace/airspace_evidence.json        (N=40 粗网格，τ=0.05)
定义   : h*(z_t) = 使残余双盲 L2_bestFeasible ≤ τ 的**最小**限高（闭式判据：τ=0.05，
         即"盲带基本消失"）。h_star_lo = 最后一个未达标的限高 ⇒ h* 的真实区间 (lo, h*]。
         全部取自脚本导出字段，不手打。
面板   : (a) L2_bestFeasible vs 限高，四档目标高度 + τ 阈值线 + h* 落点
         (b) h*(z_t)：细网格 vs 粗网格，外加深色 8 m 限高参考线

红线落实
--------
1. **h* 不手打**：直接读 JSON 的 h_star 字段，脚本内置复现校验（与 RESULTS_DIGEST 一致）。
2. **网格粗细必须同报**：细网格 13/13/22/26，粗网格 —/14/24/28 ⇒ 只报一组会掩盖网格依赖。
3. **h* 全部高于 8 m 限高** —— 这正是本文的结论（站位存在，但被限高删掉），图内必须画出参考线。
4. z_t=2 曲线在 c∈[8,12] 有非单调小幅回升（N=60 采样波动），如实展示、不修饰。
"""

import json
import os
import sys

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
ROOT = os.path.dirname(HERE)
EV = _D()
OUT = os.path.join(ROOT, "figures", "fig_x1_airspace_requirement")

TAU = 0.05
CIEL_REF = 8.0          # 本文场景的限高参考

REF_FINE = {2.0: 13.0, 5.0: 13.0, 10.0: 22.0, 15.0: 26.0}
REF_COARSE = {5.0: 14.0, 10.0: 24.0, 15.0: 28.0}

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-40s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def load(name):
    with open(os.path.join(EV, name, "airspace_evidence.json"), encoding="utf-8") as f:
        return json.load(f)


def curves(d):
    out = {}
    for r in d["rows"]:
        out.setdefault(r["z_t"], []).append(
            (r["ceiling"], r["L2_bestFeasible"]["mean"]))
    for z in out:
        out[z].sort()
    return out


def self_check(fine, coarse):
    print("=" * 74)
    print("J-6 自校验（h* 与官方导出字段一致）")
    print("=" * 74)
    ck("τ = 0.05", abs(fine["meta"]["tau"] - TAU) < 1e-12)
    ck("细网格 N = 60", fine["meta"]["scenes"] == 60)
    ck("细网格目标高度 = {2,5,10,15}",
       sorted(fine["meta"]["heights"]) == [2.0, 5.0, 10.0, 15.0])

    for z, exp in REF_FINE.items():
        got = fine["h_star"][str(z) if str(z) in fine["h_star"] else z]["h_star"]
        ck("fine h*(z_t=%g) = %g m" % (z, exp), abs(got - exp) < 1e-9, "got=%g" % got)
    for z, exp in REF_COARSE.items():
        got = coarse["h_star"][str(z)]["h_star"]
        ck("coarse h*(z_t=%g) = %g m" % (z, exp), abs(got - exp) < 1e-9, "got=%g" % got)

    # h* 必须在最后一个未达标限高之上
    for z, v in fine["h_star"].items():
        lo, hi = v["h_star_lo"], v["h_star"]
        ck("fine z_t=%s: h* 严格高于 lo (%g > %g)" % (z, hi, lo),
           v["h_star_L2"] <= TAU < v["h_star_lo_L2"],
           "L2@h*=%.6f  L2@lo=%.6f" % (v["h_star_L2"], v["h_star_lo_L2"]))

    # 全部 h* 高于 8 m 限高（本文核心）
    all_h = [v["h_star"] for v in fine["h_star"].values()] + \
            [v["h_star"] for v in coarse["h_star"].values()]
    ck("所有 h* > 8 m 限高", all(v > CIEL_REF for v in all_h),
       "min=%g m" % min(all_h))

    # h* 随 z_t 单调不减
    zs = sorted(REF_FINE)
    mono = all(REF_FINE[zs[i]] <= REF_FINE[zs[i + 1]] for i in range(len(zs) - 1))
    ck("fine h* 随 z_t 单调不减", mono,
       " ".join("%g" % REF_FINE[z] for z in zs))
    zc = sorted(REF_COARSE)
    mono2 = all(REF_COARSE[zc[i]] <= REF_COARSE[zc[i + 1]] for i in range(len(zc) - 1))
    ck("coarse h* 随 z_t 单调不减", mono2,
       " ".join("%g" % REF_COARSE[z] for z in zc))

    # 网格依赖：粗网格一律不低于细网格，且差值不超过一个粗网格步长
    diffs = {z: REF_COARSE[z] - REF_FINE[z] for z in REF_COARSE}
    ck("粗网格 h* ≥ 细网格 h*（网格依赖如实）",
       all(v >= 0 for v in diffs.values()),
       " ".join("z=%g:%g/%g" % (z, REF_FINE[z], REF_COARSE[z]) for z in zc))
    ck("网格差异 ≤ 2 m（不得夸大）", max(diffs.values()) == 2.0,
       "逐档 " + " ".join("z=%g:+%g" % (z, diffs[z]) for z in zc))

    # 与正文报告的区间形式一致（L566-571）
    interval_ref = {2.0: (12.0, 13.0), 5.0: (12.0, 13.0),
                    10.0: (20.0, 22.0), 15.0: (24.0, 26.0)}
    bad = []
    for z, (exp_lo, exp_hi) in interval_ref.items():
        v = fine["h_star"][str(z) if str(z) in fine["h_star"] else z]
        if (v["h_star_lo"], v["h_star"]) != (exp_lo, exp_hi):
            bad.append(z)
    ck("h* 区间与正文 (12,13]/(20,22]/(24,26] 一致", not bad,
       "违例 z=%s" % bad if bad else "z=5/10/15 逐位相同")
    print("=" * 74)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 74)


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
COLS = {2.0: "#8FBEDC", 5.0: "#4E8FC4", 10.0: "#2A6099", 15.0: "#123A63"}
COLS_C = {5.0: "#C98B2E", 10.0: "#A96A16", 15.0: "#7E4A08"}


def main():
    fine = load("airspace_fine")
    coarse = load("airspace")
    self_check(fine, coarse)
    cf = curves(fine)
    cc = curves(coarse)

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.2, 4.6),
                                   gridspec_kw={"width_ratios": [1.45, 1.0]})
    fig.patch.set_facecolor("white")

    # ---------------- (a) 残余双盲 vs 限高 ----------------
    axA.axhspan(0, TAU, facecolor="#E3F0E4", zorder=0)
    H_LAB = {2.0: (8.3, 0.145), 5.0: (15.5, 0.30), 10.0: (20.3, 0.44),
             15.0: (25.3, 0.66)}
    for z in sorted(cf):
        xs = [c for c, _ in cf[z]]
        ys = [v for _, v in cf[z]]
        axA.plot(xs, ys, "-o", color=COLS[z], markersize=3.4, linewidth=1.5,
                 label=r"$z_t=%g$ m" % z, zorder=4)
        h = REF_FINE[z]
        lo = fine["h_star"][str(z) if str(z) in fine["h_star"] else z]["h_star_lo"]
        axA.plot([h], [0], marker="v", color=COLS[z], markersize=8,
                 markeredgecolor="white", markeredgewidth=0.8, zorder=6)
        tx, ty = H_LAB[z]
        axA.annotate(r"$h^\star(z_t\!=\!%g)\in(%g,%g]$" % (z, lo, h),
                     xy=(h, 0.012), xytext=(tx, ty), fontsize=8.0, color=COLS[z],
                     ha="left",
                     arrowprops=dict(arrowstyle="-", color=COLS[z], linewidth=0.7))
    axA.axhline(TAU, color="#2E6B34", linewidth=1.2, linestyle="--", zorder=3)
    axA.text(28.4, TAU + 0.075, r"$\tau=0.05$: crack essentially closed",
             ha="right", fontsize=8.4, color="#2E6B34")
    axA.axvline(CIEL_REF, color="#A32D2D", linewidth=1.3, linestyle=":", zorder=3)
    axA.text(CIEL_REF + 0.45, 1.005, r"$8$ m ceiling",
             fontsize=8.4, color="#A32D2D", va="top")
    axA.set_xlim(5, 29)
    axA.set_ylim(-0.045, 1.06)
    axA.set_xlabel(r"ceiling $h_{\rm ciel}$ (m)", fontsize=9.4, color=AX_SUB)
    axA.set_ylabel(r"residual double-blind $L_2$ at the best feasible station",
                   fontsize=9.0, color=AX_SUB)
    axA.set_title("(a) Closing the crack requires airspace, not a better sensor "
                  "(fine grid, $N=60$)", fontsize=9.8, color=AX_TXT, pad=7)
    axA.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=8.6, loc="upper right", framealpha=0.95, title=None)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.4, colors=AX_SUB)

    # ---------------- (b) h*(z_t) ----------------
    zf = sorted(REF_FINE)
    axB.plot(zf, [REF_FINE[z] for z in zf], "-o", color="#123A63",
             markersize=6, linewidth=1.8, label=r"fine grid ($N=60$)", zorder=5)
    zc = sorted(REF_COARSE)
    axB.plot(zc, [REF_COARSE[z] for z in zc], "--s", color="#C98B2E",
             markersize=6, linewidth=1.5, label=r"coarse grid ($N=40$)", zorder=4)
    axB.axhline(CIEL_REF, color="#A32D2D", linewidth=1.4, linestyle=":", zorder=2)
    axB.text(2.15, CIEL_REF + 0.9, r"$8$ m ceiling", fontsize=8.6, color="#A32D2D")
    for z in zf:
        axB.annotate("%g" % REF_FINE[z], xy=(z, REF_FINE[z]),
                     xytext=(0, 9), textcoords="offset points",
                     ha="center", fontsize=8.4, color="#123A63")
    for z in zc:
        axB.annotate("%g" % REF_COARSE[z], xy=(z, REF_COARSE[z]),
                     xytext=(0, -14), textcoords="offset points",
                     ha="center", fontsize=8.4, color="#C98B2E")
    axB.set_xlim(1.2, 16.2)
    axB.set_ylim(0, 31)
    axB.set_xticks([2, 5, 10, 15])
    axB.set_xlabel(r"target height $z_t$ (m)", fontsize=9.4, color=AX_SUB)
    axB.set_ylabel(r"airspace required $h^\star(z_t)$ (m)", fontsize=9.0, color=AX_SUB)
    axB.set_title("(b) Required airspace grows with target height;\n"
                  "the grid coarseness adds a further $1$–$2$ m",
                  fontsize=9.8, color=AX_TXT, pad=7)
    axB.grid(color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    axB.legend(fontsize=8.6, loc="upper left", framealpha=0.95)
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.4, colors=AX_SUB)

    fig.text(0.5, 0.008,
             r"$h^\star$ = smallest ceiling at which the residual double-blind reaches "
             r"$\tau=0.05$ at the best feasible station (read from the sweep export; "
             r"no value typed in)." "\n"
             r"Every $h^\star$ lies far above the $8$ m ceiling the scenario fixes — the "
             r"closing station exists, but the airspace budget removes it. Both grids are "
             r"shown, since coarseness alone adds up to $2$ m.",
             ha="center", va="bottom", fontsize=7.7, color=AX_SUB)

    fig.subplots_adjust(left=0.068, right=0.985, top=0.855, bottom=0.215, wspace=0.30)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
