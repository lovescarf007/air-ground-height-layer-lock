#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R1+R2 feasibility gate -- **the single source of truth shared by the geometric (local) and image (4090/CarlaAir) layers**.

Design purpose
--------
The mistake an image-level upgrade invites (R3) is implementing the feasibility test twice: once for the
geometric version and once for the image, so an inflated coverage delta is incomparable across the two. This
module reduces R1 (device kinematic envelope) + R2 (footprint / clearance) to a pure-numpy, dependency-free
decision function imported by both harnesses, so only the rendering layer can explain a cross-layer delta.

All three layers share one semantics:
  R1 device kinematic envelope -- the UAV station height must lie in [uav_h_min, uav_h_max];
                        the UGV is ground-locked (z about 0).
  R2 footprint / clearance -- the UAV station track keeps clearance >= clearance from every footprint;
                        the ceiling is a **hard cap** (not a clearance problem: it cannot fly through).

Usage
----
    from feasibility_gate import GateParams, judge, box_dist
    gp = GateParams(ceiling=8.0, clearance=0.6, uav_h_min=1.0, uav_h_max=40.0)
    res = judge(uav_h=7.5, uav_traj=traj, boxes=boxes, gp=gp)   # -> dict

Self-test (runs on this machine, pure numpy):
    python feasibility_gate.py --self-test
"""

from __future__ import annotations

import numpy as np

__all__ = ['GateParams', 'judge', 'box_dist', 'box_center_size', 'SELFTEST_CASES']


# --------------------------------------------------------------------------- #
# parameters
# --------------------------------------------------------------------------- #
class GateParams(object):
    """Feasibility-gate parameters. Geometry and imaging must instantiate from the same JSON or arguments."""

    def __init__(self, ceiling=8.0, clearance=0.6,
                 uav_h_min=1.0, uav_h_max=40.0,
                 ugv_z=0.0, ugv_z_tol=0.35, apply=True):
        self.ceiling = float(ceiling)      # ceiling hard cap (m); <=0 means open airspace
        self.clearance = float(clearance)  # R2 minimum clearance from a footprint (m)
        self.uav_h_min = float(uav_h_min)  # R1 flight envelope lower bound (m)
        self.uav_h_max = float(uav_h_max)  # R1 flight envelope upper bound (m)
        self.ugv_z = float(ugv_z)          # UGV ground-locked height
        self.ugv_z_tol = float(ugv_z_tol)  # UGV ground-lock tolerance
        self.apply = bool(apply)           # False = sanity mode (gate off; Route B must then equal Route A)

    def to_dict(self):
        return dict(ceiling=self.ceiling, clearance=self.clearance,
                    uav_h_min=self.uav_h_min, uav_h_max=self.uav_h_max,
                    ugv_z=self.ugv_z, ugv_z_tol=self.ugv_z_tol,
                    apply=self.apply)

    @staticmethod
    def from_dict(d):
        return GateParams(**{k: v for k, v in d.items()
                             if k in ('ceiling', 'clearance', 'uav_h_min',
                                      'uav_h_max', 'ugv_z', 'ugv_z_tol', 'apply')})

    def __repr__(self):
        return ('GateParams(ceiling=%g, clearance=%g, envelope=[%g,%g])'
                % (self.ceiling, self.clearance, self.uav_h_min, self.uav_h_max))


# --------------------------------------------------------------------------- #
# geometric primitives (equivalent to this round's s_device_feasible.py)
# --------------------------------------------------------------------------- #
def box_center_size(b):
    """Accept both the occ.Box (bmin,bmax) and dict (center,size) representations."""
    if isinstance(b, dict):
        return np.asarray(b['center'], float), np.asarray(b['size'], float)
    bmin = np.asarray(b.bmin, float)
    bmax = np.asarray(b.bmax, float)
    return (bmin + bmax) / 2.0, bmax - bmin


def box_dist(center, size, p):
    """Nearest distance from point p to an axis-aligned box (0 inside the box)."""
    c = np.asarray(center, float)
    half = np.asarray(size, float) / 2.0
    d = np.abs(np.asarray(p, float) - c) - half
    outside = np.maximum(d, 0.0)
    return float(np.linalg.norm(outside))


def min_clearance(uav_traj, boxes):
    """Minimum distance from the whole UAV station track to every footprint, plus what is needed to judge it."""
    traj = np.atleast_2d(np.asarray(uav_traj, float))
    if len(boxes) == 0:
        return float('inf'), None
    worst = float('inf')
    worst_b = None
    for k in range(traj.shape[0]):
        for b in boxes:
            c, s = box_center_size(b)
            d = box_dist(c, s, traj[k])
            if d < worst:
                worst, worst_b = d, b
    return worst, worst_b


# --------------------------------------------------------------------------- #
# decision
# --------------------------------------------------------------------------- #
def envelope_ok(uav_h, gp):
    """R1: device kinematic envelope (the UAV flight-height interval)."""
    return bool((uav_h >= gp.uav_h_min) and (uav_h <= gp.uav_h_max))


def clearance_ok(uav_traj, boxes, gp):
    """R2: footprint / clearance (including the ceiling hard cap).

    Returns (bool, reason, info); info is a dict holding two **independent, well-signed** quantities:

      ceiling_residual   float|None
          ceiling_residual  float  ceiling - uav_h. **<=0 means the station is too high (cannot fly through)**;
          None when gp.ceiling<=0 (open airspace). Only this branch gives a negative value.
      obstacle_clearance float
          obstacle_clearance float  minimum distance from the track to the nearest footprint (0 inside a box =
          an actual collision). **Always >= 0**: a negative distance never means penetration.
      min_dist          float  (backward compatible)
          equals ceiling_residual when too high, otherwise obstacle_clearance.

    The old version mixed the two into one signed min_dist, which made §5.4 read -22 m as "the UAV sits
    inside a footprint AABB". They are split apart here so the paper can disclose them separately.
    """
    uav_h = float(np.asarray(uav_traj, float)[..., 2].mean())
    ceiling_residual = None
    if gp.ceiling and gp.ceiling > 0:
        ceiling_residual = float(gp.ceiling - uav_h)
    # ceiling hard cap (interior ceiling / under canopy / constrained airspace: it cannot fly through) -- a separate criterion
    if ceiling_residual is not None and ceiling_residual < 0:
        info = dict(ceiling_residual=ceiling_residual,
                    obstacle_clearance=0.0, min_dist=ceiling_residual)
        return False, 'ceiling_hard_cap', info
    dmin, wb = min_clearance(uav_traj, boxes)
    obstacle_clearance = float(dmin)
    over = obstacle_clearance < gp.clearance
    kind = wb.get('kind', 'obstacle') if isinstance(wb, dict) else 'obstacle'
    reason = 'ok' if not over else 'clearance<%g@%s' % (gp.clearance, kind)
    info = dict(ceiling_residual=ceiling_residual,
                obstacle_clearance=obstacle_clearance,
                min_dist=obstacle_clearance)
    return (not over), reason, info


def judge(uav_h, uav_traj, boxes, gp):
    """Full decision. Returns a dict (with a per-item reason) for cross-layer auditing.

    Returned fields:
      feasible           bool   whether the configuration is ultimately feasible
      r1_env             bool   whether the R1 envelope passed
      r2_ok              bool   whether the R2 clearance passed
      reason             str    main cause of infeasibility (ok / envelope / ceiling_hard_cap / clearance)
      min_dist           float  backward compatible: ceiling residual when too high, else footprint clearance
      ceiling_residual   float|None  ceiling residual (<=0 means too high)
      obstacle_clearance float|None  minimum distance to a footprint (0 inside = collision, always >=0)
    """
    boxes = list(boxes or [])
    traj = np.atleast_2d(np.asarray(uav_traj, float))

    if not gp.apply:                       # sanity: gate off
        dmin, _ = min_clearance(traj, boxes)
        return dict(feasible=True, r1_env=True, r2_ok=True,
                    reason='gate_disabled', min_dist=dmin,
                    ceiling_residual=None, obstacle_clearance=float(dmin))

    r1 = envelope_ok(uav_h, gp)
    if not r1:
        return dict(feasible=False, r1_env=False, r2_ok=True,
                    reason='envelope', min_dist=None,
                    ceiling_residual=None, obstacle_clearance=None)
    r2, why, info = clearance_ok(traj, boxes, gp)
    return dict(feasible=bool(r2), r1_env=True, r2_ok=bool(r2),
                reason=why, min_dist=info['min_dist'],
                ceiling_residual=info['ceiling_residual'],
                obstacle_clearance=info['obstacle_clearance'])


# --------------------------------------------------------------------------- #
# self-test: verifiable on this machine's CPU (no risk_gate / CarlaAir / ROS2 needed)
# --------------------------------------------------------------------------- #
SELFTEST_CASES = [
    # (name, uav_h, boxes, expect_feasible, expect_reason)
    ('open airspace, low, unobstructed', 5.0, [], True, 'ok'),
    ('open airspace, below the envelope floor', 0.5, [], False, 'envelope'),
    ('ceiling 8 m, flying at 9 m (hard cap)', 9.0,
     [{'center': [0, 0, 8.0], 'size': [40, 40, 0.5], 'kind': 'ceiling'}],
     False, 'ceiling_hard_cap'),
    ('ceiling 8 m, flying at 6 m (passes)', 6.0,
     [{'center': [0, 0, 8.0], 'size': [40, 40, 0.5], 'kind': 'ceiling'}],
     True, 'ok'),
    ('canopy at 3.45 m, too close (clearance 0.6)', 3.0,
     [{'center': [0, 0, 3.45], 'size': [6, 6, 0.3], 'kind': 'canopy'}],
     False, 'clearance'),
]


def _self_test(gp=None, verbose=True):
    gp = gp or GateParams()
    n_bad = 0
    rows = []
    for name, h, boxes, exp_f, exp_r in SELFTEST_CASES:
        # build a static station track (same (N,3) shape as s_device_feasible's uav)
        traj = np.tile(np.array([0.0, 0.0, float(h)]), (4, 1))
        r = judge(h, traj, boxes, gp)
        ok = (r['feasible'] == exp_f)
        # the reason allows prefix matching (clearance<0.6@canopy starts with 'clearance')
        if exp_r != 'ok':
            ok = ok and str(r['reason']).startswith(exp_r.split('@')[0])
        else:
            ok = ok and r['reason'] == 'ok'
        if not ok:
            n_bad += 1
        rows.append((name, exp_f, r['feasible'], r['reason'], 'PASS' if ok else 'FAIL'))
    if verbose:
        print('=== feasibility_gate self-test (pure numpy, this machine) ===')
        print('gate params: %s' % gp)
        print('%-34s %8s %8s %-24s %s' % ('case', 'expected', 'actual', 'reason', 'verdict'))
        for name, exp_f, got_f, why, st in rows:
            print('%-34s %8s %8s %-24s %s'
                  % (name, str(exp_f), str(got_f), str(why), st))
        print('result: %d/%d PASS' % (len(rows) - n_bad, len(rows)))
    return n_bad == 0, rows


def main():
    import argparse
    ap = argparse.ArgumentParser(description='R1+R2 feasibility gate (source of truth shared across layers)')
    ap.add_argument('--self-test', action='store_true', help='run the local self-test')
    ap.add_argument('--ceiling', type=float, default=8.0)
    ap.add_argument('--clearance', type=float, default=0.6)
    a = ap.parse_args()
    gp = GateParams(ceiling=a.ceiling, clearance=a.clearance)
    ok, _rows = _self_test(gp)
    if not ok:
        print('\nfeasibility_gate self-test FAILED -- do not run any layer with it.')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()
