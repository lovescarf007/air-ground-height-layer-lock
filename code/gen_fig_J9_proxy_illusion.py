# -*- coding: utf-8 -*-
"""
J-9 · 基线代理的「幻觉」：覆盖率-步数曲线 + 高估量的分解
==========================================================
落点   : §5.2「Three curves」(a) Coverage--steps（正文 L855--860, L878--881）
数据源 : results/compare_baselines/coverage_vs_step.csv（纯仿真 harness，N=24 场景）
         ours = 死区(A2) + UGV 救援上限(A3) + 限高(A4)；
         naive = OA-NBV/DRAGON/GLIDE/RRF/Broyles 的忠实代理（遮挡感知但
                  死区盲 / 限高盲 / 救援上限盲）
要说明 : naive 在第 5 步就封顶在 **0.9915** 并再也不动 —— 一个"几乎全覆盖"的
         账面数字；ours 一路爬到第 26 步停在 **0.8859**。
         两者相差 **+10.56 pp**（相对 +11.9%），这就是规划器以为自己看到的、
         实际并不存在的覆盖。
         更快：达到各自终值 95% 所需步数 ours **14** 步 vs naive **4** 步（3.5×），
         ⇒ 代理不只是报高了，它还**更早地**报高（早收敛到错误答案）。

2026-10-19 harness 修正（UGV 分支接线）
--------------------------------------
`s_compare_baselines.precompute_vis` 原用 `c[2] >= 0.5` 判平台类型，而 UGV 候选
高度为 0.6 ⇒ 25 个 UGV 候选全被送进 `see_uav`，`see_ugv` 调用数为 0 ⇒
A3（UGV 救援上限 7.44 m）与 UGV 俯仰上限从未参与，正文「ours = A2+A3+A4」名不副实。
修复后 ours 终值 0.8750 → **0.8859**，高估 +11.65 pp → **+10.56 pp**
（naive 不受影响，仍为 0.9915）。本图所有数字改为从 CSV 现算，
REF_* 仅作「与正文逐位一致」的闭锁，不再承担写死图面文字的职责。

红线落实
--------
1. **所有数字从 CSV 读**，包括终值 / 差值 / 收敛步数；脚本内建复算与正文比对。
2. **"收敛步数"必须给定义**：本文用「首次达到各自终值 95% 的步数」，
   图内与 caption 都要写出该定义（否则 "14 vs 4" 不可核验）⇒ 脚本内建 95% 复算自检。
3. **措辞红线 F-3（2026-10-19 更新）**：harness 曲线 (b) 修复后为**单调不减**
   （$z_t\\le5$ m 两箱均为 0.0000），但本图 **只画曲线 (a)**，不承担 (b) 的单调性。
4. 必须说明 harness 是 **纯仿真代理**，不是真实规划器复现 ⇒ 图内标注 proxy。
5. 本图不含 $L_2$、$\\Delta$、$\\bar\\Delta$，避免与 Fig.~(c) / Table 口径混淆。
"""

import csv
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
EV = _D("compare_baselines")
OUT = os.path.join(ROOT, "figures", "fig_proxy_illusion")

CONV_FRAC = 0.95          # 收敛判据：达到各自终值的 95%
# ↓ REF_* 只作「与正文逐位一致」的闭锁（2026-10-19 UGV 修复后同步更新）。
#   图面文字一律由 CSV 现算得到，禁止再写死。
REF_GAP_PP = 10.56        # 正文 §5.2(a) / 两图 caption: +10.56 percentage points
REF_REL = 11.9            # 正文: relative +11.9%
REF_OURS_FINAL = 0.8859   # 正文 §5.2(a) / fig:curves(a) / fig:proxyillusion(a)
REF_NAIVE_FINAL = 0.9915  # 同上
REF_STEPS_OURS = 14       # 正文：ours 收敛步数（终值 95% 定义）
REF_STEPS_NAIVE = 4       # 正文：naive 收敛步数
REF_RATIO = 3.5           # 正文：步数比 3.5×

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def load():
    rows = []
    with open(os.path.join(EV, "coverage_vs_step.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append({"step": int(r["step"]),
                         "ours": float(r["ours_mean"]),
                         "ours_std": float(r["ours_std"]),
                         "naive": float(r["naive_mean"]),
                         "naive_std": float(r["naive_std"])})
    rows.sort(key=lambda r: r["step"])
    return rows


def first_step_at(rows, key, frac):
    """首次达到该曲线终值 frac 倍的步数（终值取该曲线最后一步）。"""
    final = rows[-1][key]
    thr = final * frac
    for r in rows:
        if r[key] >= thr:
            return r["step"], final, thr
    return None, final, thr


def self_check(rows):
    print("=" * 78)
    print("J-9 自校验（coverage--steps 与正文 §5.2(a) 逐位一致）")
    print("=" * 78)

    _n = len(rows)
    ck("步数 = 1..%d 连续" % _n, [r["step"] for r in rows] == list(range(1, _n + 1)),
       "n=%d" % _n)

    o_final, n_final = rows[-1]["ours"], rows[-1]["naive"]
    ck("ours 终值 = %.4f" % REF_OURS_FINAL, abs(o_final - REF_OURS_FINAL) < 5e-5,
       "got=%.4f @ step %d" % (o_final, rows[-1]["step"]))
    ck("naive 终值 = %.4f" % REF_NAIVE_FINAL,
       abs(n_final - REF_NAIVE_FINAL) < 5e-5, "got=%.4f" % n_final)

    gap_pp = (n_final - o_final) * 100.0
    ck("高估 = +%.2f pp（正文同口径）" % REF_GAP_PP,
       abs(gap_pp - REF_GAP_PP) < 0.02, "got=%.4f pp" % gap_pp)
    rel = (n_final - o_final) / o_final * 100.0
    ck("相对高估 = +%.1f%%（正文）" % REF_REL, abs(rel - REF_REL) < 0.05,
       "got=%.3f%%" % rel)

    # naive 提前封顶：首次达到终值即不再变化
    n_first = next(r["step"] for r in rows if abs(r["naive"] - n_final) < 1e-12)
    ck("naive 第 %d 步即封顶且此后恒定" % n_first,
       all(abs(r["naive"] - n_final) < 1e-12 for r in rows[n_first - 1:]),
       "first_at=%d" % n_first)

    # ours 单调递增（这条曲线是单调的 —— 只在曲线 (a) 上成立，不涉及曲线 (b)）
    ck("ours 随步数单调不减（仅曲线 (a)）",
       all(rows[i]["ours"] <= rows[i + 1]["ours"] + 1e-12 for i in range(len(rows) - 1)))

    # 收敛步数（定义：首次达到各自终值的 95%）
    so, of, tho = first_step_at(rows, "ours", CONV_FRAC)
    sn, nf, thn = first_step_at(rows, "naive", CONV_FRAC)
    ck("收敛判据 = 终值的 %.0f%%" % (CONV_FRAC * 100), True,
       "thr_ours=%.5f  thr_naive=%.5f" % (tho, thn))
    ck("ours 收敛步数 = %d" % REF_STEPS_OURS, so == REF_STEPS_OURS, "got=%s" % so)
    ck("naive 收敛步数 = %d" % REF_STEPS_NAIVE, sn == REF_STEPS_NAIVE,
       "got=%s" % sn)
    ck("步数比 = %.1f×" % REF_RATIO, abs(so / sn - REF_RATIO) < 1e-12,
       "got=%.3f" % (so / sn))

    # 早期差距：峰值必须落在前段（第 3 步）—— 图内要展示"代理一开始就报高"
    _gaps = [(r["naive"] - r["ours"]) * 100.0 for r in rows]
    _imax = max(range(len(_gaps)), key=lambda i: _gaps[i])
    ck("过报峰值落在早期（第 3 步，> 40 pp）",
       _imax == 2 and _gaps[_imax] > 40.0,
       "peak=%.2f pp @ step %d" % (_gaps[_imax], _imax + 1))

    print("=" * 78)
    if FAIL:
        print("自校验 FAIL %d 项，拒绝出图" % len(FAIL))
        sys.exit(1)
    print("自校验全部通过 → 出图")
    print("=" * 78)
    return o_final, n_final, so, sn


AX_TXT = "#1F2933"
AX_SUB = "#5A6570"
C_OURS = "#2A6099"
C_NAIVE = "#C0563A"


def main():
    rows = load()
    o_final, n_final, so, sn = self_check(rows)

    st = [r["step"] for r in rows]
    ours = [r["ours"] for r in rows]
    ost = [r["ours_std"] for r in rows]
    naive = [r["naive"] for r in rows]
    nst = [r["naive_std"] for r in rows]

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.0, 4.3),
                                   gridspec_kw={"width_ratios": [1.30, 1.0]})
    fig.patch.set_facecolor("white")

    # ---------------- (a) 覆盖率-步数 ----------------
    axA.fill_between(st, [o - s for o, s in zip(ours, ost)],
                     [o + s for o, s in zip(ours, ost)],
                     color=C_OURS, alpha=0.16, linewidth=0, zorder=2)
    axA.fill_between(st, [n - s for n, s in zip(naive, nst)],
                     [n + s for n, s in zip(naive, nst)],
                     color=C_NAIVE, alpha=0.16, linewidth=0, zorder=2)
    axA.plot(st, ours, "-o", color=C_OURS, markersize=3.4, linewidth=2.0,
             label=r"ours (dead zone $+$ rescue ceiling $+$ limit height)",
             zorder=5)
    axA.plot(st, naive, "-s", color=C_NAIVE, markersize=3.4, linewidth=2.0,
             label=r"naive proxy (occlusion-aware, blind to the other three)",
             zorder=4)

    # 终值水平参考线 + 差距括号
    axA.axhline(n_final, color=C_NAIVE, linewidth=0.9, linestyle=":", zorder=3)
    axA.axhline(o_final, color=C_OURS, linewidth=0.9, linestyle=":", zorder=3)
    # 以下文字全部由 CSV 现算（2026-10-19）—— 图内禁止出现写死的数字
    L = len(rows)
    _gap_pp = (n_final - o_final) * 100.0
    _rel = (n_final - o_final) / o_final * 100.0
    _nfrz = next(r["step"] for r in rows if abs(r["naive"] - n_final) < 1e-12)
    axA.annotate("", xy=(L - 0.7, o_final), xytext=(L - 0.7, n_final),
                 arrowprops=dict(arrowstyle="<->", color="#7A2E1E",
                                 linewidth=1.3))
    # 注：用 .format 而非 %-格式化 —— 图内要输出真正的 `\%`（mathtext 的百分号），
    #     而 `%` 格式化会把 `\%$` 里的 `%\` 当成非法转换符。
    _lab_gap = "$+{:.2f}$ pp\n($+{:.1f}\\%$ rel.)".format(_gap_pp, _rel)
    axA.text(L - 1.4, (o_final + n_final) / 2.0, _lab_gap,
             ha="right", va="center", fontsize=8.4, color="#7A2E1E",
             fontweight="bold")
    axA.text(1.4, n_final + 0.012,
             r"naive final $=%.4f$ (frozen from step %d)" % (n_final, _nfrz),
             fontsize=8.0, color=C_NAIVE)
    axA.text(1.4, o_final - 0.055,
             r"ours final $=%.4f$ (step %d)" % (o_final, L),
             fontsize=8.0, color=C_OURS)

    axA.set_xlabel("planning step", fontsize=9.4, color=AX_SUB)
    axA.set_ylabel("reported coverage", fontsize=9.2, color=AX_SUB)
    axA.set_xlim(0.5, L + 0.9)
    axA.set_ylim(0.0, 1.10)
    axA.set_title("(a) The proxy reports coverage it never had "
                  "(simulation harness, $N=24$ scenes, ceiling $8$ m)",
                  fontsize=9.7, color=AX_TXT, pad=7)
    axA.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=7.9, loc="lower right", framealpha=0.95)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.6, colors=AX_SUB)

    # ---------------- (b) 早期幻觉 + 收敛速度 ----------------
    gap = [(n - o) * 100.0 for o, n in zip(ours, naive)]
    axB.plot(st, gap, "-o", color="#7A2E1E", markersize=3.6, linewidth=2.0,
             zorder=5)
    axB.axhline(0, color="#98A0A8", linewidth=1.0)
    gmax = max(gap)
    for s_, g, (dx, dy) in ((3, gap[2], (0, 10)), (5, gap[4], (16, -3)),
                            (so, gap[so - 1], (0, -15))):
        axB.plot([s_], [g], marker="o", markersize=7.5, color="#7A2E1E",
                 markeredgecolor="white", markeredgewidth=1.0, zorder=6)
        axB.annotate("%.1f pp" % g, xy=(s_, g), xytext=(dx, dy),
                     textcoords="offset points", ha="center", fontsize=8.0,
                     color="#7A2E1E")
    axB.axvline(sn, color=C_NAIVE, linewidth=1.2, linestyle="--", zorder=3)
    axB.axvline(so, color=C_OURS, linewidth=1.2, linestyle="--", zorder=3)
    axB.annotate("", xy=(so, gmax * 0.13), xytext=(sn, gmax * 0.13),
                 arrowprops=dict(arrowstyle="<->", color="#1F2933",
                                 linewidth=1.1))
    _lab_steps = ("${}$ vs ${}$ steps to $95\\%$".format(so, sn) + "\n"
                  + "of each own final (${:.1f}\\times$)".format(so / sn))
    axB.text((so + sn) / 2.0, gmax * 0.18, _lab_steps,
             ha="center", fontsize=8.1, color=AX_TXT)
    axB.text(sn + 2.4, gmax * 0.78, r"naive settles at step %d" % sn,
             ha="left", fontsize=8.0, color=C_NAIVE)
    axB.text(so + 0.5, gmax * 0.56,
             r"ours still" "\n" r"climbing at %d" % so,
             ha="left", fontsize=8.0, color=C_OURS)

    axB.set_xlabel("planning step", fontsize=9.4, color=AX_SUB)
    axB.set_ylabel(r"over-claim $\;=$ naive $-$ ours (pp)",
                   fontsize=9.2, color=AX_SUB)
    axB.set_xlim(0.5, L + 0.9)
    axB.set_ylim(-1.5, gmax * 1.19)
    axB.set_title("(b) The over-claim is largest early,\n"
                  "when a planner would still act on it",
                  fontsize=9.7, color=AX_TXT, pad=7)
    axB.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.6, colors=AX_SUB)

    # 坑：本段含图内百分号 `$95\%$`，若用 %-格式化会把 `\%$` 里的 `%$` 当转换符
    #     ⇒ 整段用 .format（相邻字面量会先拼接再取运算符，包一层括号更明确）。
    fig.text(0.5, 0.005,
             ("Both agents run the same CPU-only harness (s_compare_baselines.py). The naive "
              "proxy is a faithful stand-in for occlusion-aware NBV planners — it is not blind\n"
              "to occlusion, it is blind to the dead zone, the limit height and the rescue "
              "ceiling. Convergence step is the first step reaching $95\\%$ of that curve's own\n"
              "final value, which is what makes ${}$ vs ${}$ (${:.1f}\\times$) checkable. "
              "Shaded bands are $\\pm1$ s.d. over $N=24$ scenes. Harness curve (b) "
              "(double-blind vs $z_t$) is monotone\n"
              "non-decreasing at its binning after the 2026-10-19 harness correction, but is "
              "still not used to\nestablish monotonicity in this paper.").format(so, sn, so / sn),
             ha="center", va="bottom", fontsize=7.6, color=AX_SUB,
             linespacing=1.45)

    fig.subplots_adjust(left=0.062, right=0.985, top=0.862, bottom=0.262,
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
