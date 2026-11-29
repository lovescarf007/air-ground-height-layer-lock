# -*- coding: utf-8 -*-
"""
J-10 · 限高压塌可行站位余量：feasible_hu_frac vs 限高（5 档目标高度）
======================================================================
落点   : §5.2（Fig.~\ref{fig:inv} 之后）/ §5.5（跨目标高度的普适性）
数据源 : results/structcrack/l2_exact.json → by_ceiling[] 的
         ceiling / z_t / feasible_hu_frac（N=40 gold envelope，medium clutter，bar targets）
定义   : feasible_hu_frac = 在给定限高下，**仍 admissible 的候选 UAV 站位占比**。
         它是"空域预算还剩下多少机动自由度"的直接度量（注意：它度量的是
         **站位余量**，不是覆盖率 —— 与 $L_2$ 不是同一个量，不得混用）。
要说明 : ① 限高从 0 掉到 4 m 时余量从 ≈0.98 塌到 ≈0.07（$z_t=10$ 一档 -90.8 pp），
          这是本文 A4 机制 (i) 的直接证据；
        ② **5 档目标高度的曲线几乎重合**（任一固定限高下跨 $z_t$ 的极差 ≤ 3.0 pp，
          而限高本身造成的落差达 89.8--91.0 pp，差一个数量级）
          ⇒ 压塌是**空域属性，不是目标属性**：不管目标多高，
             "能被批准飞到哪里"这件事几乎一样地被限高掐死。
        ③ Fig.~\ref{fig:inv}(d-L) 只画了 $z_t=10$ m 一条；本图补齐全部 5 档，
           并据此给出上面的跨 $z_t$ 结论 ⇒ 两图分工不同，不重复。

红线落实
--------
1. **不手打**：feasible_hu_frac 全部从 JSON 读；极差、落差由脚本算。
2. **与正文 L729--730 / L900 逐位一致**：0.985 → 0.0775（0→4 m），
   0.230 @6 m、0.525 @12 m、0.738 @20 m（$z_t=10$ m 一列）⇒ 脚本内建比对。
3. **$h^\\star$（任务限高，扫描实测）与 $h_u^*$（临界站位，解析）不得互换**（红线）：
   本图只画 8 m 场景限高参考线与 $z_t=10$ 的 $h_u^*\\in[13.33,20]$ m 带，
   并图内注明二者不同。
4. **措辞保守**：只说"跨 $z_t$ 的离散度比限高的落差小一个数量级"，
   **不**说"完全与 $z_t$ 无关"（有 3.0 pp 的残余差异，且未做该差值的显著性检验）。
5. 本图不涉及 $\\Delta$ / $\\bar\\Delta$，图内不出现这两个符号。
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
EV = _D("structcrack")
OUT = os.path.join(ROOT, "figures", "fig_ceiling_margin")

CIEL_REF = 8.0                      # 本文场景固定的限高
HU_STAR_Z10 = (13.33, 20.0)         # 正文 L710: z_t=10 时 h_u* = z_t/β ∈ [13.33, 20.0] m
MAX_SPREAD = 0.031                  # 跨 z_t 极差上限（脚本算，此为断言阈值）
REF_Z10 = {0.0: 0.985, 4.0: 0.0775, 6.0: 0.230, 8.0: 0.3625,
           12.0: 0.525, 20.0: 0.738}   # 正文 L729--730（20 m 处正文报 0.738）

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def self_check(grid):
    """grid: {(ceiling, z_t): feasible_hu_frac}"""
    print("=" * 78)
    print("J-10 自校验（可行站位余量与正文一致 + 跨 z_t 离散度量级比较）")
    print("=" * 78)

    ceilings = sorted({c for c, _ in grid})
    zts = sorted({z for _, z in grid})
    ck("限高档位 = {0,4,6,8,12,20} m", ceilings == [0.0, 4.0, 6.0, 8.0, 12.0, 20.0],
       str(ceilings))
    ck("目标高度 = {0.3,2,5,10,15} m", zts == [0.3, 2.0, 5.0, 10.0, 15.0], str(zts))

    # ① 与正文 L729--730 / L900 的 z_t=10 一列逐位一致
    bad = []
    for c, exp in REF_Z10.items():
        got = grid[(c, 10.0)]
        if abs(got - exp) > 5e-4:
            bad.append((c, got, exp))
    ck("$z_t=10$ m 一列与正文 0.985/0.0775/0.230/../0.738 一致", not bad,
       "; ".join("c=%g got=%.4f exp=%.3f" % t for t in bad) if bad
       else "6 档逐位相同")

    # ② 0→4 m 的坍塌（A4 机制 (i)）
    drop = {z: grid[(0.0, z)] - grid[(4.0, z)] for z in zts}
    ck("限高 0→4 m 的坍塌 ≥ 0.85（每档 z_t）",
       all(v >= 0.85 for v in drop.values()),
       " ".join("z=%g:%.4f" % (z, drop[z]) for z in zts))

    # ③ 跨 z_t 离散度 vs 限高落差，差一个数量级
    spread = {c: max(grid[(c, z)] for z in zts) - min(grid[(c, z)] for z in zts)
              for c in ceilings}
    ck("任一限高下跨 $z_t$ 极差 ≤ 3.1 pp", max(spread.values()) <= MAX_SPREAD,
       " ".join("c=%g:%.4f" % (c, spread[c]) for c in ceilings))
    ratio = min(drop.values()) / max(spread.values())
    ck("限高落差 / 跨 $z_t$ 极差 > 10（差一个数量级）", ratio > 10.0,
       "min_drop=%.4f  max_spread=%.4f  ratio=%.1f"
       % (min(drop.values()), max(spread.values()), ratio))

    # ④ 随限高单调恢复（4 m 之后）
    for z in zts:
        seq = [grid[(c, z)] for c in ceilings[1:]]
        ok = all(seq[i] <= seq[i + 1] + 1e-12 for i in range(len(seq) - 1))
        ck("$z_t=%g$ m: 4 m 之后随限高单调不减" % z, ok,
           " ".join("%.4f" % v for v in seq))

    # ⑤ 8 m 限高处余量仍不足一半（本文结论：空域预算删掉了可用站位）
    ck("8 m 限高下余量 < 0.5（每档 z_t）",
       all(grid[(8.0, z)] < 0.5 for z in zts),
       " ".join("%.4f" % grid[(8.0, z)] for z in zts))

    # ⑥ 与 h_u* 的区分：8 m 远低于 z_t=10 的 h_u* 下界
    ck("8 m 限高 < $h_u^*(z_t=10)$ 下界 %.2f m" % HU_STAR_Z10[0],
       CIEL_REF < HU_STAR_Z10[0])

    # ⑦ 跨 z_t 落差的**区间**（图内与正文都引用它；初稿曾硬编码成 85.7--90.8，
    #    实为 89.75--91.0 ⇒ 本断言把该值钉死，禁止再手打）
    lo, hi = min(drop.values()) * 100.0, max(drop.values()) * 100.0
    ck("限高 0→4 m 落差 ∈ [89.7, 91.0] pp（跨 5 档 z_t，非 85.7--90.8）",
       abs(lo - 89.75) < 0.05 and abs(hi - 91.0) < 0.05,
       "%.2f--%.2f pp" % (lo, hi))
    ratio = lo / (max(spread.values()) * 100.0)
    ck("落差下界 / 跨 z_t 极差 ≈ 29.9×（图内标注 ≈30×）",
       abs(ratio - 29.9) < 0.2, "%.1f×" % ratio)

    print("=" * 78)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 78)
    return ceilings, zts, spread, drop


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
COLS = {0.3: "#8FBEDC", 2.0: "#4E8FC4", 5.0: "#2A6099",
        10.0: "#123A63", 15.0: "#7A2E1E"}


def main():
    with open(os.path.join(EV, "l2_exact.json"), encoding="utf-8") as f:
        d = json.load(f)
    grid = {(r["ceiling"], r["z_t"]): r["feasible_hu_frac"] for r in d["by_ceiling"]}
    ceilings, zts, spread, drop = self_check(grid)

    # ⚠ 全部由数据算，**不手打**（2026-10-17 修订：初稿曾把跨 z_t 落差区间
    #   误写成 85.7--90.8 pp，实际为 89.8--91.0 pp —— 正是"手写数字一律按嫌疑处理"）
    DROP_LO = min(drop.values()) * 100.0          # 0→4 m 落差下界（跨 5 档 z_t）
    DROP_HI = max(drop.values()) * 100.0          # 上界
    SPREAD_MAX = max(spread.values()) * 100.0     # 跨 z_t 最大极差 = 3.00 pp
    DROP_Z10 = drop[10.0] * 100.0                 # z_t=10 一档的落差 = 90.8 pp
    RATIO = DROP_LO / SPREAD_MAX                  # ≈ 29.9×

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.0, 4.3),
                                   gridspec_kw={"width_ratios": [1.34, 1.0]})
    fig.patch.set_facecolor("white")

    # ---------------- (a) 余量 vs 限高（5 条曲线） ----------------
    for z in zts:
        ys = [grid[(c, z)] for c in ceilings]
        axA.plot(ceilings, ys, "-o", color=COLS[z], markersize=5.0,
                 linewidth=1.9 if z == 10.0 else 1.5,
                 label=r"$z_t=%g$ m" % z, zorder=5 if z == 10.0 else 4)

    # 8 m 限高参考线
    axA.axvline(CIEL_REF, color="#A32D2D", linewidth=1.4, linestyle=":", zorder=3)
    axA.text(CIEL_REF + 0.35, 1.005, r"$8$ m ceiling",
             fontsize=8.4, color="#A32D2D", va="top")
    # h_u*(z_t=10) 带（解析临界站位，与 h* 任务限高不同）
    axA.axvspan(HU_STAR_Z10[0], HU_STAR_Z10[1], facecolor="#F0E7D2",
                alpha=0.75, zorder=1)
    axA.text(HU_STAR_Z10[0] + 0.25, 0.905,
             r"$h_u^*(z_t\!=\!10)\in[13.33,20]$ m" "\n" r"(critical STATION, analytic)",
             fontsize=7.8, color="#7A5C10", va="top")

    axA.annotate("$-%.1f$ pp" % DROP_Z10 + "\n" + r"($0.985\to0.0775$)",
                 xy=(2.0, 0.52), xytext=(2.35, 0.72), fontsize=8.3,
                 color="#123A63", ha="center",
                 arrowprops=dict(arrowstyle="->", color="#123A63",
                                 linewidth=1.1, linestyle="--"))

    axA.set_xticks(ceilings)
    axA.set_xlabel(r"ceiling $h_{\rm ciel}$ (m)", fontsize=9.4, color=AX_SUB)
    axA.set_ylabel("feasible UAV-station fraction (feasible_hu_frac)",
                   fontsize=9.0, color=AX_SUB)
    axA.set_xlim(-0.6, 21.2)
    axA.set_ylim(-0.03, 1.08)
    axA.set_title("(a) The airspace budget removes the stations "
                  "($N=40$, medium clutter)",
                  fontsize=9.7, color=AX_TXT, pad=7)
    axA.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=8.2, loc="lower right", framealpha=0.95, ncol=2)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.6, colors=AX_SUB)

    # ---------------- (b) 跨 z_t 离散度 vs 限高落差 ----------------
    spread_pp = [spread[c] * 100.0 for c in ceilings]
    bars = axB.bar(range(len(ceilings)), spread_pp, 0.60, color="#4E8FC4",
                   edgecolor="white", linewidth=0.7, zorder=3)
    for i, v in enumerate(spread_pp):
        axB.text(i, v + 0.09, "%.2f" % v, ha="center", fontsize=8.2,
                 color=AX_TXT, zorder=5)
    axB.axhline(max(spread_pp), color="#A32D2D", linewidth=1.0,
                linestyle=":", zorder=4)
    axB.text(0.35, max(spread_pp) + 0.06,
             r"max cross-$z_t$ spread $=%.2f$ pp" % max(spread_pp),
             ha="left", fontsize=8.1, color="#A32D2D")
    axB.set_xticks(range(len(ceilings)))
    axB.set_xticklabels(["%g" % c for c in ceilings])
    axB.set_xlabel(r"ceiling $h_{\rm ciel}$ (m)", fontsize=9.4, color=AX_SUB)
    axB.set_ylabel(r"spread across $z_t$ (pp)", fontsize=9.2, color=AX_SUB)
    axB.set_ylim(0, 3.9)
    axB.set_title("(b) The collapse is an airspace property,\n"
                  "not a target property", fontsize=9.7, color=AX_TXT, pad=7)
    axB.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    axB.text(0.02, 0.955,
             "ceiling $0\\!\\to\\!4$ m drops the margin by\n"
             "$%.1f$–$%.1f$ pp, i.e. $\\approx\\!%.0f\\times$ the cross-$z_t$ spread"
             % (DROP_LO, DROP_HI, RATIO),
             transform=axB.transAxes, fontsize=8.0, color=AX_TXT, va="top")
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.6, colors=AX_SUB)

    fig.text(0.5, 0.005,
             "feasible_hu_frac is the share of candidate UAV stations that remain admissible "
             "under the ceiling — a measure of MARGIN, not of coverage, not of $L_2$.\n"
             "All five target heights collapse together: at any fixed ceiling the spread across "
             "$z_t$ is at most $%.2f$ pp, whereas $0\\to4$ m removes $%.1f$–$%.1f$ pp.\n"
             "We therefore attribute the collapse to the airspace budget, not to target height, "
             "and state it as AN ORDER OF MAGNITUDE SMALLER — not as INDEPENDENT OF $z_t$.\n"
             "The residual $%.1f$ pp is reported as is. $h_u^*$ (critical station, closed form) "
             "and $h^\\star$ (ceiling needed to close the crack, by sweep) are never substituted."
             % (SPREAD_MAX, DROP_LO, DROP_HI, SPREAD_MAX),
             ha="center", va="bottom", fontsize=7.6, color=AX_SUB,
             linespacing=1.45)

    fig.subplots_adjust(left=0.062, right=0.985, top=0.868, bottom=0.300,
                        wspace=0.28)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
