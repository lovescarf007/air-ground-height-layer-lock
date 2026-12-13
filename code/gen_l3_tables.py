#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""Export the CSV and LaTeX fragments for the L3 tables of Paper I (X1/X2/X3 + Tables 3/6/7/12).

Background
----------
The skeleton .tex names, in its §5.3/§5.5, the Main Result tables (X1/X2/X3) plus Table 3
(L3-11, D3) / Table 6 (L3-05, D5) / Table 7 (L3-06) / Table 12 (L3-12, D2), yet
`gen_41_tables_csv.py` covers only the two older tables of §5.7/§5.11 -- this script fills
in all seven.

X1/X2/X3 cover the main-result numbers that are **already fixed in the manuscript but
absent from every .tex file**
(0.4199/0.4193/0.0044/0.0569/21-90/13-90/64-90/0.990/0.995/0.973/0.2267/0.4010).
The script pins those manuscript values in `MD_FIXTURES` as **reverse-check targets**:
every exported item must agree with them, and a single FAIL means the export has drifted
from the manuscript and must not be written back. That is the closure criterion for the
kind of gap a section listing cannot reveal and only a number cross-check exposes.

Design rules (following the discipline of gen_41_tables_csv.py)
---------------------------------------------------------------
1) **Never hand-typed**: every number is recomputed from the row-level raw data in
   results and cross-checked against the aggregate/grid values shipped with that
   evidence within a rounding tolerance; out of tolerance is a FAIL, not a WARN.
2) **Reproducible**: re-running this script after the evidence changes resynchronises
   everything, and source hashes are recorded in l3_tables_provenance.json.
3) **Isolated conventions**: the round6 parsed column and the render-layer checked column
   of L3-12 are two different conventions (independent approximation vs the feasible-set
   correction of the joint convention). They are **never mixed into one column**; the
   relative deviation appears only as a side-by-side note.
4) **Both conventions reported together**: wherever a render-side number appears, the
   geometric one sits beside it (likewise for Δ), honouring the hard rule that beyond Δ
   the quantity Δbar must also be reported.
5) **Δ != Δbar (P0 convention red line)**: Δ (Eq.`eq:delta`) is an **extremal statistic**,
   $C^A_{best}-C^B_{best}$, while Δbar (Eq.`eq:bardelta`) is a **non-extremal** cross-layer
   discriminant. The skeleton says outright that the two must never be quoted
   interchangeably, so at export time **a column name must match its quantity**: a column
   labelled Δ takes `delta_*`, one labelled Δbar takes `delta_bar_*`. The two **coexist in
   separate columns** and are never interchanged; the `X1_delta_vs_bar_*` checks
   machine-lock the distinction.

Usage
-----
  python gen_l3_tables.py                 # export the four tables as CSV + tex + provenance
  python gen_l3_tables.py --quiet         # summary only

Outputs (written to ../results/)
------------------------------------
  tab_x1_delta_full_grid.csv   / .tex   X1 main result over the full grid (90 cells x N=40)
  tab_x1_detail_full_grid.csv  / .tex   X4 appendix: all 90 rows of X1 (longtable, paginated)
  tab_x2_h2_scan.csv           / .tex   X2 L3-10 second-platform station h_2 scan (9 x 2 z_t)
  tab_x3_second_view_gain.csv  / .tex   X3 L3-05 gain unique to the second view (D5)
  tab_l3_11_clearance_delta.csv/ .tex   Table 3  (L3-11 clearance sweep and Δ invariance, D3)
  tab_l3_05_height_divided.csv / .tex   Table 6  (L3-05 height-separated second view, D5)
  tab_l3_06_blindband_grid.csv / .tex   Table 7  (L3-06 blind band, z_t x h_u coupling)
  tab_l3_12_lookup_calib.csv   / .tex   Table 12 (L3-12 lookup calibration, D2)
  l3_tables_provenance.json             source hashes + tolerance + manuscript values + checks

Data sources and their conventions (do not mix)
-----------------------------------------------
  X1  results/l3_delta_full/l3_delta_summary.json + 90 per-cell CSV files
      -- per-cell Δ/σ/gap/sign test are **all recomputed from the 40 raw rows** of the
         per-cell CSV; the bootstrap CI depends on the sampling sequence and cannot be
         reproduced from those rows, so the summary value is carried over and flagged.
      -- **Δ and Δbar are exported in separate columns**: Δ takes `delta_*` (extremal,
         Eq.eq:delta), Δbar takes `delta_bar_*` (non-extremal, Eq.eq:bardelta), and the
         latter is cross-checked cell by cell against `env_delta_bar`, the envelope-side
         isomorphic quantity. The two are **never equal** cell by cell (90/90), so column
         names must correspond strictly to values.
      -- Note the field name mean_abs_gap_** (prefix mean_)**: the **mean** of
         |Δ_r - Δ_g| over scenarios.
  X2  results/l3_p4/l3_p4_h2.json (ceiling=40, no feasibility gate folded in)
      -- The field name max_abs is a per-scenario **maximum** (no mean_ prefix), a
         different convention from X1; do not carry it over.
      -- The manuscript uses only 7 offsets and omits z_t; the data has 9 offsets x 2 z_t
         and the manuscript takes the z_t=10 column, so this table exports all 9 offsets
         with the difference noted in the footnote; comparison with the manuscript uses
         nd=3 because that table is written to three decimals.
  X3  results/l3_p5/l3_05_height_diverse.json (D5_detail + 2560 rows)
      -- Same source as Table 6, but Table 6 is the full 64-configuration grid while X3 is
         the 4-row selection of the D5 criterion.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import statistics
import sys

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
TAB = _D("tables")
PROV = _D("provenance")
os.makedirs(TAB, exist_ok=True)
os.makedirs(PROV, exist_ok=True)
P5 = os.path.join(EV, "l3_p5")
ASSETS = os.path.join(HERE, "design_table_r3.json")
ASSETS_RENDER = os.path.join(HERE, "design_table_r3_render.json")

# Rounding tolerance: the evidence aggregates keep 4 decimals (some 6), so 5e-5 covers a last-digit carry.
TOL = 5e-5

CHECKS: list[tuple[str, bool, str]] = []

# Per-cell detail cache for table_x1: the appendix detail table (X4) reuses the same row-level
# recomputation instead of re-reading the 90 per-cell CSVs, which would give two drifting paths.
X1_DETAIL: list = []


# --------------------------------------------------------------------------- #
# Basics
# --------------------------------------------------------------------------- #
def sha256(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load_json(path: str):
    return json.load(io.open(path, encoding="utf-8"))


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append((name, bool(ok), detail))
    if not ok:
        print("  [FAIL] %s  %s" % (name, detail))


def write_csv(path: str, header: list[str], rows: list[list]) -> None:
    with io.open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _sci(x, nd=3):
    """Uniform number format: 0 prints as 0, values below 1e-4 use scientific notation."""
    try:
        v = float(x)
    except Exception:
        return str(x)
    if v == 0:
        return "0"
    if abs(v) < 1e-4:
        return "%.1e" % v
    return ("%%.%df" % nd) % v


def _n(v) -> str:
    """Axis-label values in tables: one decimal, so digit counts line up (2.0 -> '2.0', not '2')."""
    try:
        return str(float(v))
    except Exception:
        return str(v)


def footnote(text: str) -> list[str]:
    r"""LaTeX table footnote.

    Note: `\\[2pt]` **must not** be written bare outside tabular -- it raises
    "There's no line here to end". Use \vspace + \parbox instead.
    """
    return ["\\vspace{2pt}", "\\parbox{\\linewidth}{\\footnotesize " + text + "}"]


# --------------------------------------------------------------------------- #
# Table 3 . L3-11  clearance sweep and Δ invariance (D3)
# --------------------------------------------------------------------------- #
def table_3(d11: dict) -> tuple[str, str, list[list]]:
    rows = d11["rows"]
    agg = d11["agg"]

    # Recompute, from the rows, the mean Δ and the feasibility fraction at each clearance
    by: dict[float, list[dict]] = {}
    for r in rows:
        by.setdefault(round(float(r["clearance"]), 4), []).append(r)

    out_rows = []
    max_dev_d = max_dev_f = 0.0
    for a in agg:
        c = round(float(a["clearance"]), 4)
        grp = by.get(c, [])
        recomputed_d = statistics.mean(float(r["Delta_geom"]) for r in grp)
        recomputed_f = statistics.mean(float(r["feas_frac"]) for r in grp)
        # Cross-check against the aggregate (the same applies on the render side)
        max_dev_d = max(max_dev_d, abs(recomputed_d - float(a["Delta_geom_mean"])))
        max_dev_f = max(max_dev_f, abs(recomputed_f - float(a["feas_frac_mean"])))
        out_rows.append([
            c,
            _sci(a["L2_bestFeasible_geom"]), _sci(a["L2_bestFeasible_render"]),
            _sci(a["Delta_geom_mean"], 4), _sci(a["Delta_render_mean"], 4),
            _sci(a["max_abs_L2"], 4),
            _sci(a["feas_frac_mean"], 4),
            len(grp),
        ])

    check("T3 mean Δ recomputed from rows agrees", max_dev_d <= TOL, "max dev=%.2e" % max_dev_d)
    check("T3 feasibility fraction recomputed from rows agrees", max_dev_f <= TOL, "max dev=%.2e" % max_dev_f)

    # Recompute the D3 criterion: L2 invariant across clearance + feasibility fraction monotone decreasing
    l2_vals = [float(r[1]) for r in out_rows] + [float(r[2]) for r in out_rows]
    invariant = max(l2_vals) - min(l2_vals) <= TOL
    feas = [float(r[6]) for r in out_rows]
    mono_down = all(feas[i] >= feas[i + 1] - TOL for i in range(len(feas) - 1))
    check("T3 D3.L2 invariant across clearance", invariant == bool(d11["D3"]["L2_invariant_across_clearance"]),
          "recomputed=%s recorded=%s" % (invariant, d11["D3"]["L2_invariant_across_clearance"]))
    check("T3 D3.feasibility fraction monotone decreasing", mono_down == bool(d11["D3"]["feas_frac_monotonic_down"]),
          "recomputed=%s recorded=%s" % (mono_down, d11["D3"]["feas_frac_monotonic_down"]))

    header = ["c_clr_m", "L2_geom_bestFeasible", "L2_render_bestFeasible",
              "Delta_geom_mean", "Delta_render_mean", "max_abs_L2",
              "feas_frac_mean", "n_scenes"]
    csv_path = os.path.join(TAB, "tab_l3_11_clearance_delta.csv")
    write_csv(csv_path, header, out_rows)

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_p5/l3_11_clearance_delta.json",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{L3-11: clearance sweep and the invariance of $\\Delta$ (D3). "
        "$L_2$ under the best-feasible placement stays constant across the whole "
        "clearance range, whereas the feasible-set fraction falls monotonically.}",
        "\\label{tab:l3_11_clearance}",
        "\\begin{tabular}{ccccc}",
        "\\toprule",
        "$c_{\\rm clr}$ (m) & $L_2^{\\rm geom}$ & $L_2^{\\rm render}$ & "
        "$\\Delta^{\\rm geom}$ & $\\Delta^{\\rm render}$ \\\\",
        "\\midrule",
    ]
    for r in out_rows:
        tex.append("  %s & %s & %s & %s & %s \\\\" % (r[0], r[1], r[2], r[3], r[4]))
    tex += [
        "\\bottomrule",
        "\\end{tabular}",
    ] + footnote(
        "Non-varying $\\max|\\Delta L_2|$ and monotonically decreasing feasible "
        "fraction are reported in the supplementary CSV "
        "\\texttt{tab\\_l3\\_11\\_clearance\\_delta.csv}.") + [
        "\\end{table}",
    ]
    return "Table 3 (L3-11)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table 6 . L3-05  height-separated second view (D5)
# --------------------------------------------------------------------------- #
def table_6(d5: dict) -> tuple[str, str, list[list]]:
    rows = d5["rows"]
    agg = d5["agg"]

    by: dict[tuple, list[dict]] = {}
    for r in rows:
        k = (round(float(r["z_t"]), 4), round(float(r["pitch2"]), 4), round(float(r["h2"]), 4))
        by.setdefault(k, []).append(r)

    max_dev = 0.0
    grid: dict[tuple, dict] = {}
    for a in agg:
        k = (round(float(a["z_t"]), 4), round(float(a["pitch2"]), 4), round(float(a["h2"]), 4))
        grp = by.get(k, [])
        ru = statistics.mean(float(r["uav2_unique_geom"]) for r in grp)
        rb = statistics.mean(float(r["blind_geom"]) for r in grp)
        max_dev = max(max_dev, abs(ru - float(a["uav2_unique_geom"])),
                      abs(rb - float(a["blind_geom"])))
        grid[k] = a
    check("T6 uav2_unique / blind recomputed from rows agree", max_dev <= TOL, "max dev=%.2e" % max_dev)

    zs = sorted({r["z_t"] for r in agg})
    h2s = sorted({r["h2"] for r in agg})
    pitches = sorted({r["pitch2"] for r in agg})

    # CSV: the complete long table (no information loss)
    csv_rows = []
    for z in zs:
        for p in pitches:
            for h in h2s:
                a = grid[(z, p, h)]
                csv_rows.append([z, p, h, _sci(a["blind_geom"]), _sci(a["blind_render"]),
                                 _sci(a["uav2_unique_geom"]), _sci(a["uav2_unique_render"]),
                                 _sci(a["max_abs"], 4), a["D4_pass"], len(by[(z, p, h)])])
    csv_path = os.path.join(TAB, "tab_l3_05_height_divided.csv")
    write_csv(csv_path, ["z_t_m", "pitch2_deg", "h2_m", "blind_geom", "blind_render",
                         "uav2_unique_geom", "uav2_unique_render", "max_abs",
                         "D4_pass", "n_scenes"], csv_rows)

    # tex: matrix of second-view gain (rows = z_t x pitch2, columns = h2)
    def lbl(p):
        return "$+55^\\circ$ (down)" if float(p) > 0 else "$-30^\\circ$ (up)"

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_p5/l3_05_height_divided.json",
        "% Cell value: uav2_unique_render (unique visible gain from the 2nd UAV, render layer)",
        "% NOTE: kept a single-column table (NOT table*) because the skeleton uses",
        "%       \\documentclass[letterpaper,10pt]{article} (one column), where table*",
        "%       is undefined. The grid is compressed with \\resizebox instead.",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{L3-05: height-divided second viewpoint. Each cell reports the "
        "unique visible gain contributed by the second UAV at $h_2$, in the render "
        "layer; $0$ means the second viewpoint adds nothing beyond the first.}",
        "\\label{tab:l3_05_second_view}",
        "\\resizebox{\\textwidth}{!}{%",
        "\\begin{tabular}{ll" + "c" * len(h2s) + "}",
        "\\toprule",
        "$z_t$ (m) & UAV2 attitude & " + " & ".join("$%s$" % _n(h) for h in h2s) + " \\\\",
        "\\midrule",
    ]
    for z in zs:
        for i, p in enumerate(pitches):
            cells = [_sci(grid[(z, p, h)]["uav2_unique_render"], 4) for h in h2s]
            zlbl = "$%s$" % _n(z) if i == 0 else ""
            tex.append("  %s & %s & %s \\\\" % (zlbl, lbl(p), " & ".join(cells)))
        tex.append("\\midrule" if z != zs[-1] else "")
    tex = [t for t in tex if t != ""]
    tex += [
        "\\bottomrule",
        "\\end{tabular}%",
        "}",
    ] + footnote(
        "Full grid including the geometry layer, the blind fraction and per-cell D4 "
        "verdicts is exported to \\texttt{tab\\_l3\\_05\\_height\\_divided.csv}.") + [
        "\\end{table}",
    ]
    return "Table 6 (L3-05)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table 7 . L3-06  blind band coupling as height varies, z_t x h_u
# --------------------------------------------------------------------------- #
def table_7(d6: dict) -> tuple[str, str, list[list]]:
    rows = d6["rows"]
    grid = d6["grid"]

    by: dict[tuple, list[dict]] = {}
    for r in rows:
        by.setdefault((round(float(r["z_t"]), 4), round(float(r["hu"]), 4)), []).append(r)

    max_dev = 0.0
    csv_rows = []
    for zk, huk in grid.items():
        for hu, cell in huk.items():
            k = (round(float(zk), 4), round(float(hu), 4))
            grp = by.get(k, [])
            rec = statistics.mean(float(r["blind_geom"]) for r in grp)
            max_dev = max(max_dev, abs(rec - float(cell["blind_geom"])))
            csv_rows.append([float(zk), float(hu), _sci(cell["blind_geom"]),
                             _sci(cell["blind_render"]), _sci(cell["max_abs"], 4),
                             _sci(cell["feas_frac"], 4), cell["D4_pass"], len(grp)])
    csv_rows.sort(key=lambda r: (r[0], r[1]))
    check("T7 blind recomputed from rows agrees", max_dev <= TOL, "max dev=%.2e" % max_dev)

    csv_path = os.path.join(TAB, "tab_l3_06_blindband_grid.csv")
    write_csv(csv_path, ["z_t_m", "hu_m", "blind_geom", "blind_render", "max_abs",
                         "feas_frac", "D4_pass", "n_scenes"], csv_rows)

    zs = sorted(grid.keys(), key=float)
    hus = sorted(grid[zs[0]].keys(), key=float)

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_p5/l3_05_06_blindband.json",
        "% Cell format: geometric / render-layer blind fraction",
        "% Width control (2026-10-10): 6 columns of value/value cells overflowed 93.5pt at 10pt, "
        "% hence one size down and tighter column separation; the change affects this table only.",
        "\\begin{table}[t]",
        "\\centering\\footnotesize",
        "\\setlength{\\tabcolsep}{4pt}",
        "\\caption{L3-06: height coupling of the blind band, $z_t \\times h_u$. "
        "Each cell pairs the geometric blind fraction with its render-layer "
        "counterpart (render is uniformly lower because pixels are strictly "
        "easier to reach than rays).}",
        "\\label{tab:l3_06_blindband}",
        "\\begin{tabular}{l" + "c" * len(zs) + "}",
        "\\toprule",
        "$h_u$ (m) & " + " & ".join("$z_t=%s$" % _n(z) for z in zs) + " \\\\",
        "\\midrule",
    ]
    for hu in hus:
        cells = []
        for z in zs:
            c = grid[z][hu]
            cells.append("%s / %s" % (_sci(c["blind_geom"], 4), _sci(c["blind_render"], 4)))
        tex.append("  $%s$ & %s \\\\" % (_n(hu), " & ".join(cells)))
    tex += [
        "\\bottomrule",
        "\\end{tabular}",
    ] + footnote(
        "Values are the mean blind fractions over $N=40$ scenes per cell; the "
        "feasible fraction and per-cell D4 verdicts are exported to "
        "\\texttt{tab\\_l3\\_06\\_blindband\\_grid.csv}.") + [
        "\\end{table}",
    ]
    return "Table 7 (L3-06)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table 12 . L3-12  target height layer -> platform configuration, lookup calibration (D2)
# --------------------------------------------------------------------------- #
def table_12(dt: dict, dtr: dict) -> tuple[str, str, list[list]]:
    parse = dt["L2_double_blind_vs_zt"]
    rl = dtr["render_layer"]["L2_double_blind_vs_zt"]

    zs_p, v_p = parse["z_t"], parse["L2"]
    zs_g, v_g = rl["z_t"], rl["L2_geom"]
    zs_r, v_r = rl["z_t"], rl["L2_render"]

    check("T12 the three column axes z_t are aligned",
          [float(x) for x in zs_p] == [float(x) for x in zs_g] == [float(x) for x in zs_r],
          "parse=%s geom=%s render=%s" % (zs_p, zs_g, zs_r))

    csv_rows = []
    max_abs_gv = 0.0
    for i, z in enumerate(zs_p):
        g, rr = float(v_g[i]), float(v_r[i])
        max_abs_gv = max(max_abs_gv, abs(g - rr))
        # Always reported as a ratio, matching §5.5 of the manuscript and the L3-12 entry of the index
        #   (the registered max_rel_dev_vs_parse=35.0 means 35x, NOT 35 percent)
        ratio = rr / float(v_p[i]) if float(v_p[i]) else float("nan")
        csv_rows.append([z, _sci(v_p[i]), _sci(v_g[i]), _sci(v_r[i]),
                         _sci(max_abs_gv, 4), "%.1f" % ratio])
    # The largest absolute render-vs-geometric deviation must recompute to the registered 0.0268
    check("T12 max_abs(render vs geom) recomputes to the registered value",
          abs(max_abs_gv - float(dtr["render_layer"]["max_abs_render_vs_geom"])) <= TOL,
          "recomputed=%.4f recorded=%s" % (max_abs_gv,
                                           dtr["render_layer"]["max_abs_render_vs_geom"]))

    csv_path = os.path.join(TAB, "tab_l3_12_lookup_calib.csv")
    write_csv(csv_path, ["z_t_m", "L2_parse_round6_current", "L2_geom_joint_audit",
                         "L2_render_joint_audit", "max_abs_render_vs_geom",
                         "ratio_render_vs_parse_x"], csv_rows)

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: 03_structcrack/design_table_r3.json  (round6 parsed column, independent approximation)",
        "%     03_structcrack/design_table_r3_render.json (render-layer checked column, joint convention)",
        "% !! Convention red line: parsed and checked are two conventions, never one column !!",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{L3-12: calibration of the height-layer $\\rightarrow$ platform "
        "configuration lookup table. The round6 analytic column retains the "
        "independent-approximation reading; the render layer is reported "
        "separately as an audit column, not as a replacement.}",
        "\\label{tab:l3_12_lookup}",
        "\\begin{tabular}{cccccc}",
        "\\toprule",
        "$z_t$ (m) & \\multicolumn{1}{c}{round6 analytic} & "
        "\\multicolumn{2}{c}{render-layer audit} & max $|\\cdot|$ & rel. dev. \\\\",
        "\\cmidrule(lr){3-4}",
        " & $L_2$ & $L_2^{\\rm geom}$ & $L_2^{\\rm render}$ & (g vs r) & (r vs parse) \\\\",
        "\\midrule",
    ]
    for r in csv_rows:
        tex.append("  $%s$ & %s & %s & %s & %s & $%s\\times$ \\\\" %
                   (_n(r[0]), r[1], r[2], r[3], "%.4f" % float(r[4]), r[5]))
    tex += [
        "\\bottomrule",
        "\\end{tabular}",
    ] + footnote(
        "The (g vs r) column accumulates the running maximum gap between the joint "
        "geometry and render layers; its final value %.4f is the self-consistency "
        "bound showing the render predicate is faithful. The rightmost column is a "
        "RATIO (not a percentage): it reaches $\\approx%s\\times$ at $z_t=0.3$\\,m and "
        "stays in $1.6$--$2.7\\times$ for $z_t\\ge10$\\,m, far above the D2 threshold "
        "of $20\\%%$. D2 is therefore NOT claimed --- the divergence comes from the "
        "two pipelines' differing reading, not from the render predicate (see "
        "Limitation 4)." % (max_abs_gv, csv_rows[0][5])) + [
        "\\end{table}",
    ]
    return "Table 12 (L3-12)", csv_path, tex


# --------------------------------------------------------------------------- #
# Orthogonal manuscript values of §5.3 (the bold numbers in the text)
#
# Purpose: **reverse check**. Once the three new tables are exported, their numbers must match the
# values already fixed in the manuscript, item by item. This is the closure criterion for the gap
# "12/12 core results never reached tex": a single FAIL means the export has drifted, do not write back.
# --------------------------------------------------------------------------- #
MD_FIXTURES = {
    "X1_delta_geom_mean": 0.4199,     # md L141
    "X1_delta_render_mean": 0.4193,   # md L142
    "X1_gap_mean": 0.0044,            # md L143
    "X1_gap_max": 0.0569,             # md L144
    "X1_saturated": 21,               # md L145 (21/90)
    "X1_gap_gt_0p01": 13,             # md L146 (13/90)
    "X1_ci_excl_zero": 64,            # md L155 (64/90)
    "X1_sign_sig": 40,                # 10_L3 backflow execution list L224 (L3-03: one-sided sign test significant in 40/90 cells)
    # ---- Δbar (the non-extremal discriminant) manuscript values: first exported by the 2026-10-07 P0 sweep, never written in the manuscript ----
    "X1_bar_delta_geom_mean": 0.2036,    # per-cell Δbar_geom averaged over the 90 cells (exact 0.203585)
    "X1_bar_delta_render_mean": 0.2039,  # exact 0.203892
    "X1_bar_delta_neg": 15,              # cells where Δbar_geom<0 (all at c_ceil=0, -0.0250..-0.0019)
    "X1_delta_vs_bar_gt_0p01": 71,       # cells where |Δ-Δbar_geom|>0.01 (out of 90)
    "X2_down_geom_z10": 0.990,        # dead-zone row of the manuscript table at L188
    "X2_down_render_z10": 0.995,      # md L188
    "X2_up_geom_z10": 0.973,          # md L188
    "X2_up_render_z10": 0.990,        # md L188
    "X3_uav2_unique_z10": 0.2267,     # md L224
    "X3_uav2_unique_z15": 0.4010,     # md L225
}

# Extra provenance slots (filled in by the table functions, so the return signatures stay put)
EXTRA_PROV: dict = {}


def _binom_sf(k: int, n: int, p: float = 0.5) -> float:
    """Upper-tail probability P(X >= k) of a one-sided sign test, X~Binom(n, p). numpy/scipy unavailable: hand compute."""
    from math import comb
    return sum(comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(k, n + 1))


def _read_cell_csv(csv_rel: str) -> list[dict]:
    r"""Read one per-cell CSV (40 rows per cell).

    The csv path recorded in the summary looks like ``results/l3_delta_full/xxx.csv``,
    relative to the round6 root; this script's EV already points at results, so two fallbacks are tried.
    """
    base = os.path.basename(csv_rel)
    for p in (os.path.join(EV, "l3_delta_full", base), os.path.join(EV, base)):
        if os.path.exists(p):
            return list(csv.DictReader(io.open(p, encoding="utf-8")))
    raise FileNotFoundError("per-cell CSV not found: %s" % csv_rel)


def check_md(name: str, got, want, nd: int = 4) -> None:
    """Compare against the manuscript value: decimals to the precision used in the text, integers exactly.

    nd must match the writing precision of that table in the manuscript (X1/X3 to 4 decimals, X2 to 3),
    otherwise "the manuscript rounded it" is misread as "the conventions disagree".
    """
    if isinstance(want, int) and not isinstance(want, bool):
        ok = (int(got) == want)
        check(name, ok, "got=%s md=%s" % (got, want))
    else:
        ok = abs(round(float(got), nd) - float(want)) <= 1e-9
        check(name, ok, "got=%.6f md=%.4f" % (float(got), float(want)))


# --------------------------------------------------------------------------- #
# Table X1 . full-grid main result (90 cells = ceiling 6 x density 3 x z_t 5, N=40 per cell)
#
# This is the main-result table of §5.3, a block of evidence the skeleton tex **lacks entirely**.
# Every statistic of every cell is recomputed independently from the 40 raw rows of the per-cell CSV,
# then cross-checked against the aggregate in summary.json; the bootstrap CI depends on the sampling
# sequence, cannot be reproduced from rows, so the summary value is carried over and flagged in provenance.
# --------------------------------------------------------------------------- #
def table_x1(summary: dict) -> tuple[str, str, list[str]]:
    cells = summary["cells"]
    ncells = len(cells)

    import hashlib as _hl
    joint = _hl.sha256()
    detail, maxdev = [], 0.0
    for c in cells:
        rd = _read_cell_csv(c["csv"])
        joint.update(os.path.basename(c["csv"]).encode("utf-8"))
        dg = [float(r["delta_geom"]) for r in rd]
        dr = [float(r["delta_render"]) for r in rd]
        # Δbar is the **non-extremal** discriminant (Eq.eq:bardelta); it coexists with Δ in a separate column
        bg = [float(r["delta_bar_geom"]) for r in rd]
        br = [float(r["delta_bar_render"]) for r in rd]
        # env_delta_bar = envelope-side isomorphic quantity (independent convention), the second check on Δbar
        bv = [float(r["env_delta_bar"]) for r in rd] if "env_delta_bar" in rd[0] else []

        rg = statistics.mean(dg)
        rr = statistics.mean(dr)
        mbg = statistics.mean(bg)
        mbr = statistics.mean(br)
        mev = statistics.mean(bv) if bv else float("nan")
        rstd = statistics.stdev(dg) if len(dg) > 1 else 0.0
        rgap = statistics.mean([abs(b - a) for a, b in zip(dg, dr)])
        npos = sum(1 for x in dg if x > 0)

        maxdev = max(maxdev,
                     abs(rg - float(c["delta_geom"]["mean"])),
                     abs(rr - float(c["delta_render"]["mean"])),
                     abs(rstd - float(c["delta_geom"]["std"])),
                     abs(rgap - float(c["mean_abs_gap_render_vs_geom"])),
                     # Δbar is likewise recomputed from rows and cross-checked against the summary aggregate (two sources)
                     abs(mbg - float(c["delta_bar_geom"]["mean"])),
                     abs(mbr - float(c["delta_bar_render"]["mean"])),
                     abs(_binom_sf(npos, len(rd)) - float(c["delta_geom_sign"]["p_one_sided"])))
        if npos != int(c["delta_geom_sign"]["n_pos"]):
            maxdev = max(maxdev, 1.0)

        dgm = c["delta_geom"]
        ci_nonzero = not (dgm["ci_lo"] <= 0.0 <= dgm["ci_hi"])
        detail.append([
            c["tag"], float(c["ceiling"]), c["density"], float(c["z_t"]), len(rd),
            round(rg, 6), round(rstd, 6), dgm["ci_lo"], dgm["ci_hi"],
            round(rr, 6), round(rgap, 6),
            int(abs(rg - 1.0) < 1e-9), int(ci_nonzero),
            npos, c["delta_geom_sign"]["p_one_sided"],
            int(c["self_check"]["ok"]), int(c["self_check"]["n"]),
            # 17/18 = Δbar (the non-extremal discriminant), isolated in its own column, never mixed with Δ at 5/9
            round(mbg, 6), round(mbr, 6),
            # 19 = envelope-side isomorphic quantity (the second check on Δbar)
            round(mev, 6) if bv else "",
        ])

    X1_DETAIL[:] = detail

    check("X1 every cell recomputed from rows agrees", maxdev <= TOL, "max dev=%.2e" % maxdev)
    check("X1 self-check 3600/3600",
          all(int(r[15]) == int(r[16]) for r in detail),
          "self_check ok/n")
    EXTRA_PROV["x1_cell_csv_joint_sha256"] = joint.hexdigest()
    EXTRA_PROV["x1_scene_rows_read"] = sum(int(r[4]) for r in detail)

    # global six statistics (the six manuscript numbers)
    dg_all = [r[5] for r in detail]
    dr_all = [r[9] for r in detail]
    gaps = [r[10] for r in detail]
    gm = statistics.mean(dg_all)
    rm = statistics.mean(dr_all)
    gmean = statistics.mean(gaps)
    gmax = max(gaps)
    nsat = sum(r[11] for r in detail)
    n_ci = sum(r[12] for r in detail)
    n_gapgt = sum(1 for x in gaps if x > 0.01)
    argmax_cell = max(detail, key=lambda r: r[10])[0]

    check_md("X1·md Δgeom", gm, MD_FIXTURES["X1_delta_geom_mean"])
    check_md("X1·md Δrender", rm, MD_FIXTURES["X1_delta_render_mean"])
    check_md("X1.md mean gap", gmean, MD_FIXTURES["X1_gap_mean"])
    check_md("X1.md max gap", gmax, MD_FIXTURES["X1_gap_max"])
    check_md("X1.md saturated cells", nsat, MD_FIXTURES["X1_saturated"])
    check_md("X1.md cells with gap>0.01", n_gapgt, MD_FIXTURES["X1_gap_gt_0p01"])
    check_md("X1.md cells whose CI excludes 0", n_ci, MD_FIXTURES["X1_ci_excl_zero"])
    check("X1 cell holding the largest gap", argmax_cell == "c6_dense_z2", "got=%s" % argmax_cell)

    # Δbar (Eq.eq:bardelta, the non-extremal discriminant): reported beside Δ (P0 convention red line)
    # Past incident: the X1 table once headed the delta_geom column (= Δ) as $\bar\Delta$, hitting the very
    # "the two must never be quoted interchangeably" it had itself written. The six checks below pin it.
    bg_all = [r[17] for r in detail]
    br_all = [r[18] for r in detail]
    bm_g = statistics.mean(bg_all)
    bm_r = statistics.mean(br_all)
    n_bar_neg = sum(1 for x in bg_all if x < 0.0)
    n_eq = sum(1 for r in detail if abs(r[5] - r[17]) < 1e-9)
    n_diff = sum(1 for r in detail if abs(r[5] - r[17]) > 0.01)
    bar_span = max(abs(r[5] - r[17]) for r in detail)
    bar_range_ok = all(-1.0 - 1e-9 <= x <= 1.0 + 1e-9 for x in bg_all + br_all)
    bar_cross = max(abs(r[17] - r[18]) for r in detail)
    env_rows = [r for r in detail if r[19] != ""]
    bar_env_dev = max(abs(r[17] - r[19]) for r in env_rows) if env_rows else float("nan")

    check_md("X1.Δbar_geom mean", bm_g, MD_FIXTURES["X1_bar_delta_geom_mean"])
    check_md("X1.Δbar_render mean", bm_r, MD_FIXTURES["X1_bar_delta_render_mean"])
    check_md("X1.Δbar_geom negative-cell count", n_bar_neg, MD_FIXTURES["X1_bar_delta_neg"])
    check_md("X1.|Δ-Δbar|>0.01 cell count", n_diff, MD_FIXTURES["X1_delta_vs_bar_gt_0p01"])
    check("X1.Δ and Δbar never equal cell by cell (not interchangeable)", n_eq == 0,
          "equal cells=%d (largest Δ-Δbar %.4f)" % (n_eq, bar_span))
    check("X1.Δbar stays within [-1,1]", bar_range_ok,
          "[%.4f, %.4f]" % (min(bg_all), max(bg_all)))
    check("X1.Δbar two predicates agree across layers (cell mean)", bar_cross <= 0.05,
          "max |Δ̄r−Δ̄g|=%.4f" % bar_cross)
    check("X1.Δbar agrees with the envelope side cell by cell", env_rows and bar_env_dev <= TOL,
          "n=%d max dev=%.2e" % (len(env_rows), bar_env_dev))
    check("X1.Δbar is negative only at c_ceil=0",
          all(r[1] == 0.0 for r in detail if r[17] < 0.0),
          "negative ceiling set=%s" % sorted({r[1] for r in detail if r[17] < 0.0}))
    EXTRA_PROV["x1_bar_delta"] = {
        "mean_geom": round(bm_g, 6), "mean_render": round(bm_r, 6),
        "n_negative_geom": n_bar_neg, "span_geom_max": round(max(bg_all), 6),
        "span_geom_min": round(min(bg_all), 6),
        "cells_equal_to_delta": n_eq, "max_abs_delta_minus_bar": round(bar_span, 6),
        "max_abs_bar_cross_predicate": round(bar_cross, 6),
        "env_side_max_dev": round(bar_env_dev, 9) if env_rows else None,
    }

    # L3-03 statistical criterion (the meta-analysis pair: bootstrap CI + one-sided sign test)
    # The significant set is always rebuilt from n_pos recomputed on per-scene rows (via _binom_sf) and then
    # checked against the p recorded in the summary: same discipline as the main result from rows, no copying.
    sig_rows = {r[0] for r in detail if _binom_sf(int(r[13]), int(r[4])) < 0.05}
    _p_geom = {c["tag"]: float(c["delta_geom_sign"]["p_one_sided"]) for c in cells}
    _p_rend = {c["tag"]: float(c["delta_render_sign"]["p_one_sided"]) for c in cells}
    sig_geom = {t for t, p in _p_geom.items() if p < 0.05}
    sig_rend = {t for t, p in _p_rend.items() if p < 0.05}
    ci_set = {r[0] for r in detail if r[12] == 1}
    n_neg = sum(1 for r in detail if r[5] < 0.0)
    check("X1.L3-03 significant set rows vs summary agree", sig_rows == sig_geom,
          "rows=%d summary=%d" % (len(sig_rows), len(sig_geom)))
    check_md("X1.L3-03 cells significant under the sign test", len(sig_geom), MD_FIXTURES["X1_sign_sig"])
    check("X1.L3-03 geom and render give the same set", sig_geom == sig_rend,
          "geom=%d render=%d difference=%s" % (len(sig_geom), len(sig_rend),
                                        sorted(sig_geom ^ sig_rend)[:4] or "∅"))
    check("X1.L3-03 sign test subset of CI", sig_geom <= ci_set,
          "|sig\\CI|=%d |CI\\sig|=%d" % (len(sig_geom - ci_set), len(ci_set - sig_geom)))
    check("X1.L3-03 Δgeom non-negative (Prop. bias scope)", n_neg == 0, "negative cells=%d" % n_neg)

    csv_path = os.path.join(TAB, "tab_x1_delta_full_grid.csv")
    write_csv(csv_path,
              ["tag", "ceiling", "density", "z_t_m", "n_scenes",
               "Delta_geom_mean", "Delta_geom_std", "Delta_geom_ci_lo", "Delta_geom_ci_hi",
               "Delta_render_mean", "mean_abs_gap_render_vs_geom",
               "saturated", "ci_excludes_zero", "n_pos", "p_one_sided",
               "self_ok", "self_n",
               # Δbar and Δ exported in separate columns (red line: the two are not interchangeable)
               "DeltaBar_geom_mean", "DeltaBar_render_mean", "env_DeltaBar_geom_mean"],
              detail)

    # tex: 18-row summary grouped by ceiling x density, plus Overall
    ceils = sorted({r[1] for r in detail})
    dens_order = ["sparse", "medium", "dense"]
    dens = [x for x in dens_order if x in {r[2] for r in detail}]
    grp: dict[tuple, list] = {}
    for r in detail:
        grp.setdefault((r[1], r[2]), []).append(r)

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_delta_full/l3_delta_summary.json + 90 per-cell CSVs (N=40 per cell)",
        "% Per-cell statistics are all recomputed from the 40 raw rows; the bootstrap CI is carried over.",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Main result over the full $6\\times3\\times5$ grid "
        "($c_{\\rm ceil} \\times$ density $\\times z_t$, $N=40$ scenes per "
        "cell, $90$ cells in total). $\\Delta$ is the extremal signed change in "
        "coverage between configurations A and B (Eq.~\\eqref{eq:delta}); "
        "$\\bar{\\Delta}$ is the non-extremal cross-layer discriminator of "
        "Eq.~\\eqref{eq:bardelta}, given its own two columns --- the two are never "
        "interchangeable. The gap column is the per-scene mean "
        "absolute difference $|\\Delta^{\\rm render}-\\Delta^{\\rm geom}|$, i.e. the "
        "self-consistency gap between the two predicates.}",
        "\\label{tab:x1_delta_full_grid}",
        "\\resizebox{\\textwidth}{!}{%",
        "\\begin{tabular}{ll" + "c" * 9 + "}",
        "\\toprule",
        "$c_{\\rm ceil}$ & density & $\\Delta^{\\rm geom}$ & "
        "$\\Delta^{\\rm render}$ & $\\bar{\\Delta}^{\\rm geom}$ & "
        "$\\bar{\\Delta}^{\\rm render}$ & mean gap & max gap & sat. & "
        "CI$\\not\\ni0$ & cells \\\\",
        "\\midrule",
    ]
    for ce in ceils:
        for i, dn in enumerate(dens):
            rs = grp.get((ce, dn), [])
            if not rs:
                continue
            tex.append("  %s & %s & %.4f & %.4f & %.4f & %.4f & %.4f & %.4f & %d & %d & %d \\\\" % (
                ("$%g$" % ce) if i == 0 else "", dn,
                statistics.mean([r[5] for r in rs]), statistics.mean([r[9] for r in rs]),
                statistics.mean([r[17] for r in rs]), statistics.mean([r[18] for r in rs]),
                statistics.mean([r[10] for r in rs]), max(r[10] for r in rs),
                sum(r[11] for r in rs), sum(r[12] for r in rs), len(rs)))
        if ce != ceils[-1]:
            tex.append("\\midrule")
    tex += [
        "\\midrule",
        "  \\multicolumn{2}{l}{\\textbf{Overall}} & %.4f & %.4f & %.4f & %.4f & "
        "%.4f & %.4f & %d & %d & %d \\\\"
        % (gm, rm, bm_g, bm_r, gmean, gmax, nsat, n_ci, ncells),
        "\\bottomrule",
        "\\end{tabular}%",
        "}",
    ] + footnote(
        "All statistics are recomputed from the raw per-cell CSVs rather than "
        "read off the aggregates, and every cell clears its internal self-check "
        "($3600/3600$). Saturated cells sit at $\\Delta=1$, and the extremal $\\Delta$ "
        "is negative on no cell at all. The non-extremal $\\bar{\\Delta}$ --- reported in "
        "its own two columns because it is a cross-layer discriminator, not a planner "
        "quantity --- behaves differently: its grid mean is $%.4f$ (geom) and $%.4f$ "
        "(render), and it is negative on %d of %d cells (all at $c_{\\rm ceil}=0$), so the "
        "non-negativity claim must not be transferred from $\\Delta$ to $\\bar{\\Delta}$. "
        "Cells whose bootstrap $95\\%%$ CI excludes zero "
        "are $%d/%d$ (%.0f\\%%), whereas cells reaching significance under the stricter, "
        "distribution-free one-sided sign test are $%d/%d$ --- identical under the two "
        "predicates, and a strict subset of the CI set. We report both criteria rather "
        "than the more favourable one, so the sign of $\\Delta$ is resolved on most of "
        "the grid but not all of it --- we do not claim universality. The largest "
        "self-consistency gap is %.4f at cell "
        "\\texttt{%s}. Because this table collapses the $z_t$ dimension, the "
        "complete $90$-cell per-level listing is given cell by cell in "
        "Table~\\ref{tab:x1_detail_full_grid} of Appendix~\\ref{app:x1_detail}; the machine-readable "
        "form carrying all $20$ fields is "
        "\\texttt{tab\\_x1\\_delta\\_full\\_grid.csv}."
        % (bm_g, bm_r, n_bar_neg, ncells, n_ci, ncells, 100.0 * n_ci / ncells,
           len(sig_geom), ncells, gmax, argmax_cell.replace("_", r"\_"))) + [
        "\\end{table}",
    ]
    return "Table X1 (full grid)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table X4 (appendix) . X1 cell by cell: all 90 rows, restoring the $z_t$ axis the X1 table folds away
#
# Why it has to exist: the X1 main table folds by (ceiling, density), collapsing $z_t$ into one row, so
# a reader cannot look up the cell they care about ("c=4 / dense / z_t=5, what is it?"). The 90 rows were
# always in the CSV but **never in the paper**; this table lays the row-level recomputation out in full order.
#
# Typesetting: in a single-column article 90 rows x 11 columns must break across pages, hence longtable
# (longtable cannot be scaled by resizebox, which is the fundamental difference from the table environment).
#
# Convention red lines (the three a table like this gets wrong; all of them turned into checks):
#  1) Δ != Δbar: two columns each, never equal row by row (90/90), and the footnote repeats the ban.
#  2) The four flag counts S/C/T/G must match the manuscript values 21/64/40/13 item by item; this is an
#     independent recomputation from the row-level flag combinations, not a copy of the aggregate.
#  3) **Aggregate monotonicity != per-group monotonicity**: the paper claims monotonicity only for the
#     **mean** of Δ over z_t (0.0775 -> 0.8208); of the 18 (ceiling,density) groups **7 are not monotone**.
#     This table pins that fact, so no one can draw a per-group monotonicity claim from the appendix.
# --------------------------------------------------------------------------- #
def table_x1_detail() -> tuple[str, str, list[str]]:
    detail = list(X1_DETAIL)
    if not detail:
        raise SystemExit("[ERROR] X1_DETAIL is empty: table_x1 must run before table_x1_detail")

    # sort: ceiling -> density (sparse to dense) -> z_t
    dens_order = ["sparse", "medium", "dense"]
    detail.sort(key=lambda r: (r[1], dens_order.index(r[2]), r[3]))
    n = len(detail)

    # byte-identical to this frame's X1 CSV: the appendix detail must not drift from the machine-readable CSV
    x1_csv = os.path.join(TAB, "tab_x1_delta_full_grid.csv")
    h_x1 = hashlib.sha256(open(x1_csv, "rb").read()).hexdigest()
    csv_path = os.path.join(TAB, "tab_x1_detail_full_grid.csv")
    write_csv(csv_path,
              ["tag", "ceiling", "density", "z_t_m", "n_scenes",
               "Delta_geom_mean", "Delta_geom_std", "Delta_geom_ci_lo", "Delta_geom_ci_hi",
               "Delta_render_mean", "mean_abs_gap_render_vs_geom",
               "saturated", "ci_excludes_zero", "n_pos", "p_one_sided",
               "self_ok", "self_n",
               "DeltaBar_geom_mean", "DeltaBar_render_mean", "env_DeltaBar_geom_mean"],
              detail)
    h_app = hashlib.sha256(open(csv_path, "rb").read()).hexdigest()
    check("X4 appendix CSV equals X1 CSV byte for byte (no second computation path)", h_app == h_x1,
          "x1=%s app=%s" % (h_x1[:12], h_app[:12]))

    # check 1: grid completeness (18 groups x 5 z_t = 90)
    grps: dict[tuple, list] = {}
    for r in detail:
        grps.setdefault((r[1], r[2]), []).append(r)
    z_all = sorted({r[3] for r in detail})
    full = all(len(g) == len(z_all) for g in grps.values())
    check("X4 grid complete (%d groups x %d $z_t$ levels = %d)" % (len(grps), len(z_all), n),
          full and len(grps) * len(z_all) == n,
          "groups=%d z_t levels=%d rows=%d" % (len(grps), len(z_all), n))

    # check 2: the four flag counts, recomputed independently from the row-level combinations
    f_sat = [r for r in detail if r[11] == 1]
    f_ci = [r for r in detail if r[12] == 1]
    f_gap = [r for r in detail if r[10] > 0.01]
    f_sig = [r for r in detail if _binom_sf(int(r[13]), int(r[4])) < 0.05]
    for _k, _got, _fx in (("saturated", len(f_sat), "X1_saturated"),
                          ("ci_excludes_zero", len(f_ci), "X1_ci_excl_zero"),
                          ("gap>0.01", len(f_gap), "X1_gap_gt_0p01"),
                          ("sign test p<0.05", len(f_sig), "X1_sign_sig")):
        check_md("X4·flag %s" % _k, _got, MD_FIXTURES[_fx])

    # check 3: all 13 divergent cells sit at z_t <= 2 m
    zmax_div = max(r[3] for r in f_gap) if f_gap else float("nan")
    check("X4 divergent cells all at $z_t\\le2$ m", bool(f_gap) and zmax_div <= 2.0,
          "n=%d max z_t=%g" % (len(f_gap), zmax_div))

    # check 4: Δ and Δbar are still unequal row by row (the red line holds in the appendix too)
    n_eq = sum(1 for r in detail if abs(r[5] - r[17]) < 1e-9)
    check("X4 Δ and Δbar never equal row by row (90/90)", n_eq == 0, "equal rows=%d" % n_eq)

    # check 5: aggregate monotonicity != per-group monotonicity (guards against over-claiming)
    mono_groups, viol = 0, []
    for k, rs in sorted(grps.items()):
        rs.sort(key=lambda r: r[3])
        ds = [r[5] for r in rs]
        if all(b >= a - 1e-9 for a, b in zip(ds, ds[1:])):
            mono_groups += 1
        else:
            viol.append("c%g/%s" % (k[0], k[1]))
    n_viol = len(grps) - mono_groups
    check("X4 Δ is **not** monotone per group (%d/%d groups violate; only the aggregate mean may be claimed)"
          % (n_viol, len(grps)), n_viol == 7,
          "violating groups=%s" % ", ".join(viol))

    # Same as above but at the **panel** level (ceiling fixed, averaged over the three densities), i.e. the true
    # monotonicity of the six lines in Fig.fig_x1_delta_vs_zt: fewer than at group level, so it is stated apart.
    # WARNING: the three levels (grid / panel / family) do not share a count; a caption once merged them into
    # one phrase and a reader took "11/18" to describe the curves in the figure. Each is now computed separately.
    panel_seq = {}
    for ce in sorted({r[1] for r in detail}):
        seq = []
        for z in z_all:
            rs = [r for r in detail if r[1] == ce and r[3] == z]
            seq.append(statistics.mean([r[5] for r in rs]) if rs else float("nan"))
        panel_seq[ce] = seq
    mono_panels = sum(1 for s in panel_seq.values()
                      if all(b >= a - 1e-9 for a, b in zip(s, s[1:])))
    check("X4 Δ monotone at panel level (single ceiling across density) %d/%d" % (mono_panels, len(panel_seq)),
          mono_panels == 3,
          "non-monotone panels=%s" % ", ".join("c%g" % c for c, s in panel_seq.items()
                                    if not all(b >= a - 1e-9 for a, b in zip(s, s[1:]))))

    # the z_t sequence at aggregate level (cited in the footnote, same convention as Figure fig_x1_delta_vs_zt)
    zmv = [statistics.mean([r[5] for r in detail if r[3] == z]) for z in z_all]
    bar_seq = [statistics.mean([r[17] for r in detail if r[3] == z]) for z in z_all]
    check("X4 Δ aggregate mean monotone in $z_t$", all(b >= a - 1e-9 for a, b in zip(zmv, zmv[1:])),
          " ".join("%.4f" % v for v in zmv))

    EXTRA_PROV["x1_detail"] = {
        "rows": n, "groups": len(grps), "z_t_levels": [float(z) for z in z_all],
        "csv_identical_to_x1": h_app == h_x1,
        "flags": {"saturated": len(f_sat), "ci_excludes_zero": len(f_ci),
                  "gap_gt_0p01": len(f_gap), "sign_sig": len(f_sig)},
        "monotone_groups": mono_groups, "non_monotone_groups": n_viol,
        "non_monotone_group_tags": viol,
        "monotone_panels": "%d/%d" % (mono_panels, len(panel_seq)),
        "panel_non_monotone": ["c%g" % c for c, s in panel_seq.items()
                               if not all(b >= a - 1e-9 for a, b in zip(s, s[1:]))],
        "delta_mean_over_zt": [round(v, 6) for v in zmv],
        "delta_bar_mean_over_zt": [round(v, 6) for v in bar_seq],
        "note": "Monotonicity at the aggregate level is what the paper claims; %d/%d groups violate it at group level and must not be over-claimed"
                % (n_viol, len(grps)),
    }

    # tex: longtable, paginated, 11 columns
    COLS = "llccrrrrrrc"          # ceil, density, z_t, N, Δg, Δr, Δ̄g, Δ̄r, gap, p, flags
    hdr = ("$c_{\\rm ceil}$ & density & $z_t$ & $N$ & "
           "$\\Delta^{\\rm geom}$ & $\\Delta^{\\rm render}$ & "
           "$\\bar{\\Delta}^{\\rm geom}$ & $\\bar{\\Delta}^{\\rm render}$ & gap & "
           "$p_{\\rm sgn}$ & flags \\\\")
    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: same as X1 (results/l3_delta_full/ + 90 per-cell CSVs, N=40 per cell)",
        "% The X1 main table folds z_t away by (ceiling,density); this table expands all 6x3x5 = 90 cells.",
        "% longtable cannot be scaled by \\resizebox, so width is held with \\footnotesize + \\tabcolsep.",
        "% (measured 2026-10-10: this table overflows by only 15pt; the 93.5pt case is tab_l3_06_blindband_grid,"
        "%  unrelated to this table, so do not change this table's font size: \\scriptsize shrinks 90 rows for nothing)",
        "\\begingroup",
        "\\footnotesize",
        "\\setlength{\\tabcolsep}{4pt}",
        "\\begin{longtable}{%s}" % COLS,
        "\\caption{Full per-cell detail of Table~\\ref{tab:x1_delta_full_grid}: "
        "all $6\\times3\\times5=90$ cells with $N=40$ scenes each ($3600$ scenes in total). "
        "The $z_t$ dimension collapsed in Table~\\ref{tab:x1_delta_full_grid} is here kept "
        "explicit. $\\Delta$ is the extremal quantity of Eq.~\\eqref{eq:delta} and "
        "$\\bar{\\Delta}$ the non-extremal cross-layer discriminator of "
        "Eq.~\\eqref{eq:bardelta}; they occupy separate columns and are never "
        "interchangeable. Columns ``gap'' is the per-scene mean "
        "$|\\Delta^{\\rm render}-\\Delta^{\\rm geom}|$, and $p_{\\rm sgn}$ is the "
        "one-sided sign-test $p$-value over the $40$ scenes of that cell.}"
        "\\label{tab:x1_detail_full_grid}\\\\",
        "\\toprule",
        hdr,
        "\\midrule",
        "\\endfirsthead",
        "\\multicolumn{11}{c}{\\tablename~\\thetable{} --- continued from previous page}\\\\",
        "\\toprule",
        hdr,
        "\\midrule",
        "\\endhead",
        "\\midrule",
        "\\multicolumn{11}{r}{\\emph{Continued on next page}}\\\\",
        "\\endfoot",
        "\\bottomrule",
        "\\endlastfoot",
    ]
    prev_ceil = object()
    for r in detail:
        flags = ""
        flags += "S" if r[11] == 1 else ""
        flags += "C" if r[12] == 1 else ""
        flags += "T" if _binom_sf(int(r[13]), int(r[4])) < 0.05 else ""
        flags += "G" if r[10] > 0.01 else ""
        tex.append(
            "  %s & %s & %s & %d & %.4f & %.4f & %.4f & %.4f & %.4f & %s & %s \\\\" % (
                ("$%g$" % r[1]) if r[1] != prev_ceil else "", r[2], _n(r[3]), int(r[4]),
                r[5], r[9], r[17], r[18], r[10], _sci(r[14], 2), flags or "--"))
        prev_ceil = r[1]
    tex += [
        "\\end{longtable}",
        "\\endgroup",
    ] + footnote(
        "Flags: \\texttt{S} = saturated at $\\Delta=1$ (%d cells); "
        "\\texttt{C} = bootstrap $95\\%%$ CI of $\\Delta$ excludes zero (%d cells); "
        "\\texttt{T} = significant under the stricter distribution-free one-sided sign "
        "test (%d cells, a strict subset of \\texttt{C}); \\texttt{G} = "
        "self-consistency gap $>0.01$ (%d cells, all of them at $z_t\\le2$\\,m), and a cell "
        "carrying none of them is shown as \\texttt{--}. "
        "Column $N=40$ everywhere and all $3600$ scenes clear their internal self-check. "
        "The non-extremal $\\bar{\\Delta}$ is reported only as a cross-layer discriminator: "
        "it is negative on $%d$ cells (all at $c_{\\rm ceil}=0$), so the non-negativity of "
        "$\\Delta$ must not be transferred to it. Finally, the monotone claim of this paper "
        "is stated at the level of grid means --- averaged over the grid, $\\Delta$ rises "
        "with $z_t$ (%s for $z_t=%s$\\,m) --- and that grid sequence is the mean over the six "
        "panels of Fig.~\\ref{fig:x1_delta_vs_zt}, not any single curve. Below that level the "
        "record is mixed and is reported as mixed: only %d of the %d panel curves (one "
        "ceiling, densities averaged) are monotone in $z_t$, and only %d of the %d "
        "ceiling--density pairs are monotone cell by cell. Nothing stronger is claimed. "
        "Machine-readable form with all $20$ fields "
        "(including per-cell CIs) is "
        "\\texttt{tab\\_x1\\_delta\\_full\\_grid.csv}."
        % (len(f_sat), len(f_ci), len(f_sig), len(f_gap),
           sum(1 for r in detail if r[17] < 0.0),
           ", ".join("%.4f" % v for v in zmv),
           ", ".join(_n(z) for z in z_all),
           mono_panels, len(panel_seq), mono_groups, len(grps))) + [
    ]
    return "Table X4 (appendix detail)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table X2 . L3-10 second-platform station $h_2$ scan (two orientations, ceiling=40, no feasibility)
#
# The manuscript lists only 7 offsets and omits $z_t$; the data has **9 offsets** and the two $z_t$ differ,
# with the manuscript taking the $z_t=10$ column. This table exports **all 9**, difference noted in the footnote.
# --------------------------------------------------------------------------- #
def table_x2(h2: dict) -> tuple[str, str, list[str]]:
    rows = h2["rows"]
    by: dict[tuple, list[dict]] = {}
    for r in rows:
        by.setdefault((r["orient"], round(float(r["offset"]), 3),
                       round(float(r["z_t"]), 3)), []).append(r)

    grid: dict[tuple, dict] = {}
    maxdev = 0.0
    csv_rows = []
    for a in h2["agg"]:
        k = (a["orient"], round(float(a["offset"]), 3), round(float(a["z_t"]), 3))
        grp = by.get(k, [])
        # Note the field name is max_abs: the per-scenario maximum absolute deviation, not a mean (unlike X1's
        # mean_abs_gap, whose field name carries the mean_ prefix itself)
        rg = statistics.mean(float(r["L2_geom"]) for r in grp)
        rr = statistics.mean(float(r["L2_render"]) for r in grp)
        mabs = max(abs(float(r["L2_render"]) - float(r["L2_geom"])) for r in grp)
        maxdev = max(maxdev, abs(rg - float(a["L2_geom_mean"])),
                     abs(rr - float(a["L2_render_mean"])),
                     abs(mabs - float(a["max_abs"])))
        grid[k] = {"L2_geom_mean": rg, "L2_render_mean": rr, "max_abs": mabs,
                   "D4_pass": bool(a["D4_pass"]), "n": len(grp)}
        csv_rows.append([a["orient"], float(a["offset"]), float(a["z_t"]),
                         round(rg, 6), round(rr, 6), round(mabs, 6),
                         bool(a["D4_pass"]), len(grp)])
    csv_rows.sort(key=lambda r: (r[0], r[1], r[2]))
    check("X2 L2 / max_abs recomputed from rows agree", maxdev <= TOL, "max dev=%.2e" % maxdev)

    # the manuscript dead-zone row at z_t=10; that table is written to 3 decimals throughout, so nd=3, not 4
    dead = {("down", 0.0, 10.0): ("X2·md down geom", "X2_down_geom_z10", "X2·md down rend", "X2_down_render_z10"),
            ("up", 0.0, 10.0): ("X2·md up geom", "X2_up_geom_z10", "X2·md up rend", "X2_up_render_z10")}
    for k, (ng, kg, nr, kr) in dead.items():
        c = grid.get(k)
        if c is None:
            check(ng, False, "cell missing")
            continue
        check_md(ng, c["L2_geom_mean"], MD_FIXTURES[kg], nd=3)
        check_md(nr, c["L2_render_mean"], MD_FIXTURES[kr], nd=3)

    # D6 criterion recomputed: down is valid iff h2 > z_t; up is valid iff h2 < z_t
    z10_ok = True
    for o in sorted({float(r["offset"]) for r in h2["agg"]}):
        dn = grid.get(("down", o, 10.0))
        up = grid.get(("up", o, 10.0))
        if dn is None or up is None:
            continue
        # down should degrade for offset>0 (L2 well below 1) and up should degrade for offset<0
        if o > 0 and float(dn["L2_geom_mean"]) > 0.9:
            z10_ok = False
        if o < 0 and float(up["L2_geom_mean"]) > 0.9:
            z10_ok = False
    check("X2 D6 both sides valid only in their own half-space", z10_ok, "")

    csv_path = os.path.join(TAB, "tab_x2_h2_scan.csv")
    write_csv(csv_path, ["orient", "offset_h2_minus_zt_m", "z_t_m",
                         "L2_geom", "L2_render", "max_abs_render_vs_geom",
                         "D4_pass", "n_scenes"], csv_rows)

    offs = sorted({r[1] for r in csv_rows if abs(r[2] - 10.0) < 1e-9})
    ORI = ["down", "up"]
    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_p4/l3_p4_h2.json (ceiling=40, no feasibility gate folded in)",
        "% Rows are z_t=10 m; z_t=15 m and all 36 cells are in tab_x2_h2_scan.csv",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{L3-10: scan of the second-platform altitude $h_2$ at two sensor "
        "attitudes (ceiling $=40$\\,m, so feasibility never binds). The coincidence "
        "dead zone sits at $h_2\\approx z_t$ and is confirmed by both predicates.}",
        "\\label{tab:x2_h2_scan}",
        "\\begin{tabular}{rcccc}",
        "\\toprule",
        "$h_2-z_t$ (m) & \\multicolumn{2}{c}{down ($+55^\\circ$)} & "
        "\\multicolumn{2}{c}{up ($-30^\\circ$)} \\\\",
        "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}",
        " & $L_2^{\\rm geom}$ & $L_2^{\\rm render}$ & $L_2^{\\rm geom}$ & $L_2^{\\rm render}$ \\\\",
        "\\midrule",
    ]
    for o in offs:
        cells = []
        for orient in ORI:
            c = grid.get((orient, o, 10.0))
            cells += ["%.3f" % c["L2_geom_mean"], "%.3f" % c["L2_render_mean"]] if c else ["--", "--"]
        lbl = ("%g" % o) if o != 0 else "\\textbf{0}"
        tex.append("  $%s$ & %s \\\\" % (lbl, " & ".join(cells)))
    tex += [
        "\\bottomrule",
        "\\end{tabular}",
    ] + footnote(
        "Reported at $z_t=10$\\,m; the $z_t=15$\\,m column differs slightly and is "
        "exported in full (both attitudes, $9$ offsets, $36$ cells) to "
        "\\texttt{tab\\_x2\\_h2\\_scan.csv}. Note that this table carries nine "
        "offsets, whereas the working draft lists seven ($-3$ and $+2$ omitted); "
        "the dead zone at $h_2-z_t=0$ is the row where \\emph{both} attitudes degrade "
        "simultaneously (down $0.990/0.995$, up $0.973/0.990$), which is the D6 "
        "evidence. Offsets are signed: the second platform helps only in the "
        "half-space it looks into --- down views need $h_2>z_t$, up views need "
        "$h_2<z_t$. The full $36$-cell scan is drawn in "
        "Fig.~\\ref{fig:x2_h2_scan}, with the predicate self-consistency of the "
        "same scenes in Fig.~\\ref{fig:x2_predicate_consistency}.") + [
        "\\end{table}",
    ]
    return "Table X2 (L3-10 $h_2$)", csv_path, tex


# --------------------------------------------------------------------------- #
# Table X3 . L3-05 gain unique to the second view (D5)
#
# The two numbers of §5.5, 0.2267 / 0.4010, land here. The source is the same
# l3_05_height_diverse.json D5_detail, cross-checked by recomputation from its 2560 rows.
# --------------------------------------------------------------------------- #
def table_x3(d5: dict) -> tuple[str, str, list[str]]:
    rows = d5["rows"]
    by: dict[tuple, list[dict]] = {}
    for r in rows:
        by.setdefault((round(float(r["z_t"]), 3), round(float(r["pitch2"]), 3),
                       round(float(r["h2"]), 3)), []).append(r)

    maxdev = 0.0
    csv_rows = []
    for e in d5["D5_detail"]:
        z, p, h = (round(float(e["z_t"]), 3), round(float(e["pitch2"]), 3),
                   round(float(e["eff_h2"]), 3))
        grp = by.get((z, p, h), [])
        runiq = statistics.mean(float(r["uav2_unique_render"]) for r in grp)
        maxdev = max(maxdev, abs(runiq - float(e["uav2_unique_render_eff"])))
        csv_rows.append([
            float(e["z_t"]), float(e["pitch2"]), float(e["eff_h2"]),
            round(runiq, 6), float(e["uav2_unique_render_mirror"]),
            bool(e["D5_pass"]), bool(e["counts_for_D5"]), len(grp),
        ])
    check("X3 UAV2 unique contribution recomputed from rows agrees", maxdev <= TOL, "max dev=%.2e" % maxdev)

    # the two bold numbers of the manuscript
    for want_z, key in ((10.0, "X3_uav2_unique_z10"), (15.0, "X3_uav2_unique_z15")):
        cand = [r for r in csv_rows if abs(r[0] - want_z) < 1e-9 and r[1] > 0]
        if not cand:
            check("X3·md z_t=%g" % want_z, False, "cell missing")
            continue
        check_md("X3·md z_t=%g" % want_z, max(r[3] for r in cand), MD_FIXTURES[key])

    # D5 criterion: every pose counted into the gate must pass; the upward view is uncounted and below its mirror
    counted = [r for r in csv_rows if r[6]]
    check("X3 D5 every counted cell passes", all(r[5] for r in counted),
          "%d/%d" % (sum(1 for r in counted if r[5]), len(counted)))
    upward = [r for r in csv_rows if r[1] < 0]
    check("X3 caveat upward view below its same-height mirror",
          all(r[3] < r[4] + TOL for r in upward),
          "%s" % [("%.4f<%.4f" % (r[3], r[4])) for r in upward])

    csv_path = os.path.join(TAB, "tab_x3_second_view_gain.csv")
    write_csv(csv_path, ["z_t_m", "pitch2_deg", "eff_h2_m",
                         "uav2_unique_render", "uav2_unique_render_mirror_h2eq6",
                         "D5_pass", "counts_for_D5", "n_scenes"], csv_rows)

    def att(p):
        return "down $+55^\\circ$" if float(p) > 0 else "up $-30^\\circ$"

    def where(h, z):
        return "above target" if float(h) > float(z) else "below target"

    tex = [
        "% Generated by gen_l3_tables.py -- do not edit by hand",
        "% Source: results/l3_p5/l3_05_height_diverse.json (D5_detail + 2560 rows)",
        "% Width control (2026-10-10): 6 columns hold long text, overflowed 20.7pt at 10pt, one size down.",
        "\\begin{table}[t]",
        "\\centering\\footnotesize",
        "\\setlength{\\tabcolsep}{4pt}",
        "\\caption{L3-05: unique visibility contributed by the second viewpoint, "
        "render layer. At $z_t\\ge10$\\,m a single UAV is already genuinely blind; "
        "placing the second camera \\emph{above} the target looking down recovers "
        "a substantial exclusive contribution, whereas placing it below is worse "
        "than simply duplicating the altitude of the first UAV.}",
        "\\label{tab:x3_second_view_gain}",
        "\\begin{tabular}{cccccc}",
        "\\toprule",
        "$z_t$ (m) & attitude & $h_2$ (m) & unique $L_2^{\\rm render}$ & "
        "mirror $h_2{=}6$\\,m & D5 \\\\",
        "\\midrule",
    ]
    for r in sorted(csv_rows, key=lambda x: (-x[1], x[0])):
        verdict = "\\checkmark" if r[5] else "n/a"
        tex.append("  $%g$ & %s & $%g$ (%s) & %.4f & %.4f & %s \\\\" % (
            r[0], att(r[1]), r[2], where(r[2], r[0]), r[3], r[4], verdict))
    tex += [
        "\\bottomrule",
        "\\end{tabular}",
    ] + footnote(
        "``Unique'' is the visible mass reached by the second UAV and by no other "
        "platform. The mirror column is the same measurement with $h_2$ collapsed "
        "to the reference altitude $6$\\,m, i.e\\ the naive idea of just adding a "
        "second camera at the same height. Up-looking configurations are marked "
        "n/a for D5 not because they fail numerically but because they are "
        "dominated: their unique contribution (%.4f, %.4f) is \\emph{below} the "
        "same-altitude mirror (%.4f, %.4f), so altitude separation --- not merely "
        "a second viewpoint --- is what closes the crack. This is the caveat we "
        "report rather than hide. $N=40$ scenes per row, all recomputed from raw "
        "scene logs." % (upward[0][3], upward[1][3], upward[0][4], upward[1][4])
        if len(upward) >= 2 else
        "See \\texttt{tab\\_x3\\_second\\_view\\_gain.csv} for the raw rows.") + [
        "\\end{table}",
    ]
    return "Table X3 (L3-05 gain)", csv_path, tex


# --------------------------------------------------------------------------- #
# P4 falsifier fixtures . the three closing falsifier sentences of the Discussion (2026-10-08)
#   The three <<NEED-L3-04/08/12>> sentences of the skeleton Discussion cite two sets of P4 numbers; in the
#   spirit of red line 6 they are machine-locked too: recomputed from rows, aligned with the evidence agg.
#     L3-04 clearance (ceiling=8): z_t=10/15 with 11 offsets each, L2@bestFeasible constant at 1.0,
#           feasibility fraction decreasing at the ends (z=10: 0.3187->0.2687; z=15: 0.3208->0.2812).
#     L3-08 pitch (ceiling=8): 35/45/55/65/75 all give L2_render=L2_geom=1.0.
# --------------------------------------------------------------------------- #
P4_CLEARANCE_ENDPOINTS = {10.0: (0.3187, 0.2687), 15.0: (0.3208, 0.2812)}


def p4_falsifier_fixtures() -> None:
    clr = load_json(os.path.join(EV, "l3_p4", "l3_p4_clearance.json"))
    pit = load_json(os.path.join(EV, "l3_p4", "l3_p4_pitch.json"))

    # --- L3-04 clearance: L2 invariant + feasibility end points / monotonicity ---
    for z, (feas_lo, feas_hi) in sorted(P4_CLEARANCE_ENDPOINTS.items()):
        grp: dict[float, list] = {}
        for r in clr["rows"]:
            if float(r["z_t"]) == z:
                grp.setdefault(round(float(r["clearance"]), 4), []).append(r)
        cs = sorted(grp)
        l2_ok = all(abs(float(r["L2_render"]) - 1.0) <= 1e-9
                    for c in cs for r in grp[c])
        check("P4·L3-04 L2@bestFeasible=1.0 (z=%g)" % z,
              l2_ok and len(cs) == 11,
              "n_clearance=%d L2_render_all_1.0=%s" % (len(cs), l2_ok))
        seq = [statistics.mean(float(r["feas_frac"]) for r in grp[c]) for c in cs]
        check("P4.L3-04 feas end points %.4f->%.4f (z=%g)" % (feas_lo, feas_hi, z),
              abs(round(seq[0], 4) - feas_lo) <= 1e-4
              and abs(round(seq[-1], 4) - feas_hi) <= 1e-4,
              "recomputed=%.4f->%.4f" % (seq[0], seq[-1]))
        check("P4.L3-04 feas falls monotonically with clearance (z=%g)" % z,
              all(seq[i] >= seq[i + 1] - 1e-12 for i in range(len(seq) - 1)),
              "%.4f->%.4f" % (seq[0], seq[-1]))

    # --- L3-08 pitch: L2 matches the geometric baseline at every offset ---
    for z in (10.0, 15.0):
        g: dict[float, list] = {}
        for r in pit["rows"]:
            if float(r["z_t"]) == z:
                g.setdefault(round(float(r["pitch"]), 4), []).append(r)
        ps = sorted(g)
        ok = all(abs(float(r["L2_render"]) - 1.0) <= 1e-9
                 and abs(float(r["L2_geom"]) - 1.0) <= 1e-9
                 for p in ps for r in g[p])
        check("P4.L3-08 pitch L2=1.0 at every offset (z=%g)" % z,
              ok and len(ps) >= 5,
              "n_pitch=%d range=%g-%g" % (len(ps), ps[0] if ps else -1,
                                          ps[-1] if ps else -1))


# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    need = [
        os.path.join(P5, "l3_11_clearance_delta.json"),
        os.path.join(P5, "l3_05_height_diverse.json"),
        os.path.join(P5, "l3_05_06_blindband.json"),
        ASSETS, ASSETS_RENDER,
        # new X1 / X2 sources (X3 reuses l3_05_height_diverse.json above)
        os.path.join(EV, "l3_delta_full", "l3_delta_summary.json"),
        os.path.join(EV, "l3_p4", "l3_p4_h2.json"),
        # sources for the Discussion falsifier sentences (2026-10-08)
        os.path.join(EV, "l3_p4", "l3_p4_clearance.json"),
        os.path.join(EV, "l3_p4", "l3_p4_pitch.json"),
    ]
    missing = [p for p in need if not os.path.exists(p)]
    if missing:
        print("[ERROR] evidence file missing:")
        for m in missing:
            print("   ", m)
        return 2

    d11 = load_json(need[0])
    d5 = load_json(need[1])
    d6 = load_json(need[2])
    dt = load_json(ASSETS)
    dtr = load_json(ASSETS_RENDER)
    x1_summary = load_json(need[5])
    x2_h2 = load_json(need[6])

    print("=" * 66)
    print("Paper I L3 table export")
    print("=" * 66)

    results = [
        table_x1(x1_summary),   # <- main result: the six numbers of §5.3 close here
        table_x1_detail(),      # <- the 90-row detail of X1 (appendix, longtable); needs the run above
        table_x2(x2_h2),
        table_x3(d5),
        table_3(d11),
        table_6(d5),
        table_7(d6),
        table_12(dt, dtr),
    ]

    # row-level lock on the falsifier sentences (produces no table, only registers checks)
    p4_falsifier_fixtures()

    print()
    print("%-24s %-46s" % ("table", "CSV output"))
    print("-" * 72)
    for name, csv_path, tex in results:
        tex_path = csv_path[:-4] + ".tex"
        body = list(tex)
        deps = ["% LaTeX deps: \\usepackage{booktabs}"]
        if any("\\resizebox" in t for t in body):
            deps.append("%             \\usepackage{graphicx}   (for \\resizebox)")
        if any("\\begin{table*}" in t for t in body):
            deps.append("%             two-column document class (for table*)")
        if any("\\begin{longtable}" in t for t in body):
            deps.append("%             \\usepackage{longtable}  (multi-page table)")
        body[1:1] = deps
        with io.open(tex_path, "w", encoding="utf-8") as f:
            f.write("\n".join(body) + "\n")
        print("%-24s %s" % (name, os.path.basename(csv_path)))
        print("%-24s %s" % ("", "+" + os.path.basename(tex_path)))

    # provenance
    prov = {
        "_doc": "Provenance register for the four L3 tables of Paper I (Tables 3/6/7/12)",
        "generator": "gen_l3_tables.py",
        "tolerance": TOL,
        "sources": {p: sha256(p) for p in need},
        "outputs": [os.path.basename(r[1]) for r in results]
                   + [os.path.basename(r[1])[:-4] + ".tex" for r in results],
        "checks": [{"name": n, "pass": bool(o), "detail": d} for n, o, d in CHECKS],
        # bold manuscript values of §5.3: the export must match them item by item, else nothing is written back
        "md_fixtures": MD_FIXTURES,
        "extra": EXTRA_PROV,
        "red_lines": [
            "red line 6: all main-table numbers recomputed from row-level evidence, never typed",
            "convention red line: L3-12 parsed (independent approximation) and render-checked (joint) stay apart",
            "both conventions reported: a render-side number always sits beside its geometric counterpart",
            "P0 convention red line: Δ (Eq.eq:delta, extremal) and Δbar (Eq.eq:bardelta, non-extremal) "
            "coexist in separate columns, never interchangeable; non-negativity applies to Δ only, not Δbar (15 cells negative)",
        ],
    }
    prov_path = os.path.join(PROV, "l3_tables_provenance.json")
    with io.open(prov_path, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)

    # manuscript closure: the three new tables must cover every bold number of §5.3
    print()
    print("md §5.3 fixed-number closure: %d/%d" % (
        sum(1 for n, o, _ in CHECKS if o and n.startswith(("X1·md", "X2·md", "X3·md"))),
        len([1 for n, _, _ in CHECKS if n.startswith(("X1·md", "X2·md", "X3·md"))])))
    for n, o, d in CHECKS:
        if n.startswith(("X1·md", "X2·md", "X3·md")):
            print("  %s %-26s %s" % ("[OK]  " if o else "[FAIL]", n, d))

    print()
    print("-" * 72)
    nok = sum(1 for _, o, _ in CHECKS if o)
    print("self-checks: %d/%d PASS" % (nok, len(CHECKS)))
    for n, o, d in CHECKS:
        print("  %s %-40s %s" % ("[OK]  " if o else "[FAIL]", n, d))
    print("provenance ->", prov_path)

    return 0 if nok == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
