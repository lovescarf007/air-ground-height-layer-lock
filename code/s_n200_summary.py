#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N=200 样本量稳健性汇总（正文 §V-D「At five times the sample ...」的证据）。

读 l3_delta_full_n200/ 下每格 200 场景的逐场景 CSV，输出一个汇总 JSON：
  - 每格场景数、格子总数
  - Δ 恒为 0 的格子数（正文：18 个结构零格中 14 个仍 ≡0）
  - 全网格 Δ 均值（正文：0.4199 → 0.4190）
  - 非零格中"正数场景数"的最大值（正文：at most five of 200）

路径解析对「开发树（results）」与「发布包（results）」两种布局都成立。
"""
from __future__ import annotations

import csv
import glob
import io
import json
import os
import statistics as st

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


def data_dir(name):
    for cand in (os.path.join(ROOT, "results", name),
                 _D(name)):
        if os.path.isdir(cand):
            return cand
    raise SystemExit("找不到数据目录: %s" % name)


def find_file(*rel):
    for base in ("results", "results"):
        p = os.path.join(ROOT, base, *rel)
        if os.path.isfile(p):
            return p
    return None


def main():
    d = data_dir("l3_delta_full_n200")
    files = sorted(glob.glob(os.path.join(d, "l3_delta_c*_z*.csv")))
    if not files:
        raise SystemExit("没有逐场景 CSV: %s" % d)

    cells = {}
    for p in files:
        rows = list(csv.DictReader(io.open(p, encoding="utf-8-sig")))
        cells[os.path.basename(p)[:-4]] = [float(r["delta_geom"]) for r in rows]

    all_vals = [v for xs in cells.values() for v in xs]
    n_per_cell = sorted({len(v) for v in cells.values()})

    # 「结构零」以 N=40 主实验里 Delta≡0 的那批格子为准（正文的 18 格）
    grid = find_file("tables", "tab_x1_delta_full_grid.csv") or \
        find_file("tab_x1_delta_full_grid.csv")
    struct_zero = []
    if grid:
        g = list(csv.DictReader(io.open(grid, encoding="utf-8-sig")))
        struct_zero = [r["tag"] for r in g if float(r["Delta_geom_mean"]) == 0.0]

    pos_in_struct_zero = {}
    for tag in struct_zero:
        key = "l3_delta_" + tag
        if key in cells:
            pos_in_struct_zero[tag] = sum(1 for x in cells[key] if x > 0)
    still_zero = [t for t, n in pos_in_struct_zero.items() if n == 0]
    woke = {t: n for t, n in pos_in_struct_zero.items() if n > 0}

    out = {
        "kind": "n200_robustness_summary",
        "source_dir": os.path.basename(d),
        "n_cells": len(cells),
        "scenes_per_cell": n_per_cell[0] if len(n_per_cell) == 1 else n_per_cell,
        "grid_mean_delta": round(st.mean(all_vals), 6),
        "n_cells_delta_identically_zero": sum(
            1 for v in cells.values() if all(abs(x) < 1e-12 for x in v)),
        "structural_zero_group": {
            "definition": "cells whose Delta (geom mean) was exactly 0 at N=40",
            "n_cells": len(struct_zero),
            "n_still_identically_zero": len(still_zero),
            "n_with_any_positive_scene": len(woke),
            "positive_scenes_per_woken_cell": woke,
            "max_positive_scenes": max(woke.values()) if woke else 0,
        },
    }

    path = os.path.join(d, "n200_robustness_summary.json")
    io.open(path, "w", encoding="utf-8").write(
        json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("\n写出: %s" % path)


if __name__ == "__main__":
    main()
