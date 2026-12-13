# -*- coding: utf-8 -*-
"""
J-9 - the illusion of the baseline proxy: coverage-vs-step curves plus a decomposition of the overestimate
==========================================================
Landing point: Sec. 5.2 "Three curves" (a) Coverage--steps (body L855--860, L878--881)
Source: results/compare_baselines/coverage_vs_step.csv (pure-simulation harness, N=24 scenes)
         ours = dead zone (A2) + UGV rescue ceiling (A3) + height cap (A4);
         naive = a faithful proxy of OA-NBV/DRAGON/GLIDE/RRF/Broyles (occlusion aware but
                  blind to the dead zone / the height cap / the rescue ceiling)
Point: naive saturates at 0.9915 by step 5 and never moves again -- a book figure that reads
         as almost full coverage; ours climbs to step 26 and stops at 0.8859.
         The gap is +10.56 pp (+11.9% relative): coverage the planner believes it sees and which
         does not exist.
         Faster too: reaching 95% of its own final value takes ours 14 steps against naive 4 (3.5x),
         so the proxy does not merely overstate, it overstates earlier -- it converges early to the wrong answer.

2026-10-19 harness fix (UGV branch wiring)
--------------------------------------
`s_compare_baselines.precompute_vis` tested the platform type with `c[2] >= 0.5`, while a UGV candidate
sits at height 0.6, so all 25 UGV candidates were routed into `see_uav` and `see_ugv` was called zero times.
A3 (UGV rescue ceiling 7.44 m) and the UGV pitch ceiling therefore never entered, and the claim
"ours = A2+A3+A4" in the text did not hold. After the fix the ours final value moved from 0.8750 to 0.8859
and the overestimate from +11.65 pp to +10.56 pp (naive untouched at 0.9915). Every number in this
figure is now computed from the CSV; REF_* only closes the loop against the text and no longer feeds the drawn text.

Red lines observed
--------
1. Every number is read from the CSV, final values, gaps and convergence steps alike; recomputation and comparison against the text are built in.
2. The convergence step needs a definition: this paper uses the first step reaching 95% of each curve's own
   final value, and figure and caption must both state it (otherwise "14 vs 4" cannot be checked), so the script recomputes 95% as a self-check.
3. Wording red line F-3 (updated 2026-10-19): after the fix curve (b) of the harness is non-decreasing
   (both bins at $z_t\\le5$ m read 0.0000), yet this figure draws curve (a) only and does not carry (b)'s monotonicity.
4. The harness must be described as a pure-simulation proxy, not a reproduction of a real planner, so the figure is marked proxy.
5. This figure carries no $L_2$, $\\Delta$ or $\\bar\\Delta$, which keeps its basis clear of Fig. (c) / Table.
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

CONV_FRAC = 0.95          # convergence test: 95% of each curve's final value
# down REF_* only closes the loop against the text (kept in step with the 2026-10-19 UGV fix).
#   all drawn text is computed from the CSV; nothing may be hard-coded again.
REF_GAP_PP = 10.56        # text Sec. 5.2(a) / both captions: +10.56 percentage points
REF_REL = 11.9            # text: relative +11.9%
REF_OURS_FINAL = 0.8859   # text Sec. 5.2(a) / fig:curves(a) / fig:proxyillusion(a)
REF_NAIVE_FINAL = 0.9915  # same as above
REF_STEPS_OURS = 14       # text: convergence step of ours (95% definition)
REF_STEPS_NAIVE = 4       # text: convergence step of naive
REF_RATIO = 3.5           # text: step ratio 3.5x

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
    """First step reaching frac times that curve's final value (final value = the last step)."""
    final = rows[-1][key]
    thr = final * frac
    for r in rows:
        if r[key] >= thr:
            return r["step"], final, thr
    return None, final, thr


def self_check(rows):
    print("=" * 78)
    print("J-9 self-check (coverage--steps agrees with Sec. 5.2(a) digit for digit)")
    print("=" * 78)

    _n = len(rows)
    ck("steps = 1..%d contiguous" % _n, [r["step"] for r in rows] == list(range(1, _n + 1)),
       "n=%d" % _n)

    o_final, n_final = rows[-1]["ours"], rows[-1]["naive"]
    ck("ours final = %.4f" % REF_OURS_FINAL, abs(o_final - REF_OURS_FINAL) < 5e-5,
       "got=%.4f @ step %d" % (o_final, rows[-1]["step"]))
    ck("naive final = %.4f" % REF_NAIVE_FINAL,
       abs(n_final - REF_NAIVE_FINAL) < 5e-5, "got=%.4f" % n_final)

    gap_pp = (n_final - o_final) * 100.0
    ck("overestimate = +%.2f pp (same basis as the text)" % REF_GAP_PP,
       abs(gap_pp - REF_GAP_PP) < 0.02, "got=%.4f pp" % gap_pp)
    rel = (n_final - o_final) / o_final * 100.0
    ck("relative overestimate = +%.1f%% (text)" % REF_REL, abs(rel - REF_REL) < 0.05,
       "got=%.3f%%" % rel)

    # naive saturates early: constant from the first step that reaches its final value
    n_first = next(r["step"] for r in rows if abs(r["naive"] - n_final) < 1e-12)
    ck("naive saturates at step %d and stays constant" % n_first,
       all(abs(r["naive"] - n_final) < 1e-12 for r in rows[n_first - 1:]),
       "first_at=%d" % n_first)

    # ours increases monotonically (true of curve (a) only; curve (b) is not involved)
    ck("ours non-decreasing in steps (curve (a) only)",
       all(rows[i]["ours"] <= rows[i + 1]["ours"] + 1e-12 for i in range(len(rows) - 1)))

    # convergence step (definition: the first step reaching 95% of the respective final value)
    so, of, tho = first_step_at(rows, "ours", CONV_FRAC)
    sn, nf, thn = first_step_at(rows, "naive", CONV_FRAC)
    ck("convergence test = %.0f%% of the final value" % (CONV_FRAC * 100), True,
       "thr_ours=%.5f  thr_naive=%.5f" % (tho, thn))
    ck("ours convergence step = %d" % REF_STEPS_OURS, so == REF_STEPS_OURS, "got=%s" % so)
    ck("naive convergence step = %d" % REF_STEPS_NAIVE, sn == REF_STEPS_NAIVE,
       "got=%s" % sn)
    ck("step ratio = %.1fx" % REF_RATIO, abs(so / sn - REF_RATIO) < 1e-12,
       "got=%.3f" % (so / sn))

    # early gap: the peak must sit in the early part (step 3) -- the figure shows the proxy overstating from the start
    _gaps = [(r["naive"] - r["ours"]) * 100.0 for r in rows]
    _imax = max(range(len(_gaps)), key=lambda i: _gaps[i])
    ck("over-report peak lands early (step 3, > 40 pp)",
       _imax == 2 and _gaps[_imax] > 40.0,
       "peak=%.2f pp @ step %d" % (_gaps[_imax], _imax + 1))

    print("=" * 78)
    if FAIL:
        print("self-check FAIL %d items, refusing to draw" % len(FAIL))
        sys.exit(1)
    print("self-check passed -> drawing")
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

    # ---------------- (a) coverage vs steps ----------------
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

    # reference lines at the final levels plus the gap bracket
    axA.axhline(n_final, color=C_NAIVE, linewidth=0.9, linestyle=":", zorder=3)
    axA.axhline(o_final, color=C_OURS, linewidth=0.9, linestyle=":", zorder=3)
    # everything below is computed from the CSV (2026-10-19) -- no hard-coded number may appear in the figure
    L = len(rows)
    _gap_pp = (n_final - o_final) * 100.0
    _rel = (n_final - o_final) / o_final * 100.0
    _nfrz = next(r["step"] for r in rows if abs(r["naive"] - n_final) < 1e-12)
    axA.annotate("", xy=(L - 0.7, o_final), xytext=(L - 0.7, n_final),
                 arrowprops=dict(arrowstyle="<->", color="#7A2E1E",
                                 linewidth=1.3))
    # note: .format rather than %-formatting -- the figure needs a real `\%` (percent in mathtext),
    #     and `%`-formatting takes the `%\` inside `\%$` for an illegal conversion.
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

    # ---------------- (b) early illusion and convergence speed ----------------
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

    # pitfall: this block carries the in-figure percent `$95\%$`, and %-formatting would take the `%$`
    #     inside `\%$` for a conversion => the whole block uses .format (adjacent literals are joined before the operator is read, so bracketing is explicit).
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
