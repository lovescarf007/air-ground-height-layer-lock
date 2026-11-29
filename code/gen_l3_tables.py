#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""导出 稿① L3 章节表格的 CSV + LaTeX 片段（X1/X2/X3 + Table 3/6/7/12）。

背景
----
骨架 tex 在 §5.3/§5.5 点名的 Main Result (X1/X2/X3) 与 Table 3 (L3-11, D3) /
Table 6 (L3-05, D5) / Table 7 (L3-06) / Table 12 (L3-12, D2)，但
`gen_41_tables_csv.py` 只覆盖 §5.7/§5.11 两张旧表 —— 本脚本补齐全部七张。

X1/X2/X3 补的是 **md 正文已写死、tex 却一个都没有** 的主结果数字
（0.4199/0.4193/0.0044/0.0569/21-90/13-90/64-90/0.990/0.995/0.973/0.2267/0.4010）。
脚本用 `MD_FIXTURES` 把这些正文定稿值固化为**反向校验目标**：导出结果必须逐项吻合，
任一条 FAIL 即说明口径与正文脱节，禁止回填。这是「只看章节目录发现不了、
必须做数字交叉比对才暴露」的那类缺口的闭环判据。

设计原则（沿用 gen_41_tables_csv.py 的纪律）
-------------------------------------------
1) **不手打**：每个数字都由 results 的 rows 级原始数据重算得到，
   并与证据自带的 agg/grid 聚合值按舍入容差交叉校验，越界即 FAIL（不是 WARN）。
2) **可复现**：改了证据重跑本脚本即同步；写入 l3_tables_provenance.json 记录源哈希。
3) **口径隔离**：L3-12 的「round6 解析列」与「渲染层复核列」是两套口径
   （独立近似 vs 联合口径的可行集修正），**绝不在同一列混排**，
   相对偏差只作为并列注释出现。
4) **双口径同报**：凡出现渲染侧数值，必并列几何侧（Δ 亦然），满足
   「Δ 之外必须同报 Δ̄ / 两口径并列」的硬约定。
5) **Δ ≠ Δ̄（P0 口径红线）**：Δ (Eq.`eq:delta`) 是**极值统计量** $C^A_{best}-C^B_{best}$，
   Δ̄ (Eq.`eq:bardelta`) 是**非极值**的跨层判别量。正文骨架明文
   "the two must never be quoted interchangeably"。
   ⇒ 导出时**列名必须与数据的量严格对应**：写 Δ 就取 `delta_*`，写 Δ̄ 就取 `delta_bar_*`，
   两者**分列共存**，绝不互换。脚本用 `X1_delta_vs_bar_*` 系列 check 做机器闭锁。

用法
----
  python gen_l3_tables.py                 # 导出四表 CSV + tex + provenance
  python gen_l3_tables.py --quiet         # 只报摘要

产物（写入 ../results/）
---------------------------
  tab_x1_delta_full_grid.csv   / .tex   X1 全网格主结果 (90 格 × N=40, 6×3×5 满笛卡尔积)
  tab_x1_detail_full_grid.csv  / .tex   X4 附录：X1 的 90 行逐格明细（longtable 跨页）
  tab_x2_h2_scan.csv           / .tex   X2 L3-10 第二平台站位 h_2 扫描 (2 朝向 × 9 档 × 2 z_t)
  tab_x3_second_view_gain.csv  / .tex   X3 L3-05 第二视角独有增益 (D5)
  tab_l3_11_clearance_delta.csv/ .tex   Table 3  (L3-11 clearance 扫描 · D3)
  tab_l3_05_height_divided.csv / .tex   Table 6  (L3-05 高度分离第二视角 · D5)
  tab_l3_06_blindband_grid.csv / .tex   Table 7  (L3-06 盲带 z_t × h_u 耦合)
  tab_l3_12_lookup_calib.csv   / .tex   Table 12 (L3-12 查表标定 · D2)
  l3_tables_provenance.json            源哈希 + 重算容差 + md 定稿 + 校验结果

数据来源口径（勿混）
------------------
  X1  results/l3_delta_full/l3_delta_summary.json + 90 份 per-cell CSV
      ── 逐格 Δ/σ/gap/符号检验**全部由 per-cell CSV 的 40 行原始数据重算**；
         bootstrap CI 因依赖采样序列无法由 rows 精确复现，沿用 summary 值并显式标注。
      ── **Δ 与 Δ̄ 分列导出**：Δ 取 `delta_*`（极值，Eq.eq:delta），
         Δ̄ 取 `delta_bar_*`（非极值，Eq.eq:bardelta），另与 `env_delta_bar`（envelope
         侧同构量）逐格交叉校验。两者逐格**从不相等**（90/90），列名与数值必须严格对应。
      ── 注意字段名是 mean_abs_gap_**（前缀 mean_）**，等于逐场景 |Δᵣ−Δ_g| 的**均值**。
  X2  results/l3_p4/l3_p4_h2.json（ceiling=40 不掺可行性）
      ── 字段名 max_abs 是逐场景**最大值**（无 mean_ 前缀），与 X1 的口径不同，勿套用。
      ── md 只用 7 档且未注明 z_t；实测数据为 9 档 × 2 z_t，md 取的是 z_t=10 列
         ⇒ 本表导出 9 档全量，脚注注明差异；md 比对应按 nd=3（该表正文写 3 位小数）。
  X3  results/l3_p5/l3_05_height_diverse.json（D5_detail + 2560 rows）
      ── 与 Table 6 同源，但 Table 6 是 64 组全网格、X3 是 D5 判据的 4 行精选。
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

# 舍入容差：证据 agg 保留到 4 位小数（部分 6 位），故取 5e-5 覆盖末位进位
TOL = 5e-5

CHECKS: list[tuple[str, bool, str]] = []

# table_x1 逐格明细缓存：供附录明细表（X4）复用同一批 rows 级重算结果，
# 避免重复读 90 份 per-cell CSV 造成两条独立（可能漂移的）计算路径。
X1_DETAIL: list = []


# --------------------------------------------------------------------------- #
# 基础工具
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
    """数值统一格式：0 显示 0，小于 1e-4 用科学计数。"""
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
    """表格里的轴标签数值：保留一位小数以对齐位数（2.0 -> '2.0' 而非 '2'）。"""
    try:
        return str(float(v))
    except Exception:
        return str(v)


def footnote(text: str) -> list[str]:
    r"""LaTeX 表格脚注。

    注意：**不能**在 tabular 之外裸写 `\\[2pt]` —— 那会触发
    "There's no line here to end"。改用 \vspace + \parbox。
    """
    return ["\\vspace{2pt}", "\\parbox{\\linewidth}{\\footnotesize " + text + "}"]


# --------------------------------------------------------------------------- #
# Table 3 · L3-11  clearance 扫描与 Δ 不变性（D3）
# --------------------------------------------------------------------------- #
def table_3(d11: dict) -> tuple[str, str, list[list]]:
    rows = d11["rows"]
    agg = d11["agg"]

    # 由 rows 重算每档 clearance 的 Δ 均值与可行率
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
        # 与聚合值交叉校验（渲染侧同理）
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

    check("T3 Δ 均值由 rows 重算一致", max_dev_d <= TOL, "max dev=%.2e" % max_dev_d)
    check("T3 可行率由 rows 重算一致", max_dev_f <= TOL, "max dev=%.2e" % max_dev_f)

    # D3 判据复算：L2 跨 clearance 不变 + 可行率单调下降
    l2_vals = [float(r[1]) for r in out_rows] + [float(r[2]) for r in out_rows]
    invariant = max(l2_vals) - min(l2_vals) <= TOL
    feas = [float(r[6]) for r in out_rows]
    mono_down = all(feas[i] >= feas[i + 1] - TOL for i in range(len(feas) - 1))
    check("T3 D3·L2 跨 clearance 不变", invariant == bool(d11["D3"]["L2_invariant_across_clearance"]),
          "recomputed=%s recorded=%s" % (invariant, d11["D3"]["L2_invariant_across_clearance"]))
    check("T3 D3·可行率单调下降", mono_down == bool(d11["D3"]["feas_frac_monotonic_down"]),
          "recomputed=%s recorded=%s" % (mono_down, d11["D3"]["feas_frac_monotonic_down"]))

    header = ["c_clr_m", "L2_geom_bestFeasible", "L2_render_bestFeasible",
              "Delta_geom_mean", "Delta_render_mean", "max_abs_L2",
              "feas_frac_mean", "n_scenes"]
    csv_path = os.path.join(TAB, "tab_l3_11_clearance_delta.csv")
    write_csv(csv_path, header, out_rows)

    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_p5/l3_11_clearance_delta.json",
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
# Table 6 · L3-05  高度分离第二视角（D5）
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
    check("T6 uav2_unique / blind 由 rows 重算一致", max_dev <= TOL, "max dev=%.2e" % max_dev)

    zs = sorted({r["z_t"] for r in agg})
    h2s = sorted({r["h2"] for r in agg})
    pitches = sorted({r["pitch2"] for r in agg})

    # CSV：完整长表（无信息损失）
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

    # tex："第二视角增益矩阵"（行 = z_t × pitch2，列 = h2）
    def lbl(p):
        return "$+55^\\circ$ (down)" if float(p) > 0 else "$-30^\\circ$ (up)"

    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_p5/l3_05_height_divided.json",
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
# Table 7 · L3-06  盲带随高度耦合 z_t × h_u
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
    check("T7 blind 由 rows 重算一致", max_dev <= TOL, "max dev=%.2e" % max_dev)

    csv_path = os.path.join(TAB, "tab_l3_06_blindband_grid.csv")
    write_csv(csv_path, ["z_t_m", "hu_m", "blind_geom", "blind_render", "max_abs",
                         "feas_frac", "D4_pass", "n_scenes"], csv_rows)

    zs = sorted(grid.keys(), key=float)
    hus = sorted(grid[zs[0]].keys(), key=float)

    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_p5/l3_05_06_blindband.json",
        "% Cell format: geometric / render-layer blind fraction",
        "% 控宽（2026-10-10）：6 列「数值 / 数值」单元格，10pt 下溢出 93.5pt，"
        "% 故降一档字号并收紧列间距；字号改动只作用于本表。",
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
# Table 12 · L3-12  目标高度层 → 平台配置查表标定（D2）
# --------------------------------------------------------------------------- #
def table_12(dt: dict, dtr: dict) -> tuple[str, str, list[list]]:
    parse = dt["L2_double_blind_vs_zt"]
    rl = dtr["render_layer"]["L2_double_blind_vs_zt"]

    zs_p, v_p = parse["z_t"], parse["L2"]
    zs_g, v_g = rl["z_t"], rl["L2_geom"]
    zs_r, v_r = rl["z_t"], rl["L2_render"]

    check("T12 三列轴 z_t 对齐",
          [float(x) for x in zs_p] == [float(x) for x in zs_g] == [float(x) for x in zs_r],
          "parse=%s geom=%s render=%s" % (zs_p, zs_g, zs_r))

    csv_rows = []
    max_abs_gv = 0.0
    for i, z in enumerate(zs_p):
        g, rr = float(v_g[i]), float(v_r[i])
        max_abs_gv = max(max_abs_gv, abs(g - rr))
        # 一律以「倍数」口径报告，与正文 §5.5 / 索引 §「L3-12」表述一致
        #   （登记的 max_rel_dev_vs_parse=35.0 指的是 35x，NOT 35%）
        ratio = rr / float(v_p[i]) if float(v_p[i]) else float("nan")
        csv_rows.append([z, _sci(v_p[i]), _sci(v_g[i]), _sci(v_r[i]),
                         _sci(max_abs_gv, 4), "%.1f" % ratio])
    # 渲染 vs 几何的最大绝对偏差应复算出来 == 登记的 0.0268
    check("T12 max_abs(render vs geom) 复算相符",
          abs(max_abs_gv - float(dtr["render_layer"]["max_abs_render_vs_geom"])) <= TOL,
          "recomputed=%.4f recorded=%s" % (max_abs_gv,
                                           dtr["render_layer"]["max_abs_render_vs_geom"]))

    csv_path = os.path.join(TAB, "tab_l3_12_lookup_calib.csv")
    write_csv(csv_path, ["z_t_m", "L2_parse_round6_current", "L2_geom_joint_audit",
                         "L2_render_joint_audit", "max_abs_render_vs_geom",
                         "ratio_render_vs_parse_x"], csv_rows)

    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: 03_structcrack/design_table_r3.json  (round6 解析列, 独立近似口径)",
        "%     03_structcrack/design_table_r3_render.json (渲染层复核列, 联合口径)",
        "% !! 口径红线: 解析列与复核列是两套口径, 不可混用为一列 !!",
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
# md §5.3 的正交定稿值（正文加粗数字）
#
# 用途：**反向校验** —— 三张新表导出后，表中数字必须与正文中已写死的数字
# 逐项吻合。这是「md 核心结果 12/12 未进 tex」缺口的闭环判据：
# 只要这里有一条 FAIL，就说明导出口径与正文脱节，不得回填。
# --------------------------------------------------------------------------- #
MD_FIXTURES = {
    "X1_delta_geom_mean": 0.4199,     # md L141
    "X1_delta_render_mean": 0.4193,   # md L142
    "X1_gap_mean": 0.0044,            # md L143
    "X1_gap_max": 0.0569,             # md L144
    "X1_saturated": 21,               # md L145 (21/90)
    "X1_gap_gt_0p01": 13,             # md L146 (13/90)
    "X1_ci_excl_zero": 64,            # md L155 (64/90)
    "X1_sign_sig": 40,                # 10_L3回流执行清单 L224 (L3-03: 单侧符号检验 40/90 显著)
    # ---- Δ̄（非极值判别量）定稿值：由 2026-10-07 P0 盘点首次导出，md 从未写过 ----
    "X1_bar_delta_geom_mean": 0.2036,    # 逐格 Δ̄geom 再取 90 格均值（精算 0.203585）
    "X1_bar_delta_render_mean": 0.2039,  # 精算 0.203892
    "X1_bar_delta_neg": 15,              # Δ̄geom<0 的格数（全部在 c_ceil=0，−0.0250..−0.0019）
    "X1_delta_vs_bar_gt_0p01": 71,       # 逐格 |Δ−Δ̄geom|>0.01 的格数（共 90）
    "X2_down_geom_z10": 0.990,        # md L188 死区行
    "X2_down_render_z10": 0.995,      # md L188
    "X2_up_geom_z10": 0.973,          # md L188
    "X2_up_render_z10": 0.990,        # md L188
    "X3_uav2_unique_z10": 0.2267,     # md L224
    "X3_uav2_unique_z15": 0.4010,     # md L225
}

# 额外 provenance 槽位（由各表函数回填，避免改动返回值签名）
EXTRA_PROV: dict = {}


def _binom_sf(k: int, n: int, p: float = 0.5) -> float:
    """单侧符号检验上尾概率 P(X >= k), X~Binom(n, p)。numpy/scipy 不可依赖，手工算。"""
    from math import comb
    return sum(comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(k, n + 1))


def _read_cell_csv(csv_rel: str) -> list[dict]:
    r"""读单格 CSV（40 行/格）。

    summary 里记录的 csv 路径形如 ``results/l3_delta_full/xxx.csv``，
    相对 round6 根；本脚本的 EV 已指向 results，故做两级回退。
    """
    base = os.path.basename(csv_rel)
    for p in (os.path.join(EV, "l3_delta_full", base), os.path.join(EV, base)):
        if os.path.exists(p):
            return list(csv.DictReader(io.open(p, encoding="utf-8")))
    raise FileNotFoundError("per-cell CSV 未找到: %s" % csv_rel)


def check_md(name: str, got, want, nd: int = 4) -> None:
    """与 md 定稿值比对：数值按正文实际位数比，整数按严格相等比。

    nd 必须与该 table 在正文里的书写精度一致（X1/X3 是 4 位，X2 是 3 位），
    否则会把「正文四舍五入」误判成「口径不一致」。
    """
    if isinstance(want, int) and not isinstance(want, bool):
        ok = (int(got) == want)
        check(name, ok, "got=%s md=%s" % (got, want))
    else:
        ok = abs(round(float(got), nd) - float(want)) <= 1e-9
        check(name, ok, "got=%.6f md=%.4f" % (float(got), float(want)))


# --------------------------------------------------------------------------- #
# Table X1 · 全网格主结果（90 格 = ceiling 6 × density 3 × z_t 5, N=40/格）
#
# 这是 md §5.3 的主结果表 —— 骨架 tex 目前**完全缺失**的一组证据。
# 每个格的所有统计量都由 per-cell CSV 的 40 行原始数据独立重算，
# 再与 summary.json 的聚合值交叉校验；bootstrap CI 因依赖采样序列无法由
# rows 精确复现，故沿用 summary 值并在 provenance 中显式标注来源。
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
        # Δ̄ 是**非极值**判别量（Eq.eq:bardelta），与 Δ 分列共存、绝不互换
        bg = [float(r["delta_bar_geom"]) for r in rd]
        br = [float(r["delta_bar_render"]) for r in rd]
        # env_delta_bar = envelope 侧同构量（独立口径）—— Δ̄ 的第二条交叉校验来源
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
                     # Δ̄ 也由 rows 重算后与 summary 的聚合值交叉校验（双重来源）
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
            # 17/18 = Δ̄（非极值判别量）—— 单列隔离，禁止与 5/9 的 Δ 混排
            round(mbg, 6), round(mbr, 6),
            # 19 = envelope 侧同构量（Δ̄ 的第二条交叉校验来源）
            round(mev, 6) if bv else "",
        ])

    X1_DETAIL[:] = detail

    check("X1 全格由 rows 重算一致", maxdev <= TOL, "max dev=%.2e" % maxdev)
    check("X1 自验 3600/3600",
          all(int(r[15]) == int(r[16]) for r in detail),
          "self_check ok/n")
    EXTRA_PROV["x1_cell_csv_joint_sha256"] = joint.hexdigest()
    EXTRA_PROV["x1_scene_rows_read"] = sum(int(r[4]) for r in detail)

    # ---- 全局六个统计量（md 定稿的六个数）----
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
    check_md("X1·md 平均 gap", gmean, MD_FIXTURES["X1_gap_mean"])
    check_md("X1·md 最大 gap", gmax, MD_FIXTURES["X1_gap_max"])
    check_md("X1·md 饱和格数", nsat, MD_FIXTURES["X1_saturated"])
    check_md("X1·md gap>0.01 格数", n_gapgt, MD_FIXTURES["X1_gap_gt_0p01"])
    check_md("X1·md CI 不含 0 格数", n_ci, MD_FIXTURES["X1_ci_excl_zero"])
    check("X1 最大 gap 所在格", argmax_cell == "c6_dense_z2", "got=%s" % argmax_cell)

    # ---- Δ̄（Eq.eq:bardelta，非极值判别量）：与 Δ 分列同报（P0 口径红线）----
    # 历史事故：X1 表曾把 delta_geom（= Δ）的列头写成 $\bar\Delta$，撞自己写下的
    # "the two must never be quoted interchangeably"。以下 6 条 check 把该区分钉死。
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

    check_md("X1·Δ̄geom 均值", bm_g, MD_FIXTURES["X1_bar_delta_geom_mean"])
    check_md("X1·Δ̄render 均值", bm_r, MD_FIXTURES["X1_bar_delta_render_mean"])
    check_md("X1·Δ̄geom 负值格数", n_bar_neg, MD_FIXTURES["X1_bar_delta_neg"])
    check_md("X1·|Δ−Δ̄|>0.01 格数", n_diff, MD_FIXTURES["X1_delta_vs_bar_gt_0p01"])
    check("X1·Δ 与 Δ̄ 逐格从不相等（不可互换）", n_eq == 0,
          "相等格数=%d（Δ−Δ̄ 最大 %.4f）" % (n_eq, bar_span))
    check("X1·Δ̄ 取值域合法 [-1,1]", bar_range_ok,
          "[%.4f, %.4f]" % (min(bg_all), max(bg_all)))
    check("X1·Δ̄ 两谓词跨层一致（格均值）", bar_cross <= 0.05,
          "max |Δ̄r−Δ̄g|=%.4f" % bar_cross)
    check("X1·Δ̄ 与 envelope 侧逐格一致", env_rows and bar_env_dev <= TOL,
          "n=%d max dev=%.2e" % (len(env_rows), bar_env_dev))
    check("X1·Δ̄ 负值仅出现在 c_ceil=0", 
          all(r[1] == 0.0 for r in detail if r[17] < 0.0),
          "负值 ceiling 集=%s" % sorted({r[1] for r in detail if r[17] < 0.0}))
    EXTRA_PROV["x1_bar_delta"] = {
        "mean_geom": round(bm_g, 6), "mean_render": round(bm_r, 6),
        "n_negative_geom": n_bar_neg, "span_geom_max": round(max(bg_all), 6),
        "span_geom_min": round(min(bg_all), 6),
        "cells_equal_to_delta": n_eq, "max_abs_delta_minus_bar": round(bar_span, 6),
        "max_abs_bar_cross_predicate": round(bar_cross, 6),
        "env_side_max_dev": round(bar_env_dev, 9) if env_rows else None,
    }

    # ---- L3-03 统计判据（meta-analysis 式两位一体：bootstrap CI + 单侧符号检验）----
    # 显著集一律用 per-scene rows 重算的 n_pos 反推 p（_binom_sf），再与 summary 记录的
    # p 交叉校验 —— 与「符号即位/main result 由 rows 重算」同一纪律，不读现成结论。
    sig_rows = {r[0] for r in detail if _binom_sf(int(r[13]), int(r[4])) < 0.05}
    _p_geom = {c["tag"]: float(c["delta_geom_sign"]["p_one_sided"]) for c in cells}
    _p_rend = {c["tag"]: float(c["delta_render_sign"]["p_one_sided"]) for c in cells}
    sig_geom = {t for t, p in _p_geom.items() if p < 0.05}
    sig_rend = {t for t, p in _p_rend.items() if p < 0.05}
    ci_set = {r[0] for r in detail if r[12] == 1}
    n_neg = sum(1 for r in detail if r[5] < 0.0)
    check("X1·L3-03 显著集 rows↔summary 一致", sig_rows == sig_geom,
          "rows=%d summary=%d" % (len(sig_rows), len(sig_geom)))
    check_md("X1·L3-03 符号检验显著格数", len(sig_geom), MD_FIXTURES["X1_sign_sig"])
    check("X1·L3-03 geom=render 同集", sig_geom == sig_rend,
          "geom=%d render=%d 差集=%s" % (len(sig_geom), len(sig_rend),
                                        sorted(sig_geom ^ sig_rend)[:4] or "∅"))
    check("X1·L3-03 符号检验 ⊂ CI", sig_geom <= ci_set,
          "|sig\\CI|=%d |CI\\sig|=%d" % (len(sig_geom - ci_set), len(ci_set - sig_geom)))
    check("X1·L3-03 Δgeom 非负（Prop. bias 适用范围）", n_neg == 0, "负值格数=%d" % n_neg)

    csv_path = os.path.join(TAB, "tab_x1_delta_full_grid.csv")
    write_csv(csv_path,
              ["tag", "ceiling", "density", "z_t_m", "n_scenes",
               "Delta_geom_mean", "Delta_geom_std", "Delta_geom_ci_lo", "Delta_geom_ci_hi",
               "Delta_render_mean", "mean_abs_gap_render_vs_geom",
               "saturated", "ci_excludes_zero", "n_pos", "p_one_sided",
               "self_ok", "self_n",
               # Δ̄ 与 Δ 分列导出（口径红线：两者不可互换）
               "DeltaBar_geom_mean", "DeltaBar_render_mean", "env_DeltaBar_geom_mean"],
              detail)

    # ---- tex：按 ceiling × density 分组的 18 行摘要 + Overall ----
    ceils = sorted({r[1] for r in detail})
    dens_order = ["sparse", "medium", "dense"]
    dens = [x for x in dens_order if x in {r[2] for r in detail}]
    grp: dict[tuple, list] = {}
    for r in detail:
        grp.setdefault((r[1], r[2]), []).append(r)

    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_delta_full/l3_delta_summary.json + 90 份 per-cell CSV (N=40/格)",
        "% 逐格统计量全部由 per-cell CSV 的 40 行原始数据重算；bootstrap CI 沿用 summary 值。",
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
# Table X4（附录）· X1 的逐格明细：90 行全展开，补全 X1 主表折叠掉的 $z_t$ 维
#
# 为什么必须补：X1 主表按 (ceiling, density) 折叠，$z_t$ 这一维被聚成一行，
# 读者无法核对自己关心的那一格（"c=4 / dense / z_t=5 到底多少"）。CSV 里早有 90 行，
# 但**稿里没有**。本表把 rows 级重算结果按 ceiling → density → z_t 全序排出。
#
# 排版：单栏 article 下 90 行 × 11 列必须跨页 ⇒ 用 longtable（非 table+resizebox；
# longtable 不可被 resizebox 缩放，这是它与 table 环境的根本差别）。
#
# 口径红线（本表最容易被写错的三条，全部落成 check）：
#  1) Δ ≠ Δ̄ —— 两者各占两列，逐行都不相等（90/90），脚注重复禁止互换的措辞。
#  2) flags 四计数 S/C/T/G 必须与 md 定稿的 21/64/40/13 逐项吻合 ——
#     这是从"逐行 flag 组合"角度独立重算的另一种视图，不是复制主表的聚合值。
#  3) **聚合单调 ≠ 逐组单调**：全文只主张 Δ 随 z_t 的**聚合均值**单调
#     （0.0775 → 0.8208）；实测 18 个 (ceiling,density) 组里有 **7 组不单调**。
#     本表把该事实钉住，防止有人据附录画出"逐组单调"的过度声明。
# --------------------------------------------------------------------------- #
def table_x1_detail() -> tuple[str, str, list[str]]:
    detail = list(X1_DETAIL)
    if not detail:
        raise SystemExit("[ERROR] X1_DETAIL 为空：table_x1 必须先于 table_x1_detail 执行")

    # ---- 排序：ceiling → density(稀疏→稠密) → z_t ----
    dens_order = ["sparse", "medium", "dense"]
    detail.sort(key=lambda r: (r[1], dens_order.index(r[2]), r[3]))
    n = len(detail)

    # ---- 与本帧 X1 CSV 逐字节一致：附录明细不得与机器可读 CSV 漂移 ----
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
    check("X4·附录 CSV = X1 CSV 逐字节（无第二计算路径）", h_app == h_x1,
          "x1=%s app=%s" % (h_x1[:12], h_app[:12]))

    # ---- check 1：网格完整性（18 组 × 5 z_t = 90）----
    grps: dict[tuple, list] = {}
    for r in detail:
        grps.setdefault((r[1], r[2]), []).append(r)
    z_all = sorted({r[3] for r in detail})
    full = all(len(g) == len(z_all) for g in grps.values())
    check("X4·网格完整（%d 组 × %d 个 $z_t$ = %d）" % (len(grps), len(z_all), n),
          full and len(grps) * len(z_all) == n,
          "组数=%d z_t档=%d 行数=%d" % (len(grps), len(z_all), n))

    # ---- check 2：flags 四计数（逐行组合视角独立重算）----
    f_sat = [r for r in detail if r[11] == 1]
    f_ci = [r for r in detail if r[12] == 1]
    f_gap = [r for r in detail if r[10] > 0.01]
    f_sig = [r for r in detail if _binom_sf(int(r[13]), int(r[4])) < 0.05]
    for _k, _got, _fx in (("saturated", len(f_sat), "X1_saturated"),
                          ("ci_excludes_zero", len(f_ci), "X1_ci_excl_zero"),
                          ("gap>0.01", len(f_gap), "X1_gap_gt_0p01"),
                          ("sign test p<0.05", len(f_sig), "X1_sign_sig")):
        check_md("X4·flag %s" % _k, _got, MD_FIXTURES[_fx])

    # ---- check 3：13 个分歧格全部 z_t ≤ 2 m ----
    zmax_div = max(r[3] for r in f_gap) if f_gap else float("nan")
    check("X4·分歧格全部落在 $z_t\\le2$ m", bool(f_gap) and zmax_div <= 2.0,
          "n=%d max z_t=%g" % (len(f_gap), zmax_div))

    # ---- check 4：Δ 与 Δ̄ 逐行仍不相等（口径红线在附录同样生效）----
    n_eq = sum(1 for r in detail if abs(r[5] - r[17]) < 1e-9)
    check("X4·Δ 与 Δ̄ 逐行从不相等（90/90）", n_eq == 0, "相等行数=%d" % n_eq)

    # ---- check 5：聚合单调 ≠ 逐组单调（防止过度声明）----
    mono_groups, viol = 0, []
    for k, rs in sorted(grps.items()):
        rs.sort(key=lambda r: r[3])
        ds = [r[5] for r in rs]
        if all(b >= a - 1e-9 for a, b in zip(ds, ds[1:])):
            mono_groups += 1
        else:
            viol.append("c%g/%s" % (k[0], k[1]))
    n_viol = len(grps) - mono_groups
    check("X4·Δ 逐组单调**不成立**（%d/%d 组违例；仅聚合均值可主张单调）"
          % (n_viol, len(grps)), n_viol == 7,
          "违例组=%s" % ", ".join(viol))

    # 同上一条，但换到**面板层**（ceiling 固定、跨三档 density 平均），
    # 即 Fig.fig_x1_delta_vs_zt 里那 6 条线的真实单调性 —— 比族级更少，必须分开陈述。
    # ⚠ 三个层级（网格 / 面板 / 族）的计数互不相同，历史上曾在 caption 里混写成一句，
    # 读者会误以为「11/18」描述的是图中的曲线。故三者分别算出、分别钉住。
    panel_seq = {}
    for ce in sorted({r[1] for r in detail}):
        seq = []
        for z in z_all:
            rs = [r for r in detail if r[1] == ce and r[3] == z]
            seq.append(statistics.mean([r[5] for r in rs]) if rs else float("nan"))
        panel_seq[ce] = seq
    mono_panels = sum(1 for s in panel_seq.values()
                      if all(b >= a - 1e-9 for a, b in zip(s, s[1:])))
    check("X4·Δ 面板级单调（单 ceiling 跨 density）%d/%d" % (mono_panels, len(panel_seq)),
          mono_panels == 3,
          "非单调面板=%s" % ", ".join("c%g" % c for c, s in panel_seq.items()
                                    if not all(b >= a - 1e-9 for a, b in zip(s, s[1:]))))

    # 聚合层面的 z_t 序列（脚注引用，保持与 Figure fig_x1_delta_vs_zt 同一口径）
    zmv = [statistics.mean([r[5] for r in detail if r[3] == z]) for z in z_all]
    bar_seq = [statistics.mean([r[17] for r in detail if r[3] == z]) for z in z_all]
    check("X4·Δ 聚合均值随 $z_t$ 单调", all(b >= a - 1e-9 for a, b in zip(zmv, zmv[1:])),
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
        "note": "聚合层面的 z_t 单调是本稿的主张口径；逐组层面 %d/%d 组违例，不得过度声明"
                % (n_viol, len(grps)),
    }

    # ---- tex：longtable，跨页，11 列 ----
    COLS = "llccrrrrrrc"          # ceil, density, z_t, N, Δg, Δr, Δ̄g, Δ̄r, gap, p, flags
    hdr = ("$c_{\\rm ceil}$ & density & $z_t$ & $N$ & "
           "$\\Delta^{\\rm geom}$ & $\\Delta^{\\rm render}$ & "
           "$\\bar{\\Delta}^{\\rm geom}$ & $\\bar{\\Delta}^{\\rm render}$ & gap & "
           "$p_{\\rm sgn}$ & flags \\\\")
    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: 与 X1 同源（results/l3_delta_full/ + 90 份 per-cell CSV, N=40/格）",
        "% X1 主表按 (ceiling,density) 折叠 z_t；本表把 6×3×5 = 90 格全展开。",
        "% longtable 不可被 \\resizebox 缩放，故用 \\footnotesize + \\tabcolsep 控宽。",
        "% （2026-10-10 实测：本表仅溢出 15pt；93.5pt 的那处是 tab_l3_06_blindband_grid，"
        " 与本表无关，勿误改本表字号 —— \\scriptsize 会让 90 行明细过小且并不收窄溢出）",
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
# Table X2 · L3-10  第二平台站位 $h_2$ 扫描（两朝向，ceiling=40 不掺可行性）
#
# md 只列了 7 档 offset 且未注明 $z_t$；实测数据有 **9 档** 且两 $z_t$ 数值不同，
# md 取的是 $z_t=10$ 列。本表导出 **9 档全量**，并在脚注明确该口径差异。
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
        # 注意字段名是 max_abs —— 逐场景最大绝对偏差，不是均值（与 X1 的
        # mean_abs_gap 不同，那里的字段名本身就带 mean_ 前缀）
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
    check("X2 L2 / max_abs 由 rows 重算一致", maxdev <= TOL, "max dev=%.2e" % maxdev)

    # md 死区行 @ z_t=10。md 该表全书 3 位小数，故 nd=3（不是 4）
    dead = {("down", 0.0, 10.0): ("X2·md down geom", "X2_down_geom_z10", "X2·md down rend", "X2_down_render_z10"),
            ("up", 0.0, 10.0): ("X2·md up geom", "X2_up_geom_z10", "X2·md up rend", "X2_up_render_z10")}
    for k, (ng, kg, nr, kr) in dead.items():
        c = grid.get(k)
        if c is None:
            check(ng, False, "cell missing")
            continue
        check_md(ng, c["L2_geom_mean"], MD_FIXTURES[kg], nd=3)
        check_md(nr, c["L2_render_mean"], MD_FIXTURES[kr], nd=3)

    # D6 判据复算：down 有效 ⟺ h2 > z_t；up 有效 ⟺ h2 < z_t
    z10_ok = True
    for o in sorted({float(r["offset"]) for r in h2["agg"]}):
        dn = grid.get(("down", o, 10.0))
        up = grid.get(("up", o, 10.0))
        if dn is None or up is None:
            continue
        # down 在 offset>0 时应退化（L2 显著 < 1），up 在 offset<0 时应退化
        if o > 0 and float(dn["L2_geom_mean"]) > 0.9:
            z10_ok = False
        if o < 0 and float(up["L2_geom_mean"]) > 0.9:
            z10_ok = False
    check("X2 D6·两侧只在各自半空间有效", z10_ok, "")

    csv_path = os.path.join(TAB, "tab_x2_h2_scan.csv")
    write_csv(csv_path, ["orient", "offset_h2_minus_zt_m", "z_t_m",
                         "L2_geom", "L2_render", "max_abs_render_vs_geom",
                         "D4_pass", "n_scenes"], csv_rows)

    offs = sorted({r[1] for r in csv_rows if abs(r[2] - 10.0) < 1e-9})
    ORI = ["down", "up"]
    tex = [
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_p4/l3_p4_h2.json (ceiling=40, 可行性门不掺入)",
        "% 行为 z_t=10 m；z_t=15 m 与全 36 格见 tab_x2_h2_scan.csv",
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
# Table X3 · L3-05  第二视角独有增益（D5）
#
# md §5.5 的 0.2267 / 0.4010 两数在此落地。数据源为同一
# l3_05_height_diverse.json 的 D5_detail，并由 2560 行 rows 重算交叉校验。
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
    check("X3 UAV2 独有贡献由 rows 重算一致", maxdev <= TOL, "max dev=%.2e" % maxdev)

    # md 的两个加粗数
    for want_z, key in ((10.0, "X3_uav2_unique_z10"), (15.0, "X3_uav2_unique_z15")):
        cand = [r for r in csv_rows if abs(r[0] - want_z) < 1e-9 and r[1] > 0]
        if not cand:
            check("X3·md z_t=%g" % want_z, False, "cell missing")
            continue
        check_md("X3·md z_t=%g" % want_z, max(r[3] for r in cand), MD_FIXTURES[key])

    # D5 判据：所有计入门的姿态必须通过；上视不计入且低于同高镜像
    counted = [r for r in csv_rows if r[6]]
    check("X3 D5·计入格全部通过", all(r[5] for r in counted),
          "%d/%d" % (sum(1 for r in counted if r[5]), len(counted)))
    upward = [r for r in csv_rows if r[1] < 0]
    check("X3 caveat·上视低于同高镜像",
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
        "% 自动生成 by gen_l3_tables.py —— 请勿手改",
        "% 源: results/l3_p5/l3_05_height_diverse.json (D5_detail + 2560 rows)",
        "% 控宽（2026-10-10）：6 列含长文本单元格，10pt 下溢出 20.7pt，降一档字号。",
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
# P4 falsifier fixtures · Discussion 三条 falsifier 尾句（2026-10-08）
#   骨架 Discussion 的 <<NEED-L3-04/08/12>> 三条尾句引用了两组 P4 数字，按红线 6
#   的精神一并纳入机器闭锁：必须由 rows 级重算，与证据 agg 对齐，不得手打。
#     L3-04 clearance（ceiling=8）：z_t=10/15 各 11 档，L2@bestFeasible 恒 1.0，
#           可行率端点单调降（z=10: 0.3187->0.2687；z=15: 0.3208->0.2812）。
#     L3-08 pitch（ceiling=8）：35/45/55/65/75 全档 L2_render=L2_geom=1.0。
# --------------------------------------------------------------------------- #
P4_CLEARANCE_ENDPOINTS = {10.0: (0.3187, 0.2687), 15.0: (0.3208, 0.2812)}


def p4_falsifier_fixtures() -> None:
    clr = load_json(os.path.join(EV, "l3_p4", "l3_p4_clearance.json"))
    pit = load_json(os.path.join(EV, "l3_p4", "l3_p4_pitch.json"))

    # --- L3-04 clearance：L2 不变 + 可行率端点/单调性 ---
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
        check("P4·L3-04 feas 端点 %.4f->%.4f (z=%g)" % (feas_lo, feas_hi, z),
              abs(round(seq[0], 4) - feas_lo) <= 1e-4
              and abs(round(seq[-1], 4) - feas_hi) <= 1e-4,
              "recomputed=%.4f->%.4f" % (seq[0], seq[-1]))
        check("P4·L3-04 feas 随 clearance 单调降 (z=%g)" % z,
              all(seq[i] >= seq[i + 1] - 1e-12 for i in range(len(seq) - 1)),
              "%.4f->%.4f" % (seq[0], seq[-1]))

    # --- L3-08 pitch：全档 L2 与几何基线一致 ---
    for z in (10.0, 15.0):
        g: dict[float, list] = {}
        for r in pit["rows"]:
            if float(r["z_t"]) == z:
                g.setdefault(round(float(r["pitch"]), 4), []).append(r)
        ps = sorted(g)
        ok = all(abs(float(r["L2_render"]) - 1.0) <= 1e-9
                 and abs(float(r["L2_geom"]) - 1.0) <= 1e-9
                 for p in ps for r in g[p])
        check("P4·L3-08 pitch 全档 L2=1.0 (z=%g)" % z,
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
        # X1 / X2 新增源（X3 复用上面的 l3_05_height_diverse.json）
        os.path.join(EV, "l3_delta_full", "l3_delta_summary.json"),
        os.path.join(EV, "l3_p4", "l3_p4_h2.json"),
        # Discussion falsifier 尾句来源（2026-10-08）
        os.path.join(EV, "l3_p4", "l3_p4_clearance.json"),
        os.path.join(EV, "l3_p4", "l3_p4_pitch.json"),
    ]
    missing = [p for p in need if not os.path.exists(p)]
    if missing:
        print("[ERROR] 证据文件缺失:")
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
    print("稿① L3 章节表格导出")
    print("=" * 66)

    results = [
        table_x1(x1_summary),   # ← 主结果，md §5.3 的六个数字在此闭环
        table_x1_detail(),      # ← X1 的 90 行明细（附录，longtable）；依赖上面先跑
        table_x2(x2_h2),
        table_x3(d5),
        table_3(d11),
        table_6(d5),
        table_7(d6),
        table_12(dt, dtr),
    ]

    # P4 falsifier 尾句的 rows 级闭锁（不产出表，只登记 checks）
    p4_falsifier_fixtures()

    print()
    print("%-24s %-46s" % ("表", "CSV 产物"))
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
        "_doc": "稿① L3 章节四张表的来源登记（Table 3/6/7/12）",
        "generator": "gen_l3_tables.py",
        "tolerance": TOL,
        "sources": {p: sha256(p) for p in need},
        "outputs": [os.path.basename(r[1]) for r in results]
                   + [os.path.basename(r[1])[:-4] + ".tex" for r in results],
        "checks": [{"name": n, "pass": bool(o), "detail": d} for n, o, d in CHECKS],
        # md §5.3 正文加粗定稿值：导出结果必须与其逐项吻合，否则不得回填正文
        "md_fixtures": MD_FIXTURES,
        "extra": EXTRA_PROV,
        "red_lines": [
            "红线6: 主表数字全部由 rows 级原始证据重算导出, 未手打",
            "口径红线: L3-12 解析列(独立近似) 与 渲染层复核列(联合) 分列隔离, 不混排",
            "双口径同报: 凡渲染侧数值必并列几何侧",
            "★P0 口径红线: Δ(Eq.eq:delta, 极值) 与 Δ̄(Eq.eq:bardelta, 非极值) "
            "分列共存、绝不可互换; 非负性仅适用于 Δ, 不得外推到 Δ̄(实测 15 格为负)",
        ],
    }
    prov_path = os.path.join(PROV, "l3_tables_provenance.json")
    with io.open(prov_path, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)

    # md 定稿闭环：三张新表必须覆盖正文 §5.3 的全部加粗数字
    print()
    print("md §5.3 定稿数字闭环: %d/%d" % (
        sum(1 for n, o, _ in CHECKS if o and n.startswith(("X1·md", "X2·md", "X3·md"))),
        len([1 for n, _, _ in CHECKS if n.startswith(("X1·md", "X2·md", "X3·md"))])))
    for n, o, d in CHECKS:
        if n.startswith(("X1·md", "X2·md", "X3·md")):
            print("  %s %-26s %s" % ("[OK]  " if o else "[FAIL]", n, d))

    print()
    print("-" * 72)
    nok = sum(1 for _, o, _ in CHECKS if o)
    print("自检: %d/%d PASS" % (nok, len(CHECKS)))
    for n, o, d in CHECKS:
        print("  %s %-40s %s" % ("[OK]  " if o else "[FAIL]", n, d))
    print("provenance ->", prov_path)

    return 0 if nok == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
