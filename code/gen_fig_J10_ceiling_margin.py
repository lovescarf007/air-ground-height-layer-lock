# -*- coding: utf-8 -*-
"""
J-10 - feasible station margin under the height cap: feasible_hu_frac vs cap (5 target heights)
======================================================================
Landing point: Sec. 5.2 (after Fig.~\ref{fig:inv}) / Sec. 5.5 (universality across target heights)
Source: results/structcrack/l2_exact.json -> the by_ceiling[] entries
         ceiling / z_t / feasible_hu_frac (N=40 gold envelope, medium clutter, bar targets)
Definition: feasible_hu_frac = the share of candidate UAV stations that remain admissible under a given height cap.
         It measures directly how much manoeuvring freedom the airspace budget leaves (note: it measures
         station margin, not coverage -- it is not the same quantity as $L_2$ and the two must not be mixed).
Point: (1) as the cap falls from 0 to 4 m the margin collapses from about 0.98 to about 0.07 (-90.8 pp at $z_t=10$),
          which is direct evidence for mechanism (i) of A4;
        (2) the five target-height curves nearly coincide (at any fixed cap the spread across $z_t$ is <= 3.0 pp,
          while the cap alone produces a drop of 89.8--91.0 pp, an order of magnitude larger)
          so the collapse is a property of the airspace, not of the target: however high the target,
             where one is allowed to fly is throttled by the cap in nearly the same way.
        (3) Fig.~\ref{fig:inv}(d-L) draws only $z_t=10$ m; this figure adds the other four levels
           and states the cross-$z_t$ conclusion, so the two figures divide the work rather than repeat it.

Red lines observed
--------
1. Nothing hand-typed: every feasible_hu_frac is read from the JSON, and spreads and drops are computed.
2. Digit-for-digit agreement with body L729--730 / L900: 0.985 -> 0.0775 (0 to 4 m),
   0.230 @6 m, 0.525 @12 m, 0.738 @20 m (the $z_t=10$ m column), all compared in-script.
3. $h^\\star$ (mission height cap, measured by sweep) and $h_u^*$ (critical station, analytic) are not interchangeable:
   this figure draws only the 8 m scene-cap reference line and the $h_u^*\\in[13.33,20]$ m band at $z_t=10$,
   and states in the figure that the two differ.
4. Conservative wording: the figure only says the cross-$z_t$ dispersion is an order of magnitude smaller than
   the cap drop, never that the effect is independent of $z_t$ (3.0 pp remains, and its significance was not tested).
5. This figure involves neither $\\Delta$ nor $\\bar\\Delta$, and neither symbol appears in it.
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

CIEL_REF = 8.0                      # the fixed height cap of this paper's scene
HU_STAR_Z10 = (13.33, 20.0)         # body L710: h_u* = z_t/beta in [13.33, 20.0] m at z_t=10
MAX_SPREAD = 0.031                  # upper bound on the cross-z_t spread (assertion threshold; the value itself is computed)
REF_Z10 = {0.0: 0.985, 4.0: 0.0775, 6.0: 0.230, 8.0: 0.3625,
           12.0: 0.525, 20.0: 0.738}   # body L729--730 (the text reports 0.738 at 20 m)

FAIL = []


def ck(name, ok, detail=""):
    print("  [%s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


def self_check(grid):
    """grid: {(ceiling, z_t): feasible_hu_frac}"""
    print("=" * 78)
    print("J-10 self-check (feasible station margin against the text, plus an order-of-magnitude comparison of the cross-z_t dispersion)")
    print("=" * 78)

    ceilings = sorted({c for c, _ in grid})
    zts = sorted({z for _, z in grid})
    ck("cap levels = {0,4,6,8,12,20} m", ceilings == [0.0, 4.0, 6.0, 8.0, 12.0, 20.0],
       str(ceilings))
    ck("target heights = {0.3,2,5,10,15} m", zts == [0.3, 2.0, 5.0, 10.0, 15.0], str(zts))

    # (1) digit-for-digit agreement with the z_t=10 column of body L729--730 / L900
    bad = []
    for c, exp in REF_Z10.items():
        got = grid[(c, 10.0)]
        if abs(got - exp) > 5e-4:
            bad.append((c, got, exp))
    ck("the $z_t=10$ m column agrees with 0.985/0.0775/0.230/../0.738", not bad,
       "; ".join("c=%g got=%.4f exp=%.3f" % t for t in bad) if bad
       else "6 levels digit for digit")

    # (2) the 0 to 4 m collapse (mechanism (i) of A4)
    drop = {z: grid[(0.0, z)] - grid[(4.0, z)] for z in zts}
    ck("collapse over 0 to 4 m >= 0.85 (every z_t level)",
       all(v >= 0.85 for v in drop.values()),
       " ".join("z=%g:%.4f" % (z, drop[z]) for z in zts))

    # (3) cross-z_t dispersion against the cap drop: an order of magnitude apart
    spread = {c: max(grid[(c, z)] for z in zts) - min(grid[(c, z)] for z in zts)
              for c in ceilings}
    ck("spread across $z_t$ <= 3.1 pp at any cap", max(spread.values()) <= MAX_SPREAD,
       " ".join("c=%g:%.4f" % (c, spread[c]) for c in ceilings))
    ratio = min(drop.values()) / max(spread.values())
    ck("cap drop / cross-$z_t$ spread > 10 (an order of magnitude)", ratio > 10.0,
       "min_drop=%.4f  max_spread=%.4f  ratio=%.1f"
       % (min(drop.values()), max(spread.values()), ratio))

    # (4) monotone recovery with the cap (beyond 4 m)
    for z in zts:
        seq = [grid[(c, z)] for c in ceilings[1:]]
        ok = all(seq[i] <= seq[i + 1] + 1e-12 for i in range(len(seq) - 1))
        ck("$z_t=%g$ m: non-decreasing in the cap beyond 4 m" % z, ok,
           " ".join("%.4f" % v for v in seq))

    # (5) at the 8 m cap the margin is still below one half (the airspace budget removes usable stations)
    ck("margin < 0.5 under the 8 m cap (every z_t level)",
       all(grid[(8.0, z)] < 0.5 for z in zts),
       " ".join("%.4f" % grid[(8.0, z)] for z in zts))

    # (6) keeping it apart from h_u*: 8 m is far below the lower end of h_u* at z_t=10
    ck("8 m cap < lower end %.2f m of $h_u^*(z_t=10)$" % HU_STAR_Z10[0],
       CIEL_REF < HU_STAR_Z10[0])

    # (7) the interval of the cross-$z_t$ drop (the figure and the text both cite it; the first draft
    #     hard-coded 85.7--90.8 while the value is 89.75--91.0, so this assertion pins it and forbids hand-typing)
    lo, hi = min(drop.values()) * 100.0, max(drop.values()) * 100.0
    ck("0 to 4 m drop in [89.7, 91.0] pp (over the 5 z_t levels, not 85.7--90.8)",
       abs(lo - 89.75) < 0.05 and abs(hi - 91.0) < 0.05,
       "%.2f--%.2f pp" % (lo, hi))
    ratio = lo / (max(spread.values()) * 100.0)
    ck("drop lower bound / cross-$z_t$ spread about 29.9x (the figure annotates 30x)",
       abs(ratio - 29.9) < 0.2, "%.1f×" % ratio)

    print("=" * 78)
    if FAIL:
        print("self-check FAIL %d items, refusing to draw" % len(FAIL))
        sys.exit(1)
    print("self-check passed -> drawing")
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

    # warning: everything is computed from the data, nothing hand-typed (revised 2026-10-17: the first draft
    #   wrote the cross-z_t drop interval as 85.7--90.8 pp when it is 89.8--91.0 pp -- hand-written numbers are suspect by default)
    DROP_LO = min(drop.values()) * 100.0          # lower end of the 0 to 4 m drop (over the 5 z_t levels)
    DROP_HI = max(drop.values()) * 100.0          # upper end
    SPREAD_MAX = max(spread.values()) * 100.0     # largest cross-z_t spread = 3.00 pp
    DROP_Z10 = drop[10.0] * 100.0                 # drop at z_t=10 = 90.8 pp
    RATIO = DROP_LO / SPREAD_MAX                  # ≈ 29.9×

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(11.0, 4.3),
                                   gridspec_kw={"width_ratios": [1.34, 1.0]})
    fig.patch.set_facecolor("white")

    # ---------------- (a) margin vs cap (five curves) ----------------
    for z in zts:
        ys = [grid[(c, z)] for c in ceilings]
        axA.plot(ceilings, ys, "-o", color=COLS[z], markersize=5.0,
                 linewidth=1.9 if z == 10.0 else 1.5,
                 label=r"$z_t=%g$ m" % z, zorder=5 if z == 10.0 else 4)

    # 8 m cap reference line
    axA.axvline(CIEL_REF, color="#A32D2D", linewidth=1.4, linestyle=":", zorder=3)
    axA.text(CIEL_REF + 0.35, 1.005, r"$8$ m ceiling",
             fontsize=8.4, color="#A32D2D", va="top")
    # h_u*(z_t=10) band (the analytic critical station, not the h* mission cap)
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

    # ---------------- (b) cross-z_t dispersion vs the cap drop ----------------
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
