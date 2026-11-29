#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿①「结构裂缝」· 本机 L1 证据抽取（直接吃真实 N=40 envelope）。

证据字段（严格对应 envelope 自身结构，已逐字段核对，避免误读）：

  ⚠⚠ 2026-09-21 口径勘误（已核到 gen_data._occ_level 源码，勿再回退）⚠⚠
  _occ_level(vis_uav, vis_ugv)：两机都见=L0，恰一机见=L1，两机都不见=L2。
  s_multiscene.eval_L1 返回 (counts[0]+counts[1])/n_tgt = **并集覆盖率 U**。
  所以以下四个量都是**同一个并集量 U** 的统计，**不是** UAV / UGV 两个平台：

    C_A      = max over h_u           → 不限高，规划器挑最优站位
    C_B      = max over FEASIBLE h_u  → 限高门后的最优可行站位   ★主指标
    C_bar_A  = mean over h_u          → 不挑站位、全高度平均
    C_bar_B  = mean over FEASIBLE h_u

  因此 **L2(双盲) ≡ 1 − U**，是精确恒等式，不需要任何独立性假设：
    L2_best_open    = 1 − C_A        开放空域、最优站位
    L2_bestFeasible = 1 − C_B        限高门后最优可行站位  ★
    L2_bar          = 1 − C_bar_A
    L2_barFeasible  = 1 − C_bar_B

  已废止：L2 := (1−C_bar_A)(1−C_bar_B)。它把"同一并集量的两个约束版本"
  当成"两个平台"，既不是双盲也不对应任何可解释的量；连带的 Fréchet/独立性
  下界（q_min=0.5641）同样作废 —— 精确值不需要假设。
  ⚠ 精确口径与成因分型见 s_structcrack_exact.py / s_structcrack_joint.py。

  adv_bar=C_bar_A-C_bar_B : 不再是"UAV 对 UGV 的优势"，而是
                            **限高约束造成的并集覆盖损失**（mean 口径）
  cross_layer_paired : **L1 减 L25**（跨渲染层差，≈0 才是 R10 不变判据的真正量化证据）
                       ⚠ 注意：L1 内的 delta_bar_stats 是 C_A_bar-C_B_bar（两约束版本差），
                         不是跨层差，上一版误用它导致不变性被错判，已更正。
  feasible_hu_frac   : 该 (ceiling,z_t) 下可行 UAV 站位占比（限高硬边界的一刀切度量）
"""
from __future__ import annotations
import json, os, csv, sys
import numpy as np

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
sys.path.insert(0, HERE)                       # import feasibility_gate
from feasibility_gate import GateParams, judge  # 限高硬边界 truth source

def _find_env():
    cands = [_D("multiscene_envelope.json"),
             os.path.join(HERE, "..", "02_本机新验证结果", "multiscene_envelope.json"),
             os.path.join(HERE, "..", "..", "migrate_to_4090_round4",
                          "02_本机新验证结果", "multiscene_envelope.json")]
    for p in cands:
        if os.path.isfile(p):
            return p
    return cands[0]
ENV = _find_env()
OUT = _D("structcrack")
os.makedirs(OUT, exist_ok=True)

BETA_LO, BETA_HI = 0.50, 0.75
UAV_H_MIN = 1.0


def load_grid():
    d = json.load(open(ENV, encoding="utf-8"))
    meta = d["meta"]
    heights = list(meta["heights"])
    R = d["results"]
    cfgs = {}
    for k, v in R.items():
        parts = k.split("_")
        c = float(parts[0].replace("ceil", ""))
        dens = parts[1]
        cfgs.setdefault(c, {})[dens] = v
    ceilings = sorted(cfgs.keys())
    densities = sorted({dd for c in cfgs for dd in cfgs[c]})
    rows = []
    for c in ceilings:
        for dens in densities:
            if dens not in cfgs[c]:
                continue
            by_z = cfgs[c][dens]["by_z"]
            for zk, e in by_z.items():
                z = float(zk)
                L1 = e["L1"]
                rows.append(dict(
                    ceiling=c, density=dens, z=z,
                    C_bar_A=L1["C_bar_A_stats"]["mean"],
                    C_bar_B=L1["C_bar_B_stats"]["mean"],
                    adv_bar=L1["delta_bar_stats"]["mean"],          # C_A_bar - C_B_bar
                    # ⚠ 精确口径 L2 ≡ 1 − U；不是 (1-C_A)(1-C_B)
                    L2_bar=(1.0 - L1["C_bar_A_stats"]["mean"]),
                    L2_bar_feas=(1.0 - L1["C_bar_B_stats"]["mean"]),
                    L2_best=(1.0 - L1["C_A_stats"]["mean"]),
                    L2_best_feas=(1.0 - L1["C_B_stats"]["mean"]),
                    cross_layer=e["cross_layer_paired"]["stats"]["mean"],   # L1-L25（真）
                    cross_layer_max=max(np.abs(e["cross_layer_paired"]["diff_L1_minus_L25"])),
                    sign_agree=e["cross_layer_paired"].get("sign_agree", None),
                    feasible_hu_frac=L1["feasible_hu_frac"],
                    n=L1["C_bar_A_stats"]["n"]))
    return dict(heights=heights, ceilings=ceilings, densities=densities,
                rows=rows, n_scenes=meta["scenes"], seed_base=meta.get("seed_base"))


def L2_vs_zt(grid):
    """C1/R3：双盲 L2 随 z_t（medium, open ceiling=0）。

    ⚠ 精确口径：L2 ≡ 1 − U（U = UAV∪UGV 并集覆盖率），恒等式、无独立性假设。
    已废止 (1−C_bar_A)(1−C_bar_B)：那是把"同一并集量的两个约束版本"误当两平台。

    四档（同一并集量 U 的不同统计口径）：
      L2_bar       = 1 − C_bar_A  全高度平均（不挑站位）
      L2_bar_feas  = 1 − C_bar_B  限高门后可行高度平均
      L2_best      = 1 − C_A      最优站位
      L2_best_feas = 1 − C_B      限高门后最优可行站位 ★
    """
    out = []
    for z in grid["heights"]:
        sel = [r for r in grid["rows"]
               if r["density"] == "medium" and r["z"] == z and r["ceiling"] == 0.0]
        if not sel:
            continue
        r = sel[0]
        out.append(dict(z=z, C_bar_A=r["C_bar_A"], C_bar_B=r["C_bar_B"],
                        L2=r["L2_bar"], L2_bar=r["L2_bar"],
                        L2_bar_feas=r["L2_bar_feas"],
                        L2_best=r["L2_best"], L2_best_feas=r["L2_best_feas"],
                        adv_bar=r["adv_bar"]))
    return out


def invariance(grid):
    """R10：cross_layer_paired（L1-L25）跨层不变性（全网格）。"""
    arr = np.array([r["cross_layer"] for r in grid["rows"]], float)
    return dict(mean=float(arr.mean()), std=float(arr.std()),
                max_abs=float(np.abs(arr).max()),
                n=int(arr.size),
                frac_within_1pct=float(np.mean(np.abs(arr) < 0.01)))


def critical_ceiling_curve(grid, zt):
    """C3/R10 机制(i)：限高一刀切。取 medium，返回该 z_t 下 C_bar_A、feasible_frac
    随 ceiling 的曲线——展示 ceiling 跌破 h_u*=z_t/β 时覆盖跳变。"""
    series = sorted([r for r in grid["rows"]
                     if r["density"] == "medium" and r["z"] == zt],
                    key=lambda r: r["ceiling"])
    return [dict(ceiling=r["ceiling"], C_bar_A=r["C_bar_A"],
                 delta_uav=1.0 - r["C_bar_A"],
                 feasible_hu_frac=r["feasible_hu_frac"]) for r in series]


def beta_closed_form_check():
    """C3：feasibility_gate 限高硬边界复核 h_u*=z_t/β。
    z_t=10，β 网格：限高卡在 h_u* 时，UAV 站 h_u* 通过、站 h_u*+0.5 被天花板裁。"""
    res = []
    for beta in np.linspace(BETA_LO, BETA_HI, 11):
        beta = float(beta)
        zt = 10.0
        h_u_star = zt / beta
        gp = GateParams(ceiling=h_u_star, clearance=0.6,
                        uav_h_min=UAV_H_MIN, uav_h_max=40.0)
        traj_ok = np.tile([0.0, 0.0, h_u_star], (4, 1))
        traj_over = np.tile([0.0, 0.0, h_u_star + 0.5], (4, 1))
        r_ok = judge(h_u_star, traj_ok, [], gp)
        r_over = judge(h_u_star + 0.5, traj_over, [], gp)
        res.append(dict(beta=round(beta, 3), h_u_star=round(h_u_star, 3),
                        at_cap_feasible=bool(r_ok["feasible"]),
                        above_cap_blocked=bool(not r_over["feasible"])))
    return res


def main():
    grid = load_grid()
    l2 = L2_vs_zt(grid)
    inv = invariance(grid)
    cc5 = critical_ceiling_curve(grid, 5.0)
    cc10 = critical_ceiling_curve(grid, 10.0)
    beta_cf = beta_closed_form_check()

    def wcsv(name, header, rows):
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows)

    wcsv("l2_vs_zt_real.csv",
         ["z_t", "C_bar_A(union,mean-hu)", "C_bar_B(union,mean-feasible-hu)",
          "L2_bar=1-CbarA", "L2_bar_feas=1-CbarB", "L2_best=1-CA", "L2_best_feas=1-CB",
          "adv_bar(CbarA-CbarB)"],
         [[f"{r['z']:.1f}", f"{r['C_bar_A']:.4f}", f"{r['C_bar_B']:.4f}",
           f"{r['L2_bar']:.4f}", f"{r['L2_bar_feas']:.4f}",
           f"{r['L2_best']:.4f}", f"{r['L2_best_feas']:.4f}",
           f"{r['adv_bar']:.4f}"] for r in l2])

    wcsv("invariance.csv",
         ["metric", "value"],
         [["mean_L1-L25", f"{inv['mean']:.5f}"],
          ["std", f"{inv['std']:.5f}"],
          ["max_abs", f"{inv['max_abs']:.5f}"],
          ["n", inv["n"]],
          ["frac_within_1pct", f"{inv['frac_within_1pct']:.3f}"]])

    wcsv("critical_ceiling_zt5.csv",
         ["ceiling", "C_bar_A", "delta_UAV(1-CbarA)", "feasible_hu_frac"],
         [[f"{r['ceiling']:.1f}", f"{r['C_bar_A']:.4f}",
           f"{r['delta_uav']:.4f}", f"{r['feasible_hu_frac']:.3f}"] for r in cc5])

    wcsv("critical_ceiling_zt10.csv",
         ["ceiling", "C_bar_A", "delta_UAV(1-CbarA)", "feasible_hu_frac"],
         [[f"{r['ceiling']:.1f}", f"{r['C_bar_A']:.4f}",
           f"{r['delta_uav']:.4f}", f"{r['feasible_hu_frac']:.3f}"] for r in cc10])

    summary = dict(
        kind="R3+R10_structcrack_L1_evidence",
        source="multiscene_envelope.json (N=40, real)",
        n_scenes=grid["n_scenes"], seed_base=grid["seed_base"],
        heights=grid["heights"], ceilings=grid["ceilings"],
        densities=grid["densities"],
        L2_vs_zt=l2,
        invariance=inv,
        critical_ceiling_zt5=cc5,
        critical_ceiling_zt10=cc10,
        beta_closed_form=beta_cf,
        beta_interval_claim=[BETA_LO, BETA_HI],
    )
    with open(os.path.join(OUT, "structcrack_evidence.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("=== R3+R10 结构裂缝 · 本机 L1 证据（真实 N=%d envelope）===" % grid["n_scenes"])
    print("\n[C1/R3] L2 双盲 & UAV-UGV 优势 vs z_t（medium, open ceiling）：")
    for r in l2:
        print("  z_t=%-5.1f union_bar=%.3f union_barFeas=%.3f | L2_bar=%.3f "
              "L2_barFeas=%.3f L2_best=%.3f L2_bestFeas=%.3f"
              % (r["z"], r["C_bar_A"], r["C_bar_B"], r["L2_bar"],
                 r["L2_bar_feas"], r["L2_best"], r["L2_best_feas"]))
    print("\n[R10] 跨层不变性 cross_layer(L1-L25)：mean=%.5f std=%.5f "
          "max|·|=%.5f n=%d ≤1%%占比=%.3f"
          % (inv["mean"], inv["std"], inv["max_abs"], inv["n"],
             inv["frac_within_1pct"]))
    print("\n[C3/R10] 限高一刀切（mechanism i）—— z_t=5：")
    for r in cc5:
        print("  ceiling=%4.1f C_bar_A=%.3f Δ_UAV=%.3f feasible_frac=%.3f"
              % (r["ceiling"], r["C_bar_A"], r["delta_uav"], r["feasible_hu_frac"]))
    print("  z_t=10：")
    for r in cc10:
        print("  ceiling=%4.1f C_bar_A=%.3f Δ_UAV=%.3f feasible_frac=%.3f"
              % (r["ceiling"], r["C_bar_A"], r["delta_uav"], r["feasible_hu_frac"]))
    print("\n[C3] β 解析闭式复核（z_t=10, h_u*=z_t/β, 限高卡 h_u*）：")
    ok_all = all(r["at_cap_feasible"] and r["above_cap_blocked"] for r in beta_cf)
    for r in beta_cf:
        print("  β=%.3f h_u*=%6.3f at_cap_feasible=%s above_cap_blocked=%s"
              % (r["beta"], r["h_u_star"], r["at_cap_feasible"], r["above_cap_blocked"]))
    print("  → β∈[%.2f,%.2f) 与 gate 一致: %s" % (BETA_LO, BETA_HI, "全部通过" if ok_all else "⚠有失败"))
    print("\n输出目录:", os.path.abspath(OUT))
    return summary


if __name__ == "__main__":
    main()
