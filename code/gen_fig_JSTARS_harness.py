# -*- coding: utf-8 -*-
r"""
gen_fig_JSTARS_harness.py -- paper 1, JSTARS two-column full-width harness flow figure

Division of labour with 03_structcrack/gen_fig_J15_harness.py
----------------------------------------------
  old script -> figures/fig_harness_flow.pdf    for the 49-page skeleton, canvas 12.2x6.95 in
  this script -> figures/fig_jstars_harness.pdf for the compressed JSTARS version, canvas 7.16x4.25 in

  the old figure was 11.24 in wide and went into a 3.455 in single column => scale 0.31 => 6.9 pt printed at 2.1 pt.
  this version goes full width (\textwidth = 7.16 in) and renders at 7.16 in directly, scale factor 1.0.

* no-hand-written-numbers rule (identical to the old script, nothing relaxed)
--------------------------------------------
1. The predicate list is parsed from the see_uav / see_ugv source with ast -- never written by hand.
   The position of `if naive: return True` decides the shared / ours-only split, and is parsed too.
   Short labels for the conditions are matched on source features; a failed match is a FAIL (edit the code and the figure errors out).
2. Every constant (d_max / UAV_H_MIN / dead-zone half-width / FOV / pitch) is imported from the module.
3. Call counts and the ugv_wiring state come from the provenance block of summary.json.
4. Scales (cells/scenes, candidate counts) are drawn on the spot with the same seed, never copied from old numbers.

* three changes against the old script
--------------------------
(i)   canvas 7.16x4.25 in, every font size raised to >=8 pt (the IEEE floor).
(ii) the note column of (b) is squeezed from sentences into short codes (e.g. "$|h_2-z_c|<\Delta h^*$ out"
     -> "dh*"). A 3.35 in half column cannot hold the four-tuple of label + sentence + two switch columns.
(iii) the five-line 7.2 pt footnote at the bottom of the old script is gone, leaving one line at 8 pt; the rest moved into the caption.
      Reason: five lines at 7.2 pt need 8.2 in at 7.16 in width, which blows the canvas apart.

Landing point: Sec. V-A \ref{sec:exp:harness}. A failed self-check exits with 1.
"""
import ast
import csv
import io
import json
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
OUT_PKG = _D("figures")
SCRIPT = os.path.join(HERE, "s_compare_baselines.py")
SUMMARY = _D("compare_baselines", "summary.json")

sys.path.insert(0, HERE)
import s_compare_baselines as H          # has a __main__ guard, safe to import

AX_TXT = "#2C3E50"
AX_SUB = "#5A6C7D"
C_BOX = "#EDF2F7"
C_BOX_HI = "#123A63"
C_OURS = "#1B5E20"
C_NAIVE = "#8E2B2B"
C_SHARED = "#4A5568"
C_GHOST = "#8A97A3"
C_EDGE = "#8A97A3"

# ---- canvas and font sizes (full width 7.16 in straight out => scale factor 1.0) ----
FIG_W, FIG_H = 7.16, 4.25
FS_T = 8.5    # box titles / panel titles
FS_B = 8.0    # body text and labels
FS_N = 8.0    # note column

FAILS = []


def ck(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print("  [%s] %s%s" % (tag, name, ("  | " + detail) if detail else ""))
    if not ok:
        FAILS.append(name)
    return ok


# --------------------------------------------------------------------------- #
# (1) parse the predicates from source (ast, never by hand)
# --------------------------------------------------------------------------- #
SRC = io.open(SCRIPT, encoding="utf-8").read()
SRCLINES = SRC.splitlines()
TREE = ast.parse(SRC)
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
ck("source contains see_uav / see_ugv", "see_uav" in FUNCS and "see_ugv" in FUNCS,
   "funcs=%d" % len(FUNCS))


def _cond_of(st):
    return ast.unparse(st.test)


def _first_ret(body):
    for s in body:
        if isinstance(s, ast.Return):
            return ast.unparse(s.value)
    return ""


def parse_predicates(fname):
    """Extract the top-level conditions in source order -> [(kind, cond, ret, lineno, tag)]"""
    out = []
    for st in FUNCS[fname].body:
        if isinstance(st, ast.If):
            out.append(("if", _cond_of(st), _first_ret(st.body), st.lineno))
        elif isinstance(st, ast.Return):
            out.append(("return", "(fallthrough)", ast.unparse(st.value),
                        st.lineno))
    return out


def tag_of(lineno):
    """Take the iron-fact tag out of the trailing comment on that line, e.g. '# A4 height-cap hard boundary' -> 'A4'"""
    ln = SRCLINES[lineno - 1]
    m = [t for t in ("A2", "A3", "A4", "A5") if ("# " + t) in ln]
    return m[0] if m else ""


PRED_UAV = parse_predicates("see_uav")
PRED_UGV = parse_predicates("see_ugv")
ck("see_uav predicate count = 7", len(PRED_UAV) == 7, "got=%d" % len(PRED_UAV))
ck("see_ugv predicate count = 5", len(PRED_UGV) == 5, "got=%d" % len(PRED_UGV))


def split_by_naive(pred):
    """Conditions before the naive early return are shared; those after belong to ours only."""
    for i, (kind, cond, ret, ln) in enumerate(pred):
        if kind == "if" and cond.strip() == "naive" and ret.strip() == "True":
            return i
    return -1


IDX_UAV = split_by_naive(PRED_UAV)
IDX_UGV = split_by_naive(PRED_UGV)
ck("see_uav contains the naive early return", IDX_UAV >= 0, "idx=%d" % IDX_UAV)
ck("see_ugv contains the naive early return", IDX_UGV >= 0, "idx=%d" % IDX_UGV)
ck("shared conditions precede the naive early return (>= 2 on both sides)", IDX_UAV >= 2 and IDX_UGV >= 2,
   "uav=%d ugv=%d" % (IDX_UAV, IDX_UGV))

# --------------------------------------------------------------------------- #
# (2) condition -> short label inside the figure (matched on source features; a failed match is a FAIL)
#    the note column is squeezed into short codes here: a 3.35 in half column cannot hold label + sentence + two switch columns
# --------------------------------------------------------------------------- #
def label_for(cond, tag, who):
    c = cond.replace(" ", "")
    if c.startswith("horiz>D_MAX"):
        return r"standoff $d\leq d_{\max}$", "%.1f m" % H.D_MAX
    if c.startswith("notlos_clear"):
        return "line of sight clear", "shared"
    if c.startswith("h2<UAV_H_MIN"):
        return r"above $h_{\min}$", "%.1f m" % H.UAV_H_MIN
    if "h2>ceiling" in c:
        return "below limit height", "A4"
    if c.startswith("abs(dh)<DEAD_MARGIN"):
        return "outside dead zone", "A2"
    if c.startswith("cz>ZT_MAX"):
        return r"below $z_t^{\max}$", "A3"
    if c.startswith("(fallthrough)"):
        if who == "uav":
            return "within half-FOV", r"$%.0f^\circ$" % H.FOV_HALF
        return "within UGV pitch", r"$%.0f^\circ$" % H.PITCH_MAX
    if c.strip() == "naive":
        return "naive early exit", "claim"
    return None, None


ROWS = []       # (who, label, note, ours_on, naive_on, tag)
for who, pred, idx in (("uav", PRED_UAV, IDX_UAV), ("ugv", PRED_UGV, IDX_UGV)):
    for i, (kind, cond, ret, ln) in enumerate(pred):
        lab, note = label_for(cond, tag_of(ln), who)
        if lab is None:
            ck("condition label recognisable", False, "unrecognised condition: %s" % cond)
            lab, note = cond, ""
        if i == idx:
            ours_on, naive_on = False, True     # the baseline claims coverage right here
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

ck("matrix rows = 12 (UAV 7 + UGV 5)", len(ROWS) == 12, "got=%d" % len(ROWS))
_tags = set(r["tag"] for r in ROWS)
ck("ours-only conditions cover A2 / A3 / A4",
   {"A2", "A3", "A4"} <= _tags, "tags=%s" % sorted(t for t in _tags if t))
ck("every ours-only condition is switched off under naive",
   all((r["naive"] is False) for r in ROWS if r["kind"] == "ours"))

# --------------------------------------------------------------------------- #
# (3) constants / scales / call counts (all computed here)
# --------------------------------------------------------------------------- #
SUM = json.load(io.open(SUMMARY, encoding="utf-8"))
PROV = SUM.get("provenance", {})
CALL_UAV = int(PROV.get("predicate_calls", {}).get("see_uav", 0))
CALL_UGV = int(PROV.get("predicate_calls", {}).get("see_ugv", 0))
ck("both platform branches are wired (call count > 0)", CALL_UAV > 0 and CALL_UGV > 0,
   "see_uav=%d  see_ugv=%d" % (CALL_UAV, CALL_UGV))
ck("provenance records the ugv wiring fix",
   "fixed" in str(PROV.get("ugv_wiring", "")), str(PROV.get("ugv_wiring")))
ck("provenance records that feasibility_gate is never called",
   "never-invoked" in str(PROV.get("feasibility_gate", "")),
   str(PROV.get("feasibility_gate")))

ck("is_uav_cand: a UGV height is classed as UGV", H.is_uav_cand([0, 0, H.UGV_H]) is False,
   "UGV_H=%.2f" % H.UGV_H)
ck("is_uav_cand: every UAV height layer is classed as UAV",
   all(H.is_uav_cand([0, 0, h]) for h in H.UAV_HS if h >= H.UAV_H_MIN),
   "layers=%d" % len([h for h in H.UAV_HS if h >= H.UAV_H_MIN]))

rng = random.Random(H.SEED)
_ncells = []
for _ in range(H.N_SCENES):
    _t, _c, _b = H.make_scene(rng)
    _ncells.append(len(_c))
C_MIN, C_MAX = min(_ncells), max(_ncells)
C_MEAN = sum(_ncells) / float(len(_ncells))
ck("scenes = %d, targets per scene %d" % (H.N_SCENES, H.N_TARGETS),
   len(_ncells) == H.N_SCENES, "cells min/max/mean=%d/%d/%.1f"
   % (C_MIN, C_MAX, C_MEAN))

C_DEF = SUM.get("ceiling_default", 8.0)
CANDS = H.candidates(C_DEF)
N_UAV_C = sum(1 for c in CANDS if H.is_uav_cand(c))
N_UGV_C = len(CANDS) - N_UAV_C
ck("candidate set = UAV + UGV, both branches non-empty", N_UAV_C > 0 and N_UGV_C > 0,
   "C=%g -> %d (UAV %d + UGV %d)" % (C_DEF, len(CANDS), N_UAV_C, N_UGV_C))
ck("UGV candidates = 25 (5x5 ground grid)", N_UGV_C == 25, "got=%d" % N_UGV_C)

with io.open(_D("compare_baselines",
                          "coverage_vs_step.csv"), encoding="utf-8") as f:
    _rows = list(csv.DictReader(f))
O_FINAL = float(_rows[-1]["ours_mean"])
N_FINAL = float(_rows[-1]["naive_mean"])
ck("curve a final value ours = 0.8859 (as in the text)", abs(O_FINAL - 0.8859) < 5e-5,
   "%.4f" % O_FINAL)
ck("curve a final value naive = 0.9915 (as in the text)", abs(N_FINAL - 0.9915) < 5e-5,
   "%.4f" % N_FINAL)

print("\n  measured scale: scenes %d x targets %d | cells/scene %d-%d (mean %.1f) | candidates %d "
      "(UAV %d + UGV %d)\n  predicate calls: see_uav %s | see_ugv %s"
      % (H.N_SCENES, H.N_TARGETS, C_MIN, C_MAX, C_MEAN, len(CANDS),
         N_UAV_C, N_UGV_C, format(CALL_UAV, ","), format(CALL_UGV, ",")))

# --------------------------------------------------------------------------- #
# (4) draw
# --------------------------------------------------------------------------- #
fig = plt.figure(figsize=(FIG_W, FIG_H))


def box(ax, x, y, w, h, fc, ec, lw=1.2, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                                linewidth=lw, edgecolor=ec, facecolor=fc,
                                linestyle=ls, zorder=3))


def arrow(ax, p1, p2, color=C_EDGE, lw=1.3, ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=11,
                                 linewidth=lw, color=color, linestyle=ls,
                                 zorder=4))


# ---------------- (a) data-flow pipeline ----------------
axA = fig.add_axes([0.040, 0.610, 0.920, 0.305])
axA.set_xlim(0, 1)
axA.set_ylim(0, 1)
axA.axis("off")

# box text is re-broken for a 1.10 in box width: at 8 pt about 17 characters per line, wrap beyond that
STAGES = [
    ("scene generation",
     "seed %d\n%d scenes\n%d targets each\n%d-%d cells"
     % (H.SEED, H.N_SCENES, H.N_TARGETS, C_MIN, C_MAX)),
    ("candidate set",
     "UAV %d + UGV %d\n= %d\nat %g m" % (N_UAV_C, N_UGV_C, len(CANDS), C_DEF)),
    ("visibility test",
     "UAV %d / UGV %d\nchecks\n%s calls" % (len(PRED_UAV), len(PRED_UGV),
                                            format(CALL_UAV + CALL_UGV, ","))),
    ("aggregation",
     "greedy\nours vs naive\nsame scenes"),
    ("three curves",
     "coverage\n$L_2$ vs $z_t$\n$\\Delta$ vs $c$"),
]
BW = 0.178
GAP = 0.020
x0 = 0.010
for i, (t, s) in enumerate(STAGES):
    x = x0 + i * (BW + GAP)
    hi = (i in (2, 4))
    box(axA, x, 0.300, BW, 0.600,
        "#DCE6F0" if hi else C_BOX, C_BOX_HI if hi else "#7B8A99",
        lw=1.5 if hi else 1.1)
    axA.text(x + BW / 2.0, 0.845, t, ha="center", va="center",
             fontsize=FS_T, color=AX_TXT, fontweight="bold", zorder=5)
    axA.text(x + BW / 2.0, 0.530, s, ha="center", va="center",
             fontsize=FS_B, color=AX_SUB, zorder=5, linespacing=1.40)
    if i < len(STAGES) - 1:
        arrow(axA, (x + BW + 0.003, 0.600),
              (x + BW + GAP - 0.003, 0.600), C_BOX_HI, 1.3)

axA.text(0.010, 0.155,
         "both agents traverse the identical pipeline; they differ only in (b)",
         fontsize=FS_B, color=AX_SUB, ha="left", va="center")
axA.text(0.010, 0.055,
         "no absolute number in this paper comes from this harness",
         fontsize=FS_B, color="#7A2E1E", ha="left", va="center")
axA.set_title("(a) data flow: one pipeline, two agents", fontsize=FS_T,
              color=AX_TXT, pad=6)

# ---------------- (b) predicate switch matrix ----------------
axB = fig.add_axes([0.040, 0.085, 0.468, 0.470])
axB.set_xlim(0, 1)
axB.set_ylim(0, 1)
axB.axis("off")

DISPLAY = [("head", "UAV predicate (see_uav)")]
DISPLAY += [("row", r) for r in ROWS if r["who"] == "uav"]
DISPLAY += [("head", "UGV predicate (see_ugv)")]
DISPLAY += [("row", r) for r in ROWS if r["who"] == "ugv"]
n = len(DISPLAY)
ck("displayed rows = 14 (2 group headers + 12 conditions)", n == 14, "got=%d" % n)

y_top, y_bot = 0.880, 0.045
rh = (y_top - y_bot) / n

COL_X = {"label": 0.020, "ours": 0.790, "naive": 0.910}
axB.text(COL_X["ours"], 0.955, "ours", ha="center", fontsize=FS_T,
         color=C_OURS, fontweight="bold")
axB.text(COL_X["naive"], 0.955, "naive", ha="center", fontsize=FS_T,
         color=C_NAIVE, fontweight="bold")
axB.plot([0.005, 0.975], [0.932, 0.932], color="#C3CBD3", linewidth=0.9,
         zorder=2)

for i, (kind, payload) in enumerate(DISPLAY):
    y = y_top - (i + 0.5) * rh
    if kind == "head":
        axB.text(0.008, y, payload, ha="left", va="center", fontsize=FS_N,
                 color="#1F2933", style="italic", zorder=5)
        continue
    r = payload
    col = C_NAIVE if r["kind"] == "exit" else (
        C_SHARED if r["kind"] == "shared" else C_OURS)
    axB.text(COL_X["label"], y, r["label"], ha="left", va="center",
             fontsize=FS_B, color=AX_TXT, zorder=5)
    axB.text(COL_X["label"] + 0.560, y, r["note"], ha="left", va="center",
             fontsize=FS_N, color=AX_SUB, zorder=5)
    for k, on in (("ours", r["ours"]), ("naive", r["naive"])):
        if r["kind"] == "exit" and k == "ours":
            mark, mc = "--", C_GHOST
        else:
            mark, mc = ("ON" if on else "OFF"), (col if on else C_GHOST)
        axB.text(COL_X[k], y, mark, ha="center", va="center", fontsize=FS_B,
                 color=mc, fontweight="bold" if on else "normal", zorder=5)

axB.set_title("(b) which predicate is on for which agent", fontsize=FS_T,
              color=AX_TXT, pad=6)

# ---------------- (c) ground-truth audit ----------------
axC = fig.add_axes([0.535, 0.085, 0.425, 0.470])
axC.set_xlim(0, 1)
axC.set_ylim(0, 1)
axC.axis("off")

box(axC, 0.040, 0.700, 0.920, 0.230, "#F2F4F7", C_GHOST, lw=1.2, ls="--")
axC.text(0.5, 0.888, "feasibility_gate.judge()", ha="center", va="center",
         fontsize=FS_T, color=C_GHOST, fontweight="bold")
axC.text(0.5, 0.812, "imported, never invoked", ha="center", va="center",
         fontsize=FS_B, color=C_NAIVE)
axC.text(0.5, 0.744, "zero call sites in the harness",
         ha="center", va="center", fontsize=FS_N, color=AX_SUB)

box(axC, 0.040, 0.360, 0.920, 0.220, "#E8F3E9", C_OURS, lw=1.4)
axC.text(0.5, 0.542, "inline half-space criterion", ha="center", va="center",
         fontsize=FS_T, color=C_OURS, fontweight="bold")
axC.text(0.5, 0.482, r"same rule: $h_2>c_{\rm ceil}\Rightarrow$ out",
         ha="center", va="center", fontsize=FS_B, color=AX_TXT)
axC.text(0.5, 0.424, "in predicate and in candidate filter",
         ha="center", va="center", fontsize=FS_N, color=AX_SUB)

arrow(axC, (0.5, 0.700), (0.5, 0.590), C_GHOST, 1.2, "--")
# the clearance between the two boxes is 0.096 normalised units (about 14 pt). With 8 pt text each side keeps
# about 2 pt; moving either way by 0.01 is swallowed by the pad=0.012 of FancyBboxPatch.
axC.text(0.520, 0.642, "re-implemented", fontsize=FS_N, color=C_GHOST,
         ha="left", va="center")

box(axC, 0.040, 0.045, 0.920, 0.225, "#EDF2F7", C_BOX_HI, lw=1.2)
axC.text(0.5, 0.226, "wiring self-check (runtime)", ha="center", va="center",
         fontsize=FS_T, color=C_BOX_HI, fontweight="bold")
axC.text(0.5, 0.158,
         "see_uav %s  |  see_ugv %s" % (format(CALL_UAV, ","),
                                        format(CALL_UGV, ",")),
         ha="center", va="center", fontsize=FS_N, color=AX_TXT)
axC.text(0.5, 0.100, "evidence refused if a branch is uncalled",
         ha="center", va="center", fontsize=FS_N, color=AX_SUB)

arrow(axC, (0.5, 0.360), (0.5, 0.282), C_GHOST, 1.2)

axC.set_title("(c) truth-source audit", fontsize=FS_T, color=AX_TXT, pad=6)

# ---------------- footnote: one line at 8 pt (five lines at 7.2 pt blew the canvas at 7.16 in) ----
fig.text(0.5, 0.016,
         "Panel (b) is parsed from see_uav / see_ugv source by this script, "
         "not typed in; the naive early return decides what is shared.",
         ha="center", va="bottom", fontsize=FS_B, color=AX_SUB)

if not os.path.isdir(FIGDIR):
    os.makedirs(FIGDIR)
if not os.path.isdir(OUT_PKG):
    os.makedirs(OUT_PKG)
for d in (FIGDIR, OUT_PKG):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(d, "fig_jstars_harness.%s" % ext),
                    dpi=170, facecolor="white")
print("\nwrote figures/fig_jstars_harness.pdf / .png  (%.2f x %.2f in)"
      % (FIG_W, FIG_H))

n_fail = len(FAILS)
print("\nconclusion: FAIL=%d" % n_fail)
if n_fail:
    print("!! self-check failed: %s" % "; ".join(FAILS))
    sys.exit(1)
print("[ok] JSTARS harness flow figure agrees with source/evidence")
