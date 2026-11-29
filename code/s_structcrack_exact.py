#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿①「结构裂缝」· 精确双盲口径重算（勘误版，替代旧 (1-C_A)(1-C_B)）。

## 勘误（2026-09-21，本机核实到底层 `_occ_level` 源码）

`gen_data._occ_level(vis_uav, vis_ugv)`：两机都见→L0，恰一机见→L1，两机都不见→L2。
`s_multiscene.eval_L1` 返回 `(counts[0]+counts[1])/n_tgt`，即**并集覆盖率** U。
因此

        L2(双盲) ≡ 1 − U          （精确恒等式，不需要任何独立性假设）

envelope 里的四个覆盖量都是**同一个并集量 U** 在不同站位口径下的统计：

    C_A      = max over h_u           规划器不限高、挑最优站位 → L2_best_open   = 1 − C_A
    C_B      = max over FEASIBLE h_u  限高门后挑最优可行站位 → L2_best_feasible = 1 − C_B  ★主指标
    C_bar_A  = mean over h_u          不挑站位、全高度平均   → L2_bar           = 1 − C_bar_A
    C_bar_B  = mean over FEASIBLE h_u 限高且平均            → L2_bar_feasible  = 1 − C_bar_B

旧口径 `L2 := (1−C_bar_A)(1−C_bar_B)` 把「同一并集量的两个约束版本」误当成
「UAV 与 UGV 两个平台」，既不是双盲、也不对应任何可解释的量。**已废止**，
连带 §4.1 的 Fréchet/独立性下界（q_min=0.5641）一并作废 —— 精确值不需要任何假设。

## 输出
    l2_exact_vs_zt.csv        开放/本机限高两条主曲线 + 95% bootstrap CI
    l2_exact_by_ceiling.csv   限高 × 目标高度 的 L2@bestFeasible 矩阵（主表）
    l2_exact_by_density.csv   密度分层（sparse/medium/dense）
    l2_exact.json             机读版（含与 envelope 的自洽断言）
"""
from __future__ import annotations
import csv, json, os, sys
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


def _find_env():
    cands = [_D("multiscene_envelope.json"),
             os.path.join(HERE, "..", "..", "migrate_to_4090_round4",
                          "02_本机新验证结果", "multiscene_envelope.json")]
    for p in cands:
        if os.path.isfile(p):
            return os.path.abspath(p)
    raise SystemExit("找不到 multiscene_envelope.json")


def ci(x, boot=4000, seed=12345):
    a = np.asarray(list(x), float)
    a = a[np.isfinite(a)]
    if a.size == 0:
        return dict(mean=None, std=None, ci_lo=None, ci_hi=None, n=0)
    r = np.random.default_rng(seed)
    bs = a[r.integers(0, a.size, size=(boot, a.size))].mean(axis=1)
    return dict(mean=round(float(a.mean()), 6), std=round(float(a.std(ddof=1)), 6),
                ci_lo=round(float(np.percentile(bs, 2.5)), 6),
                ci_hi=round(float(np.percentile(bs, 97.5)), 6), n=int(a.size))


def main():
    ENV = _find_env()
    OUT = _D("structcrack")
    os.makedirs(OUT, exist_ok=True)
    d = json.load(open(ENV, encoding="utf-8"))
    R, meta = d["results"], d["meta"]
    heights = [float(z) for z in meta["heights"]]

    grid = {}
    for k, v in R.items():
        p = k.split("_")
        grid.setdefault(float(p[0].replace("ceil", "")), {})[p[1]] = v
    ceilings = sorted(grid)
    dens_all = sorted({dd for c in grid for dd in grid[c]})

    def cell(c, dens, z):
        v = grid.get(c, {}).get(dens)
        if v is None:
            return None
        return v["by_z"].get(("%g" % z)) or v["by_z"].get(("%.1f" % z))

    # ---------- 主曲线：medium，开放(0) vs 本机限高(8) ----------
    main_rows = []
    for z in heights:
        row = dict(z_t=z)
        for tag, c in (("open", 0.0), ("ceil8", 8.0)):
            e = cell(c, "medium", z)
            if e is None:
                continue
            L1 = e["L1"]
            cA, cB = np.asarray(L1["C_A"], float), np.asarray(L1["C_B"], float)
            cbA = np.asarray(L1["delta_bar"], float)  # 不用；占位避免误读
            mA = cA  # 占位
            row["L2_best_%s" % tag] = ci(1.0 - cA)["mean"]
            row["L2_best_%s_ci" % tag] = "[%.4f, %.4f]" % (
                ci(1.0 - cA)["ci_lo"], ci(1.0 - cA)["ci_hi"])
            row["L2_bestFeas_%s" % tag] = ci(1.0 - cB)["mean"]
            row["L2_bestFeas_%s_ci" % tag] = "[%.4f, %.4f]" % (
                ci(1.0 - cB)["ci_lo"], ci(1.0 - cB)["ci_hi"])
            row["L2_bar_%s" % tag] = round(1.0 - float(L1["C_bar_A_stats"]["mean"]), 6)
            row["L2_barFeas_%s" % tag] = round(1.0 - float(L1["C_bar_B_stats"]["mean"]), 6)
            row["feas_hu_frac_%s" % tag] = L1["feasible_hu_frac"]
        main_rows.append(row)

    # ---------- 限高 × 高度 主表（medium，L2 在最优可行站位） ----------
    mat_rows = []
    for c in ceilings:
        for z in heights:
            e = cell(c, "medium", z)
            if e is None:
                continue
            L1 = e["L1"]
            cB = np.asarray(L1["C_B"], float)
            cA = np.asarray(L1["C_A"], float)
            s = ci(1.0 - cB)
            mat_rows.append(dict(ceiling=c, z_t=z,
                                 L2_bestFeasible=s["mean"],
                                 ci_lo=s["ci_lo"], ci_hi=s["ci_hi"],
                                 L2_bestOpen=ci(1.0 - cA)["mean"],
                                 L2_barFeasible=round(1.0 - float(L1["C_bar_B_stats"]["mean"]), 6),
                                 feasible_hu_frac=L1["feasible_hu_frac"]))

    # ---------- 密度分层 ----------
    den_rows = []
    for dens in dens_all:
        for c in (0.0, 8.0, 20.0):
            for z in heights:
                e = cell(c, dens, z)
                if e is None:
                    continue
                L1 = e["L1"]
                den_rows.append(dict(density=dens, ceiling=c, z_t=z,
                                     L2_bestFeasible=ci(1.0 - np.asarray(L1["C_B"], float))["mean"],
                                     L2_bestOpen=ci(1.0 - np.asarray(L1["C_A"], float))["mean"],
                                     L2_barFeasible=round(1.0 - float(L1["C_bar_B_stats"]["mean"]), 6),
                                     feasible_hu_frac=L1["feasible_hu_frac"]))

    def wcsv(name, header, rows):
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    wcsv("l2_exact_vs_zt.csv",
         ["z_t", "L2_best_open", "L2_best_open_CI", "L2_bestFeas_open", "L2_bestFeas_open_CI",
          "L2_bar_open", "L2_barFeas_open", "feas_hu_frac_open",
          "L2_best_ceil8", "L2_best_ceil8_CI", "L2_bestFeas_ceil8", "L2_bestFeas_ceil8_CI",
          "L2_bar_ceil8", "L2_barFeas_ceil8", "feas_hu_frac_ceil8"],
         [[r.get("z_t"),
           r.get("L2_best_open"), r.get("L2_best_open_ci"),
           r.get("L2_bestFeas_open"), r.get("L2_bestFeas_open_ci"),
           r.get("L2_bar_open"), r.get("L2_barFeas_open"), r.get("feas_hu_frac_open"),
           r.get("L2_best_ceil8"), r.get("L2_best_ceil8_ci"),
           r.get("L2_bestFeas_ceil8"), r.get("L2_bestFeas_ceil8_ci"),
           r.get("L2_bar_ceil8"), r.get("L2_barFeas_ceil8"),
           r.get("feas_hu_frac_ceil8")] for r in main_rows])

    wcsv("l2_exact_by_ceiling.csv",
         ["ceiling", "z_t", "L2_bestFeasible", "ci_lo", "ci_hi",
          "L2_bestOpen", "L2_barFeasible", "feasible_hu_frac"],
         [[r["ceiling"], r["z_t"], r["L2_bestFeasible"], r["ci_lo"], r["ci_hi"],
           r["L2_bestOpen"], r["L2_barFeasible"], r["feasible_hu_frac"]] for r in mat_rows])

    wcsv("l2_exact_by_density.csv",
         ["density", "ceiling", "z_t", "L2_bestFeasible", "L2_bestOpen",
          "L2_barFeasible", "feasible_hu_frac"],
         [[r["density"], r["ceiling"], r["z_t"], r["L2_bestFeasible"],
           r["L2_bestOpen"], r["L2_barFeasible"], r["feasible_hu_frac"]] for r in den_rows])

    # ---------- 自洽断言 ----------
    checks = []
    for r in mat_rows:
        e = cell(r["ceiling"], "medium", r["z_t"])["L1"]
        # (a) L2 = 1 - union：与 envelope 直接取 1-C_B 一致
        #     envelope 的 *_stats 只存 4 位小数（mean_std_ci round(..,4)），故容差 2e-4
        checks.append(dict(name="L2eq1minusC_B c=%g z=%g" % (r["ceiling"], r["z_t"]),
                           ok=abs(r["L2_bestFeasible"] - (1.0 - float(e["C_B_stats"]["mean"]))) < 2e-4))
        # (b) 覆盖与双盲划分落在 [0,1]
        checks.append(dict(name="range c=%g z=%g" % (r["ceiling"], r["z_t"]),
                           ok=-1e-9 <= r["L2_bestFeasible"] <= 1 + 1e-9))

    payload = dict(
        kind="structcrack_L2_exact",
        identity="L2(双盲) = 1 - U(并集覆盖)；C_A/C_B/C_bar_A/C_bar_B 均为同一并集量 U 的统计",
        source=os.path.basename(ENV), scenes=meta["scenes"], seed_base=meta.get("seed_base"),
        ceilings=ceilings, densities=dens_all, heights=heights,
        main_curve=main_rows, by_ceiling=mat_rows, by_density=den_rows,
        checks=checks, n_checks=len(checks), n_pass=sum(c["ok"] for c in checks))
    with open(os.path.join(OUT, "l2_exact.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print("=== 精确双盲 L2 = 1 − 并集覆盖（N=%d，无独立性假设）===" % meta["scenes"])
    print("\n[主曲线] medium：开放空域 vs 本机 8m 限高")
    print("  z_t    L2@best(开放)      L2@bestFeas(开放)    L2@bestFeas(8m)     L2@best(8m)")
    for r in main_rows:
        print("  %-5.1f  %.4f              %.4f                %.4f                %.4f"
              % (r["z_t"], r.get("L2_best_open", float('nan')),
                 r.get("L2_bestFeas_open", float('nan')),
                 r.get("L2_bestFeas_ceil8", float('nan')),
                 r.get("L2_best_ceil8", float('nan'))))
    print("\n[限高 × 高度] L2@bestFeasible（主表）")
    print("  ceiling  " + "  ".join("z=%-5.1f" % z for z in heights))
    for c in ceilings:
        line = "  %-8g " % c
        for z in heights:
            m = [r for r in mat_rows if r["ceiling"] == c and r["z_t"] == z]
            line += "  %.4f " % m[0]["L2_bestFeasible"] if m else "     -    "
        print(line)
    print("\n[密度分层] L2@bestFeasible @ ceiling=8")
    print("  density  " + "  ".join("z=%-5.1f" % z for z in heights))
    for dens in dens_all:
        line = "  %-8s " % dens
        for z in heights:
            m = [r for r in den_rows if r["density"] == dens and r["ceiling"] == 8.0 and r["z_t"] == z]
            line += "  %.4f " % m[0]["L2_bestFeasible"] if m else "     -    "
        print(line)
    print("\n自洽断言 %d/%d 通过" % (payload["n_pass"], payload["n_checks"]))
    print("输出目录:", os.path.abspath(OUT))
    return payload


if __name__ == "__main__":
    main()
