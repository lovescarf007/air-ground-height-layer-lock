#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R1+R2 可行性门 —— **几何级（本机）与图像级（4090/CarlaAir）共用的唯一真相源**。

设计目的
--------
R3 图像级升级最容易出的错是：几何版与图像版各自实现一套可行性判定，
导致「覆盖虚高 Δ」在两层不可比。本模块把 R1（设备运动学包络）+ R2（占位/间隙）
抽成纯 numpy、零外部依赖的可判定函数，被两层的 harness 同时 import，
保证 **同一份门代码**，因此 Δ 的跨层差异只可能来自「渲染层级」，不会来自门。

三层共用同一套语义：
  R1 设备运动学包络  —— UAV 站位高度须落在 [uav_h_min, uav_h_max]；
                        UGV 受地面锁定 (z≈0)。
  R2 占位/间隙       —— UAV 站位轨迹全程与占位体保持 ≥ clearance；
                        天花板 ceiling 为**硬上限**（不是间隙问题，飞不过去）。

用法
----
    from feasibility_gate import GateParams, judge, box_dist
    gp = GateParams(ceiling=8.0, clearance=0.6, uav_h_min=1.0, uav_h_max=40.0)
    res = judge(uav_h=7.5, uav_traj=traj, boxes=boxes, gp=gp)   # -> dict

自测（本机即可跑，纯 numpy）：
    python feasibility_gate.py --self-test
"""

from __future__ import annotations

import numpy as np

__all__ = ['GateParams', 'judge', 'box_dist', 'box_center_size', 'SELFTEST_CASES']


# --------------------------------------------------------------------------- #
# 参数
# --------------------------------------------------------------------------- #
class GateParams(object):
    """可行性门参数。几何级与图像级必须由同一份 JSON/构造参数实例化。"""

    def __init__(self, ceiling=8.0, clearance=0.6,
                 uav_h_min=1.0, uav_h_max=40.0,
                 ugv_z=0.0, ugv_z_tol=0.35, apply=True):
        self.ceiling = float(ceiling)      # 天花板硬上限（m）；<=0 表示开放空域
        self.clearance = float(clearance)  # R2 与占位体最小间隙（m）
        self.uav_h_min = float(uav_h_min)  # R1 飞行包络下限（m）
        self.uav_h_max = float(uav_h_max)  # R1 飞行包络上限（m）
        self.ugv_z = float(ugv_z)          # UGV 地面锁定高度
        self.ugv_z_tol = float(ugv_z_tol)  # UGV 地面锁定容差
        self.apply = bool(apply)           # False = sanity（关掉门，Route B 应 == Route A）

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
# 几何原语（与本轮 s_device_feasible.py 逐等价）
# --------------------------------------------------------------------------- #
def box_center_size(b):
    """兼容 occ.Box（bmin,bmax）与 dict（center,size）两种表示。"""
    if isinstance(b, dict):
        return np.asarray(b['center'], float), np.asarray(b['size'], float)
    bmin = np.asarray(b.bmin, float)
    bmax = np.asarray(b.bmax, float)
    return (bmin + bmax) / 2.0, bmax - bmin


def box_dist(center, size, p):
    """点 p 到轴对齐盒的最近距离（盒内为 0）。"""
    c = np.asarray(center, float)
    half = np.asarray(size, float) / 2.0
    d = np.abs(np.asarray(p, float) - c) - half
    outside = np.maximum(d, 0.0)
    return float(np.linalg.norm(outside))


def min_clearance(uav_traj, boxes):
    """UAV 站位轨迹全程到所有占位体的最小距离，以及是否达标所需的信息。"""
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
# 判定
# --------------------------------------------------------------------------- #
def envelope_ok(uav_h, gp):
    """R1：设备运动学包络（UAV 飞行高度区间）。"""
    return bool((uav_h >= gp.uav_h_min) and (uav_h <= gp.uav_h_max))


def clearance_ok(uav_traj, boxes, gp):
    """R2：占位/间隙（含天花板硬上限）。

    返回 (bool, reason, info)，info 为 dict，含两个**彼此独立、符号明确**的量：

      ceiling_residual   float|None
          天花板剩余高度 = ceiling − uav_h。**<=0 表示站位超高（飞不过去）**；
          gp.ceiling<=0（开放空域）时为 None。负值只来自这一支。
      obstacle_clearance float
          轨迹到最近占位体的最小距离（盒内为 0 = 实际碰撞）。**恒 >= 0**，
          永不为负——"负距离 = 穿透占位体"的归因是错的，负值必来自天花板支。
      min_dist           float  （向后兼容）
          超高时 = ceiling_residual；否则 = obstacle_clearance。

    旧版把二者混在单个带符号 min_dist 里，导致 §5.4 把 −22 m 误读成
    "UAV 落在占位体 AABB 内部"。这里显式拆开，便于论文分别披露。
    """
    uav_h = float(np.asarray(uav_traj, float)[..., 2].mean())
    ceiling_residual = None
    if gp.ceiling and gp.ceiling > 0:
        ceiling_residual = float(gp.ceiling - uav_h)
    # 天花板硬上限（室内顶棚/林下/受限空域：飞不过去）—— 独立判据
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
    """完整判定。返回 dict（含逐项原因），便于跨层审计。

    返回字段：
      feasible           bool   最终是否可行
      r1_env             bool   R1 包络是否通过
      r2_ok              bool   R2 间隙是否通过
      reason             str    不可行的主因（ok / envelope / ceiling_hard_cap / clearance…）
      min_dist           float  向后兼容：超高时为天花板剩余，否则为占位体间隙
      ceiling_residual   float|None  天花板剩余高度（<=0 表示超高）
      obstacle_clearance float|None  到占位体的最小距离（盒内 0 = 碰撞，恒 >=0）
    """
    boxes = list(boxes or [])
    traj = np.atleast_2d(np.asarray(uav_traj, float))

    if not gp.apply:                       # sanity：关掉门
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
# 自测：本机 CPU 即可验证（不依赖 risk_gate / CarlaAir / ROS2）
# --------------------------------------------------------------------------- #
SELFTEST_CASES = [
    # (name, uav_h, boxes, expect_feasible, expect_reason)
    ('开放空域·低空·无阻挡', 5.0, [], True, 'ok'),
    ('开放空域·低于飞行包络下限', 0.5, [], False, 'envelope'),
    ('天花板8m·飞到9m(硬上限)', 9.0,
     [{'center': [0, 0, 8.0], 'size': [40, 40, 0.5], 'kind': 'ceiling'}],
     False, 'ceiling_hard_cap'),
    ('天花板8m·飞到6m(通过)', 6.0,
     [{'center': [0, 0, 8.0], 'size': [40, 40, 0.5], 'kind': 'ceiling'}],
     True, 'ok'),
    ('树冠3.45m·贴太近(clearance 0.6)', 3.0,
     [{'center': [0, 0, 3.45], 'size': [6, 6, 0.3], 'kind': 'canopy'}],
     False, 'clearance'),
]


def _self_test(gp=None, verbose=True):
    gp = gp or GateParams()
    n_bad = 0
    rows = []
    for name, h, boxes, exp_f, exp_r in SELFTEST_CASES:
        # 构造一条静止站位轨迹（与 s_device_feasible 的 uav 同形 (N,3)）
        traj = np.tile(np.array([0.0, 0.0, float(h)]), (4, 1))
        r = judge(h, traj, boxes, gp)
        ok = (r['feasible'] == exp_f)
        # 原因允许前缀匹配（clearance<0.6@canopy 以 'clearance' 开头）
        if exp_r != 'ok':
            ok = ok and str(r['reason']).startswith(exp_r.split('@')[0])
        else:
            ok = ok and r['reason'] == 'ok'
        if not ok:
            n_bad += 1
        rows.append((name, exp_f, r['feasible'], r['reason'], 'PASS' if ok else 'FAIL'))
    if verbose:
        print('=== feasibility_gate 自测（纯 numpy，本机） ===')
        print('门参数：%s' % gp)
        print('%-34s %8s %8s %-24s %s' % ('用例', '期望', '实际', '原因', '判定'))
        for name, exp_f, got_f, why, st in rows:
            print('%-34s %8s %8s %-24s %s'
                  % (name, str(exp_f), str(got_f), str(why), st))
        print('结果：%d/%d PASS' % (len(rows) - n_bad, len(rows)))
    return n_bad == 0, rows


def main():
    import argparse
    ap = argparse.ArgumentParser(description='R1+R2 可行性门（跨层共用真相源）')
    ap.add_argument('--self-test', action='store_true', help='运行本机自测')
    ap.add_argument('--ceiling', type=float, default=8.0)
    ap.add_argument('--clearance', type=float, default=0.6)
    a = ap.parse_args()
    gp = GateParams(ceiling=a.ceiling, clearance=a.clearance)
    ok, _rows = _self_test(gp)
    if not ok:
        print('\n可行性门自测未通过 —— 禁止用它跑任何一层实验。')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()
