# -*- coding: utf-8 -*-
r"""
gen_fig_JSTARS_curves.py -- the three result curves of Paper I, JSTARS two-column edition (1x3, figure* full width)

* Why this is a new script instead of an edit of gen_figures.py:
  - the three curve figures of gen_figures.py were designed for the 49-page single-column skeleton (4.2x3.0 in, 7--8 pt type).
    Under IEEEtran's two columns \columnwidth is only 3.455 in, so dropping the old figure in at
    0.32\columnwidth (the first compressed draft) scales by about 0.28 and prints 8 pt type at 2.2 pt: unreadable.
  - a full-width figure* has \textwidth = 7.16 in available. This script draws at (7.16, 2.25) in and the
    paper includes it as width=\textwidth, so the scale factor is about 1.0, the in-figure size is the printed
    size, and everything is >= 8 pt, which meets the IEEE requirement for text inside figures.

* Red line (project §2): every number inside a figure is computed live from the evidence files, never hard-coded.
  The data sources are identical to gen_figures.py, so the two editions cannot contradict each other:
    results/compare_baselines/coverage_vs_step.csv
    results/compare_baselines/l2_vs_zt.csv
    results/compare_baselines/delta_vs_ceiling.csv

* The jstars_ prefix keeps this file alongside the single-column edition and never overwrites the 49-page figures.

Output: figures/fig_jstars_curves.pdf / .png plus a copy under results/figures/
"""
import os
import csv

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
EVD = _D()
CB = os.path.join(EVD, "compare_baselines")
OUT_WS = os.path.join(HERE, "..", "figures")
OUT_PKG = os.path.join(EVD, "figures")
os.makedirs(OUT_WS, exist_ok=True)
os.makedirs(OUT_PKG, exist_ok=True)

BLUE, RED, GREY = "#1f77b4", "#d62728", "#7f7f7f"

# two-column layout constants (measured on IEEEtran journal: \textwidth 7.16 in, \columnwidth 3.455 in)
FIG_W = 7.16        # figure* full width, one-to-one with width=\textwidth in the paper
FIG_H = 2.25
FS_LABEL = 9.0      # axis labels
FS_TICK = 8.0       # tick labels
FS_TITLE = 9.0      # subplot titles
FS_LEG = 8.0        # legend
FS_ANN = 8.0        # in-figure annotations

plt.rcParams.update({
    "font.size": FS_TICK,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "axes.axisbelow": True,
    "mathtext.fontset": "stix",
})


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def savefig(fig, name):
    for d in (OUT_WS, OUT_PKG):
        fig.savefig(os.path.join(d, name + ".pdf"), bbox_inches="tight")
        fig.savefig(os.path.join(d, name + ".png"), bbox_inches="tight")
    plt.close(fig)


def _tick(ax):
    ax.tick_params(labelsize=FS_TICK)


def panel_a(ax):
    rows = _read_csv(os.path.join(CB, "coverage_vs_step.csv"))
    step = [int(r["step"]) for r in rows]
    ours = [float(r["ours_mean"]) for r in rows]
    ours_s = [float(r["ours_std"]) for r in rows]
    naive = [float(r["naive_mean"]) for r in rows]
    o_end, n_end = ours[-1], naive[-1]
    rel = (n_end - o_end) / o_end * 100.0

    ax.plot(step, ours, "-o", color=BLUE, ms=3.5, lw=1.6, label="ours")
    ax.fill_between(step, [o - s for o, s in zip(ours, ours_s)],
                    [o + s for o, s in zip(ours, ours_s)], color=BLUE, alpha=0.15)
    ax.plot(step, naive, "--s", color=RED, ms=3.5, lw=1.6, label="naive proxy")
    ax.axhline(o_end, color=BLUE, ls=":", lw=0.9)
    ax.axhline(n_end, color=RED, ls=":", lw=0.9)
    # the two end-value labels sit left and right of each other, so that (x=step[-1], ha=right) cannot collide;
    # the upper limit is raised to 1.20 to leave headroom for the red-line label (1.12 pushed "+x pct" off the axes).
    ax.annotate("%.4f" % o_end, (step[-1], o_end), color=BLUE,
                fontsize=FS_ANN, va="top", ha="right")
    ax.annotate("%.4f (+%.1f pct)" % (n_end, rel), (step[0], n_end), color=RED,
                fontsize=FS_ANN, va="bottom", ha="left")
    ax.set_xlabel("planning step", fontsize=FS_LABEL)
    ax.set_ylabel("converged coverage", fontsize=FS_LABEL)
    ax.set_ylim(0, 1.20)
    ax.set_title("(a) coverage vs step, 8 m ceiling", fontsize=FS_TITLE)
    ax.legend(fontsize=FS_LEG, loc="lower right", framealpha=0.9)
    _tick(ax)


def panel_b(ax):
    rows = _read_csv(os.path.join(CB, "l2_vs_zt.csv"))
    bins = [r["zt_bin"] for r in rows]
    ours = [float(r["ours_blind_frac"]) for r in rows]
    naive = [float(r["naive_blind_frac"]) for r in rows]
    x = list(range(len(bins)))

    ax.plot(x, ours, "-o", color=BLUE, ms=4, lw=1.8, label="ours")
    ax.plot(x, naive, "--s", color=RED, ms=4, lw=1.6, label="naive proxy")
    ax.set_xticks(x)
    ax.set_xticklabels(bins, fontsize=FS_TICK)
    ax.set_xlabel(r"target height $z_t$ (m, binned)", fontsize=FS_LABEL)
    ax.set_ylabel(r"double-blind $L_2$", fontsize=FS_LABEL)
    mono = all(ours[i + 1] >= ours[i] - 1e-12 for i in range(len(ours) - 1))
    ax.set_title("(b) $L_2$ vs $z_t$ (%s)" % ("monotone" if mono else "non-monotone"),
                 fontsize=FS_TITLE)
    ax.legend(fontsize=FS_LEG, loc="upper left", framealpha=0.9)
    _tick(ax)


def panel_c(ax):
    rows = _read_csv(os.path.join(CB, "delta_vs_ceiling.csv"))
    ceil = [float(r["ceiling"]) for r in rows]
    d_ours = [float(r["ours_delta_mean"]) for r in rows]
    d_ours_s = [float(r["ours_delta_std"]) for r in rows]
    d_naive = [float(r["naive_delta"]) for r in rows]
    xlab = ["open" if c == 0 else "%g" % c for c in ceil]
    x = list(range(len(ceil)))

    ax.errorbar(x, d_ours, yerr=d_ours_s, fmt="-o", color=BLUE, ms=4, lw=1.8,
                capsize=3, label=r"ours $\Delta$")
    ax.plot(x, d_naive, "--s", color=RED, ms=4, lw=1.6, label=r"naive $\Delta$")
    ax.set_xticks(x)
    ax.set_xticklabels(xlab, fontsize=FS_TICK)
    ax.set_xlabel("flight ceiling (m)", fontsize=FS_LABEL)
    ax.set_ylabel(r"coverage overestimate $\Delta$", fontsize=FS_LABEL)
    ax.set_title(r"(c) $\Delta$ vs limit height", fontsize=FS_TITLE)
    ip = max(range(len(d_ours)), key=lambda i: d_ours[i])
    # the legend takes the top right and the peak pushes into the y ticks, so the label goes in the empty area below right
    ax.annotate(r"$\Delta$=%.2f" % d_ours[ip], (ip, d_ours[ip]),
                xytext=(6, 2), textcoords="offset points",
                color=BLUE, fontsize=FS_ANN, va="bottom", ha="left")
    ax.legend(fontsize=FS_LEG, loc="upper right", framealpha=0.9)
    _tick(ax)


def main():
    fig, axes = plt.subplots(1, 3, figsize=(FIG_W, FIG_H))
    panel_a(axes[0])
    panel_b(axes[1])
    panel_c(axes[2])
    fig.tight_layout()
    savefig(fig, "fig_jstars_curves")
    print("[OK] figures/fig_jstars_curves.pdf  (%.2f x %.2f in, fontsize >= 8 pt)"
          % (FIG_W, FIG_H))


if __name__ == "__main__":
    main()
