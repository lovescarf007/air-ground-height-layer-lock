# -*- coding: utf-8 -*-
"""
J-8 · 盲区成因三分解：cov（两平台都在视锥外）/ occ（两平台都被遮挡）/ mix（一各一）
====================================================================================
落点   : §5.2「Cause of the band: geometry, not occlusion.」（正文 L521--529）
数据源 : results/results_digest.json → A_L2_exact[] 的 cov_frac / occ_frac（N=40）
         mix = 1 - cov - occ（脚本算，不手打）
要说明 : 低目标处三种成因**混杂**（z_t=0.3: cov 0.353 / occ 0.294 / mix 0.353；
         z_t=2: 0.211 / 0.158 / 0.632）；
         从 z_t=5 m 起 occ **恒为 0**，盲区的 89--91% 是 cov 型
         ⇒ 目标不是被障碍挡住，而是落在**两个视锥之外** ⇒ 换/加大传感器救不回来。
         ⚠ 这是对被广泛默认的「盲区 = 遮挡」直觉的直接反驳，也是 §5.2 的核心论据。

红线落实
--------
1. **mix 不手打**：由 1-cov-occ 现算；三段之和恒为 1，脚本自检。
2. **occ 在低目标处非零必须如实展示**：正文 L523--524 只写了 $z_t\\ge10$ m 的情况，
   本图把 $z_t=0.3/2$ m 的 occ=0.29/0.16 一起画出 ⇒ caption 必须交代，
   否则「occ = 0」会被误读成全高度成立（**新增诚实披露，不是新结论**）。
3. 与 Table~\ref{tab:ablation} 的传感器消融是**同一结论的两条证据**：
   本图说"成因是视锥外不是遮挡"，消融说"加大 FOV 也救不回" ⇒ 图内交叉引用。
4. 不出现 $\\Delta$、$\\bar\\Delta$（本图与规划器高估无关）。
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
OUT = os.path.join(ROOT, "figures", "fig_blind_causes")

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def self_check(rows):
    print("=" * 78)
    print("J-8 自校验（盲区成因三分解 + 与正文 §5.2 措辞一致）")
    print("=" * 78)

    ck("N = 40（每条记录）", all(r["n"] == 40 for r in rows))
    ck("目标高度 = {0.3,2,5,10,15}",
       sorted(r["z_t"] for r in rows) == [0.3, 2.0, 5.0, 10.0, 15.0])

    # ① 三段闭合
    worst = max(abs(1.0 - r["cov_frac"] - r["occ_frac"] - (1 - r["cov_frac"] - r["occ_frac"]))
                for r in rows)
    ck("cov + occ + mix ≡ 1（代数闭合）", worst < 1e-12, "max|Σ-1| = %.3e" % worst)

    # ② 三段非负
    ok = all(r["cov_frac"] >= -1e-12 and r["occ_frac"] >= -1e-12
             and (1 - r["cov_frac"] - r["occ_frac"]) >= -1e-12 for r in rows)
    ck("cov / occ / mix 均非负", ok)

    # ③ 正文核心断言：z_t>=10 时 cov ∈ [0.89,0.91] 且 occ ≡ 0
    hi = [r for r in rows if r["z_t"] >= 10.0]
    # ⚠ 诚实性修正（2026-10-17）：cov(10)=0.9107 **略超** 0.91，正文写作
    #   "0.89--0.91" 是两位四舍五入（0.9107→0.91）。断言必须用同样的舍入口径，
    #   否则守卫会因 0.0007 的差而误报；图内阴影带也相应放宽到 0.915。
    ck("z_t>=10 m: cov 两位舍入 ∈ [0.89, 0.91]（正文 0.89--0.91）",
       all(0.89 <= round(r["cov_frac"], 2) <= 0.91 for r in hi),
       " ".join("%.4f(→%.2f)" % (r["cov_frac"], round(r["cov_frac"], 2))
                for r in hi))
    ck("cov 原始值不超 0.915（未舍入上界）",
       all(r["cov_frac"] <= 0.915 for r in rows),
       "max=%.4f" % max(r["cov_frac"] for r in rows))
    ck("z_t>=10 m: occ ≡ 0", all(abs(r["occ_frac"]) < 1e-12 for r in hi))

    # ④ 诚实披露：低目标处 occ **非零**（正文只写了 z_t>=10 的情形）
    lo = {r["z_t"]: r["occ_frac"] for r in rows}
    ck("低目标处 occ 非零（如实披露，不得抹平）",
       lo[0.3] > 0.05 and lo[2.0] > 0.05,
       "occ(0.3)=%.4f  occ(2)=%.4f" % (lo[0.3], lo[2.0]))
    ck("occ 随 z_t 单调不增（z>=5 起归零）",
       all(lo[a] >= lo[b] for a, b in
           zip([0.3, 2.0, 5.0, 10.0], [2.0, 5.0, 10.0, 15.0])),
       " ".join("%.4f" % lo[z] for z in [0.3, 2.0, 5.0, 10.0, 15.0]))

    # ⑤ cov 序列与正文 0.353/0.211/0.891/0.911/0.898（tab:L2 末行）一致
    exp_cov = {0.3: 0.3529, 2.0: 0.2105, 5.0: 0.8911, 10.0: 0.9107, 15.0: 0.8977}
    bad = [r["z_t"] for r in rows if abs(r["cov_frac"] - exp_cov[r["z_t"]]) > 5e-5]
    ck("cov 与 tab:L2 末行 0.353/0.211/0.891/0.911/0.898 一致", not bad,
       "违例 z=%s" % bad if bad else "5 档逐位相同")

    # ⑥ 断言：从 z_t=5 起，cov 型占绝对多数（> 0.85）
    ck("z_t>=5 m: cov 型 > 0.85（主导成因）",
       all(r["cov_frac"] > 0.85 for r in rows if r["z_t"] >= 5.0),
       " ".join("%.3f" % r["cov_frac"] for r in rows if r["z_t"] >= 5.0))

    print("=" * 78)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 78)


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
C_COV = "#2A6099"     # 蓝：cov（两视锥之外）→ 本文主张的成因
C_OCC = "#8A8F98"     # 灰：occ（都被遮挡）→ 被排除的直觉
C_MIX = "#D9B168"     # 黄：mix（一各一）


def main():
    with open(os.path.join(EV, "results_digest.json"), encoding="utf-8") as f:
        dig = json.load(f)
    rows = dig["A_L2_exact"]
    self_check(rows)

    rows = sorted(rows, key=lambda r: r["z_t"])
    zs = [r["z_t"] for r in rows]
    cov = [r["cov_frac"] for r in rows]
    occ = [r["occ_frac"] for r in rows]
    mix = [1.0 - c - o for c, o in zip(cov, occ)]
    xlab = ["0.3", "2", "5", "10", "15"]
    x = range(len(zs))

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.0, 4.3),
                                   gridspec_kw={"width_ratios": [1.18, 1.0]})
    fig.patch.set_facecolor("white")
    W = 0.58

    # ---------------- (a) 三段堆叠 ----------------
    b1 = list(cov)
    b2 = [cov[i] + occ[i] for i in range(len(zs))]
    axA.bar(x, cov, W, color=C_COV,
            label="cov: outside BOTH frusta", edgecolor="white",
            linewidth=0.7, zorder=3)
    axA.bar(x, occ, W, bottom=b1, color=C_OCC,
            label="occ: occluded for BOTH", edgecolor="white",
            linewidth=0.7, zorder=3)
    axA.bar(x, mix, W, bottom=b2, color=C_MIX,
            label="mix: one of each", edgecolor="white", linewidth=0.7,
            zorder=3)
    for i in range(len(zs)):
        for v, bot, col in ((cov[i], 0, "white"), (occ[i], b1[i], AX_TXT),
                            (mix[i], b2[i], AX_TXT)):
            if v >= 0.085:
                axA.text(i, bot + v / 2.0, "%.3f" % v, ha="center", va="center",
                         fontsize=8.2, color=col,
                         fontweight="bold" if v >= 0.3 else "normal", zorder=5)
            elif v >= 0.005:
                axA.text(i, bot + v + 0.022, "%.3f" % v, ha="center",
                         va="bottom", fontsize=7.4, color="#3A4048", zorder=5)

    axA.set_xticks(list(x))
    axA.set_xticklabels(xlab)
    axA.set_xlabel(r"target height $z_t$ (m)", fontsize=9.4, color=AX_SUB)
    axA.set_ylabel("share of the double-blind set", fontsize=9.2, color=AX_SUB)
    axA.set_ylim(0, 1.29)
    axA.set_yticks([0.0, 0.25, 0.5, 0.75, 1.0])
    axA.set_title("(a) Why a sample is blind ($N=40$, ceiling $8$ m)",
                  fontsize=9.8, color=AX_TXT, pad=7)
    axA.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=7.7, loc="upper center", ncol=3, framealpha=0.95,
               borderaxespad=0.3, columnspacing=1.1, handlelength=1.3)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.6, colors=AX_SUB)

    # occ 归零的批注（放在柱顶之上的窄带，避免压住满高柱体）
    axA.text(3.5, 1.030, r"occ $\equiv 0$ from $z_t=5$ m on" "\n"
             r"$\Rightarrow$ cov is the whole story",
             fontsize=7.8, color="#123A63", ha="center", va="bottom",
             linespacing=1.3, zorder=6)

    # ---------------- (b) cov 占比 vs z_t（正文断言的量化） ----------------
    axB.axhspan(0.89, 0.915, facecolor="#E6EEF7", zorder=0)
    axB.plot(x, cov, "-o", color=C_COV, markersize=7, linewidth=2.1, zorder=5)
    axB.plot(x, occ, "--s", color=C_OCC, markersize=6, linewidth=1.6,
             label=r"occ", zorder=4)
    axB.plot(x, mix, ":^", color="#B8912F", markersize=6, linewidth=1.6,
             label=r"mix", zorder=3)
    for i in range(len(zs)):
        axB.annotate("%.3f" % cov[i], xy=(i, cov[i]), xytext=(0, 10),
                     textcoords="offset points", ha="center", fontsize=8.4,
                     color="#123A63")
    axB.text(4.32, 0.905, r"$0.89$–$0.91$", fontsize=8.2, color="#2A6099",
             ha="right")
    axB.set_xticks(list(x))
    axB.set_xticklabels(xlab)
    axB.set_xlabel(r"target height $z_t$ (m)", fontsize=9.4, color=AX_SUB)
    axB.set_ylabel("share of the double-blind set", fontsize=9.2, color=AX_SUB)
    axB.set_ylim(-0.05, 1.12)
    axB.set_title("(b) The band is a field-of-view fact,\nnot an occlusion fact",
                  fontsize=9.8, color=AX_TXT, pad=7)
    axB.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    axB.legend([r"cov (outside both frusta)", r"occ (occluded)", r"mix"],
               fontsize=8.2, loc="center right", framealpha=0.95)
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.6, colors=AX_SUB)

    fig.text(0.5, 0.005,
             "Blind samples are of three kinds: both platforms occluded (occ), both outside "
             "their fields of view (cov), or one of each (mix); "
             "mix $=1-\\mathrm{cov}-\\mathrm{occ}$.\n"
             "occ is NOT zero everywhere — it is $0.294$ at $z_t=0.3$ m and $0.158$ at "
             "$2$ m, where the ground sight line grazes the clutter — but it is exactly $0$\n"
             "from $z_t=5$ m on, where cov accounts for $89$–$91\\%$ of the blind set. The band "
             "is therefore a height-layer / field-of-view fact, which is why no admissible\n"
             "change of sensor field of view can close it.",
             ha="center", va="bottom", fontsize=7.7, color=AX_SUB,
             linespacing=1.45)

    fig.subplots_adjust(left=0.062, right=0.985, top=0.868, bottom=0.250,
                        wspace=0.24)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for ext in ("pdf", "png"):
        p = OUT + "." + ext
        fig.savefig(p, dpi=170, facecolor="white",
                    bbox_inches="tight" if ext == "png" else None)
        print("wrote", p, os.path.getsize(p), "bytes")
    plt.close(fig)


if __name__ == "__main__":
    main()
