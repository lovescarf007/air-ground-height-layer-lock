# -*- coding: utf-8 -*-
"""
J-7 · 并集覆盖的四段分解：UAV 独占 / UGV 独占 / 两平台共有 / 双盲 L2
=====================================================================
落点   : §5.2（Table~\ref{tab:L2} 之后，与 Fig.~\ref{fig:l2partition} 相邻）
数据源 : results/results_digest.json  →  A_L2_exact[] 的
         C_uav / C_ugv / L2_bestFeasible（N=40 gold envelope，medium clutter，bar targets）
定义   : 并集覆盖 U ≡ 1 - L2（与正文 Theorem 的恒等式同源）。
         四段是 U 与两个单平台量的**精确**代数分解，不是估计：
             shared   = C_uav + C_ugv - U      （两平台都能看到的样本占比）
             uav_only = U - C_ugv              （只有 UAV 能看到）
             ugv_only = U - C_uav              （只有 UGV 能看到）
             L2       = 1 - U                  （两个平台都看不到 = 双盲带）
         四段之和恒等于 1，脚本内建自检。
要说明 : **UGV 的独占贡献在 z_t=5 m 处塌到 0.023、z_t>=10 m 处归零，
         同时共有区从 0.603 塌到 0** ⇒ "空地互补"退化为单平台问题。
         这是 §5.2「Complementarity collapses」一句的可视化。

红线落实
--------
1. **不手打任何数字**：C_uav / C_ugv / L2 全部从 results_digest.json 读；分解由脚本算。
2. **Δ ≠ Δ̄ 无关本图**（本图只涉及覆盖率 C，不涉及规划器高估 Δ）⇒ 图内不出现 Δ 符号。
3. 与 Table~\ref{tab:L2} 的第 4--5 行同源，图内标注该行号以便对账。
4. 四段之和必须逐位为 1.0（浮点容差 1e-9），否则拒绝出图。
5. $L_2$ **越小越好**，且 $L_2=1$ 是失效态 ⇒ 图内标注 (lower is better) / failure state。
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
OUT = os.path.join(ROOT, "figures", "fig_coverage_decomposition")

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def decompose(rows):
    """返回 [(z_t, shared, uav_only, ugv_only, L2), ...]，四段和恒为 1。"""
    out = []
    for r in rows:
        c_uav = r["C_uav"]
        c_ugv = r["C_ugv"]
        L2 = r["L2_bestFeasible"]
        U = 1.0 - L2
        shared = c_uav + c_ugv - U
        uav_only = U - c_ugv
        ugv_only = U - c_uav
        out.append((r["z_t"], shared, uav_only, ugv_only, L2))
    return out


def self_check(rows, dec):
    print("=" * 78)
    print("J-7 自校验（并集分解的代数闭合 + 与 Table~ref{tab:L2} 同源）")
    print("=" * 78)

    ck("N = 40（每条记录）", all(r["n"] == 40 for r in rows))
    ck("目标高度 = {0.3,2,5,10,15}",
       sorted(r["z_t"] for r in rows) == [0.3, 2.0, 5.0, 10.0, 15.0])

    # ① 四段闭合
    worst = max(abs(s + a + g + l - 1.0) for _, s, a, g, l in dec)
    ck("四段之和 ≡ 1（代数闭合）", worst < 1e-9, "max|Σ-1| = %.3e" % worst)

    # ② 四段非负（结构与语义都要求非负）
    nonneg = all(min(s, a, g, l) >= -1e-9 for _, s, a, g, l in dec)
    ck("四段均非负", nonneg)

    # ③ 与 Table~ref{tab:L2} 第 4--5 行（4 位小数）逐位一致
    tab_l2 = {0.3: (0.8247, 0.7503), 2.0: (0.8007, 0.4444),
              5.0: (0.5785, 0.0229), 10.0: (0.0000, 0.0000),
              15.0: (0.0000, 0.0000)}
    bad = []
    for r in rows:
        exp_u, exp_g = tab_l2[r["z_t"]]
        if round(r["C_uav"], 4) != exp_u or round(r["C_ugv"], 4) != exp_g:
            bad.append(r["z_t"])
    ck("C_uav/C_ugv 与 tab:L2 第 4--5 行一致（4 位）", not bad,
       "违例 z=%s" % bad if bad else "5 档逐位相同")

    # ④ UGV 独占贡献的塌缩（本图的核心结论）
    #    ⚠ 诚实性修正（2026-10-17）：UGV 独占贡献在 0.3→2 m 处**微升** +0.0014
    #      （0.1476 → 0.1490），不是全程单调。原因：共享区塌得更快
    #      （0.6028 → 0.2955），UGV 的"补位价值"在 2 m 处反而短暂上升。
    #      ⇒ 断言不可写成"全程单调不增"，必须如实披露这一段（红线 4：不得抹平）。
    ugv_seq = {z: g for z, _, _, g, _ in dec}
    ck("$z_t\\ge2$ m 起 UGV 独占贡献单调不增",
       all(ugv_seq[a] >= ugv_seq[b] for a, b in
           zip([2.0, 5.0, 10.0], [5.0, 10.0, 15.0])),
       " ".join("%.4f" % ugv_seq[z] for z in [2.0, 5.0, 10.0, 15.0]))
    ck("0.3→2 m 处 UGV 独占贡献微升 +0.0014（如实披露，非单调）",
       ugv_seq[2.0] > ugv_seq[0.3] and ugv_seq[2.0] - ugv_seq[0.3] < 0.005,
       "0.1476 → 0.1490 (Δ=+%.4f)" % (ugv_seq[2.0] - ugv_seq[0.3]))
    ck("z_t>=10 m 处 UGV 独占贡献 ≡ 0",
       abs(ugv_seq[10.0]) < 1e-9 and abs(ugv_seq[15.0]) < 1e-9)
    ck("UGV 总覆盖 C_ugv 全程单调不增（0.7503→0）",
       all(rows[i]["C_ugv"] >= rows[i + 1]["C_ugv"] for i in range(len(rows) - 1)),
       " ".join("%.4f" % r["C_ugv"] for r in rows))

    # ⑤ 共有区塌缩（互补性退化的直接证据）
    sh = {z: s for z, s, _, _, _ in dec}
    ck("共有区随 z_t 单调不增",
       all(sh[a] >= sh[b] for a, b in
           zip([0.3, 2.0, 5.0, 10.0], [2.0, 5.0, 10.0, 15.0])),
       " ".join("%.4f" % sh[z] for z in [0.3, 2.0, 5.0, 10.0, 15.0]))
    ck("z_t=5 m 起共有区 ≈ 0（两平台几乎不重叠）",
       all(sh[z] < 1e-6 for z in [5.0, 10.0, 15.0]),
       "z=5: %.6f" % sh[5.0])

    # ⑥ L2 与正文 0.0278 / 0.0503 / 0.3986 / 1.0000 一致
    expL2 = {0.3: 0.0278, 2.0: 0.0503, 5.0: 0.3986, 10.0: 1.0, 15.0: 1.0}
    l2 = {z: l for z, _, _, _, l in dec}
    ck("L2 与正文 0.0278/0.0503/0.3986/1.0000 一致（4 位）",
       all(round(l2[z], 4) == expL2[z] for z in expL2),
       " ".join("%.4f" % l2[z] for z in [0.3, 2.0, 5.0, 10.0, 15.0]))

    print("=" * 78)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 78)


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
C_SHARED = "#4E8FC4"     # 蓝：两平台共有
C_UAV = "#7FB2A8"        # 青绿：仅 UAV
C_UGV = "#E8A33D"        # 橙：仅 UGV（塌缩的主角）
C_L2 = "#A32D2D"         # 红：双盲带


def main():
    with open(os.path.join(EV, "results_digest.json"), encoding="utf-8") as f:
        dig = json.load(f)
    rows = dig["A_L2_exact"]
    dec = decompose(rows)
    self_check(rows, dec)

    zs = [d[0] for d in dec]
    shared = [d[1] for d in dec]
    uav_only = [d[2] for d in dec]
    ugv_only = [d[3] for d in dec]
    L2 = [d[4] for d in dec]
    xlab = ["0.3", "2", "5", "10", "15"]

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.2, 4.5),
                                   gridspec_kw={"width_ratios": [1.30, 1.0]})
    fig.patch.set_facecolor("white")
    x = range(len(zs))
    W = 0.60

    # ---------------- (a) 四段堆叠 ----------------
    b1 = list(uav_only)
    b2 = [uav_only[i] + ugv_only[i] for i in range(len(zs))]
    b3 = [b2[i] + shared[i] for i in range(len(zs))]

    axA.bar(x, b1, W, color=C_UAV, label=r"UAV only ($U-C_{\rm ugv}$)",
            edgecolor="white", linewidth=0.7, zorder=3)
    axA.bar(x, ugv_only, W, bottom=b1, color=C_UGV,
            label=r"UGV only ($U-C_{\rm uav}$)", edgecolor="white",
            linewidth=0.7, zorder=3)
    axA.bar(x, shared, W, bottom=b2, color=C_SHARED,
            label=r"both platforms ($C_{\rm uav}+C_{\rm ugv}-U$)",
            edgecolor="white", linewidth=0.7, zorder=3)
    axA.bar(x, L2, W, bottom=b3, color=C_L2,
            label=r"double-blind $L_2=1-U$ (lower is better)",
            edgecolor="white", linewidth=0.7, zorder=3)

    # 数值标注：段内放得下就放段内，放不下（UGV-only 微块 / 极薄 L2 段）移到上方
    for i in range(len(zs)):
        for v, bot in ((uav_only[i], 0.0), (ugv_only[i], b1[i]),
                       (shared[i], b2[i])):
            if v >= 0.03:
                axA.text(i, bot + v / 2.0, "%.3f" % v, ha="center", va="center",
                         fontsize=8.0,
                         color="white" if v >= 0.12 else AX_TXT,
                         fontweight="bold" if v >= 0.12 else "normal", zorder=5)
        if 0.0 < ugv_only[i] < 0.03:
            # 橙块太薄放不下文字 ⇒ 标到段上方（**恰为 0 时不标**，
            # 避免在 z_t>=10 m 的整块红柱上留下不可读的暗色 "0.000"）
            axA.text(i, b1[i] + ugv_only[i] + 0.012, "%.3f" % ugv_only[i],
                     ha="center", va="bottom", fontsize=7.6, color="#8A5A00",
                     zorder=6)
        if L2[i] >= 0.999:
            axA.text(i, 1.014, "$L_2=1$" "\n" "failure state", ha="center",
                     va="bottom", fontsize=7.3, color="#7A1F1F", zorder=6,
                     linespacing=1.25)
        elif L2[i] < 0.07:
            axA.text(i, b3[i] + 0.009, "%.3f" % L2[i], ha="center",
                     va="bottom", fontsize=7.8, color="#7A1F1F", zorder=5)
        else:
            axA.text(i, b3[i] - L2[i] / 2.0, "%.3f" % L2[i], ha="center",
                     va="center", fontsize=8.0, color="white",
                     fontweight="bold", zorder=5)

    axA.set_xticks(list(x))
    axA.set_xticklabels(xlab)
    axA.set_xlabel(r"target height $z_t$ (m)", fontsize=9.4, color=AX_SUB)
    axA.set_ylabel("share of samples", fontsize=9.2, color=AX_SUB)
    axA.set_ylim(0, 1.36)
    axA.set_yticks([0.0, 0.25, 0.5, 0.75, 1.0])
    axA.set_title("(a) Exact four-way split of the sample space "
                  "($N=40$, ceiling $8$ m, best feasible station)",
                  fontsize=9.8, color=AX_TXT, pad=7)
    axA.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=7.7, loc="upper center", ncol=2, framealpha=0.95,
               borderaxespad=0.3, columnspacing=1.4, handlelength=1.6)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.6, colors=AX_SUB)

    # 说明：柱内的四段数字已足够表达塌缩，(a) 不再另加箭头批注（会压住柱体与数值）；
    # 叙事由 (b) 与图注承担。

    # ---------------- (b) 两条关键曲线 ----------------
    axB.plot(x, ugv_only, "-o", color=C_UGV, markersize=6.5, linewidth=2.0,
             label=r"UGV only ($U-C_{\rm uav}$)", zorder=5)
    axB.plot(x, shared, "-s", color=C_SHARED, markersize=6.0, linewidth=2.0,
             label=r"both platforms", zorder=4)
    axB.plot(x, L2, "--^", color=C_L2, markersize=6.0, linewidth=1.6,
             label=r"double-blind $L_2$", zorder=3)
    for i in range(len(zs)):
        axB.annotate("%.3f" % ugv_only[i], xy=(i, ugv_only[i]),
                     xytext=(0, 9), textcoords="offset points", ha="center",
                     fontsize=8.2, color="#8A5A00")
    axB.set_xticks(list(x))
    axB.set_xticklabels(xlab)
    axB.set_xlabel(r"target height $z_t$ (m)", fontsize=9.4, color=AX_SUB)
    axB.set_ylabel("share of samples", fontsize=9.2, color=AX_SUB)
    axB.set_ylim(-0.05, 1.09)
    axB.set_title("(b) Complementarity collapses:\n"
                  "UGV-only and shared samples both go to zero",
                  fontsize=9.8, color=AX_TXT, pad=7)
    axB.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    axB.legend(fontsize=8.2, loc="upper left", framealpha=0.95)

    # 诚实披露：0.3 → 2 m 处 UGV 独占贡献微升（不是全程单调）
    axB.annotate(r"$+0.0014$: UGV-only ticks up at $2$ m" "\n"
                 "\u2014 the shared block falls faster",
                 xy=(1.0, ugv_only[1]), xytext=(1.62, 0.335), fontsize=7.9,
                 color="#8A5A00", ha="left", va="center",
                 arrowprops=dict(arrowstyle="->", color="#8A5A00",
                                 linewidth=0.9, linestyle="--"))
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.6, colors=AX_SUB)

    fig.text(0.5, 0.006,
             "All four segments are an exact algebraic split of the same union coverage "
             "$U=1-L_2$; no value is typed in.\n"
             "Rows 4–5 of the $L_2$ table ($C_{\\mathrm{uav}}$, $C_{\\mathrm{ugv}}$) are the "
             "inputs. At $z_t=0.3$ m the two platforms share $60.3\\%$ and each adds something\n"
             "the other misses — cooperation pays. By $z_t\\geq 5$ m the shared block is $0$ "
             "and the UGV's exclusive contribution falls to $0.023$ then to $0$:\n"
             "air–ground cooperation degenerates to a single-platform problem. The UGV-only "
             "share is NOT monotone — it ticks up by $0.0014$ at $z_t=2$ m, reported as is.",
             ha="center", va="bottom", fontsize=7.7, color=AX_SUB,
             linespacing=1.45)

    fig.subplots_adjust(left=0.062, right=0.985, top=0.865, bottom=0.255,
                        wspace=0.26)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
