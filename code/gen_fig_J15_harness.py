# -*- coding: utf-8 -*-
r"""
J-15 · 纯仿真 harness 流程图 -> §5.1  fig_harness_flow

要说明 : §5.1 只用文字列了 ours / naive 两个 agent 的定义，没有任何图。
        审稿人无法回答三个问题：数据从哪来到哪去、两条 agent 到底差哪几个判据、
        「复用 feasibility_gate」这句话到底是不是真的。
        本图三面板一次答完：
        (a) 数据流 pipeline —— 场景生成 -> 候选站位 -> 可见性谓词 -> 覆盖聚合 -> 三曲线，
            每一步标出**实测规模**；
        (b) 谓词开关矩阵 —— UAV 7 条 / UGV 5 条判据，逐条标 ours 是否启用、naive 是否启用；
        (c) 真相源审计 —— feasibility_gate 是 imported-but-never-invoked（如实画虚框），
            并给出两条平台分支的接线证据与运行时自检。

★ 反手写铁律
------------
1. **谓词清单用 ast 从 see_uav / see_ugv 源码解析**，不手写。
   `if naive: return True` 的位置决定「共享/ours-only」分界，也是解析出来的。
   判据的中文短标签按条件源码特征匹配，**匹配不上即 FAIL**（代码改了图会报错）。
2. 所有常量（d_max / UAV_H_MIN / 死区半宽 / FOV / pitch / z_t^max）从模块 import 取。
3. 调用计数、ugv_wiring 状态从 summary.json 的 provenance 取。
4. 规模（cells/场景、候选数）用同一 seed 现场生成统计，不抄旧数。

落点     : §5.1 \ref{sec:exp:harness}。
自校验    : 见下方 ck()，FAIL 即 exit(1)。
"""
import ast
import io
import os
import random
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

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
ROUND6 = os.path.dirname(HERE)
FIGDIR = os.path.join(ROUND6, "figures")
SCRIPT = os.path.join(HERE, "s_compare_baselines.py")
SUMMARY = _D("compare_baselines", "summary.json")

sys.path.insert(0, HERE)
import s_compare_baselines as H          # noqa: E402  有 __main__ 守卫，import 安全

AX_TXT = "#2C3E50"
AX_SUB = "#5A6C7D"
C_BOX = "#EDF2F7"
C_BOX_HI = "#123A63"
C_OURS = "#1B5E20"
C_NAIVE = "#8E2B2B"
C_SHARED = "#4A5568"
C_GHOST = "#8A97A3"
C_EDGE = "#8A97A3"

FAILS = []


def ck(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print("  [%s] %s%s" % (tag, name, ("  | " + detail) if detail else ""))
    if not ok:
        FAILS.append(name)
    return ok


# --------------------------------------------------------------------------- #
# ① 从源码解析谓词（ast，不手写）
# --------------------------------------------------------------------------- #
SRC = io.open(SCRIPT, encoding="utf-8").read()
SRCLINES = SRC.splitlines()
TREE = ast.parse(SRC)
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
ck("源码含 see_uav / see_ugv", "see_uav" in FUNCS and "see_ugv" in FUNCS,
   "funcs=%d" % len(FUNCS))


def _cond_of(st):
    return ast.unparse(st.test)


def _first_ret(body):
    for s in body:
        if isinstance(s, ast.Return):
            return ast.unparse(s.value)
    return ""


def parse_predicates(fname):
    """按源码顺序抽出顶层判据 -> [(kind, cond, ret, lineno, tag)]"""
    out = []
    for st in FUNCS[fname].body:
        if isinstance(st, ast.If):
            out.append(("if", _cond_of(st), _first_ret(st.body), st.lineno))
        elif isinstance(st, ast.Return):
            out.append(("return", "(fallthrough)", ast.unparse(st.value), st.lineno))
    return out


def tag_of(lineno):
    """取该行的行尾注释里的铁事实编号，如 '# A4 限高硬边界' -> 'A4'"""
    ln = SRCLINES[lineno - 1]
    m = [t for t in ("A2", "A3", "A4", "A5") if ("# " + t) in ln]
    return m[0] if m else ""


PRED_UAV = parse_predicates("see_uav")
PRED_UGV = parse_predicates("see_ugv")
ck("see_uav 判据数 = 7", len(PRED_UAV) == 7, "got=%d" % len(PRED_UAV))
ck("see_ugv 判据数 = 5", len(PRED_UGV) == 5, "got=%d" % len(PRED_UGV))


def split_by_naive(pred):
    """naive 早退之前的判据两方共享，之后的仅 ours 启用"""
    for i, (kind, cond, ret, ln) in enumerate(pred):
        if kind == "if" and cond.strip() == "naive" and ret.strip() == "True":
            return i
    return -1


IDX_UAV = split_by_naive(PRED_UAV)
IDX_UGV = split_by_naive(PRED_UGV)
ck("see_uav 内存在 naive 早退", IDX_UAV >= 0, "idx=%d" % IDX_UAV)
ck("see_ugv 内存在 naive 早退", IDX_UGV >= 0, "idx=%d" % IDX_UGV)
ck("naive 早退前有共享判据（两侧 >= 2 条）", IDX_UAV >= 2 and IDX_UGV >= 2,
   "uav=%d ugv=%d" % (IDX_UAV, IDX_UGV))

# --------------------------------------------------------------------------- #
# ② 判据 -> 图内短标签（按条件源码特征匹配；匹配不上即 FAIL）
# --------------------------------------------------------------------------- #
def label_for(cond, tag, who):
    c = cond.replace(" ", "")
    if c.startswith("horiz>D_MAX"):
        return r"within standoff radius $d \leq d_{\max}$", "%.1f m" % H.D_MAX
    if c.startswith("notlos_clear"):
        return "line of sight clear", "shared geometry"
    if c.startswith("h2<UAV_H_MIN"):
        return r"above min altitude $h_{\min}$", "%.1f m" % H.UAV_H_MIN
    if "h2>ceiling" in c:
        return "below limit height (A4)", r"$h_2>c_{\rm ceil}\Rightarrow$ out"
    if c.startswith("abs(dh)<DEAD_MARGIN"):
        return "outside dead zone (A2)", r"$|h_2-z_c|<\Delta h^*$ out"
    if c.startswith("cz>ZT_MAX"):
        return r"below rescue ceiling (A3)", r"$z_c>z_t^{\max}$ out"
    if c.startswith("(fallthrough)"):
        if who == "uav":
            return "within half-FOV", r"$%.0f^\circ$" % H.FOV_HALF
        return "within UGV pitch limit", r"$%.0f^\circ$" % H.PITCH_MAX
    if c.strip() == "naive":
        return "naive early exit", "claim coverage here"
    return None, None


ROWS = []       # (who, label, note, ours_on, naive_on, tag)
for who, pred, idx in (("uav", PRED_UAV, IDX_UAV), ("ugv", PRED_UGV, IDX_UGV)):
    for i, (kind, cond, ret, ln) in enumerate(pred):
        lab, note = label_for(cond, tag_of(ln), who)
        if lab is None:
            ck("判据标签可识别", False, "未识别条件: %s" % cond)
            lab, note = cond, ""
        if i == idx:
            ours_on, naive_on = False, True     # 基线在此处直接声称覆盖
            kindrow = "exit"
        elif i < idx:
            ours_on, naive_on = True, True
            kindrow = "shared"
        else:
            ours_on, naive_on = True, False
            kindrow = "ours"
        ROWS.append(dict(who=who, label=lab, note=note, ours=ours_on,
                         naive=naive_on, kind=kindrow, tag=tag_of(ln),
                         ret=ret))

ck("矩阵行数 = 12（UAV 7 + UGV 5）", len(ROWS) == 12, "got=%d" % len(ROWS))
_tags = set(r["tag"] for r in ROWS)
ck("ours-only 判据覆盖 A2 / A3 / A4",
   {"A2", "A3", "A4"} <= _tags, "tags=%s" % sorted(t for t in _tags if t))
ck("每条 ours-only 判据 naive 均为关",
   all((r["naive"] is False) for r in ROWS if r["kind"] == "ours"))

# --------------------------------------------------------------------------- #
# ③ 常量 / 规模 / 调用计数（全部现算）
# --------------------------------------------------------------------------- #
import json  # noqa: E402

SUM = json.load(io.open(SUMMARY, encoding="utf-8"))
PROV = SUM.get("provenance", {})
CALL_UAV = int(PROV.get("predicate_calls", {}).get("see_uav", 0))
CALL_UGV = int(PROV.get("predicate_calls", {}).get("see_ugv", 0))
ck("两条平台分支均已接线（调用数 > 0）", CALL_UAV > 0 and CALL_UGV > 0,
   "see_uav=%d  see_ugv=%d" % (CALL_UAV, CALL_UGV))
ck("provenance 记录 ugv 接线已修复",
   "fixed" in str(PROV.get("ugv_wiring", "")), str(PROV.get("ugv_wiring")))
ck("provenance 记录 feasibility_gate 未调用",
   "never-invoked" in str(PROV.get("feasibility_gate", "")),
   str(PROV.get("feasibility_gate")))

# 类型判据自测
ck("is_uav_cand: UGV 高度判为 UGV", H.is_uav_cand([0, 0, H.UGV_H]) is False,
   "UGV_H=%.2f" % H.UGV_H)
ck("is_uav_cand: 全部 UAV 高度层判为 UAV",
   all(H.is_uav_cand([0, 0, h]) for h in H.UAV_HS if h >= H.UAV_H_MIN),
   "layers=%d" % len([h for h in H.UAV_HS if h >= H.UAV_H_MIN]))

# 场景规模（同一 seed，只 make_scene，不跑可见性）
rng = random.Random(H.SEED)
_ncells = []
for _ in range(H.N_SCENES):
    _t, _c, _b = H.make_scene(rng)
    _ncells.append(len(_c))
C_MIN, C_MAX = min(_ncells), max(_ncells)
C_MEAN = sum(_ncells) / float(len(_ncells))
ck("场景数 = %d，每场景目标 %d" % (H.N_SCENES, H.N_TARGETS),
   len(_ncells) == H.N_SCENES, "cells min/max/mean=%d/%d/%.1f"
   % (C_MIN, C_MAX, C_MEAN))

# 候选集规模（曲线 a/c 的默认限高 8 m）
C_DEF = SUM.get("ceiling_default", 8.0)
CANDS = H.candidates(C_DEF)
N_UAV_C = sum(1 for c in CANDS if H.is_uav_cand(c))
N_UGV_C = len(CANDS) - N_UAV_C
ck("候选集 = UAV + UGV 且两分支非空", N_UAV_C > 0 and N_UGV_C > 0,
   "C=%g -> %d (UAV %d + UGV %d)" % (C_DEF, len(CANDS), N_UAV_C, N_UGV_C))
ck("UGV 候选数 = 25（5x5 地面网格）", N_UGV_C == 25, "got=%d" % N_UGV_C)

# 曲线末值（与正文 0.8859 对齐，防止图与正文脱节）
import csv  # noqa: E402

with io.open(_D("compare_baselines",
                          "coverage_vs_step.csv"), encoding="utf-8") as f:
    _rows = list(csv.DictReader(f))
O_FINAL = float(_rows[-1]["ours_mean"])
N_FINAL = float(_rows[-1]["naive_mean"])
ck("曲线 a 末值 ours = 0.8859（正文口径）", abs(O_FINAL - 0.8859) < 5e-5,
   "%.4f" % O_FINAL)
ck("曲线 a 末值 naive = 0.9915（正文口径）", abs(N_FINAL - 0.9915) < 5e-5,
   "%.4f" % N_FINAL)

print("\n  实测规模：场景 %d × 目标 %d ｜ cells/场景 %d–%d（均值 %.1f）｜ 候选 %d "
      "(UAV %d + UGV %d)\n  谓词调用：see_uav %s ｜ see_ugv %s"
      % (H.N_SCENES, H.N_TARGETS, C_MIN, C_MAX, C_MEAN, len(CANDS),
         N_UAV_C, N_UGV_C, format(CALL_UAV, ","), format(CALL_UGV, ",")))

# --------------------------------------------------------------------------- #
# ④ 作图
# --------------------------------------------------------------------------- #
fig = plt.figure(figsize=(12.2, 6.95))


def box(ax, x, y, w, h, fc, ec, lw=1.2, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                                linewidth=lw, edgecolor=ec, facecolor=fc,
                                linestyle=ls, zorder=3))


def arrow(ax, p1, p2, color=C_EDGE, lw=1.3, ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=11,
                                 linewidth=lw, color=color, linestyle=ls,
                                 zorder=4))


# ---------------- (a) 数据流 pipeline ----------------
axA = fig.add_axes([0.052, 0.600, 0.905, 0.335])
axA.set_xlim(0, 1)
axA.set_ylim(0, 1)
axA.axis("off")

STAGES = [
    ("scene generation",
     "seed %d\n%d scenes x %d targets\n%d-%d cells/scene (mean %.1f)"
     % (H.SEED, H.N_SCENES, H.N_TARGETS, C_MIN, C_MAX, C_MEAN)),
    ("candidate set",
     "UAV %d + UGV %d = %d\nat $c_{\\rm ceil}=%g$ m" % (N_UAV_C, N_UGV_C,
                                                        len(CANDS), C_DEF)),
    ("visibility predicates",
     "UAV 7 checks\nUGV 5 checks\n%s / %s calls" % (format(CALL_UAV, ","),
                                                    format(CALL_UGV, ","))),
    ("coverage aggregation",
     "greedy over cells\nours vs naive\nsame scenes, same order"),
    ("three curves",
     "(a) coverage-steps\n(b) L2 vs $z_t$\n(c) $\\Delta$ vs $c_{\\rm ceil}$"),
]
BW = 0.168
GAP = 0.026
x0 = 0.012
for i, (t, s) in enumerate(STAGES):
    x = x0 + i * (BW + GAP)
    hi = (i in (2, 4))
    box(axA, x, 0.335, BW, 0.565,
        "#DCE6F0" if hi else C_BOX, C_BOX_HI if hi else "#7B8A99",
        lw=1.5 if hi else 1.1)
    axA.text(x + BW / 2.0, 0.845, t, ha="center", va="center",
             fontsize=8.6, color=AX_TXT, fontweight="bold", zorder=5)
    axA.text(x + BW / 2.0, 0.570, s, ha="center", va="center",
             fontsize=7.4, color=AX_SUB, zorder=5, linespacing=1.5)
    if i < len(STAGES) - 1:
        arrow(axA, (x + BW + 0.004, 0.617),
              (x + BW + GAP - 0.004, 0.617), C_BOX_HI, 1.4)

axA.text(0.012, 0.205,
         "both agents traverse the identical pipeline; they differ only in panel (b)",
         fontsize=7.8, color=AX_SUB, ha="left", va="center")
axA.text(0.012, 0.075,
         r"no absolute number in this paper comes from this harness — it is used only for the "
         "relative ours-vs-naive comparison",
         fontsize=7.4, color="#7A2E1E", ha="left", va="center")
axA.set_title("(a) data flow: one pipeline, two agents", fontsize=9.8,
              color=AX_TXT, pad=8)

# ---------------- (b) 谓词开关矩阵 ----------------
axB = fig.add_axes([0.052, 0.150, 0.500, 0.400])
axB.set_xlim(0, 1)
axB.set_ylim(0, 1)
axB.axis("off")

# 显示行 = 两组标题行 + 12 条判据行（组标题独占一行，避免与判据行压字）
DISPLAY = [("head", "UAV predicate (see_uav)")]
DISPLAY += [("row", r) for r in ROWS if r["who"] == "uav"]
DISPLAY += [("head", "UGV predicate (see_ugv)")]
DISPLAY += [("row", r) for r in ROWS if r["who"] == "ugv"]
n = len(DISPLAY)
ck("显示行数 = 14（2 组标题 + 12 判据）", n == 14, "got=%d" % n)

y_top, y_bot = 0.900, 0.055
rh = (y_top - y_bot) / n

COL_X = {"label": 0.030, "ours": 0.700, "naive": 0.845}
axB.text(COL_X["ours"], 0.962, "ours", ha="center", fontsize=8.4,
         color=C_OURS, fontweight="bold")
axB.text(COL_X["naive"], 0.962, "naive", ha="center", fontsize=8.4,
         color=C_NAIVE, fontweight="bold")
axB.plot([0.010, 0.960], [0.942, 0.942], color="#C3CBD3", linewidth=0.9,
         zorder=2)

for i, (kind, payload) in enumerate(DISPLAY):
    y = y_top - (i + 0.5) * rh
    if kind == "head":
        axB.text(0.014, y, payload, ha="left", va="center", fontsize=7.1,
                 color="#1F2933", style="italic", zorder=5)
        continue
    r = payload
    col = C_NAIVE if r["kind"] == "exit" else (
        C_SHARED if r["kind"] == "shared" else C_OURS)
    axB.text(COL_X["label"], y, r["label"], ha="left", va="center",
             fontsize=7.6, color=AX_TXT, zorder=5)
    axB.text(COL_X["label"] + 0.335, y, r["note"], ha="left", va="center",
             fontsize=6.9, color=AX_SUB, zorder=5)
    for k, on in (("ours", r["ours"]), ("naive", r["naive"])):
        if r["kind"] == "exit" and k == "ours":
            mark, mc = "--", C_GHOST
        else:
            mark, mc = ("ON" if on else "OFF"), (col if on else C_GHOST)
        axB.text(COL_X[k], y, mark, ha="center", va="center", fontsize=7.4,
                 color=mc, fontweight="bold" if on else "normal", zorder=5)

axB.set_title("(b) which predicate is switched on for which agent",
              fontsize=9.8, color=AX_TXT, pad=8)

# ---------------- (c) 真相源审计 ----------------
axC = fig.add_axes([0.600, 0.150, 0.357, 0.400])
axC.set_xlim(0, 1)
axC.set_ylim(0, 1)
axC.axis("off")

box(axC, 0.045, 0.680, 0.910, 0.235, "#F2F4F7", C_GHOST, lw=1.2, ls="--")
axC.text(0.5, 0.865, "feasibility_gate.judge()", ha="center", va="center",
         fontsize=8.4, color=C_GHOST, fontweight="bold")
axC.text(0.5, 0.775, "imported but never invoked", ha="center", va="center",
         fontsize=7.6, color=C_NAIVE)
axC.text(0.5, 0.715, r"(declared, zero call sites in the harness)",
         ha="center", va="center", fontsize=7.0, color=AX_SUB)

box(axC, 0.045, 0.335, 0.910, 0.250, "#E8F3E9", C_OURS, lw=1.4)
axC.text(0.5, 0.520, "inline half-space criterion", ha="center", va="center",
         fontsize=8.4, color=C_OURS, fontweight="bold")
axC.text(0.5, 0.440, r"same rule: $h_2>c_{\rm ceil}\Rightarrow$ infeasible",
         ha="center", va="center", fontsize=7.4, color=AX_TXT)
axC.text(0.5, 0.375, "in predicate + in candidate filter",
         ha="center", va="center", fontsize=7.0, color=AX_SUB)

arrow(axC, (0.5, 0.680), (0.5, 0.592), C_GHOST, 1.2, "--")
axC.text(0.535, 0.632, "re-implemented", fontsize=7.0, color=C_GHOST,
         ha="left", va="center")

box(axC, 0.045, 0.040, 0.910, 0.235, "#EDF2F7", C_BOX_HI, lw=1.2)
axC.text(0.5, 0.215, "wiring self-check (runtime)", ha="center", va="center",
         fontsize=8.2, color=C_BOX_HI, fontweight="bold")
axC.text(0.5, 0.135,
         "see_uav %s  |  see_ugv %s" % (format(CALL_UAV, ","),
                                        format(CALL_UGV, ",")),
         ha="center", va="center", fontsize=7.2, color=AX_TXT)
axC.text(0.5, 0.072, "evidence refused if either branch is uncalled",
         ha="center", va="center", fontsize=6.9, color=AX_SUB)

axC.set_title("(c) truth-source audit: what the harness really calls",
              fontsize=9.8, color=AX_TXT, pad=8)

# ---------------- 脚注（手工折行，避免 bbox_inches 撑爆画布） ----------------
fig.text(0.5, 0.028,
         "Panel (b) is parsed from the source of see_uav / see_ugv by this script, not typed in: the position of the naive early\n"
         "return decides which checks are shared (before it) and which are ours-only (after it). The naive proxy is therefore not\n"
         "blind to occlusion — it keeps the standoff radius and the line-of-sight test — it is blind to the dead zone (A2), the\n"
         "rescue ceiling (A3), the limit height (A4), the minimum altitude, and both angular limits. Panel (c) reports the\n"
         "re-implementation honestly: the shared gate module is imported but its judge routine has zero call sites. Panel (a)\n"
         "sizes are recomputed from the same seed; call counts come from the provenance block written by the harness itself.",
         ha="center", va="bottom", fontsize=7.2, color=AX_SUB, linespacing=1.5)

if not os.path.isdir(FIGDIR):
    os.makedirs(FIGDIR)
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(FIGDIR, "fig_harness_flow.%s" % ext),
                dpi=170, facecolor="white",
                bbox_inches="tight" if ext == "pdf" else None)
print("\nwrote figures/fig_harness_flow.pdf / .png")

n_fail = len(FAILS)
print("\n结论：FAIL=%d" % n_fail)
if n_fail:
    print("!! 自检未通过：%s" % "; ".join(FAILS))
    sys.exit(1)
print("[ok] harness 流程图与源码/证据一致")
