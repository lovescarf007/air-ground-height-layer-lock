#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 paper 1 structural crack -- baseline comparison harness, geometric level only (CPU, numpy, no GPU).

Origin: D:/migrate_to_4090_round6/03_structcrack/ (self-contained, the envelope lives in ../results/).
Ported from the round4 harness; paths are aligned to round6 and neither the logic nor the numbers moved.

Why a vertical bar target?
----------------------------
The first version treated the target as a point, so a UAV saw a tall target through its
up-looking cone from far away and no structural blind band appeared (gap ~ 0). In the real
envelope C_bar_A falls to 0.22 at z_t=15, which says the target is a vertical bar:
the upper cells need a station above them (down-looking cone), so a ceiling that cuts that
height turns them into L2; cells from 0.3 to z_t reproduce the monotone collapse.

Comparison targets
--------
  ours   : dead zone (A2) + UGV rescue ceiling (A3) + hard ceiling bound (A4).
  naive  : occlusion-aware but blind to the dead zone, the ceiling and the UGV limit
           (what OA-NBV / DRAGON / GLIDE / RRF / Broyles would in effect claim) -- a SOTA proxy, not a reimplementation.
Writes to ../results/compare_baselines/: 3 CSV files + summary.json + report.html.

What this file honestly claims (revised 2026-10-19; Sec. 5.1 of the paper follows it)
----------------------------------------------------
1. A4 is re-implemented inline, not a call into the truth source: this file does
   from feasibility_gate import GateParams, judge, yet judge( has zero call sites.
   The ceiling rule is inline in see_uav()
   (if ceiling and ceiling > 0 and h2 > ceiling: return False) and in the height
   filter of candidates(). It agrees semantically but must not claim reuse of the gate.
2. UGV branch wiring (fixed the same day): precompute_vis used c[2] >= 0.5 to guess the
   platform type, so UGV_H=0.6 was taken for a UAV, see_ugv was never called, and A3 with
   the UGV pitch never ran. It now compares against UGV_H exactly (is_uav_cand) and sets
   a runtime self-check inside precompute_vis that raises when either branch is at zero.
   Evidence from before the fix: results/_archive/compare_baselines_pre_ugvfix_20261019/.
"""
from __future__ import annotations

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)



import json, os, csv, math, random
import numpy as np
from feasibility_gate import GateParams, judge  # truth source of the hard ceiling bound

# --------------------------------------------------------------------------- #
R_SCENE   = 12.0
ZT_MAX    = 7.44      # A3
BETA_LO, BETA_HI = 0.50, 0.75
DEAD_MARGIN = 2.0     # B7 dead-zone half-width
UAV_H_MIN  = 1.0
UGV_H      = 0.6      # UGV viewpoint height above ground (its only layer) -- kept strictly apart from UAV_H_MIN
FOV_HALF   = 30.0     # UAV half field of view
PITCH_MAX  = 37.0     # B6 UGV elevation limit
D_MAX      = 9.1      # inspection standoff radius (scene-size cap, documented value)
N_TARGETS  = 24
N_SCENES   = 24
SEED       = 20260919
CEILINGS   = [0.0, 4.0, 6.0, 8.0, 12.0, 20.0]
UAV_HS     = [3.0, 4.5, 6.0, 7.5, 9.0, 12.0, 15.0, 20.0, 25.0, 30.0]

OUT = _D("compare_baselines")
os.makedirs(OUT, exist_ok=True)


# --------------------------------------------------------------------------- #
def seg_aabb(p0, p1, c, s):
    c = np.asarray(c, float); s = np.asarray(s, float)
    lo = c - s / 2.0; hi = c + s / 2.0
    d = np.asarray(p1, float) - np.asarray(p0, float)
    t0, t1 = 0.0, 1.0
    for i in range(3):
        if abs(d[i]) < 1e-9:
            if p0[i] < lo[i] or p0[i] > hi[i]:
                return False
        else:
            ta = (lo[i] - p0[i]) / d[i]; tb = (hi[i] - p0[i]) / d[i]
            if ta > tb: ta, tb = tb, ta
            t0 = max(t0, ta); t1 = min(t1, tb)
            if t0 > t1: return False
    return t0 <= t1 and t1 > 0.0 and t0 < 1.0


def los_clear(v, t, boxes):
    if not boxes: return True
    for b in boxes:
        if seg_aabb(v, t, np.asarray(b["center"], float), np.asarray(b["size"], float)):
            return False
    return True


def see_uav(uav, cell, boxes, ceiling, naive=False):
    h2 = float(uav[2]); cz = float(cell[2])
    horiz = math.hypot(uav[0] - cell[0], uav[1] - cell[1])
    if horiz > D_MAX: return False
    if not los_clear(uav, cell, boxes): return False
    if naive:
        return True  # naive proxy: line of sight plus inside the standoff radius is enough to claim coverage
    if h2 < UAV_H_MIN: return False
    if ceiling and ceiling > 0 and h2 > ceiling: return False   # A4 hard ceiling bound
    dh = h2 - cz
    if abs(dh) < DEAD_MARGIN: return False                       # A2 dead zone
    ang = math.degrees(math.atan2(abs(dh), horiz + 1e-9))
    return ang <= FOV_HALF


def see_ugv(ugv, cell, boxes, naive=False):
    cz = float(cell[2])
    horiz = math.hypot(ugv[0] - cell[0], ugv[1] - cell[1])
    if horiz > D_MAX: return False
    if not los_clear(ugv, cell, boxes): return False
    if naive: return True
    if cz > ZT_MAX: return False                                 # A3 UGV cannot reach
    elev = math.degrees(math.atan2(cz - ugv[2], horiz + 1e-9))
    return elev <= PITCH_MAX


# --------------------------------------------------------------------------- #
def make_scene(rng):
    targets = []   # (xt, yt, zt, n_cells)
    cells = []     # (xt, yt, zc)
    for _ in range(N_TARGETS):
        if rng.random() < 0.45:
            zt = rng.choice([0.3, 2.0, 5.0, 10.0, 15.0])
        else:
            zt = rng.uniform(0.3, 18.0)
        xt = rng.uniform(-R_SCENE, R_SCENE); yt = rng.uniform(-R_SCENE, R_SCENE)
        nc = max(3, int(zt / 1.5) + 1)
        zcs = np.linspace(0.3, zt, nc)
        targets.append((xt, yt, zt, nc))
        for zc in zcs:
            cells.append((xt, yt, float(zc)))
    boxes = []
    for _ in range(2):
        boxes.append({"center": [rng.uniform(-R_SCENE, R_SCENE),
                                  rng.uniform(-R_SCENE, R_SCENE),
                                  rng.uniform(1.5, 6.0)],
                      "size": [rng.uniform(2.0, 4.0)] * 3, "kind": "canopy"})
    return targets, cells, boxes


def is_uav_cand(c):
    """Candidate platform-type predicate.

    Historical defect (fixed 2026-10-19): the old code guessed the type from c[2] >= 0.5, and a
    UGV candidate at UGV_H=0.6 >= 0.5 was called a UAV and went to see_uav; on the ours side
    0.6 < UAV_H_MIN covered 0 cells, and on the naive side if naive: return True fired before
    the height check, so it counted as a free ground station: see_ugv was called zero times,
    and A3 (the UGV rescue bound of 7.44 m) with the UGV pitch of 37 deg never ran.
    Fix: the UGV has a single layer UGV_H and every UAV layer is >= UAV_H_MIN > UGV_H,
    so an exact comparison against UGV_H separates the two without ambiguity.
    """
    return abs(float(c[2]) - UGV_H) > 1e-9


def candidates(ceiling):
    xs = np.linspace(-R_SCENE, R_SCENE, 5); ys = np.linspace(-R_SCENE, R_SCENE, 5)
    if ceiling and ceiling > 0:
        hs = [h for h in UAV_HS if UAV_H_MIN <= h <= ceiling] or [UAV_H_MIN]
    else:
        hs = UAV_HS
    uav = [np.array([x, y, h], float) for x in xs for y in ys for h in hs]
    ugv = [np.array([x, y, UGV_H], float) for x in xs for y in ys]
    return uav + ugv


# predicate call counts (for the self-check): confirm both platform branches really run
CALL = {"see_uav": 0, "see_ugv": 0}


def precompute_vis(cands, cells, boxes, ceiling, naive):
    out = []
    for c in cands:
        v = np.zeros(len(cells), bool)
        is_uav = is_uav_cand(c)
        for i, cell in enumerate(cells):
            if is_uav:
                CALL["see_uav"] += 1
                v[i] = see_uav(c, cell, boxes, ceiling, naive)
            else:
                CALL["see_ugv"] += 1
                v[i] = see_ugv(c, cell, boxes, naive)
        out.append(v)
    if CALL["see_uav"] == 0 or CALL["see_ugv"] == 0:
        raise RuntimeError(
            "UGV/UAV branches not both wired: see_uav=%d, see_ugv=%d -- refusing to emit evidence"
            % (CALL["see_uav"], CALL["see_ugv"]))
    return out


def greedy(vis_list, n_cells):
    covered = np.zeros(n_cells, bool)
    frac = []
    for _ in range(n_cells):
        bestk = -1; best = -1
        for k, v in enumerate(vis_list):
            g = int(np.sum(v & ~covered))
            if g > best: best = g; bestk = k
        if bestk < 0 or best == 0: break
        covered |= vis_list[bestk]
        frac.append(float(np.sum(covered)) / n_cells)
    if not frac: frac = [0.0]
    return frac, covered


# --------------------------------------------------------------------------- #
def run():
    rng = random.Random(SEED)
    ceil_a = 8.0
    step_ours, step_naive = [], []
    blind_ours, blind_naive, zt_all = [], [], []

    for s in range(N_SCENES):
        targets, cells, boxes = make_scene(rng)
        cands = candidates(ceil_a)
        vis_o = precompute_vis(cands, cells, boxes, ceil_a, naive=False)
        vis_n = precompute_vis(cands, cells, boxes, ceil_a, naive=True)
        fo, cov_o = greedy(vis_o, len(cells))
        fn, cov_n = greedy(vis_n, len(cells))
        L = max(len(fo), len(fn))
        fo += [fo[-1]] * (L - len(fo)); fn += [fn[-1]] * (L - len(fn))
        step_ours.append(fo); step_naive.append(fn)
        # uncovered-cell share of each target
        idx = 0; bo = []; bn = []; zz = []
        for (xt, yt, zt, nc) in targets:
            seg_o = ~cov_o[idx:idx + nc]; seg_n = ~cov_n[idx:idx + nc]
            bo.append(float(seg_o.mean())); bn.append(float(seg_n.mean())); zz.append(zt)
            idx += nc
        blind_ours.append(bo); blind_naive.append(bn); zt_all.append(np.array(zz))

    L = max(len(x) for x in step_ours)
    step_ours = [x + [x[-1]] * (L - len(x)) for x in step_ours]
    step_naive = [x + [x[-1]] * (L - len(x)) for x in step_naive]
    a_step = list(range(1, L + 1))
    a_ours = np.array(step_ours).mean(0); a_ours_s = np.array(step_ours).std(0)
    a_naive = np.array(step_naive).mean(0); a_naive_s = np.array(step_naive).std(0)

    edges = [0, 2, 5, 10, 15, 18.01]; labels = ["0-2", "2-5", "5-10", "10-15", "15-18"]
    b_ours, b_naive = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = np.concatenate([(z >= lo) & (z < hi) for z in zt_all])
        if not m.any():
            b_ours.append(0.0); b_naive.append(0.0); continue
        o = np.concatenate([x for x in blind_ours])[m]; n = np.concatenate([x for x in blind_naive])[m]
        b_ours.append(float(o.mean())); b_naive.append(float(n.mean()))

    c_ceil, c_ours_d, c_ours_ds, c_naive_d = [], [], [], []
    for C in CEILINGS:
        cands = candidates(C)
        d_o, d_n = [], []
        for s in range(N_SCENES):
            targets, cells, boxes = make_scene(rng)
            vis_o = precompute_vis(cands, cells, boxes, C, naive=False)
            vis_n = precompute_vis(cands, cells, boxes, C, naive=True)
            _, cov_o = greedy(vis_o, len(cells)); _, cov_n = greedy(vis_n, len(cells))
            d_o.append(float(cov_o.mean())); d_n.append(float(cov_n.mean()))
        c_ceil.append(C); c_ours_d.append(1.0 - float(np.mean(d_o)))
        c_ours_ds.append(float(np.std(d_o))); c_naive_d.append(1.0 - float(np.mean(d_n)))

    # ---- write out ----
    def wcsv(name, rows):
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
    wcsv("coverage_vs_step.csv",
         [["step", "ours_mean", "ours_std", "naive_mean", "naive_std"]] +
         [[a_step[i], f"{a_ours[i]:.4f}", f"{a_ours_s[i]:.4f}",
           f"{a_naive[i]:.4f}", f"{a_naive_s[i]:.4f}"] for i in range(L)])
    wcsv("l2_vs_zt.csv",
         [["zt_bin", "ours_blind_frac", "naive_blind_frac"]] +
         [[labels[i], f"{b_ours[i]:.4f}", f"{b_naive[i]:.4f}"] for i in range(len(labels))])
    wcsv("delta_vs_ceiling.csv",
         [["ceiling", "ours_delta_mean", "ours_delta_std", "naive_delta"]] +
         [[c_ceil[i], f"{c_ours_d[i]:.4f}", f"{c_ours_ds[i]:.4f}", f"{c_naive_d[i]:.4f}"]
          for i in range(len(c_ceil))])
    summary = dict(
        n_scenes=N_SCENES, n_targets=N_TARGETS, seed=SEED, ceiling_default=ceil_a,
        zt_max=ZT_MAX, beta_interval=[BETA_LO, BETA_HI], d_max=D_MAX,
        curve_a=dict(step=a_step, ours=list(np.round(a_ours, 4)),
                     ours_std=list(np.round(a_ours_s, 4)), naive=list(np.round(a_naive, 4))),
        curve_b=dict(bins=labels, ours=b_ours, naive=b_naive),
        curve_c=dict(ceiling=c_ceil, ours_delta=c_ours_d, ours_std=c_ours_ds, naive=c_naive_d),
        sanity_envelope_CbarA_L1_ceil0_medium={
            "zt": [0.3, 2.0, 5.0, 10.0, 15.0],
            "C_bar_A": [0.9735, 0.9164, 0.6697, 0.3872, 0.2186]},
        provenance=dict(
            ugv_wiring="fixed-2026-10-19",
            ugv_wiring_note=("precompute_vis used c[2]>=0.5 to type candidates, so UGV_H=0.6 "
                             "was taken for a UAV, see_ugv was never called and neither A3 nor "
                             "the UGV pitch ran. It now compares UGV_H exactly with a runtime self-check. Pre-fix evidence: "
                             "results/_archive/compare_baselines_pre_ugvfix_20261019/"),
            feasibility_gate="imported-but-never-invoked (A4 re-implemented inline)",
            predicate_calls=dict(CALL),
            ugv_cand_h=UGV_H, uav_h_min=UAV_H_MIN,
        ),
    )
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("=== R3+R10 paper 1 baseline comparison (ours vs the naive proxy, bar targets, round6 self-contained) ===")
    print("curve (a) converged coverage (ceiling 8 m): ours=%.3f  naive=%.3f  gap=%.3f"
          % (a_ours[-1], a_naive[-1], a_naive[-1] - a_ours[-1]))
    print("curve (b) L2 blind share vs zt: " +
          ", ".join("%s:%.2f" % (labels[i], b_ours[i]) for i in range(len(labels))))
    print("curve (c) Delta vs limit height: " +
          ", ".join("C=%g→Δ%.2f" % (c_ceil[i], c_ours_d[i]) for i in range(len(c_ceil))))
    print("the naive Delta is identically 0 (the proxy assumes no dead zone, no ceiling, no rescue bound).")
    print("predicate call self-check: see_uav=%d  see_ugv=%d  (both must be >0, else raise)"
          % (CALL["see_uav"], CALL["see_ugv"]))
    print("output:", os.path.abspath(OUT))
    return summary


if __name__ == "__main__":
    run()
