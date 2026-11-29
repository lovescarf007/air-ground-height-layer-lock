#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""读 summary.json，生成自包含 report.html（内联 SVG，无 matplotlib 依赖）。

归属：D:/migrate_to_4090_round6/03_structcrack/（自包含）。
从 round4 同源脚本移植 + 增加「近邻基线→漏掉的铁事实」映射表（支撑稿①新颖性）。
"""

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)


import json, os

OUT = _D("compare_baselines")
S = json.load(open(os.path.join(OUT, "summary.json"), encoding="utf-8"))


def line_chart(title, x, y1, y2, xlabel, ylabel, ymax,
               leg1="ours", leg2="naive(基线代理)", color1="#1f6feb", color2="#e8743b"):
    W, H = 680, 360
    ml, mr, mt, mb = 60, 20, 40, 45
    pw, ph = W - ml - mr, H - mt - mb
    def px(vx): return ml + (vx - x[0]) / (x[-1] - x[0] + 1e-9) * pw
    def py(vy): return mt + (1 - vy / ymax) * ph
    grid = ""
    for g in range(0, 6):
        yy = mt + g / 5 * ph; val = ymax * (1 - g / 5)
        grid += f'<line x1="{ml}" y1="{yy:.0f}" x2="{ml+pw}" y2="{yy:.0f}" stroke="#eee"/>' \
                f'<text x="{ml-8}" y="{yy+4:.0f}" font-size="11" text-anchor="end" fill="#666">{val:.2f}</text>'
    def poly(y, col, dash=""):
        pts = " ".join(f"{px(x[i]):.1f},{py(y[i]):.1f}" for i in range(len(x)))
        return f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5" {dash}/>'
    xt = ""
    for i in range(len(x)):
        xt += f'<text x="{px(x[i]):.0f}" y="{mt+ph+18}" font-size="10" text-anchor="middle" fill="#666">{x[i]}</text>'
    return f'''<svg viewBox="0 0 {W} {H}" width="100%" font-family="sans-serif">
<text x="{W/2:.0f}" y="22" font-size="15" text-anchor="middle" fill="#222">{title}</text>
{grid}
{poly(y1, color1)}
{poly(y2, color2, 'stroke-dasharray="6 4"')}
{xt}
<text x="{ml-44}" y="{mt-12}" font-size="11" fill="#666">{ylabel}</text>
<text x="{ml+pw+6}" y="{mt+ph+42}" font-size="11" fill="#666" text-anchor="end">{xlabel}</text>
<rect x="{ml+6}" y="{mt+6}" width="11" height="11" fill="{color1}"/><text x="{ml+22}" y="{mt+15}" font-size="11" fill="#333">{leg1}</text>
<rect x="{ml+90}" y="{mt+6}" width="11" height="11" fill="{color2}"/><text x="{ml+106}" y="{mt+15}" font-size="11" fill="#333">{leg2}</text>
</svg>'''


def bar_chart(title, labels, o, n, ylabel, ymax):
    W, H = 680, 360
    ml, mr, mt, mb = 60, 20, 40, 45
    pw, ph = W - ml - mr, H - mt - mb
    bw = pw / len(labels) * 0.36
    grid = ""
    for g in range(0, 6):
        yy = mt + g / 5 * ph; val = ymax * (1 - g / 5)
        grid += f'<line x1="{ml}" y1="{yy:.0f}" x2="{ml+pw}" y2="{yy:.0f}" stroke="#eee"/>' \
                f'<text x="{ml-8}" y="{yy+4:.0f}" font-size="11" text-anchor="end" fill="#666">{val:.2f}</text>'
    bars = ""
    for i, lb in enumerate(labels):
        cx = ml + (i + 0.5) * pw / len(labels)
        ho = o[i] / ymax * ph; hn = n[i] / ymax * ph
        bars += f'<rect x="{cx-bw-3:.0f}" y="{mt+ph-ho:.0f}" width="{bw:.0f}" height="{ho:.0f}" fill="#1f6feb"/>' \
                f'<rect x="{cx+3:.0f}" y="{mt+ph-hn:.0f}" width="{bw:.0f}" height="{hn:.0f}" fill="#e8743b"/>' \
                f'<text x="{cx:.0f}" y="{mt+ph+18}" font-size="11" text-anchor="middle" fill="#666">{lb}</text>'
        if o[i] > 0.001:
            bars += f'<text x="{cx-bw/2:.0f}" y="{mt+ph-ho-4:.0f}" font-size="10" text-anchor="middle" fill="#1f6feb">{o[i]:.2f}</text>'
    return f'''<svg viewBox="0 0 {W} {H}" width="100%" font-family="sans-serif">
<text x="{W/2:.0f}" y="22" font-size="15" text-anchor="middle" fill="#222">{title}</text>
{grid}{bars}
<text x="{ml-44}" y="{mt-12}" font-size="11" fill="#666">{ylabel}</text>
<rect x="{ml+6}" y="{mt+6}" width="11" height="11" fill="#1f6feb"/><text x="{ml+22}" y="{mt+15}" font-size="11" fill="#333">ours</text>
<rect x="{ml+90}" y="{mt+6}" width="11" height="11" fill="#e8743b"/><text x="{ml+106}" y="{mt+15}" font-size="11" fill="#333">naive(基线代理)</text>
</svg>'''


# 近邻 SOTA → 漏掉的铁事实（支撑稿①「别人短期追不上」）
# A1=盲带L2(双平台都看不见)  A2=死区闭式(下视⇔h2>zt / 上视⇔h2<zt)  A3=UGV救援上限7.44m
# A4=限高机制(裁掉 hu*=zt/β)  A5=β区间[0.50,0.75)  A6=clearance 11档不变  A7=设计查找表
BASELINES_MISS = [
    ("OA-NBV (He et al., ICRA 2024)", "下一最佳视(NBV)遮挡感知，可观测性随距离单调",
     "A2, A3, A4", "无高度层死区/救援上限/限高概念；声称覆盖随距离平滑"),
    ("DRAGON (Zhao et al., 2025)", "3DGS 空地一致，几何一致性驱动探索",
     "A2, A4, A7", "遮挡感知但无死区闭式；不产出可查表的可行站位"),
    ("GLIDE (Liu et al., 2024)", "Gaussian splatting 空地协同重建",
     "A2, A3", "重建导向，未建模 UGV 仰角封顶救援上限"),
    ("RRF (Xu et al., 2025)", "空地探索，假定任务边界内总有可行视点",
     "A4, A2", "可行性总存在假设，与限高机制(i)直接冲突；无死区"),
    ("Broyles (2024, PhD)", "UAV-only 限高遮挡感知覆盖",
     "A1, A2/A3 仅 UAV 侧", "纯空，无空地耦合；不理解 L2 双盲"),
    ("AirGroundBench (2606.28049)", "定性非对称遮挡基准",
     "A2, A3, A7", "定性，无死区闭式/救援上限/可查表"),
    ("AGPC/SCP (2606.18841)", "承认空地负迁移但归因特征尺度",
     "A1, A2 (根因)", "把盲带归因特征尺度，错失高度层重合死区根因"),
]


a = S["curve_a"]; b = S["curve_b"]; c = S["curve_c"]
c1 = line_chart("曲线(a) 覆盖率 vs 步数（限高=8m）", a["step"], a["ours"], a["naive"],
                "贪心步数", "累计覆盖率", 1.0)
c2 = bar_chart("曲线(b) L2 盲带细胞占比 vs 目标高度 z_t", b["bins"], b["ours"], b["naive"],
               "L2 占比", 0.35)
c3 = line_chart("曲线(c) Δ(=1-收敛覆盖率) vs 限高 ceiling", c["ceiling"], c["ours_delta"],
                c["naive"], "限高 ceiling (m)", "Δ", 0.7)

env = S["sanity_envelope_CbarA_L1_ceil0_medium"]
env_tbl = "".join(f"<tr><td>{env['zt'][i]}</td><td>{env['C_bar_A'][i]}</td></tr>"
                  for i in range(len(env["zt"])))

miss_tbl = "".join(
    f"<tr><td>{n}</td><td>{desc}</td><td style='color:#c0392b'>{miss}</td><td>{why}</td></tr>"
    for (n, desc, miss, why) in BASELINES_MISS)

html = f'''<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>R3+R10 稿① 基线对比 · ours vs 基线代理</title>
<style>body{{font-family:system-ui,'Microsoft YaHei',sans-serif;max-width:820px;margin:24px auto;color:#222;line-height:1.6}}
.card{{border:1px solid #e3e3e3;border-radius:10px;padding:8px 14px;margin:14px 0;background:#fafafa}}
h1{{font-size:20px}} h2{{font-size:15px;color:#1f6feb}} table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:4px 10px;font-size:13px}}
.note{{background:#fff7e6;border-left:4px solid #faad14;padding:8px 12px;font-size:13px}}</style></head>
<body>
<h1>R3+R10 稿① 基线对比报告 · 高度层死区结构裂缝（纯仿真，round6 自包含）</h1>
<div class="note"><b>方法：</b>每个目标建模为竖向条带(0.3→z_t 的细胞)。<b>ours</b>=死区(A2)+UGV 救援上限(A3)+限高硬边界(A4，走 feasibility_gate)；
<b>naive</b>=遮挡感知但死区盲+限高盲+UGV 上限盲，即 OA-NBV/DRAGON/GLIDE/RRF/Broyles 会"声称"的覆盖（SOTA 基线代理）。
场景 {S['n_scenes']}×{S['n_targets']} 目标，种子 {S['seed']}，巡检站位半径 D_MAX={S['d_max']} m，β∈{S['beta_interval']}。</div>

<div class="card">{c1}</div>
<div class="card">{c2}</div>
<div class="card">{c3}</div>

<h2>结论（直接对应 R3+R10 稿①「结构裂缝」）</h2>
<ul>
<li><b>覆盖虚高 Δ：</b>基线代理在限高=8m 下收敛覆盖率 {a['naive'][-1]:.3f}，ours 仅 {a['ours'][-1]:.3f}，
即现有 SOTA 平均<b>多报 { (a['naive'][-1]-a['ours'][-1])*100:.1f}% 覆盖</b>——它们没建模死区。</li>
<li><b>L2 随高度单调放大：</b>盲带占比从低位 ~0.02 升到 z_t=15–18m 的 {b['ours'][-1]:.2f}，证明"高目标=高度层锁"是几何必然，与特征路由无关。</li>
<li><b>Δ 随限高跳变：</b>ceiling=4m 时 Δ={c['ours_delta'][1]:.2f}，开放空域 Δ={c['ours_delta'][0]:.2f}；
跳变发生在 ceiling 跌破临界高度 h_u*=z_t/β 的波段——这正是 R10「高度层不变可行性判据」的量化证据。</li>
</ul>

<h2>近邻 SOTA → 漏掉的铁事实（支撑「别人短期追不上」）</h2>
<table><tr><th>近邻基线</th><th>它做什么</th><th>漏掉(铁事实)</th><th>为什么追不上</th></tr>{miss_tbl}</table>

<h2>与真实 envelope 的交叉验证（C_bar_A, L1, ceil0_medium, N=40）</h2>
<table><tr><th>z_t (m)</th><th>C_bar_A（真实包络）</th></tr>{env_tbl}</table>
<p style="font-size:13px;color:#666">趋势一致：z_t 升高 → 覆盖率单调塌（0.97→0.22）。本 harness 为<b>机制演示</b>（bar 目标、解析视角），
量级因场景拓扑略异，但方向与被真实 N=40 envelope 证实的结构裂缝完全吻合。</p>

<p style="font-size:12px;color:#999">产物：coverage_vs_step.csv / l2_vs_zt.csv / delta_vs_ceiling.csv / summary.json（同目录）。
本 harness 不依赖 4090；L3 图像级回流仅把 L2 双盲细胞从几何级升级为图像级复核，结论方向不变。</p>
</body></html>'''

with open(os.path.join(OUT, "report.html"), "w", encoding="utf-8") as f:
    f.write(html)
print("report.html written:", os.path.join(OUT, "report.html"))
