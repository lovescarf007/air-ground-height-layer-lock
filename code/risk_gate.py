# -*- coding: utf-8 -*-
"""Direction C risk gate and D3 L2 cause typing: a single geometric source of truth (pure geometry, CPU only).

This file is the **only** visibility implementation shared by directories 41/42/43.  Any
script that needs "per (target, frame) UGV/UAV visibility -> L0/L1/L2" must import from
here and must not fork another copy of the geometric loop: the historic lesson is that
42's l2_typology_ablation.py and 43's risk_gate.py each copied the loop, after which the
two conventions could drift apart without anyone noticing.

Two entry points
  run_height_typology   superset: also returns the L2 cause typing and single-platform
                        failure attribution
  run_height_scan       thin wrapper kept for older callers (42's phase/mpc/blind_band
                        scripts still use it)

Why this comes first (Round3 handbook, step 4)
Direction C starts from adding a third axis, the target height layer, to the occlusion
spectrum.  Its hypothesis is that "the L1 coverage gain of a UAV on high targets is
markedly larger than on ground targets".  The cheapest way to test it -- geometric
occlusion analysis, no rendering, no training -- is: for a set of target heights h,
compute visibility per (target, frame) -> occ_level -> L0/L1/L2, and watch the L1
coverage gain, in particular how the drone_only share (UAV sees, UGV blocked) moves
with height.

L2 typing (the ground D3 stands on)
The existing protocol (C6/P1) defines only one cause of L2: **an occluder blocks both
aircraft**.  D3 found a **second cause**: the scene holds no occluder at all and the
target simply flies out through the geometric slit between the flat UGV frustum and the
downward UAV frustum.  The two demand completely different cures:

    occlusion L2 (occ) : changing station or going around solves it (the A2/C6 reading)
    coverage  L2 (cov) : going around is useless; **raising the UAV is the only cure**
                         (the new D3 claim)
    mixed     L2 (mix) : one platform is blocked, the other is out of frustum

For each platform, an invisible sample (v=0) is attributed in priority order:
    1) occ : visible-sample ratio < VIS_THR (an occluder is in the way)
    2) fov : the target projects outside the frustum or image frame (it never entered)
When both hold, occ wins: "something is in the way" is the more fundamental failure.

`run_height_typology(..., no_occ=True)` runs the **no-occluder control**: every
occ_count is set to zero and boxes are emptied while scene, motion, camera and target
height stay exactly as they were.  If L2 is still markedly above zero, coverage L2
exists independently of occlusion -- the hardest single blow in the whole argument.

Dependencies (all CPU / numpy)
  * the real occlusion.py (same convention as the ROS acquisition side, slab with shrink=0.90)
  * the geometry functions of gen_data.py (scene / motion / robot following / camera /
    visibility / occ_level) -- its main() is not called and no image is rendered, so
    only the geometry is borrowed and the run is fast.

Target-height injection writes pos[..., 2] = h, overwriting the z column, without
touching the gen_data.py source, so it cannot collide with round3's
patch_target_height.py (the one used for 4090 batch runs).

Causal control: within a random seed every height reuses **the same random scenes** and
only the target z changes, so an L1 difference is caused by height alone and is not
contaminated by scene randomness; several seeds are averaged to suppress variance.

Verdict (the gate)
  The drone_only share of L1 rises monotonically and markedly with height
  (0.3 m -> 5 m) => pass, direction C holds.
  If it is flat or reverses => that angle does not hold and another must be taken
  (coverage band / perception-frustum orchestration).

Migration: it ships with the round3 package; on the 4090, point --gen-data-dir /
--occ-nodes-dir at the corresponding paths and raise --scenes/--frames/--density to
re-run.  43_D3_4090_migration/risk_gate.py is a **byte-for-byte copy** of this file (the
same source of truth); after editing here, overwrite that copy -- never edit it alone.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np


# --------------------------------------------------------------------------- #
# paths (prefer the environment variables; no code change needed)
#   ROUND3_GEN_DIR -> directory holding gen_data.py
#   ROUND3_OCC_DIR -> directory holding occlusion.py
# these two engine modules are not distributed with the package and default to this file's own
# directory: drop gen_data.py and occlusion.py beside this file and it runs with no setup at all.
# --------------------------------------------------------------------------- #
_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_GEN = os.environ.get("ROUND3_GEN_DIR", _HERE)
DEFAULT_OCC = os.environ.get("ROUND3_OCC_DIR", _HERE)


class _Tee(object):
    """Write to stdout and to a UTF-8 log file at once (dodges the Windows console mangling CJK)."""

    def __init__(self, path):
        self.f = open(path, 'w', encoding='utf-8')
        self.stdout = sys.stdout

    def write(self, s):
        try:
            self.stdout.write(s)
        except Exception:
            pass
        try:
            self.f.write(s)
        except Exception:
            pass

    def flush(self):
        try:
            self.stdout.flush()
        except Exception:
            pass
        try:
            self.f.flush()
        except Exception:
            pass


def _setup_log(path):
    if not path:
        return
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    sys.stdout = _Tee(path)
    sys.stderr = sys.stdout


def _load_modules(gen_dir: str, occ_dir: str):
    """Import the real occlusion and gen_data, and force gen_data to use the real occ module."""
    sys.path.insert(0, occ_dir)
    import occlusion as occ
    sys.path.insert(0, gen_dir)
    import gen_data as gd
    gd.occ = occ                      # force-overwrite the occ reference inside gen_data
    return occ, gd


def _classify_l2(occ_f: bool, occ_d: bool) -> str:
    """L2 cause typing (the single convention the whole project calls).

    occ_f / occ_d: whether the UGV / UAV side is "blocked by an occluder" (visible ratio < VIS_THR).
    both blocked -> occ (occlusion type, already covered by the protocol)
    both out of frustum -> cov (coverage type, the new D3 finding the protocol misses)
    one blocked, one out -> mix (mixed type)
    """
    if occ_f and occ_d:
        return 'occ'
    if (not occ_f) and (not occ_d):
        return 'cov'
    return 'mix'


# --------------------------------------------------------------------------- #
# the core geometric loop (the only implementation)
# --------------------------------------------------------------------------- #
def run_height_typology(occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
                        uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
                        W, H, jitter, no_occ=False):
    """Scan one target height h; return visibility counts, L2 typing and single-platform attribution.

    h is both the target-height sweep variable of the risk gate and the z grid of the phase
    diagram (l2_typology_ablation sweeps a (z, h_u) grid with this same function).

    With no_occ=True every occluder count is forced to zero and boxes are emptied (scene, motion
    and camera unchanged), giving the clean "only occluders change" causal control.

    Returns (counts, drone_only, ugv_only, typ, fail, n_tgt):
      counts      {0: L0, 1: L1, 2: L2}
      typ         {'occ','cov','mix'} -- the three L2 types (L2 samples only)
      fail        {'ugv_occ','ugv_fov','uav_occ','uav_fov'} -- single-platform attribution
    """
    counts = {0: 0, 1: 0, 2: 0}
    typ = {'occ': 0, 'cov': 0, 'mix': 0}
    fail = {'ugv_occ': 0, 'ugv_fov': 0, 'uav_occ': 0, 'uav_fov': 0}
    drone_only = ugv_only = 0
    n_tgt = 0
    for s in range(n_scenes):
        occ_counts = gd._occ_counts_for(rng, occ_types, density, 18.0)
        if no_occ:
            occ_counts = {t: 0 for t in occ_counts}
        bounds, boxes, _kinds = gd.gen_scene(rng, occ_counts)
        if no_occ:
            boxes = []                             # belt and braces: make sure the scene holds no occluder at all
        n_obj = int(rng.integers(1, max_objs + 1))
        pos, _ = gd.make_motion(rng, bounds, n_obj, frames, dt, motive)
        # -- inject the target height (without touching the gen_data source) --
        # make_motion integrates xy only and z never changes; here the whole z column is lifted to h +/- jitter.
        zoff = rng.uniform(-jitter, jitter, size=n_obj)        # a fixed offset per target
        pos[..., 2] = h + zoff[None, :]
        ugv, uav, ugv_yaw, uav_yaw = gd.make_robot_traj(
            rng, bounds, frames, dt, uav_h, pos, uav_pitch=uav_pitch,
            side_deg=uav_side, follow=True, lag=follow_lag)
        for k in range(frames):
            cam_f = gd.make_cam(ugv[k], ugv_yaw[k], 7.0, W, H)
            cam_d = gd.make_cam(uav[k], float(uav_yaw[k]), uav_pitch, W, H)
            for j in range(n_obj):
                # in_fov test (same convention as gen_data.render_view, projected per target)
                qf, _ = gd.project(cam_f, pos[k][j])
                qd, _ = gd.project(cam_d, pos[k][j])
                inf_f = (qf is not None) and (-8 <= qf[0] < cam_f['W'] + 8) and (-8 <= qf[1] < cam_f['H'] + 8)
                inf_d = (qd is not None) and (-8 <= qd[0] < cam_d['W'] + 8) and (-8 <= qd[1] < cam_d['H'] + 8)
                vf_raw = gd._visibility(cam_f['pos'], pos[k][j], boxes)
                vd_raw = gd._visibility(cam_d['pos'], pos[k][j], boxes)
                occ_f = vf_raw < gd.VIS_THR       # UGV side: blocked?
                occ_d = vd_raw < gd.VIS_THR       # UAV side: blocked?
                vf = 1 if (not occ_f and inf_f) else 0
                vd = 1 if (not occ_d and inf_d) else 0
                L = gd._occ_level(vd, vf)
                counts[L] += 1
                n_tgt += 1
                if L == 1:
                    if vd and not vf:
                        drone_only += 1
                    elif vf and not vd:
                        ugv_only += 1
                # -- single-platform attribution (counted only when invisible) --
                if vf == 0:
                    fail['ugv_occ' if occ_f else 'ugv_fov'] += 1
                if vd == 0:
                    fail['uav_occ' if occ_d else 'uav_fov'] += 1
                # -- L2 typing --
                if L == 2:
                    typ[_classify_l2(occ_f, occ_d)] += 1
    return counts, drone_only, ugv_only, typ, fail, n_tgt


def run_height(occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
               uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
               W, H, jitter, no_occ=False):
    """Thin wrapper for older callers: returns only (counts, drone_only, ugv_only, n_tgt).

    42's phase_diagram_fine / mpc_trajectory_demo / blind_band_phase and 43's moduleB_mpc_rl
    all use this four-tuple signature; the geometry always goes through run_height_typology.
    """
    counts, drone_only, ugv_only, _typ, _fail, n_tgt = run_height_typology(
        occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
        uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
        W, H, jitter, no_occ=no_occ)
    return counts, drone_only, ugv_only, n_tgt


# --------------------------------------------------------------------------- #
# aggregation and verdict
# --------------------------------------------------------------------------- #
def aggregate(results, heights, gate_delta=0.05):
    """results: {h: (counts, drone_only, ugv_only, n_tgt[, typ, fail])}.

    Accepts both the old four-tuple and the six-tuple with typing; the latter also gives the L2 shares.
    Returns a dict of shares per height plus the verdict.
    """
    rows = {}
    for h in heights:
        r = results[h]
        counts, drone_only, ugv_only, n = r[0], r[1], r[2], r[3]
        typ = r[4] if len(r) > 4 else None
        fail = r[5] if len(r) > 5 else None
        tot = counts[0] + counts[1] + counts[2]
        row = {
            'n_tgt_frames': n,
            'L0': counts[0], 'L1': counts[1], 'L2': counts[2],
            'frac_L0': round(counts[0] / max(1, tot), 4),
            'frac_L1': round(counts[1] / max(1, tot), 4),
            'frac_L2': round(counts[2] / max(1, tot), 4),
            'drone_only': drone_only,
            'ugv_only': ugv_only,
            'frac_drone_only': round(drone_only / max(1, tot), 4),
            'frac_ugv_only': round(ugv_only / max(1, tot), 4),
        }
        if typ is not None:
            l2 = counts[2]
            row.update({
                'typ_occ': typ['occ'], 'typ_cov': typ['cov'], 'typ_mix': typ['mix'],
                'frac_occ_of_L2': round(typ['occ'] / max(1, l2), 4),
                'frac_cov_of_L2': round(typ['cov'] / max(1, l2), 4),
                'frac_mix_of_L2': round(typ['mix'] / max(1, l2), 4),
            })
        if fail is not None:
            row.update({
                'ugv_occ_fail': fail['ugv_occ'], 'ugv_fov_fail': fail['ugv_fov'],
                'uav_occ_fail': fail['uav_occ'], 'uav_fov_fail': fail['uav_fov'],
            })
        rows[h] = row
    # verdict: compare drone_only L1 at the lowest (0.3) and the highest typical (5.0) level
    lo, hi = heights[0], 5.0
    if lo in rows and hi in rows:
        d_lo = rows[lo]['frac_drone_only']
        d_hi = rows[hi]['frac_drone_only']
        delta = round(d_hi - d_lo, 4)
        # monotonicity: the drone_only share must show no marked reversal as height increases
        seq = [rows[hh]['frac_drone_only'] for hh in heights]
        monotonic = all(seq[i] <= seq[i + 1] + 1e-9 for i in range(len(seq) - 1))
        passed = (delta >= gate_delta) and monotonic
        verdict = {
            'compared': f"{lo}m vs {hi}m",
            'drone_only_lo': d_lo, 'drone_only_hi': d_hi,
            'delta_drone_only': delta,
            'monotonic_non_decreasing': monotonic,
            'gate_delta': gate_delta,
            'PASS': passed,
            'interpretation': (
                "drone_only L1 rises markedly with target height and never reverses, so the target height"
                "layer really does change the air-ground visibility asymmetry; batch runs are justified."
                if passed else
                "drone_only L1 is flat or reverses, so the L1 coverage gain does not hold and the claim"
                "must move to the coverage band / perception-frustum orchestration. "),
        }
    else:
        verdict = {'PASS': None, 'note': 'No 0.3 m and 5.0 m levels at once; automatic verdict skipped.'}
    return rows, verdict


def _print(rows, verdict, heights, show_typology=True):
    print('\n=== risk gate: target height -> L0/L1/L2 coverage ladder (pure geometry, CPU) ===')
    hdr = '%-7s %9s %9s %9s %10s %10s %10s %10s %10s'
    print(hdr % ('height(m)', 'L0%', 'L1%', 'L2%',
                 'droneOnly%', 'ugvOnly%', 'nL1', 'nDrone', 'nUGV'))
    for h in heights:
        r = rows[h]
        print('%-7.1f %8.1f%% %8.1f%% %8.1f%% %9.1f%% %9.1f%% %9d %9d %9d'
              % (h, r['frac_L0'] * 100, r['frac_L1'] * 100, r['frac_L2'] * 100,
                 r['frac_drone_only'] * 100, r['frac_ugv_only'] * 100,
                 r['L1'], r['drone_only'], r['ugv_only']))
    print('L1% = share seen by exactly one aircraft (the collaboration zone); droneOnly% = of those, UAV sees / UGV blocked')
    print('ugvOnly% = UGV sees / UAV blocked (ground side filling the aerial gap). Watch whether droneOnly% rises.')

    has_typ = any('typ_cov' in rows[h] for h in heights)
    if show_typology and has_typ:
        print('\n--- L2 cause typing (share of all L2 at that height) ---')
        print(hdr % ('height(m)', 'occ%', 'cov%', 'mix%', 'nL2', 'nOcc', 'nCov', 'nMix', 'cov share'))
        for h in heights:
            r = rows[h]
            l2 = r['L2']
            print('%-7.1f %8.1f%% %8.1f%% %8.1f%% %9d %9d %9d %9d %8.1f%%'
                  % (h, r['frac_occ_of_L2'] * 100, r['frac_cov_of_L2'] * 100,
                     r['frac_mix_of_L2'] * 100, l2, r['typ_occ'], r['typ_cov'],
                     r['typ_mix'], r['frac_cov_of_L2'] * 100))
        print('occ = both blocked (solvable by going around, already covered); cov = both out of frustum (going')
        print('around is useless, raising the UAV is the only cure); mix = one blocked, one out. A high cov')

    if verdict.get('PASS') is not None:
        print('\n=== verdict ===')
        print('  comparing %s: drone_only L1 = %.1f%% -> %.1f%% (delta=%.1f points)'
              % (verdict['compared'], verdict['drone_only_lo'] * 100,
                 verdict['drone_only_hi'] * 100, verdict['delta_drone_only'] * 100))
        print('  non-decreasing: %s   gate threshold delta>=%.0f%%: %s'
              % (verdict['monotonic_non_decreasing'], verdict['gate_delta'] * 100,
                 'met' if verdict['delta_drone_only'] >= verdict['gate_delta'] else 'not met'))
        print('  >>> gate %s' % ('PASS' if verdict['PASS'] else 'FAIL'))
        print('  reading: ' + verdict['interpretation'])


# --------------------------------------------------------------------------- #
# main flow
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--heights', type=float, nargs='+',
                    default=[0.3, 2.0, 5.0, 10.0],
                    help='target heights to scan (m). The first level is usually ground; include 5.0 for the aerial comparison.')
    ap.add_argument('--scenes', type=int, default=60)
    ap.add_argument('--frames', type=int, default=40)
    ap.add_argument('--dt', type=float, default=0.25)
    ap.add_argument('--max-objs', type=int, default=3)
    ap.add_argument('--motive', default='mix',
                    choices=['mix', 'linear', 'waypoint', 'cv_noise', 'evasive', 'static'])
    ap.add_argument('--seeds', type=int, default=3, help='number of random seeds (averaged to suppress variance)')
    ap.add_argument('--base-seed', type=int, default=20260917)
    ap.add_argument('--density', default='medium', choices=['sparse', 'medium', 'dense'])
    ap.add_argument('--occ-types', default='wall,trunk,canopy',
                    help='subset of occluder types: wall/trunk/canopy/furniture/person')
    ap.add_argument('--uav-h', type=float, default=6.5, help='UAV hover height (m)')
    ap.add_argument('--uav-pitch', type=float, default=55.0, help='UAV pitch angle (deg)')
    ap.add_argument('--uav-side', type=float, default=60.0,
                    help='UAV station azimuth (deg) from UGV->target. 0 = frusta least overlapping, 180 = closest to collinear')
    ap.add_argument('--follow-lag', type=float, default=0.35)
    ap.add_argument('--img', type=int, default=64, help='camera resolution (frustum test only, nothing rendered)')
    ap.add_argument('--jitter', type=float, default=0.3,
                    help='target height jitter (m), a fixed offset per target, mimicking a real height distribution')
    ap.add_argument('--no-occ', action='store_true',
                    help='causal control: drop all occluders (everything else unchanged) to show coverage L2 is independent of them')
    ap.add_argument('--no-typology', action='store_true',
                    help='do not print the L2 typing table (typing is still computed, only the output changes)')
    ap.add_argument('--gate-delta', type=float, default=0.05,
                    help='gate threshold: drone_only L1(5m) minus drone_only L1(0.3m) >= this and non-decreasing => pass')
    ap.add_argument('--gen-data-dir', default=DEFAULT_GEN)
    ap.add_argument('--occ-nodes-dir', default=DEFAULT_OCC)
    ap.add_argument('--out', default=None, help='path of the result JSON')
    ap.add_argument('--log', default=None, help='UTF-8 log file (also printed to the screen)')
    a = ap.parse_args()

    _setup_log(a.log)
    occ, gd = _load_modules(a.gen_data_dir, a.occ_nodes_dir)
    occ_types = [t.strip() for t in a.occ_types.split(',') if t.strip() in gd.OCC_TYPES]
    if not occ_types:
        occ_types = ['wall', 'trunk', 'canopy']
    W = H = a.img
    heights = sorted(set(a.heights))

    # per-height counts accumulated across seeds (counts add up; shares are computed at the end)
    def _zero():
        return ({0: 0, 1: 0, 2: 0}, 0, 0, 0,
                {'occ': 0, 'cov': 0, 'mix': 0},
                {'ugv_occ': 0, 'ugv_fov': 0, 'uav_occ': 0, 'uav_fov': 0})

    acc = {h: _zero() for h in heights}

    print('risk gate start: heights=%s scenes=%d frames=%d seeds=%d density=%s%s'
          % (heights, a.scenes, a.frames, a.seeds, a.density,
             '  [no-occ control, no occluders]' if a.no_occ else ''))
    for si in range(a.seeds):
        seed = a.base_seed + si
        for h in heights:
            # within one seed every height shares the same rng, so the scene is fixed and only target z changes
            rng = np.random.default_rng(seed)
            c, d, u, t, f, n = run_height_typology(
                occ, gd, h, rng, a.scenes, a.frames, a.dt, a.max_objs, a.motive,
                a.uav_h, a.uav_pitch, a.uav_side, a.follow_lag, occ_types, a.density,
                W, H, a.jitter, no_occ=a.no_occ)
            prev = acc[h]
            acc[h] = (
                {0: prev[0][0] + c[0], 1: prev[0][1] + c[1], 2: prev[0][2] + c[2]},
                prev[1] + d, prev[2] + u, prev[3] + n,
                {k: prev[4][k] + t[k] for k in t},
                {k: prev[5][k] + f[k] for k in f})
            print('  seed %d  h=%.1fm -> L0/L1/L2=%d/%d/%d  drone_only=%d ugv_only=%d  '
                  'L2 typing occ/cov/mix=%d/%d/%d'
                  % (si, h, c[0], c[1], c[2], d, u, t['occ'], t['cov'], t['mix']))

    packed = {h: acc[h] for h in heights}
    rows, verdict = aggregate(packed, heights, gate_delta=a.gate_delta)
    _print(rows, verdict, heights, show_typology=not a.no_typology)

    if a.out:
        out = {'heights': heights, 'no_occ': a.no_occ,
               'params': vars(a), 'rows': rows, 'verdict': verdict}
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print('\nresult written ->', a.out)


if __name__ == '__main__':
    main()
