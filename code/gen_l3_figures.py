#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""gen_l3_figures.py -- paper 1 (R3+R10), L3 image-level section figures (matplotlib / Agg).

Division of labour with the existing gen_figures.py
----------------------------
gen_figures.py   covers the five L1 geometric figures (curve a/b/c/d + L2 exact) -- for Sec. 5.2
this script        covers the four L3 image-level figures -- for the named needs of Sec. 5.3-5.5:

  fig_l3_11_clearance_delta.pdf   Figure 3  (L3-11 clearance sweep, D3)
  fig_l3_06_blindband_coupling    Figure ?  (L3-06 blind band, z_t x h_u coupling)
  fig_l3_05_second_view           Figure ?  (L3-05 height-separated second view, D5)
  fig_l3_12_lookup_calib          Figure ?  (L3-12 lookup calibration, D2)

  fig_x1_delta_vs_zt              X1 main figure  (Delta / Delta-bar vs z_t, faceted by ceiling, 2x3)
  fig_x1_delta_vs_ceil            X1 main figure  (Delta vs ceiling, three density curves + Delta-bar)
  fig_x1_predicate_scatter        X1 main figure  (3600 per-scene Delta^render vs Delta^geom + 13 divergent cells)

  The last three serve completion plan Sec. 3-B: the 3600-scene main result previously had no figure at all,
  and the $z_t$ dimension had been collapsed away by the aggregate tables.

Discipline
----
1) Every number comes from the row-level data in results/l3_p5/*.json and design_table_r3*.json;
   this script introduces no new model and extrapolates to no configuration that has not been run.
2) All labels are English (the gen_figures.py convention, which avoids missing CJK fonts).
3) Every rendering-side curve is always accompanied by its geometric counterpart, and the two are
   separated by line style within one colour family -- a single-basis figure showing rendering but not geometry is not allowed (this is the basis red line).
4) Only figures/ and results/figures/ are written; gen_figures.py outputs are left untouched.

Output
----
  ../figures/            (already on \graphicspath, used when the skeleton tex is compiled)
  ../results/figures/ (shipped with the package)
"""
from __future__ import annotations

import csv
import io
import json
import os
import statistics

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
EV = _D()
P5 = os.path.join(EV, "l3_p5")
DT = os.path.join(HERE, "design_table_r3.json")
DT_RENDER = os.path.join(HERE, "design_table_r3_render.json")

OUT_TEX = os.path.join(HERE, "..", "figures")          # tex \graphicspath{{figures/}}
OUT_PKG = os.path.join(EV, "figures")
os.makedirs(OUT_TEX, exist_ok=True)
os.makedirs(OUT_PKG, exist_ok=True)

plt.rcParams.update({
    "font.size": 10, "axes.grid": True, "grid.alpha": 0.3,
    "figure.dpi": 150, "savefig.dpi": 150, "axes.axisbelow": True,
})

BLUE, RED, GREY, GREEN = "#1f77b4", "#d62728", "#7f7f7f", "#2ca02c"
_ORANGE, _PURPLE, _BROWN, _PINK, _TEAL = "#ff7f0e", "#9467bd", "#8c564b", "#e377c2", "#17becf"


def savefig(fig, name):
    for d in (OUT_TEX, OUT_PKG):
        fig.savefig(os.path.join(d, name + ".pdf"), bbox_inches="tight")
        fig.savefig(os.path.join(d, name + ".png"), bbox_inches="tight")
    plt.close(fig)
    print("  ->", name + ".{pdf,png}")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- #
# Figure 3 - L3-11  clearance sweep and Delta invariance (D3)
#   left axis: Delta(geom) / Delta(render) -- the two nearly coincide, visual evidence of invariance
#   warning: the quantity is the extremal Delta (Delta_*_mean), not the non-extremal Delta-bar -- label it Delta
#   right axis: feasibility rate -- monotonically decreasing, i.e. invariant Delta is not invariant cost
# --------------------------------------------------------------------------- #
def fig_l3_11(d11):
    agg = d11["agg"]
    clr = [float(a["clearance"]) for a in agg]
    dg = [float(a["Delta_geom_mean"]) for a in agg]
    dr = [float(a["Delta_render_mean"]) for a in agg]
    feas = [float(a["feas_frac_mean"]) for a in agg]

    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    ax.plot(clr, dg, "-", color=BLUE, lw=2.0, marker="o", ms=4,
            label=r"$\Delta$ (geometric)")
    ax.plot(clr, dr, "--", color=RED, lw=1.6, marker="s", ms=3.5, mfc="none",
            label=r"$\Delta$ (render layer)")
    ax.set_xlabel(r"clearance $c_{\rm clr}$ (m)")
    ax.set_ylabel(r"visible gap $\Delta$")
    ax.set_ylim(min(min(dg), min(dr)) - 0.05, max(max(dg), max(dr)) + 0.05)
    ax.set_xticks(clr)

    ax2 = ax.twinx()
    ax2.plot(clr, feas, ":", color=GREY, lw=1.8, marker="^", ms=4,
             label="feasible fraction")
    ax2.set_ylabel("feasible-set fraction", color=GREY)
    ax2.tick_params(axis="y", labelcolor=GREY)
    ax2.grid(False)
    ax2.set_ylim(0, max(feas) + 0.08)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="center right", fontsize=8, framealpha=0.9)

    ax.set_title("L3-11: $\\Delta$ is invariant to clearance (D3)", fontsize=10)
    fig.tight_layout()
    savefig(fig, "fig_l3_11_clearance_delta")


# --------------------------------------------------------------------------- #
# L3-06  blind band coupled with height, z_t x h_u
#   one curve per h_u, z_t on the abscissa; solid for geometry, dashed for rendering
# --------------------------------------------------------------------------- #
def fig_l3_06(d6):
    grid = d6["grid"]
    zs = sorted(grid.keys(), key=float)
    zsf = [float(z) for z in zs]
    hus = sorted(grid[zs[0]].keys(), key=float)
    palette = [BLUE, _ORANGE, GREEN, RED, _PURPLE]

    fig, (axG, axR) = plt.subplots(1, 2, figsize=(9.0, 3.3), sharey=True)
    for ax, key, tag in ((axG, "blind_geom", "geometric"),
                         (axR, "blind_render", "render layer")):
        for i, hu in enumerate(hus):
            vals = [float(grid[z][hu][key]) for z in zs]
            ax.plot(zsf, vals, "-", color=palette[i % len(palette)],
                    lw=1.8, marker="o", ms=3.5, label="$h_u$=%g m" % float(hu))
        ax.set_xlabel(r"target top height $z_t$ (m)")
        ax.set_xticks(zsf)
        ax.set_title("blind band (%s)" % tag, fontsize=10)
    axG.set_ylabel("blind fraction")
    axG.legend(fontsize=8, ncol=2, framealpha=0.9)
    fig.suptitle("L3-06: height coupling of the blind band ($z_t \\times h_u$)",
                 fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    savefig(fig, "fig_l3_06_blindband_coupling")


# --------------------------------------------------------------------------- #
# L3-05  height-separated second view (D5)
#   2x2 facets, one z_t per facet; two curves per facet (looking down / looking up), h2 on the abscissa
# --------------------------------------------------------------------------- #
def fig_l3_05(d5):
    agg = d5["agg"]
    zs = sorted({float(a["z_t"]) for a in agg})
    pitches = sorted({float(a["pitch2"]) for a in agg})
    h2s = sorted({float(a["h2"]) for a in agg})

    lut = {}
    for a in agg:
        lut[(float(a["z_t"]), float(a["pitch2"]), float(a["h2"]))] = a

    fig, axes = plt.subplots(2, 2, figsize=(9.0, 6.0), sharex=True, sharey=True)
    style = {pitches[-1]: (BLUE, "-", "down-looking $+55^\\circ$"),
             pitches[0]: (RED, "--", "up-looking $-30^\\circ$")}

    for idx, z in enumerate(zs):
        ax = axes[idx // 2][idx % 2]
        for p in pitches:
            color, ls, lbl = style[p]
            vals = [float(lut[(z, p, h)]["uav2_unique_render"]) for h in h2s]
            ax.plot(h2s, vals, ls, color=color, lw=1.8, marker="o", ms=3.5, label=lbl)
        ax.axhline(0, color=GREY, lw=0.8)
        ax.set_title("$z_t$ = %g m" % z, fontsize=10)
        ax.set_xticks(h2s)
        if idx // 2 == 1:
            ax.set_xlabel(r"second-UAV height $h_2$ (m)")
        if idx % 2 == 0:
            ax.set_ylabel("unique gain of UAV2 (render)")
        ax.legend(fontsize=8, framealpha=0.9)

    fig.suptitle("L3-05: height-divided second viewpoint (D5)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    savefig(fig, "fig_l3_05_second_view")


# --------------------------------------------------------------------------- #
# L3-12  target height layer -> platform configuration lookup calibration (D2)
#   z_t on the abscissa; three curves: round6 analytic column / joint geometric / joint rendering
#   -- the eye alone shows the two bases converging at high targets and separating at low ones (so D2 fails)
# --------------------------------------------------------------------------- #
def fig_l3_12(dt, dtr):
    parse = dt["L2_double_blind_vs_zt"]
    rl = dtr["render_layer"]["L2_double_blind_vs_zt"]

    zs = [float(z) for z in parse["z_t"]]
    y_parse = [float(v) for v in parse["L2"]]
    y_geom = [float(v) for v in rl["L2_geom"]]
    y_render = [float(v) for v in rl["L2_render"]]

    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    ax.plot(zs, y_parse, "-", color=GREY, lw=2.0, marker="o", ms=4,
            label="round6 analytic (current)")
    ax.plot(zs, y_geom, "--", color=BLUE, lw=1.8, marker="s", ms=3.5, mfc="none",
            label=r"$L_2^{\rm geom}$ (joint audit)")
    ax.plot(zs, y_render, "-.", color=RED, lw=1.8, marker="^", ms=3.5, mfc="none",
            label=r"$L_2^{\rm render}$ (joint audit)")

    ax.set_xlabel(r"target top height $z_t$ (m)")
    ax.set_ylabel(r"double-blind fraction $L_2$")
    ax.set_xticks(zs)
    ax.set_ylim(-0.05, 1.08)
    ax.legend(fontsize=8, loc="lower right", framealpha=0.9)
    ax.set_title("L3-12: lookup-table calibration (D2 not claimed)", fontsize=10)
    fig.tight_layout()
    savefig(fig, "fig_l3_12_lookup_calib")


# --------------------------------------------------------------------------- #
# X1 main-result trio (3600 scenes / 90 cells) -- completion plan Sec. 3-B
#
#   source: results/l3_delta_full/l3_delta_summary.json + 90 per-cell CSVs
#   red line: Delta (extremal) and Delta-bar (non-extremal) must be visually separable
#     (solid vs dashed plus a legend naming extremal/non-extremal); the two are never interchangeable.
#   every number is recomputed from rows/aggregates and machine-checked against MD_FIX at the end of main().
# --------------------------------------------------------------------------- #
X1_SUM = os.path.join(EV, "l3_delta_full", "l3_delta_summary.json")

# hard numbers shared with MD_FIXTURES in gen_l3_tables.py (checked here only, nothing is generated)
MD_FIX = {
    "delta_geom_mean": 0.4199,      # md Sec. 5.3 final
    "bar_delta_geom_mean": 0.2036,  # added after the P0 correction
    "bar_delta_neg_cells": 15,
    "gap_gt_0p01_cells": 13,
    "scenes": 3600,
    "cells": 90,
}

# ---- X2 - L3-10 second-platform station h_2 sweep (completion plan: 36 cells had a table but no figure) ----
X2_SRC = os.path.join(EV, "l3_p4", "l3_p4_h2.json")

# warning, symbol meaning (same source as skeleton L227 / table_x2): $L_2 \equiv 1-U$ is the double-blind share,
#   so lower is better; $L_2=1$ is the failed state where the second platform adds nothing at all, not the best case.
#   the figure must state "lower is better", or the visual direction is read backwards.
X2_UP = r"up-looking $-30^\circ$"
X2_DOWN = r"down-looking $+55^\circ$"

MD_FIX_X2 = {
    "scenes": 1440,        # 36 cells x 40 scenes
    "cells": 36,           # 2 orientations x 9 offsets x 2 z_t
    "per_cell": 40,
    "down_z10_geom": 0.990,    # md Table X2 dead-zone row (3 decimals)
    "down_z10_render": 0.995,
    "up_z10_geom": 0.973,
    "up_z10_render": 0.990,
    "worst_gap": 0.5833,       # largest per-scene disagreement @ up / z_t=10
    "n_nonzero_cells": 4,      # cells with max_abs > 0 (all of them at offset=0)
    "n_diff_scenes": 8,        # scenes where the two predicates disagree
}

CHECKS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append((name, bool(ok), detail))
    if not ok:
        print("  [FAIL] %s  %s" % (name, detail))


def _cell_rows(c: dict) -> list[dict]:
    """Read one cell's 40-row CSV (two-level fallback on paths relative to the round6 root)."""
    base = os.path.basename(c["csv"])
    for p in (os.path.join(EV, "l3_delta_full", base), os.path.join(EV, base)):
        if os.path.exists(p):
            with io.open(p, encoding="utf-8") as f:
                return list(csv.DictReader(f))
    raise FileNotFoundError("per-cell CSV not found: %s" % c["csv"])


def _x1_grouped(summary: dict):
    """Group by (ceiling, z_t) / (ceiling); return the mean over density and the min/max band."""
    by_cz, by_c = {}, {}
    for c in summary["cells"]:
        ce, z, dn = float(c["ceiling"]), float(c["z_t"]), c["density"]
        d = float(c["delta_geom"]["mean"])
        b = float(c["delta_bar_geom"]["mean"])
        by_cz.setdefault((ce, z), []).append((dn, d, b))
        by_c.setdefault(ce, []).append((dn, d, b))
    return by_cz, by_c


def fig_x1_delta_vs_zt(summary: dict) -> None:
    r"""Delta and Delta-bar vs $z_t$, faceted by ceiling 2x3 (each line averaged over density, band = min-max).

    This figure is here because the central claim -- the higher the target, the larger the gain from
    adding one aerial view -- rested entirely on a 19-row aggregate table, with the $z_t$ dimension collapsed.
    """
    by_cz, _ = _x1_grouped(summary)
    ceils = sorted({float(c["ceiling"]) for c in summary["cells"]})
    zts = sorted({float(c["z_t"]) for c in summary["cells"]})

    fig, axes = plt.subplots(2, 3, figsize=(9.0, 4.9), sharex=True, sharey=True)
    for i, ce in enumerate(ceils):
        ax = axes[i // 3][i % 3]
        dg, db, dlo, dhi = [], [], [], []
        for z in zts:
            grp = by_cz[(ce, z)]
            ds = [t[1] for t in grp]
            bs = [t[2] for t in grp]
            dg.append(statistics.mean(ds))
            dlo.append(min(ds))
            dhi.append(max(ds))
            db.append(statistics.mean(bs))
        ax.fill_between(zts, dlo, dhi, color=BLUE, alpha=0.15, lw=0,
                        label="density spread (min–max)")
        ax.plot(zts, dg, "-", color=BLUE, lw=2.0, marker="o", ms=4,
                label=r"$\Delta$ (extremal)")
        ax.plot(zts, db, "--", color=GREY, lw=1.6, marker="s", ms=3.5,
                label=r"$\bar\Delta$ (non-extremal)")
        ax.axhline(1.0, color=GREY, lw=0.7, ls=":")
        ax.set_title(r"$c_{\rm ceil}=%g$ m" % ce, fontsize=9.5)
        ax.set_xticks(zts)
        if i // 3 == 1:
            ax.set_xlabel(r"target top height $z_t$ (m)")
        if i % 3 == 0:
            ax.set_ylabel("visible gap")
        if i == 0:
            ax.legend(fontsize=7, loc="center right", framealpha=0.9)
    axes[0][0].set_ylim(-0.08, 1.12)
    fig.suptitle("X1: the gain grows with target height, and the two predicates "
                 "track it (90 cells, $N=40$ scenes each)", fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    savefig(fig, "fig_x1_delta_vs_zt")


def fig_x1_delta_vs_ceil(summary: dict) -> None:
    r"""Delta vs $c_{\rm ceil}$ (three density curves plus a dashed Delta-bar mean).

    Two facts not previously in the text: (i) the ceiling effect is non-monotone -- it starts near 0,
    jumps to a peak at $c_{\rm ceil}=4$ and then falls monotonically; (ii) the three density curves nearly
    coincide (range < 0.022), so the mechanism is geometric rather than occlusion-density driven.
    """
    by_cz, by_c = _x1_grouped(summary)
    ceils = sorted({float(c["ceiling"]) for c in summary["cells"]})
    dens = ["sparse", "medium", "dense"]
    palette = {dens[0]: GREY, dens[1]: BLUE, dens[2]: RED}

    fig, ax = plt.subplots(figsize=(5.0, 3.4))
    spread = []
    for dn in dens:
        vals = []
        for ce in ceils:
            grp = [t for t in by_c[ce] if t[0] == dn]
            vals.append(statistics.mean(t[1] for t in grp) if grp else float("nan"))
        ax.plot(ceils, vals, "-", color=palette[dn], lw=1.8, marker="o", ms=4,
                label="%s (mean $\\Delta$)" % dn)
        spread.append(vals)
    bar = [statistics.mean(t[2] for t in by_c[ce]) for ce in ceils]
    ax.plot(ceils, bar, "--", color="#2ca02c", lw=1.6, marker="^", ms=4,
            label=r"$\bar\Delta$ (non-extremal, mean)")

    # warning: the two density-spread bases differ and must be stated separately (the same name under
    #   different aggregation is a known source of past incidents):
    #   per_ceil_dev = largest spread of the three density curves at a fixed ceiling (checkable point by point)
    per_ceil_dev = max(max(spread[j][i] for j in range(len(dens)))
                       - min(spread[j][i] for j in range(len(dens)))
                       for i in range(len(ceils)))
    dgrid = [statistics.mean(t[1] for t in by_c[ce]) for ce in ceils]
    dmean_by_dn = {}
    for dn in dens:
        vals = [t[1] for ce in ceils for t in by_c[ce] if t[0] == dn]
        dmean_by_dn[dn] = statistics.mean(vals)
    grid_dev = max(dmean_by_dn.values()) - min(dmean_by_dn.values())

    ax.set_xlabel(r"flight ceiling $c_{\rm ceil}$ (m)")
    ax.set_ylabel("visible gap")
    ax.set_xticks(ceils)
    ax.set_ylim(-0.05, 1.05)
    ax.legend(fontsize=7.5, framealpha=0.9)
    pk = ceils[dgrid.index(max(dgrid))]
    ax.annotate("peak %.3f at $c_{\\rm ceil}=%g$" % (max(dgrid), pk),
                xy=(pk, max(dgrid)), xytext=(pk + 0.7, max(dgrid) + 0.13),
                fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.8, color=GREY))
    ax.text(0.975, 0.05,
            "density spread: %.3f (grid-level) / %.3f (max over ceilings)"
            % (grid_dev, per_ceil_dev),
            transform=ax.transAxes, ha="right", va="bottom", fontsize=7,
            color=GREY)
    ax.set_title("X1: the ceiling effect is non-monotone", fontsize=9.5)
    fig.tight_layout()
    savefig(fig, "fig_x1_delta_vs_ceil")


def fig_x1_predicate_scatter(summary: dict) -> None:
    r"""3600 per-scene points: $\Delta^{\rm render}$ vs $\Delta^{\rm geom}$ plus the diagonal.

    Highlighted are the cells where the two predicates genuinely disagree (per-cell mean gap > 0.01). All of
    them sit at $z_t\le2$\,m and are mostly medium/dense -- not random noise but one corner: short target, heavy occlusion.
    """
    div_tags = {c["tag"] for c in summary["cells"]
                if float(c["mean_abs_gap_render_vs_geom"]) > 0.01}
    keep, div, div_z = [], [], []
    for c in summary["cells"]:
        rd = _cell_rows(c)
        for r in rd:
            pt = (float(r["delta_geom"]), float(r["delta_render"]))
            if c["tag"] in div_tags:
                div.append(pt)
                div_z.append(float(r["z_t"]))
            else:
                keep.append(pt)

    ncell = len(summary["cells"])
    zmax = max(div_z) if div_z else float("nan")
    fig, (axA, axB) = plt.subplots(1, 2, figsize=(9.0, 3.9))

    # ---- left: all 3600 per-scene points (honest view: an extremal statistic concentrates its mass at 0 and 1) ----
    axA.plot([-0.02, 1.02], [-0.02, 1.02], "-", color=GREY, lw=0.9, zorder=1,
             label="identity $\\Delta^{\\rm render}=\\Delta^{\\rm geom}$")
    if keep:
        axA.scatter([p[0] for p in keep], [p[1] for p in keep], s=5, alpha=0.30,
                    color=BLUE, lw=0,
                    label="agreeing cells (%d/%d)" % (ncell - len(div_tags), ncell))
    if div:
        axA.scatter([p[0] for p in div], [p[1] for p in div], s=8, alpha=0.70,
                    color=RED, lw=0,
                    label="divergent cells (%d/%d)" % (len(div_tags), ncell))
    axA.set_xlabel(r"$\Delta^{\rm geom}$ (geometric predicate)")
    axA.set_ylabel(r"$\Delta^{\rm render}$ (render predicate)")
    axA.set_xlim(-0.02, 1.04)
    axA.set_ylim(-0.02, 1.04)
    axA.legend(fontsize=7, loc="upper left", framealpha=0.9)
    axA.set_title("all %d scenes (point mass at 0 and 1 is expected\nfor an "
                  "extremal statistic)" % (len(keep) + len(div)), fontsize=9)

    # ---- right: per-cell mean gap vs z_t -- where the disagreement sits, at a glance ----
    zs = [float(c["z_t"]) for c in summary["cells"]]
    gaps = [float(c["mean_abs_gap_render_vs_geom"]) for c in summary["cells"]]
    ok_z = [z for z, g in zip(zs, gaps) if g <= 0.01]
    ok_g = [g for g in gaps if g <= 0.01]
    axB.scatter(ok_z, ok_g, s=26, color=BLUE, alpha=0.65, lw=0,
                label="gap $\\leq0.01$ (%d cells)" % len(ok_g))
    axB.scatter([z for z, g in zip(zs, gaps) if g > 0.01],
                [g for g in gaps if g > 0.01], s=34, color=RED, alpha=0.85, lw=0,
                label="gap $>0.01$ (%d cells)" % (sum(1 for g in gaps if g > 0.01)))
    axB.axhline(0.01, color=GREY, lw=0.9, ls="--")
    axB.set_xlabel(r"target top height $z_t$ (m)")
    axB.set_ylabel("per-cell mean gap")
    axB.set_xticks(sorted(set(zs)))
    axB.legend(fontsize=7, loc="upper right", framealpha=0.9)
    axB.set_title("the split is not noise: every flagged cell\nsits at "
                  "$z_t\\leq%g$ m" % zmax, fontsize=9)

    fig.suptitle("X1: predicate self-consistency over the full design grid",
                 fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    savefig(fig, "fig_x1_predicate_scatter")
    return div_tags


# --------------------------------------------------------------------------- #
# X2 duo (L3-10 second-platform station sweep, 36 cells x 40 = 1440 scenes)
#
#   warning: the direction is the exact opposite of Delta in X1: larger Delta is better, smaller $L_2\equiv 1-U$ is better.
#     $L_2=1$ is the failed state where the second platform adds nothing, not the best score -- both figures must
#     say (lower is better) in the axis label, so the reader need not recall the definition.
#   warning: same name, different basis (a recurring incident pattern): max_abs here is a per-scene maximum,
#     whereas mean_abs_gap_* in X1 is a per-scene mean; annotations in the figures always read per-scene maximum.
#   every number is recomputed from the rows; the hard reverse-check values live in MD_FIX_X2 for machine checking.
# --------------------------------------------------------------------------- #
def _x2_cells(d: dict) -> dict:
    """Recompute the 36 cells from the rows (never from the aggregate); same basis as gen_l3_tables.table_x2."""
    by: dict = {}
    for r in d["rows"]:
        by.setdefault((r["orient"], round(float(r["offset"]), 3),
                       round(float(r["z_t"]), 3)), []).append(r)
    out = {}
    for k, g in by.items():
        out[k] = {
            "g": statistics.mean(float(r["L2_geom"]) for r in g),
            "r": statistics.mean(float(r["L2_render"]) for r in g),
            "mabs": max(abs(float(r["L2_render"]) - float(r["L2_geom"]))
                        for r in g),
            "n": len(g),
        }
    return out


def fig_x2_h2_scan(cells: dict) -> None:
    r"""X2 main figure: the double-blind share $L_2$ against the station offset $h_2-z_t$, faceted by $z_t$.

    This figure delivers three things that were missing: (i) one-sidedness -- down is effective only for
    $h_2>z_t$ while up is effective only for $h_2<z_t$, the two curves being mirror images; (ii) the dead zone
    is the only offset that takes both arms off the platform at once; (iii) $z_t=15$\,m reproduces the shape at
    $z_t=10$\,m -- yet the table only ever reported $z_t=10$\,m.
    """
    offs = sorted({k[1] for k in cells})
    zts = sorted({k[2] for k in cells})
    style = {"down": (BLUE, "o", X2_DOWN), "up": (_ORANGE, "s", X2_UP)}

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.9), sharey=True)
    for j, z in enumerate(zts):
        ax = axes[j]
        ax.axvspan(-0.42, 0.42, color=RED, alpha=0.10, lw=0, zorder=0)
        for o in ("down", "up"):
            col, mk, lab = style[o]
            yg = [cells[(o, off, z)]["g"] for off in offs]
            yr = [cells[(o, off, z)]["r"] for off in offs]
            ax.plot(offs, yg, "-", color=col, lw=2.0, marker=mk, ms=4,
                    label=lab + " geometric")
            ax.plot(offs, yr, "--", color=col, lw=1.4, marker=mk, ms=3.5,
                    mfc="none", label=lab + " render layer")
        ax.axhline(1.0, color=GREY, lw=0.7, ls=":")
        ax.set_ylim(-0.04, 1.16)
        ax.set_xticks(offs)
        ax.set_xlabel(r"station offset $h_2-z_t$ (m)")
        ax.set_title(r"target top height $z_t=%g$ m" % z, fontsize=10)
        if j == 0:
            ax.set_ylabel(r"double-blind fraction $L_2=1-U$ (lower is better)")
            ax.annotate("the down-looking arm gains nothing\n"
                        r"for $h_2\leq z_t$ (its own blind half-space)",
                        xy=(-3.0, 1.0), xytext=(-4.8, 0.74), fontsize=7.5,
                        arrowprops=dict(arrowstyle="->", lw=0.8, color=GREY))
            ax.text(-5.0, 0.06, "geometric and render-layer curves coincide "
                    "everywhere\nexcept in the shaded coincidence row (drawn on "
                    "top of each other)", fontsize=7, color=GREY, va="bottom")
        else:
            ax.annotate("the only row where both arms\nleave their plateau",
                        xy=(0.0, 0.985), xytext=(-4.6, 0.76), fontsize=7.5,
                        arrowprops=dict(arrowstyle="->", lw=0.8, color=RED))
            ax.legend(fontsize=7, loc="lower right", framealpha=0.9)
    fig.suptitle("X2: a second platform helps only in the half-space it looks into",
                 fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    savefig(fig, "fig_x2_h2_scan")


def fig_x2_predicate_consistency(d: dict, cells: dict) -> None:
    r"""X2 companion figure: disagreement between the two predicates happens only on the overlap rows,

    and is almost everywhere absent per scene. The left panel gives per-cell max_abs (per-scene maximum),
    the right panel the 1440 per-scene points. Both are needed: the left panel alone makes the 0.583
    disagreement look large, yet only 8 of 1440 scenes differ under either predicate -- which is how to read these columns.
    """
    rows = d["rows"]
    same, diff = [], []
    for r in rows:
        g, rr = float(r["L2_geom"]), float(r["L2_render"])
        (same if abs(rr - g) <= 1e-9 else diff).append((g, rr))
    offs = sorted({k[1] for k in cells})

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.7))
    axA = axes[0]
    series = [("down", 10.0, BLUE, X2_DOWN + r", $z_t=10$"),
              ("down", 15.0, GREEN, X2_DOWN + r", $z_t=15$"),
              ("up", 10.0, _ORANGE, X2_UP + r", $z_t=10$"),
              ("up", 15.0, RED, X2_UP + r", $z_t=15$")]
    w = 0.2
    ymax = 0.0
    worst_x = None
    for i, (o, z, col, lab) in enumerate(series):
        xs = [k + (i - 1.5) * w for k in range(len(offs))]
        vs = [cells[(o, off, z)]["mabs"] for off in offs]
        ymax = max(ymax, max(vs))
        axA.bar(xs, vs, w, color=col, label=lab)
        if o == "up" and z == 10.0:
            worst_x = xs[len(offs) // 2]      # the offset=0 bar
    axA.set_xticks(range(len(offs)))
    axA.set_xticklabels(["%g" % o for o in offs])
    axA.set_xlabel(r"station offset $h_2-z_t$ (m)")
    axA.set_ylabel("per-cell maximum over scenes of abs. diff.")
    axA.set_title("predicates disagree only at $h_2=z_t$", fontsize=9.5)
    axA.set_ylim(0, max(ymax * 1.28, 0.1))
    wv = cells[("up", 0.0, 10.0)]["mabs"]
    axA.annotate("%.3f" % wv, xy=(worst_x, wv), xytext=(worst_x + 0.45, wv + 0.02),
                 fontsize=7.5, color=RED)
    axA.legend(fontsize=6.5, framealpha=0.9, loc="upper left", ncol=1)

    axB = axes[1]
    axB.plot([-0.03, 1.05], [-0.03, 1.05], "-", color=GREY, lw=0.9, zorder=1,
             label="identity")
    if same:
        axB.scatter([p[0] for p in same], [p[1] for p in same], s=5, alpha=0.22,
                    color=BLUE, lw=0, zorder=2,
                    label="identical under both predicates (%d/%d)"
                          % (len(same), len(rows)))
    if diff:
        axB.scatter([p[0] for p in diff], [p[1] for p in diff], s=24, alpha=0.9,
                    color=RED, lw=0, zorder=3,
                    label="differ (%d/%d)" % (len(diff), len(rows)))
    n11 = sum(1 for p in same if p[0] == 1.0)
    axB.text(0.60, 0.34, "%d/%d scenes are fully blind\nunder both predicates "
             "(top-right\ncluster)" % (n11, len(rows)), fontsize=7, color=GREY,
             va="center", ha="left")
    axB.set_xlim(-0.03, 1.08)
    axB.set_ylim(-0.03, 1.08)
    axB.set_xlabel(r"per-scene $L_2^{\rm geom}$")
    axB.set_ylabel(r"per-scene $L_2^{\rm render}$")
    axB.set_title("all $%d$ scenes, nothing pooled" % len(rows), fontsize=9.5)
    axB.legend(fontsize=7, loc="upper left", framealpha=0.9)

    fig.suptitle("X2: predicate self-consistency over $%d$ scenes"
                 % len(rows), fontsize=10.5)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    savefig(fig, "fig_x2_predicate_consistency")
    return len(same), len(diff)


def main() -> int:
    print("=" * 62)
    print("paper 1, L3 section figures")
    print("=" * 62)

    need = [os.path.join(P5, "l3_11_clearance_delta.json"),
            os.path.join(P5, "l3_05_height_diverse.json"),
            os.path.join(P5, "l3_05_06_blindband.json"),
            DT, DT_RENDER, X1_SUM, X2_SRC]
    miss = [p for p in need if not os.path.exists(p)]
    if miss:
        print("[ERROR] missing evidence:")
        for m in miss:
            print("   ", m)
        return 2

    d11, d5, d6 = load(need[0]), load(need[1]), load(need[2])
    dt, dtr = load(DT), load(DT_RENDER)
    x1 = load(X1_SUM)
    x2doc = load(X2_SRC)

    fig_l3_11(d11)
    fig_l3_06(d6)
    fig_l3_05(d5)
    fig_l3_12(dt, dtr)
    fig_x1_delta_vs_zt(x1)
    fig_x1_delta_vs_ceil(x1)
    fig_x1_predicate_scatter(x1)

    x2cells = _x2_cells(x2doc)
    fig_x2_h2_scan(x2cells)
    fig_x2_predicate_consistency(x2doc, x2cells)

    # ---- self-check: every plotted quantity must match the md final numbers / the X1 table basis (red line 6) ----
    cells = x1["cells"]
    nscene = sum(len(_cell_rows(c)) for c in cells)
    dg = statistics.mean(float(c["delta_geom"]["mean"]) for c in cells)
    bg = statistics.mean(float(c["delta_bar_geom"]["mean"]) for c in cells)
    nbar_neg = sum(1 for c in cells if float(c["delta_bar_geom"]["mean"]) < 0)
    ndiv = sum(1 for c in cells
               if float(c["mean_abs_gap_render_vs_geom"]) > 0.01)
    div_z = sorted({float(c["z_t"]) for c in cells
                    if float(c["mean_abs_gap_render_vs_geom"]) > 0.01})
    zts = sorted({float(c["z_t"]) for c in cells})
    by_z = {z: statistics.mean(float(c["delta_geom"]["mean"]) for c in cells
                               if float(c["z_t"]) == z) for z in zts}
    zcurve = [by_z[z] for z in zts]
    dens_means = {}
    for dn in ("sparse", "medium", "dense"):
        dens_means[dn] = statistics.mean(float(c["delta_geom"]["mean"])
                                         for c in cells if c["density"] == dn)
    spread = max(dens_means.values()) - min(dens_means.values())
    peak = max(statistics.mean(float(c["delta_geom"]["mean"]) for c in cells
                               if float(c["ceiling"]) == ce)
               for ce in sorted({float(c["ceiling"]) for c in cells}))

    check("X1 fig: scene points = 3600", nscene == MD_FIX["scenes"], "got=%d" % nscene)
    check("X1 fig: cells = 90", len(cells) == MD_FIX["cells"], "got=%d" % len(cells))
    check("X1 fig: mean Delta = 0.4199", round(dg, 4) == MD_FIX["delta_geom_mean"],
          "got=%.6f" % dg)
    check("X1 fig: mean Delta-bar = 0.2036", round(bg, 4) == MD_FIX["bar_delta_geom_mean"],
          "got=%.6f" % bg)
    check("X1 fig: cells with a negative Delta-bar = 15", nbar_neg == MD_FIX["bar_delta_neg_cells"],
          "got=%d" % nbar_neg)
    check("X1 fig: divergent cells = 13", ndiv == MD_FIX["gap_gt_0p01_cells"], "got=%d" % ndiv)
    check("X1 fig: all divergent cells at z_t <= 2 m", div_z and max(div_z) <= 2.0,
          "z_t set = %s" % div_z)
    check("X1 fig: Delta non-decreasing in z_t",
          all(zcurve[i] <= zcurve[i + 1] + 1e-9 for i in range(len(zcurve) - 1)),
          "%.4f → %.4f" % (zcurve[0], zcurve[-1]))
    check("X1 fig: ceiling peak = 0.776", round(peak, 3) == 0.776, "got=%.6f" % peak)
    check("X1 fig: whole-grid density spread < 0.022 (the basis cited in the text)", spread < 0.022,
          "grid-level spread=%.6f" % spread)
    # a basis different from the line above: the largest spread at a fixed ceiling (the second note in the figure)
    per_ceil = max(
        max(statistics.mean(float(c["delta_geom"]["mean"]) for c in cells
                            if float(c["ceiling"]) == ce and c["density"] == dn)
            for dn in ("sparse", "medium", "dense"))
        - min(statistics.mean(float(c["delta_geom"]["mean"]) for c in cells
                              if float(c["ceiling"]) == ce and c["density"] == dn)
              for dn in ("sparse", "medium", "dense"))
        for ce in sorted({float(c["ceiling"]) for c in cells}))
    check("X1 fig: per-ceiling density spread <= 0.065", per_ceil <= 0.065,
          "per-ceiling max=%.6f (do not confuse with the 0.022 above)" % per_ceil)

    # ---- X2 self-check: 36 cells / 1440 scenes --------------------------------- #
    # warning, direction: $L_2\equiv 1-U$ is the double-blind share, so smaller is better; $L_2=1$ is a failed state.
    #   every "monotone" below means decreasing in $|h_2-z_t|$ inside the effective half-space.
    f2 = MD_FIX_X2
    x2rows = x2doc["rows"]
    check("X2 fig: scenes = %d" % f2["scenes"], len(x2rows) == f2["scenes"],
          "got=%d" % len(x2rows))
    check("X2 fig: cells = %d" % f2["cells"], len(x2cells) == f2["cells"],
          "got=%d" % len(x2cells))
    ns = sorted({v["n"] for v in x2cells.values()})
    check("X2 fig: %d scenes per cell" % f2["per_cell"], ns == [f2["per_cell"]],
          "got=%s" % ns)

    x2dev = 0.0
    for a in x2doc["agg"]:
        k = (a["orient"], round(float(a["offset"]), 3),
             round(float(a["z_t"]), 3))
        c = x2cells[k]
        x2dev = max(x2dev, abs(c["g"] - float(a["L2_geom_mean"])),
                    abs(c["r"] - float(a["L2_render_mean"])),
                    abs(c["mabs"] - float(a["max_abs"])))
    check("X2 fig: L2 recomputed from the rows agrees", x2dev <= 1e-4, "max dev=%.2e" % x2dev)

    offs2 = sorted({k[1] for k in x2cells})
    zts2 = sorted({k[2] for k in x2cells})
    dz = x2cells[("down", 0.0, 10.0)]
    uz = x2cells[("up", 0.0, 10.0)]
    check("X2 md: down dead zone %.3f/%.3f" % (f2["down_z10_geom"], f2["down_z10_render"]),
          round(dz["g"], 3) == f2["down_z10_geom"]
          and round(dz["r"], 3) == f2["down_z10_render"],
          "got=%.6f/%.6f" % (dz["g"], dz["r"]))
    check("X2 md: up dead zone %.3f/%.3f" % (f2["up_z10_geom"], f2["up_z10_render"]),
          round(uz["g"], 3) == f2["up_z10_geom"]
          and round(uz["r"], 3) == f2["up_z10_render"],
          "got=%.6f/%.6f" % (uz["g"], uz["r"]))

    bad = []
    for z in zts2:
        for off in offs2:
            dn, up = x2cells[("down", off, z)], x2cells[("up", off, z)]
            if off < 0 and dn["g"] < 0.999:
                bad.append("down z%g off%g=%.4f should be 1" % (z, off, dn["g"]))
            if off > 0 and up["g"] < 0.999:
                bad.append("up z%g off%g=%.4f should be 1" % (z, off, up["g"]))
            if off > 0 and dn["g"] > 0.95:
                bad.append("down z%g off%g=%.4f should be well below 1" % (z, off, dn["g"]))
            if off < 0 and up["g"] > 0.95:
                bad.append("up z%g off%g=%.4f should be well below 1" % (z, off, up["g"]))
    check("X2 fig: one-sidedness D6 (36/36 cells)", not bad, "violations=%s" % (bad or "none"))

    mono, mdet = True, []
    for z in zts2:
        for o, sgn in (("down", 1), ("up", -1)):
            seq = [x2cells[(o, off, z)]["g"] for off in offs2
                   if (off > 0 if sgn > 0 else off < 0)]
            seq = seq if sgn > 0 else seq[::-1]      # near to far (|offset| increasing)
            okv = all(seq[i] >= seq[i + 1] - 1e-9 for i in range(len(seq) - 1))
            mono = mono and okv
            mdet.append("%s/z%g=%s" % (o, z, "mono" if okv else "NOT"))
    check("X2 fig: $L_2$ decreasing inside the effective half-space (4/4)", mono, " ".join(mdet))

    nzc = sum(1 for v in x2cells.values() if v["mabs"] > 0)
    nzoff = sorted({k[1] for k, v in x2cells.items() if v["mabs"] > 0})
    check("X2 fig: divergent cells = %d, all at offset=0" % f2["n_nonzero_cells"],
          nzc == f2["n_nonzero_cells"] and nzoff == [0.0],
          "cells=%d offset set=%s" % (nzc, nzoff))
    wk = max(x2cells.items(), key=lambda t: t[1]["mabs"])
    check("X2 fig: worst disagreement = %.4f @ up/$z_t$=10" % f2["worst_gap"],
          round(wk[1]["mabs"], 4) == f2["worst_gap"]
          and wk[0][0] == "up" and wk[0][2] == 10.0,
          "got=%.6f @ %s/off%g/z%g" % (wk[1]["mabs"], wk[0][0], wk[0][1], wk[0][2]))
    ndfs = sum(1 for r in x2rows
               if abs(float(r["L2_render"]) - float(r["L2_geom"])) > 1e-9)
    check("X2 fig: per-scene deviations = %d" % f2["n_diff_scenes"],
          ndfs == f2["n_diff_scenes"], "got=%d" % ndfs)
    fea = all(bool(r["feasible"]) for r in x2rows)
    cei = sorted({float(r["ceiling"]) for r in x2rows})
    check("X2 fig: feasibility gate not binding (ceiling always 40, feasible all True)",
          fea and cei == [40.0], "ceiling=%s feasible_all=%s" % (cei, fea))
    # the z_t=15 versus z_t=10 difference vanishes as |offset| grows (the quantitative twin of the identical panels)
    gapdiff = [x2cells[("down", off, 15.0)]["g"] - x2cells[("down", off, 10.0)]["g"]
               for off in offs2 if off > 0]
    check("X2 fig: $z_t$ difference shrinks with $|h_2-z_t|$ (down arm)",
          all(gapdiff[i] >= gapdiff[i + 1] - 1e-9 for i in range(len(gapdiff) - 1))
          and gapdiff[0] > 0, "Δ=%.4f→%.4f" % (gapdiff[0], gapdiff[-1]))

    print()
    print("output directories:")
    print("  ", os.path.abspath(OUT_TEX), "  (tex \\graphicspath)")  # figtext-ok (a tex command in a terminal message, never drawn)
    print("  ", os.path.abspath(OUT_PKG), "  (shipped with the package)")
    print()
    print("-" * 62)
    nok = sum(1 for _, o, _ in CHECKS if o)
    print("self-check: %d/%d PASS" % (nok, len(CHECKS)))
    for n, o, d in CHECKS:
        print("  %s %-34s %s" % ("[OK]  " if o else "[FAIL]", n, d))
    return 0 if nok == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
