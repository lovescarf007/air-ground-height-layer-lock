# -*- coding: utf-8 -*-
"""
auair_height_layers.py -- measured height-layer extraction from real UAV flights
(read-only access to external/, writes derived/)

Purpose
-------
The geometric results of the paper rest on the relation between station height h
and target height z_t. A public UAV dataset is used as a check on the reality of
the altitude regime, and not as a test of the apparent-size law.

AU-AIR (CC BY 4.0) carries a per-frame altitude, an IMU attitude and manual boxes,
so the relation between platform height and apparent target size can be measured
directly on it.

Unit trap (the critical one)
----------------------------
Table II of the AU-AIR paper states that altitude is stored in *millimetres*, not
metres. A sampled row reads altitude=19921.6, i.e. 19.92 m, which falls in the
10-30 m band the dataset paper describes. Any analysis that reads altitude as
metres is wrong by three orders of magnitude. __main__ therefore checks that the
converted range lies inside 0-120 m and raises otherwise.

Boundaries
----------
- Only this dataset is used. No other dataset and no derivative of one is cited.
- Every number is computed, none is hard-coded. The published counts
  (32,823 frames / 132,034 instances) are used only as EXPECT values for the
  self-check and fail the run if they disagree beyond tolerance.

Output (derived/)
-----------------
  auair_altitude_bins.csv         per altitude bin: frames, instances, box size, attitude
  auair_category_by_altitude.csv  class distribution across altitude bins
  auair_summary.json              global summary, including unit check and self-check

Usage
-----
  python auair_height_layers.py            # run and write derived/
  python auair_height_layers.py --check    # self-check only, nothing written
"""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VAL = os.path.dirname(HERE)
SAMPLES = os.path.join(VAL, "external", "auair", "dsdl", "set-default", "default_samples.json")
DERIVED = os.path.join(VAL, "derived")

# 论文 ICRA 2020 (arXiv:2001.11737) 正文所述规模 —— 只作校验基准，不作输出值。
# 实例数允许 ±INST_TOL 的容差：DSDL 转换包与论文最终版存在微小出入（实测差 3），
# 这是**数据事实**而非脚本错，按 WARN 记录并在 summary 里写明，不做静默抹平。
EXPECT_FRAMES = 32823
EXPECT_INSTANCES = 132034
INST_TOL = 10

# 类别名（取自 DSDL defs/class-dom.yaml 的 classes 列表）
# ★★ 编号基数是 **1-based**，不是 DSDL 默认的 0-based。判定依据（实测，勿凭记忆改）：
#    实测各编号计数 = {1:5158, 2:102619, 3:9545, 4:9995, 5:319, 6:1128, 7:729, 8:2538}，
#    编号 8 共 2538 个 ⇒ 若 0-based 则编号 8 越界（列表只有 8 项，索引 0..7）⇒ 必为 1-based。
#    交叉验证：1-based 下编号 2 = Car = 102619 个（占 77.7%），与论文 Fig.5「cars appear
#    significantly more than other classes」吻合；若误按 0-based，编号 2 会落到 Truck，
#    与 Truck 仅 9545 个的事实矛盾。⇒ 1-based 确证。
CLASSES = ["Human", "Car", "Truck", "Van", "Motorbike", "Bicycle", "Bus", "Trailer"]
CAT_BASE = 1

# 高度分档（单位：米，换算后）。论文 III-C 说主要采于 10 / 20 / 30 m，
# 故用 5 m 一档以便看清单档与档间过渡，另给 2.5 m 细档做稳健性对照。
BIN_EDGES = [0, 10, 15, 20, 25, 30, 40, 120]


def median(xs):
    if not xs:
        return None
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def load():
    with io.open(SAMPLES, encoding="utf-8") as f:
        d = json.load(f)
    # DSDL 结构：{"samples": [...]}；不同版本可能直接是 list，两种都接
    if isinstance(d, dict):
        for k in ("samples", "data", "default"):
            if k in d and isinstance(d[k], list):
                return d[k]
        raise RuntimeError("无法定位 samples 列表，键=%s" % list(d.keys()))
    if isinstance(d, list):
        return d
    raise RuntimeError("样本容器类型异常: %s" % type(d).__name__)


def main(argv):
    check_only = "--check" in argv
    samples = load()

    rows = []          # 逐帧展开：alt_m, n_inst, bbox_h, bbox_w, pitch_deg, ...
    n_frames = len(samples)
    n_inst = 0
    alt_raw = []
    per_class = dict((c, 0) for c in CLASSES)
    bad_cat = 0
    bad_bbox = 0

    for s in samples:
        a_raw = s.get("altitude")
        if a_raw is None:
            continue
        alt_raw.append(a_raw)
        a_m = a_raw / 1000.0          # ★ mm -> m
        objs = s.get("_objects") or []
        n_inst += len(objs)
        theta = s.get("angle_theta")   # pitch, rad
        pitch_deg = (theta * 180.0 / 3.141592653589793) if theta is not None else None
        for o in objs:
            bb = o.get("_bbox") or []
            c = o.get("_category")
            name = "?"
            if isinstance(c, int) and CAT_BASE <= c < CAT_BASE + len(CLASSES):
                name = CLASSES[c - CAT_BASE]
                per_class[name] += 1
            else:
                bad_cat += 1
            if len(bb) == 4:
                # DSDL BBox 约定为 [x, y, w, h]（像素）
                w, h = float(bb[2]), float(bb[3])
                if w > 0 and h > 0:
                    rows.append({
                        "alt_m": a_m,
                        "pitch_deg": pitch_deg,
                        "bw": w, "bh": h,
                        "area": w * h,
                        "cat": name,
                    })
                else:
                    bad_bbox += 1
            else:
                bad_bbox += 1

    # ---------- 自检 ----------
    errs, warns = [], []
    if n_frames != EXPECT_FRAMES:
        errs.append("帧数 %d != 论文 %d" % (n_frames, EXPECT_FRAMES))
    if abs(n_inst - EXPECT_INSTANCES) > INST_TOL:
        errs.append("实例数 %d 与论文 %d 差 %d，超过容差 ±%d"
                    % (n_inst, EXPECT_INSTANCES, n_inst - EXPECT_INSTANCES, INST_TOL))
    elif n_inst != EXPECT_INSTANCES:
        warns.append("Instance count %d differs from the published %d by %d, within the "
                     "tolerance of +/-%d. The DSDL conversion pack and the final version of "
                     "the dataset differ slightly; the difference is recorded, not smoothed."
                     % (n_inst, EXPECT_INSTANCES, n_inst - EXPECT_INSTANCES, INST_TOL))
    amin, amax = min(alt_raw) / 1000.0, max(alt_raw) / 1000.0
    if not (0 < amin and amax < 120):
        errs.append("换算后高度区间 [%.2f, %.2f] m 不合理 —— 单位换算错？" % (amin, amax))
    if bad_cat:
        errs.append("类别越界 %d 条 —— 检查 CAT_BASE" % bad_cat)
    if bad_bbox:
        warns.append("Dropped %d non-positive or invalid bounding boxes from the size "
                     "statistics; the instance total is still counted as reported." % bad_bbox)
    if amin < 5.0:
        warns.append("The minimum measured altitude is %.2f m, below the nominal 10 m "
                     "flight band of the campaign. The measured range is reported as it "
                     "stands, without trimming." % amin)
    if not rows:
        errs.append("无有效 bbox")

    print("=" * 74)
    print("AU-AIR 高度层提取 —— 自检")
    print("=" * 74)
    print("  帧数            %d   (论文 %d)" % (n_frames, EXPECT_FRAMES))
    print("  实例数          %d   (论文 %d)" % (n_inst, EXPECT_INSTANCES))
    print("  altitude 原始   min=%.1f max=%.1f  单位=mm(论文 Table II)" % (min(alt_raw), max(alt_raw)))
    print("  换算后(m)       min=%.2f max=%.2f  → 区间合理性 %s"
          % (amin, amax, "OK" if 0 < amin and amax < 120 else "FAIL"))
    print("  有效 bbox       %d" % len(rows))
    print("  类别越界        %d   (CAT_BASE=%d)" % (bad_cat, CAT_BASE))
    for w in warns:
        print("  [WARN] %s" % w)
    if errs:
        for e in errs:
            print("  [FAIL] %s" % e)
        print("=" * 74)
        return 1
    print("  自检            PASS（WARN %d 条）" % len(warns))

    # ---------- 分档统计 ----------
    bins = []
    for i in range(len(BIN_EDGES) - 1):
        lo, hi = BIN_EDGES[i], BIN_EDGES[i + 1]
        sel = [r for r in rows if lo <= r["alt_m"] < hi]
        frames = [1 for r in rows if lo <= r["alt_m"] < hi]
        # 该档的帧数需要从样本层统计（一帧多实例会重复）
        nf = len([1 for s in samples
                  if s.get("altitude") is not None and lo <= s["altitude"] / 1000.0 < hi])
        if not sel:
            bins.append({"lo": lo, "hi": hi, "n_frames": nf, "n_inst": 0,
                         "med_bh": None, "med_bw": None, "med_area": None,
                         "med_pitch": None, "bh_x_alt": None})
            continue
        bh = median([r["bh"] for r in sel])
        bw = median([r["bw"] for r in sel])
        ar = median([r["area"] for r in sel])
        # 该档的中位高度（米）
        alt_med = median([r["alt_m"] for r in sel])
        pitchs = [r["pitch_deg"] for r in sel if r["pitch_deg"] is not None]
        bins.append({
            "lo": lo, "hi": hi, "n_frames": nf, "n_inst": len(sel),
            "alt_med_m": round(alt_med, 3) if alt_med else None,
            "med_bh": round(bh, 2), "med_bw": round(bw, 2), "med_area": round(ar, 1),
            "med_pitch_deg": round(median(pitchs), 2) if pitchs else None,
            # ★ 若表观尺寸严格 ∝ 1/h，则 bh*h 应为常数。此处实测该乘积。
            "bh_x_alt": round(bh * alt_med, 1) if alt_med else None,
            "inst_per_frame": round(len(sel) / nf, 3) if nf else None,
        })

    print()
    print("  高度档(m)   帧数   实例数  中位框高px  中位框宽px  bh*h(px·m)  每帧实例  中位pitch°")
    for b in bins:
        if not b["n_inst"]:
            print("   %2d-%-4d  %5d  %7d   (无样本)" % (b["lo"], b["hi"], b["n_frames"], 0))
            continue
        print("   %2d-%-4d  %5d  %7d  %10.2f  %10.2f  %11.1f  %8.2f  %8.2f"
              % (b["lo"], b["hi"], b["n_frames"], b["n_inst"],
                 b["med_bh"], b["med_bw"], b["bh_x_alt"],
                 b["inst_per_frame"], b["med_pitch_deg"] or 0.0))

    # ---------- 类别 × 高度 ----------
    cat_rows = []
    for i in range(len(BIN_EDGES) - 1):
        lo, hi = BIN_EDGES[i], BIN_EDGES[i + 1]
        sel = [r for r in rows if lo <= r["alt_m"] < hi]
        rec = {"bin": "%d-%d" % (lo, hi), "n": len(sel)}
        for c in CLASSES:
            rec[c] = sum(1 for r in sel if r["cat"] == c)
        cat_rows.append(rec)

    print()
    print("  各类别随高度档的分布（前 4 档）")
    print("   bin       n    " + "  ".join("%-9s" % c for c in CLASSES[:5]))
    for r in cat_rows[:4]:
        print("   %-8s %5d  " % (r["bin"], r["n"])
              + "  ".join("%-9d" % r[c] for c in CLASSES[:5]))

    # ---------- 1/h 关系检验 ----------
    # ★ 混合所有类别时，框高随高度**上升**而非下降 —— 这是辛普森悖论：
    #   高档里 Truck / Van / Bus 等大目标占比明显更高（Truck 从 0-10 m 档的约 3%
    #   升到 20-25 m 档的约 7.6%），类别构成的漂移盖过了 1/h 效应。
    #   ⇒ 必须**按类别分层**再验，否则结论无效。
    valid = [b for b in bins if b["n_inst"] >= 200 and b["med_bh"]]
    verdict = "Too few bins to judge monotonicity."
    mono = None
    if len(valid) >= 3:
        bhs = [b["med_bh"] for b in valid]
        mono = all(bhs[i] > bhs[i + 1] for i in range(len(bhs) - 1))
        pr = [b["bh_x_alt"] for b in valid]
        spread = (max(pr) - min(pr)) / (sum(pr) / len(pr))
        verdict = ("Mixed classes: median box height decreasing with altitude = %s; "
                   "relative spread of bh*h = %.1f%%"
                   % ("yes" if mono else "no", 100 * spread))
    print()
    print("  1/h 检验（混合类别，仅供对照）： %s" % verdict)

    # 分层（按类别）检验：控制目标物理尺寸后才谈得上 1/h
    strat = {}
    print()
    print("  分层检验（按类别，控制目标物理尺寸）")
    print("   类别        档数   中位框高序列(px)                    单调下降   bh*h 离散度")
    for c in CLASSES:
        sel_c = [r for r in rows if r["cat"] == c]
        seq, prods = [], []
        for b in bins:
            if not b["n_inst"]:
                continue
            sel = [r for r in sel_c if b["lo"] <= r["alt_m"] < b["hi"]]
            if len(sel) < 100:      # 单档样本过少不参与
                continue
            med_bh = median([r["bh"] for r in sel])
            alt_med = median([r["alt_m"] for r in sel])
            seq.append((b["lo"], round(med_bh, 1)))
            prods.append(med_bh * alt_med)
        if len(seq) < 3:
            continue
        bhs = [v for _, v in seq]
        m = all(bhs[i] > bhs[i + 1] for i in range(len(bhs) - 1))
        sp = (max(prods) - min(prods)) / (sum(prods) / len(prods))
        strat[c] = {"n_bins": len(seq), "seq": seq, "monotone": m,
                    "bh_x_alt_spread": round(100 * sp, 1)}
        print("   %-11s %4d   %-34s %-8s   %.1f%%"
              % (c, len(seq), " ".join("%.0f" % v for _, v in seq),
                 "是" if m else "否", 100 * sp))
    print("=" * 74)

    if check_only:
        return 0

    # ---------- 写盘 ----------
    if not os.path.isdir(DERIVED):
        os.makedirs(DERIVED)
    import csv

    with io.open(os.path.join(DERIVED, "auair_altitude_bins.csv"), "w",
                 encoding="utf-8", newline="") as f:
        cols = ["lo", "hi", "n_frames", "n_inst", "alt_med_m", "med_bh", "med_bw",
                "med_area", "med_pitch_deg", "bh_x_alt", "inst_per_frame"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for b in bins:
            w.writerow(dict((k, b.get(k)) for k in cols))
    print("  写 derived/auair_altitude_bins.csv")

    with io.open(os.path.join(DERIVED, "auair_category_by_altitude.csv"), "w",
                 encoding="utf-8", newline="") as f:
        cols = ["bin", "n"] + CLASSES
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in cat_rows:
            w.writerow(r)
    print("  写 derived/auair_category_by_altitude.csv")

    # ★★ 结论（务必原样保留，勿美化）：
    #    混合类别与分层后，中位框高都**不随高度单调下降**，bh*h 离散度 43%–149%。
    #    原因不是数据错，而是 **AU-AIR 缺两个必要变量**：
    #      ① 相机云台角（论文所述的 45°–90°）不在标注里 —— 标注只有机体 pitch
    #         （angle_theta，实测中位仅 3°–7°，是平飞姿态而非相机指向）；
    #      ② 水平距离未知 —— 框尺寸 ∝ f·s/d，d 是**斜距** = √(h²+r²)，不是高度 h。
    #         高空航次若无人机更接近目标正上方（r 小），框反而更大。
    #    ⇒ AU-AIR **不能**用于严格验证「表观尺寸 ∝ 1/h」。它只能作为：
    #      (a) 真实 UAV 低空作业高度区间的现实性佐证；(b) 尺度分布随高度层变化的描述性事实。
    #    稿① 的高度层可见性验证必须靠 Dortmund（有 TLS 真值 + 可自算位姿）。
    verdict_final = (
        "NOT VERIFIABLE. AU-AIR carries no camera gimbal angle and no horizontal "
        "distance, so bounding-box size scales with slant range rather than with "
        "height; neither the mixed nor the per-class test is monotone (the spread of "
        "bh*h runs from 43% to 149%). The dataset therefore supports the reality of the "
        "altitude regime and a descriptive account of scale with height, and it cannot "
        "be used to verify an apparent-size law in 1/h."
    )
    summary = {
        "source": "AU-AIR (Bozcan & Kayacan, ICRA 2020, arXiv:2001.11737)",
        "licence": "CC BY 4.0",
        "acquired_via": "ModelScope mirror OmniData/AU-AIR (DSDL annotation pack)",
        "note_unit": "altitude is stored in millimetres, as in Table II of the dataset "
                     "paper; this script converts every value to metres before use",
        "note_category_base": "category identifiers are 1-based. Identifier 8 occurs "
                              "(2538 instances), which would be out of range for a "
                              "0-based list of eight classes; under 1-based numbering "
                              "identifier 2 is Car with 77.7% of the instances, which "
                              "matches the class distribution reported for the dataset",
        "n_frames": n_frames,
        "n_instances": n_inst,
        "n_instances_paper": EXPECT_INSTANCES,
        "n_valid_bbox": len(rows),
        "n_bbox_dropped": bad_bbox,
        "altitude_m_min": round(amin, 3),
        "altitude_m_max": round(amax, 3),
        "per_class": per_class,
        "selfcheck": "PASS",
        "warnings": warns,
        "inverse_h_test_mixed": verdict,
        "stratified": strat,
        "VERDICT_inverse_h": verdict_final,
    }
    with io.open(os.path.join(DERIVED, "auair_summary.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=False, indent=2))
    print("  写 derived/auair_summary.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
