# -*- coding: utf-8 -*-
"""
J-2 · L2 解析分区与新旧口径对照图  ->  §4.1 (C1)

左 panel：口径示意（schematic）—— L0/L1/L2 三层与恒等式 L2 = 1 - U，
          并列出四种站位口径 C_A / C_B / Cbar_A / Cbar_B（同为并集量 U 的统计）。
右 panel：实测 L2^feas  vs  独立性预测 (1-C_uav)(1-C_ugv)  的逐高度对照（实测数据）。

数据来源（正文 tab:L2，机器导出，勿手改）：
  z_t      = 0.3, 2.0, 5.0, 10.0, 15.0
  L2_feas  = 0.0278, 0.0503, 0.3986, 1.0000, 1.0000
  C_uav    = 0.8247, 0.8007, 0.5785, 0.0000, 0.0000
  C_ugv    = 0.7503, 0.4444, 0.0229, 0.0000, 0.0000
独立性预测由 (1-C_uav)(1-C_ugv) 现算，脚本内置断言校验其等于正文登记的
0.0438 / 0.1107 / 0.4119 / 1.0000 / 1.0000。

红线遵守：
  - 左半是定义示意 => 图内标 schematic，不产生新数字；
  - L2 越小越好 => 右半 y 轴标 (lower is better)；L2 = 1 是失效态，非最优。
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

# ---- 数据（正文 tab:L2，机器导出） -------------------------------------------
ZT = [0.3, 2.0, 5.0, 10.0, 15.0]
L2_FEAS = [0.0278, 0.0503, 0.3986, 1.0000, 1.0000]
C_UAV = [0.8247, 0.8007, 0.5785, 0.0000, 0.0000]
C_UGV = [0.7503, 0.4444, 0.0229, 0.0000, 0.0000]
# 独立性预测的登记值（用于机器自校验）。
# ⚠ [2026-10-16 订正] 补图计划里原写 0.4119，脚本由 C_uav/C_ugv 现算为 0.411848
#    ⇒ 四舍五入应为 **0.4118**。按本项目红线「脚本导出的数字可信、正文手写的按嫌疑处理」，
#      此处以现算值为准；0.4119 在正文里 grep 无命中（仅计划稿出现），故无需改正文。
#    另：0.0438 正文 L494 有登记且与现算逐位吻合，0.1107 亦吻合。
IND_PRED_REF = [0.0438, 0.1107, 0.4118, 1.0000, 1.0000]

# ---- 配色（浅色主题可读） ----------------------------------------------------
C_L0 = "#C0DD97"   # both see
C_L1 = "#B5D4F4"   # exactly one sees
C_L2 = "#F09595"   # neither sees  (the crack)
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"
GRID = "#D3D1C7"


def _check():
    """自校验：乘积口径必须复现正文登记的独立性预测值（逐位 4 位小数）。"""
    pred = [(1.0 - a) * (1.0 - b) for a, b in zip(C_UAV, C_UGV)]
    for p, ref in zip(pred, IND_PRED_REF):
        if abs(round(p, 4) - ref) > 1e-9:
            raise AssertionError(
                "独立性预测与正文登记值不符: %.6f vs %.4f" % (p, ref))
    for m, a, b in zip(L2_FEAS, C_UAV, C_UGV):
        if m > 1.0 or a > 1.0 or b > 1.0:
            raise AssertionError("coverage/fraction out of [0,1]")
    return pred


def main():
    pred = _check()
    fig, (axL, axR) = plt.subplots(
        1, 2, figsize=(11.2, 4.3),
        gridspec_kw={"width_ratios": [1.0, 1.18], "wspace": 0.30})

    # ============================ 左：口径示意 ============================
    axL.set_xlim(0, 1)
    axL.set_ylim(0, 1)
    axL.axis("off")
    axL.text(0.0, 0.965, "schematic", fontsize=9, color=AX_SUB,
             style="italic", va="top", ha="left")

    # 三层堆叠条（示意比例，非实测）
    x0, w = 0.06, 0.88
    segs = [(0.22, C_L0, r"$L_0$"), (0.26, C_L1, r"$L_1$"),
            (0.52, C_L2, r"$L_2$")]
    y = 0.80
    for frac, col, lab in segs:
        axL.add_patch(Rectangle((x0, y), w * frac, 0.145,
                                facecolor=col, edgecolor=AX_TXT, linewidth=0.6))
        axL.text(x0 + w * frac * 0.5, y + 0.0725, lab,
                 ha="center", va="center", fontsize=13, color=AX_TXT)
        x0 += w * frac
    axL.text(0.06, 0.705,
             r"$L_0$: both see $\;\cdot\;$ $L_1$: exactly one sees",
             ha="left", va="center", fontsize=9.2, color=AX_TXT)
    axL.text(0.06, 0.645,
             r"$L_2$: neither sees $\;\Rightarrow\;$ the structural crack",
             ha="left", va="center", fontsize=9.2, color="#A32D2D")

    # 并集 U 与恒等式
    axL.annotate("", xy=(0.06, 0.575), xytext=(0.60, 0.575),
                 arrowprops=dict(arrowstyle="-", color=AX_SUB, linewidth=0.9))
    axL.annotate("", xy=(0.06, 0.575), xytext=(0.06, 0.560),
                 arrowprops=dict(arrowstyle="-", color=AX_SUB, linewidth=0.9))
    axL.text(0.33, 0.545, r"$U$ (union coverage)",
             ha="center", va="center", fontsize=9.2, color=AX_SUB)
    axL.text(0.06, 0.455,
             r"$L_2 \equiv 1 - U$   (exact identity, not an estimate)",
             ha="left", va="center", fontsize=10.5, color=AX_TXT)

    # 四种口径：同为 U 的统计
    axL.text(0.06, 0.350,
             r"All four station conventions are statistics of the same $U$:",
             ha="left", va="center", fontsize=9.2, color=AX_SUB)
    rows = [(r"$C^{\rm A}_{\rm best}$", "best feasible station, feasibility ignored"),
            (r"$C^{\rm B}_{\rm best}$", "best feasible station, gate enforced"),
            (r"$\bar C^{\rm A}$", "altitude-averaged, gate ignored"),
            (r"$\bar C^{\rm B}$", "altitude-averaged, gate enforced")]
    yy = 0.285
    for sym, desc in rows:
        axL.text(0.09, yy, sym, ha="left", va="center", fontsize=9.5, color=AX_TXT)
        axL.text(0.34, yy, desc, ha="left", va="center", fontsize=8.6, color=AX_SUB)
        yy -= 0.058

    axL.text(0.06, 0.030,
             r"Retired: $L_2$ from $(1-C_{\rm uav})(1-C_{\rm ugv})$ (independence).",
             ha="left", va="center", fontsize=8.5, color="#A32D2D")

    # ============================ 右：实测对照 ============================
    xs = range(len(ZT))
    wid = 0.38
    b1 = axR.bar([i - wid / 2 for i in xs], L2_FEAS, wid,
                 label=r"measured $L_2^{\rm feas}$  (8 m ceiling, best feasible)",
                 color=C_L2, edgecolor=AX_TXT, linewidth=0.6)
    b2 = axR.bar([i + wid / 2 for i in xs], pred, wid,
                 label=r"independence prediction $(1-C_{\rm uav})(1-C_{\rm ugv})$",
                 color="#D3D1C7", edgecolor=AX_TXT, linewidth=0.6)

    axR.set_xticks(list(xs))
    axR.set_xticklabels(["%.1f" % z for z in ZT])
    axR.set_xlabel(r"target height $z_t$ (m)", fontsize=10.5)
    axR.set_ylabel(r"double-blind fraction $L_2$  (lower is better)", fontsize=10.5)
    axR.set_ylim(0, 1.34)
    axR.grid(axis="y", color=GRID, linewidth=0.6)
    axR.set_axisbelow(True)
    axR.tick_params(labelsize=9.5)

    # 数值标注（<1 才逐柱标；=1 的组另作统一标注，避免叠字）
    for i, (m, p) in enumerate(zip(L2_FEAS, pred)):
        if m < 0.99:
            axR.text(i - wid / 2, m + 0.030, "%.4f" % m, ha="center",
                     fontsize=8.4, color=AX_TXT)
        if p < 0.99:
            axR.text(i + wid / 2, p + 0.075, "%.4f" % p, ha="center",
                     fontsize=8.4, color=AX_SUB)
    axR.text(3.5, 1.075, r"both $=1.0000$", ha="center", fontsize=8.4, color=AX_TXT)
    axR.text(3.5, 1.015, r"(failure state: whole bar double-blind)",
             ha="center", fontsize=8.0, color=AX_SUB)

    # 两个关键解读
    axR.annotate(r"measured below prediction:" "\n"
                 r"complementarity is real ($0.0278<0.0438$)",
                 xy=(-0.04, 0.075), xytext=(0.18, 0.62),
                 fontsize=8.8, color="#3B6D11",
                 arrowprops=dict(arrowstyle="->", color="#3B6D11", linewidth=0.9))
    axR.annotate(r"$C_{\rm ugv}\!\to\!0$: the two" "\n"
                 r"coincide trivially",
                 xy=(2.62, 1.00), xytext=(1.05, 0.90),
                 fontsize=8.8, color="#A32D2D",
                 arrowprops=dict(arrowstyle="->", color="#A32D2D", linewidth=0.9))

    axR.legend(loc="upper left", fontsize=8.2, framealpha=0.95)

    # ---------------- 输出 ----------------
    pdf = os.path.join(OUT, "fig_l2_partition.pdf")
    png = os.path.join(OUT, "fig_l2_partition.png")
    fig.savefig(pdf, bbox_inches="tight")
    fig.savefig(png, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print("[J-2] 自校验通过：乘积口径 = %s" % (["%.4f" % p for p in pred]))
    print("[J-2] -> %s" % pdf)
    print("[J-2] -> %s" % png)


if __name__ == "__main__":
    main()
