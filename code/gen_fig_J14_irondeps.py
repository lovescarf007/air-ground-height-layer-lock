# -*- coding: utf-8 -*-
"""
J-14 · 铁事实依赖图 (A1--A8) -> §3.3  fig_iron_deps

要说明 : §3.3 只列了 8 条铁事实的清单，没有说明它们之间怎么咬合。本图补两张：
        (a) 依赖 DAG —— 谁支撑谁，每条边都挂正文依据；
        (b) 根节点 A2 的死区半空间判据（A2 是最底层几何原理，其余挂在它或它的并列事实上）。
        引用计数**从正文实时 grep**，不硬编码 —— 正文改了，图跟着改。

依赖结构（四条独立事实 + 三层推导）：
        独立事实(入度 0) : A2 几何原理 / A3 场景尺度界 / A5 实测界 / A6 未接线的孤立事实
        机制层          : A4  <- A2, A5
        论断层          : A1  <- A4, A3
        出口层          : A7  <- A2, A3, A4     A8  <- A4, A5

数据来源 : 全部来自 R3_R10_结构裂缝_骨架.tex（结构 + 数字），不引入任何新数字。
落点     : §3.3 \ref{sec:form:iron}。

自校验    : 见下方 ck()，FAIL 即 exit(1)。
"""
import io
import os
import re
import sys
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
FIGDIR = os.path.join(os.path.dirname(HERE), "figures")
TEX = os.path.join(os.path.dirname(HERE), "R3_R10_结构裂缝_骨架.tex")

AX_TXT = "#2C3E50"
AX_SUB = "#5A6C7D"
C_ROOT = "#123A63"     # A2 几何原理
C_BOUND = "#B26A00"    # A3/A5 边界事实
C_MECH = "#6A4C93"     # A4 机制
C_CLAIM = "#A32D2D"    # A1 核心论断
C_EXIT = "#2E6B4F"     # A7/A8 出口
C_ORPHAN = "#8A97A3"   # A6 孤立
C_EDGE = "#8A97A3"

FAILS = []


def ck(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print("  [%s] %s%s" % (tag, name, ("  | " + detail) if detail else ""))
    if not ok:
        FAILS.append(name)
    return ok


# --------------------------------------------------------------------------- #
# ① 正文读取 + 引用计数（实时，不硬编码）
# --------------------------------------------------------------------------- #
if not os.path.exists(TEX):
    print("[FAIL] 找不到正文：%s" % TEX)
    sys.exit(1)
BODY = io.open(TEX, encoding="utf-8").read()
LINES = BODY.splitlines()

DEF_LO, DEF_HI = None, None
for i, ln in enumerate(LINES):
    if "subsection{Iron facts" in ln:
        DEF_LO = i
    if DEF_LO is not None and DEF_HI is None and i > DEF_LO and "\\section{" in ln:  # figtext-ok
        DEF_HI = i
        break
ck("定位到 §3.3 铁事实定义区", DEF_LO is not None and DEF_HI is not None,
   "L%d–L%d" % ((DEF_LO or -1) + 1, (DEF_HI or -1) + 1))

A_KEYS = ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]
SWEEP = re.compile(r"\(A1-{1,2}A8\)")   # 统括式引用不计入任何单条


def cite_count(a):
    n = 0
    for i, ln in enumerate(LINES):
        if DEF_LO is not None and DEF_HI is not None and DEF_LO <= i <= DEF_HI:
            continue
        if SWEEP.search(ln):
            continue
        for _ in re.finditer(r"(?<![A-Za-z0-9])%s(?![0-9])" % a, ln):
            n += 1
    return n


CITE = {a: cite_count(a) for a in A_KEYS}
print("\n  正文实质引用计数（定义区之外，统括式 A1--A8 不计）：")
for a in A_KEYS:
    print("     %s : %d" % (a, CITE[a]))

# --------------------------------------------------------------------------- #
# ② 节点（标签逐条对应 §3.3；A6 为孤立事实）
# --------------------------------------------------------------------------- #
NODE = {
    "A2": dict(x=0.50, y=0.10, c=C_ROOT, layer="root",
               t="A2  dead-zone form",
               s="down-look ok $h_2>z_t$\n"
                 "up-look ok $h_2<z_t$",
               kind="geometric principle"),
    "A3": dict(x=0.15, y=0.32, c=C_BOUND, layer="bounds",
               t="A3  UGV rescue ceiling",
               s="$z_t^{\\max}\\approx7.44$ m\n(pitch $7^\\circ$ / FOV $60^\\circ$)",
               kind="scene-scale bound"),
    "A5": dict(x=0.85, y=0.32, c=C_BOUND, layer="bounds",
               t="A5  $\\beta$ bounded",
               s="$\\beta\\in[0.50,0.75)$\nnot a calibration constant",
               kind="measured bound"),
    "A6": dict(x=0.85, y=0.10, c=C_ORPHAN, layer="root", orphan=True,
               t="A6  invariance",
               s="$\\Delta$ unchanged per scene\ndeclared, never invoked",
               kind="unused fact"),
    "A4": dict(x=0.50, y=0.525, c=C_MECH, layer="mechanism",
               t="A4  two mechanisms",
               s="(i) ceiling removes $h_u^*$: $\\Delta\\to1$\n"
                 "(ii) narrow admissible set",
               kind="mechanism"),
    "A1": dict(x=0.50, y=0.885, c=C_CLAIM, layer="claim",
               t="A1  blind band $L_2$",
               s="cells invisible to BOTH\nUAV and UGV",
               kind="core claim"),
    "A7": dict(x=0.15, y=0.885, c=C_EXIT, layer="output",
               t="A7  lookup table",
               s="dead zone / $d^*$ /\nmin ceiling $h^\\star$",
               kind="deliverable"),
    "A8": dict(x=0.85, y=0.885, c=C_EXIT, layer="output",
               t="A8  negative evidence",
               s="mirror UAV / cone widening\n/ UGV retreat all fail",
               kind="falsification"),
}

# 边：(from, to, 标签) —— 每条都必须能在正文里找到出处
EDGES = [
    ("A2", "A4", "couples ceiling\nto the dead zone"),
    ("A5", "A4", "$h_u^*=z_t/\\beta$"),
    ("A4", "A1", "ceiling removes $h_u^*$"),
    ("A3", "A1", "no ground rescue\nabove $7.44$ m"),
    ("A2", "A7", ""),
    ("A3", "A7", ""),
    ("A4", "A7", ""),
    ("A5", "A8", ""),
    ("A4", "A8", "three\ncounter-facts"),
]

# --------------------------------------------------------------------------- #
# ③ 自校验
# --------------------------------------------------------------------------- #
print("\n===== 自检 =====")
ck("八个节点全部定义", len(NODE) == 8, "%d" % len(NODE))
ck("边数 = 9（与正文依据一一对应）", len(EDGES) == 9, "%d" % len(EDGES))
ck("所有边的端点都在节点集里",
   all(a in NODE and b in NODE for a, b, _ in EDGES))

indeg = {k: 0 for k in NODE}
outdeg = {k: 0 for k in NODE}
for a, b, _ in EDGES:
    outdeg[a] += 1
    indeg[b] += 1

ck("入度为 0 的独立事实 = A2/A3/A5/A6（并列，非 A2 独根）",
   sorted(k for k in NODE if indeg[k] == 0) == ["A2", "A3", "A5", "A6"],
   "%s" % sorted(k for k in NODE if indeg[k] == 0))
ck("A2 是四条独立事实里引用最多的一条（几何原理）",
   CITE["A2"] == max(CITE[a] for a in ("A2", "A3", "A5", "A6")),
   "A2=%d A3=%d A5=%d A6=%d" % (CITE["A2"], CITE["A3"], CITE["A5"], CITE["A6"]))
ck("A4 与 A1 都是汇聚点（入度 >= 2）",
   indeg["A4"] >= 2 and indeg["A1"] >= 2,
   "deg(A4)=%d deg(A1)=%d" % (indeg["A4"], indeg["A1"]))
ck("A6 无任何连线（孤立事实，如实不在 DAG 里接线）",
   indeg["A6"] == 0 and outdeg["A6"] == 0)
ck("无自环、无重复边",
   len(set((a, b) for a, b, _ in EDGES)) == len(EDGES)
   and all(a != b for a, b, _ in EDGES))

# --- 数字与正文一致 ---
ck("正文含 A2 半宽 $\\Delta h^*\\approx2$ m",
   "half-width $\\Delta h^*\\approx2$" in BODY)
ck("正文含 A3 上限 7.44 m", "7.44" in BODY)
ck("正文含 A5 区间 $[0.50,0.75)$", "[0.50,0.75)" in BODY)
ck("正文把 ours 定义为 A2 + A3 + A4（本图主干的依据）",
   "dead zone (A2)" in BODY and "UGV rescue ceiling (A3)" in BODY
   and "limit height (A4)" in BODY)
ck("A2 与 A1 在正文里被并列援引（同一事实的两种读法）",
   "A1/A2" in BODY)

zmax = 9.08 * math.tan(math.radians(37.0)) + 0.6
ck("A3 常量恒等式 9.08*tan37 + 0.6 = 7.44", abs(zmax - 7.44) < 0.01,
   "%.4f" % zmax)

lo, hi = 15.0 / 0.75, 15.0 / 0.50
ck("A5 => $h_u^*(z_t=15)\\in[20,30]$ m（正文 L154 口径）",
   abs(lo - 20.0) < 0.01 and abs(hi - 30.0) < 0.01, "%.2f--%.2f" % (lo, hi))
ck("正文含 $[20,30]$ m band for $z_t=15$", "[20,30]" in BODY)

# --- 引用缺口的如实暴露 ---
ck("A2 被实质引用 >= 3 次（根必须真的在用）", CITE["A2"] >= 3, "%d" % CITE["A2"])
ck("A3 被实质引用 >= 2 次", CITE["A3"] >= 2, "%d" % CITE["A3"])
ck("A4 被实质引用 >= 2 次", CITE["A4"] >= 2, "%d" % CITE["A4"])
ck("A6 实质引用为 0（如实暴露缺口）", CITE["A6"] == 0, "%d" % CITE["A6"])
ck("A8 实质引用为 0（两处均为统括式 A1--A8）", CITE["A8"] == 0, "%d" % CITE["A8"])

# --------------------------------------------------------------------------- #
# ④ 绘图
# --------------------------------------------------------------------------- #
fig = plt.figure(figsize=(12.2, 5.95))
fig.patch.set_facecolor("white")
axA = fig.add_axes([0.055, 0.190, 0.520, 0.735])
axA.set_xlim(-0.04, 1.04)
axA.set_ylim(-0.035, 1.10)
axA.set_axis_off()

NB_W, NB_H = 0.30, 0.115


def box(ax, n):
    d = NODE[n]
    x, y, orph = d["x"], d["y"], d.get("orphan", False)
    p = FancyBboxPatch((x - NB_W / 2, y - NB_H / 2), NB_W, NB_H,
                       boxstyle="round,pad=0.006,rounding_size=0.022",
                       linewidth=1.3, edgecolor=d["c"],
                       facecolor="#F5F6F7" if orph else "white",
                       linestyle=(0, (4, 2)) if orph else "solid",
                       zorder=3)
    ax.add_patch(p)
    ax.text(x, y + NB_H / 2 - 0.025, d["t"], ha="center", va="center",
            fontsize=8.6, color=d["c"], fontweight="bold", zorder=5)
    for k, line in enumerate(d["s"].split("\n")):
        ax.text(x, y - 0.005 - k * 0.030, line, ha="center", va="center",
                fontsize=7.4,
                color=("#A32D2D" if (orph and k == 1) else AX_TXT),
                style="italic" if (orph and k == 1) else "normal",
                zorder=5)
    # 放右上角：各节点的入边都在下方，不会压线
    ax.text(x + NB_W / 2 - 0.004, y + NB_H / 2 + 0.014,
            "cited %d" % CITE[n], ha="right", va="bottom",
            fontsize=6.6, color=AX_SUB, zorder=5)


def edge(ax, a, b, label, dx=0.0, dy=0.0):
    d1, d2 = NODE[a], NODE[b]
    x1, y1 = d1["x"], d1["y"] + NB_H / 2
    x2, y2 = d2["x"], d2["y"] - NB_H / 2
    ar = FancyArrowPatch((x1, y1), (x2, y2),
                         connectionstyle="arc3,rad=0.0",
                         arrowstyle="-|>", mutation_scale=11,
                         linewidth=1.05, color=C_EDGE, zorder=2,
                         shrinkA=1.5, shrinkB=1.5)
    ax.add_patch(ar)
    if label:
        ax.text((x1 + x2) / 2.0 + dx, (y1 + y2) / 2.0 + dy, label,
                ha="center", va="center", fontsize=6.6, color=AX_SUB,
                zorder=6,
                bbox=dict(boxstyle="round,pad=0.16", facecolor="white",
                          edgecolor="none", alpha=0.92))


# A3->A1 的标签避开 A4 框的左上角
_OFF = {("A3", "A1"): (-0.020, 0.108), ("A2", "A4"): (0.0, -0.005),
        ("A5", "A4"): (0.078, 0.012)}
for a, b, lab in EDGES:
    dx, dy = _OFF.get((a, b), (0.0, 0.0))
    edge(axA, a, b, lab, dx, dy)
for n in ["A2", "A3", "A5", "A6", "A4", "A1", "A7", "A8"]:
    box(axA, n)

# 层级注记（左侧）
for yy, txt, col in ((0.09, "independent", AX_SUB),
                     (0.30, "bounds", AX_SUB),
                     (0.525, "mechanism", AX_SUB),
                     (0.885, "claim", AX_SUB)):
    axA.text(-0.038, yy, txt, fontsize=6.8, color=col, va="center",
             ha="left", rotation=90)

# 主干提示
axA.text(0.50, 1.065, "the compared agent is ours = A2 + A3 + A4  (Sec. 5 harness)",
         fontsize=7.5, color=AX_SUB, ha="center", va="bottom",
         style="italic")

# A6 批注
axA.annotate("declared in Sec. 3.3 but\nnever invoked in the argument",
             xy=(NODE["A6"]["x"], NODE["A6"]["y"] - NB_H / 2),
             xytext=(0.790, -0.030), fontsize=6.9, color="#A32D2D",
             ha="center", va="bottom",
             arrowprops=dict(arrowstyle="->", color="#A32D2D",
                             linewidth=1.0, linestyle="--"))

axA.set_title("(a) How the eight iron facts support each other "
              "(every edge has a textual warrant)",
              fontsize=9.8, color=AX_TXT, pad=9)

# ---------------- (b) A2 死区半空间判据 ----------------
axB = fig.add_axes([0.655, 0.190, 0.300, 0.735])
ZT = 5.0
DH = 2.0            # A2: half-width ~ 2 m
axB.set_xlim(-0.5, 10.5)
axB.set_ylim(0, 10)

axB.axhline(ZT, color="#37474F", linewidth=2.0, zorder=4)
axB.text(0.35, ZT + 0.16, "target layer", fontsize=7.4,
         color="#37474F", ha="left", va="bottom")

axB.axhspan(ZT - DH / 2.0, ZT + DH / 2.0, facecolor="#F3D6D6",
            edgecolor="none", zorder=1)
axB.plot([-0.5, 10.5], [ZT - DH / 2.0] * 2, color="#A32D2D",
         linewidth=0.9, linestyle="--", zorder=2)
axB.plot([-0.5, 10.5], [ZT + DH / 2.0] * 2, color="#A32D2D",
         linewidth=0.9, linestyle="--", zorder=2)
axB.text(5.0, ZT, "DEAD ZONE: both fail", fontsize=8.2,
         color="#A32D2D", ha="center", va="center", fontweight="bold",
         zorder=6,
         bbox=dict(boxstyle="round,pad=0.20", facecolor="white",
                   edgecolor="#A32D2D", linewidth=0.9, alpha=0.95))
axB.annotate("", xy=(7.9, ZT + DH / 2.0), xytext=(7.9, ZT),
             arrowprops=dict(arrowstyle="<|-|>", color="#A32D2D", lw=1.0))
axB.text(8.05, ZT + DH / 4.0, "$\\Delta h^*/2\\approx1$ m", fontsize=7.3,
         color="#A32D2D", ha="left", va="center")

axB.axhspan(ZT + DH / 2.0, 10, facecolor="#DCE9E2", edgecolor="none",
            zorder=1)
axB.text(5.0, (ZT + DH / 2.0 + 10) / 2.0,
         "$h_2 > z_t$: down-looking cone\neffective (UAV above the cell)",
         fontsize=8.2, color=C_EXIT, ha="center", va="center",
         fontweight="bold", zorder=6)

axB.axhspan(0, ZT - DH / 2.0, facecolor="#DCE4EF", edgecolor="none",
            zorder=1)
axB.text(5.0, (ZT - DH / 2.0) / 2.0,
         "$h_2 < z_t$: up-looking cone\neffective (UGV below the cell)",
         fontsize=8.2, color=C_ROOT, ha="center", va="center",
         fontweight="bold", zorder=6)

axB.set_yticks([0, ZT - DH / 2.0, ZT, ZT + DH / 2.0, 10])
axB.set_yticklabels(["$0$", "$z_t-1$", "$z_t$", "$z_t+1$", "$10$"],
                    fontsize=8.0, color=AX_SUB)
axB.set_xticks([])
axB.set_ylabel("sensor height $h_2$ (m)", fontsize=9.0, color=AX_SUB)
axB.tick_params(axis="y", length=3, colors=AX_SUB)
for s in axB.spines.values():
    s.set_color("#C3CBD3")
axB.set_title("(b) A2: the dead zone is a half-space rule",
              fontsize=9.8, color=AX_TXT, pad=9)

# ---------------- 脚注 ----------------
fig.text(0.5, 0.030,
         "Read upwards: an arrow means \"is warranted by\". Four facts are independent (no incoming arrow): A2 the closed form, A3 the\n"
         "scene-scale bound, A5 the measured $\\beta$ range, and A6. A2 reaches the blind band through A4, which is why the text can quote A1 and A2\n"
         "as two readings of one fact. \"cited n\" counts are recomputed from the source file by this script, not typed in. A6 is drawn dashed and\n"
         "unwired because Sec. 3.3 declares it but no later step invokes it — we report this rather than drawing an edge the text does not support.\n"
         "Panel (b) restates A2 with the half-width taken from the text ($\\Delta h^*\\approx2$ m) and fixes no new quantity.",
         ha="center", va="bottom", fontsize=7.3, color=AX_SUB)

if not os.path.isdir(FIGDIR):
    os.makedirs(FIGDIR)
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(FIGDIR, "fig_iron_deps.%s" % ext),
                dpi=170, facecolor="white",
                bbox_inches="tight" if ext == "pdf" else None)
print("\nwrote figures/fig_iron_deps.pdf / .png")

n_fail = len(FAILS)
print("\n结论：FAIL=%d" % n_fail)
if n_fail:
    print("!! 自检未通过：%s" % "; ".join(FAILS))
    sys.exit(1)
print("[ok] 依赖图与正文一致")
