#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""读 structcrack_evidence.json，生成自包含 report.html（内联 SVG）。"""
import json, os

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)


_H = os.path.dirname(os.path.abspath(__file__))
def _find_out():
    for p in [_D("structcrack"),
              os.path.join(_H, "..", "02_本机新验证结果", "structcrack")]:
        if os.path.isdir(p):
            return p
    return _D("structcrack")
OUT = _find_out()
S = json.load(open(os.path.join(OUT, "structcrack_evidence.json"), encoding="utf-8"))


def line_chart(title, x, ys, xlabel, ylabel, ymax, leg):
    W, H = 680, 340
    ml, mr, mt, mb = 60, 20, 38, 42
    pw, ph = W - ml - mr, H - mt - mb
    def px(vx): return ml + (vx - x[0]) / (x[-1] - x[0] + 1e-9) * pw
    def py(vy): return mt + (1 - vy / ymax) * ph
    grid = ""
    for g in range(0, 6):
        yy = mt + g / 5 * ph; val = ymax * (1 - g / 5)
        grid += f'<line x1="{ml}" y1="{yy:.0f}" x2="{ml+pw}" y2="{yy:.0f}" stroke="#eee"/>' \
                f'<text x="{ml-8}" y="{yy+4:.0f}" font-size="11" text-anchor="end" fill="#666">{val:.2f}</text>'
    cols = ["#1f6feb", "#e8743b", "#2da44e", "#bf3989"]
    pol = ""
    for k, (y, lb) in enumerate(zip(ys, leg)):
        pts = " ".join(f"{px(x[i]):.1f},{py(y[i]):.1f}" for i in range(len(x)))
        pol += f'<polyline points="{pts}" fill="none" stroke="{cols[k%4]}" stroke-width="2.5"/>' \
               f'<text x="{ml+6+k*86:.0f}" y="{mt+14}" font-size="11" fill="{cols[k%4]}">{lb}</text>'
    xt = "".join(f'<text x="{px(x[i]):.0f}" y="{mt+ph+18}" font-size="10" text-anchor="middle" fill="#666">{x[i]:g}</text>' for i in range(len(x)))
    return f'''<svg viewBox="0 0 {W} {H}" width="100%" font-family="sans-serif">
<text x="{W/2:.0f}" y="20" font-size="15" text-anchor="middle" fill="#222">{title}</text>{grid}{pol}{xt}
<text x="{ml-44}" y="{mt-10}" font-size="11" fill="#666">{ylabel}</text>
<text x="{ml+pw+6}" y="{mt+ph+38}" font-size="11" fill="#666" text-anchor="end">{xlabel}</text></svg>'''


l2 = S["L2_vs_zt"]
c1 = line_chart("C1/R3 · L2 双盲占比 vs 目标高度 z_t（medium, open ceiling）",
                 [r["z"] for r in l2],
                 [[r["L2"] for r in l2]],
                 "z_t (m)", "L2 双盲占比", 0.7, ["L2=(1-C_A)(1-C_B)"])

cc5 = S["critical_ceiling_zt5"]; cc10 = S["critical_ceiling_zt10"]
xc = [r["ceiling"] for r in cc5]
c2 = line_chart("C3/R10 · 限高一刀切（mechanism i）· feasible UAV 站位占比 vs ceiling",
                 xc, [[r["feasible_hu_frac"] for r in cc5],
                      [r["feasible_hu_frac"] for r in cc10]],
                 "ceiling (m)", "feasible_hu_frac", 1.0, ["z_t=5", "z_t=10"])

inv = S["invariance"]
bcf = S["beta_closed_form"]
beta_tbl = "".join(f"<tr><td>{r['beta']:.3f}</td><td>{r['h_u_star']:.3f}</td>"
                   f"<td>{r['at_cap_feasible']}</td><td>{r['above_cap_blocked']}</td></tr>"
                   for r in bcf)

l2_tbl = "".join(f"<tr><td>{r['z']:.1f}</td><td>{r['C_bar_A']:.3f}</td>"
                 f"<td>{r['C_bar_B']:.3f}</td><td>{r['L2']:.3f}</td>"
                 f"<td>{r['adv_bar']:+.3f}</td></tr>" for r in l2)

html = f'''<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>R3+R10 结构裂缝 · 本机 L1 证据</title>
<style>body{{font-family:system-ui,'Microsoft YaHei',sans-serif;max-width:780px;margin:22px auto;color:#222;line-height:1.6}}
.card{{border:1px solid #e3e3e3;border-radius:10px;padding:8px 14px;margin:14px 0;background:#fafafa}}
h1{{font-size:20px}} h2{{font-size:15px;color:#1f6feb}} table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:4px 10px;font-size:13px}}
.note{{background:#fff7e6;border-left:4px solid #faad14;padding:8px 12px;font-size:13px}}</style></head>
<body>
<h1>R3+R10 稿①「结构裂缝」· 本机 L1 证据报告（真实 N={S['n_scenes']} envelope）</h1>
<div class="note"><b>来源：</b>multiscene_envelope.json（N=40 真实包络，非随机采样）。
<b>层级：</b>纯几何 L1，CPU 即可复现，不依赖 4090。
<b>β 声明区间：</b>{S['beta_interval_claim']}。</div>

<div class="card">{c1}</div>
<h2>C1/R3 数据表（L2 双盲 & UAV-UGV 优势）</h2>
<table><tr><th>z_t</th><th>C_bar_A(UAV)</th><th>C_bar_B(UGV)</th><th>L2 双盲</th><th>adv_bar(UAV−UGV)</th></tr>{l2_tbl}</table>
<p style="font-size:13px;color:#666">L2 随 z_t 单调放大（0.003→0.612）；adv_bar≈0 说明两平台在高 bar 目标上都不占优→高度层锁死。</p>

<div class="card">{c2}</div>
<p style="font-size:13px;color:#666">C3/R10 mechanism(i)：feasible UAV 站位占比随 ceiling 跌破 h_u*=z_t/β 而塌缩（z_t=5：0.98→0.08 @4m；z_t=10：0.99→0.08）。
覆盖 C_bar_A 本身因 bar 几何在 open 已低，故限高主要切<em>可行余量</em>而非最优覆盖——这正是 Δ 双机制里"限高裁临界高度"的几何来源。</p>

<h2>R10 · 跨层不变性（L1 减 L25，真·跨渲染层差）</h2>
<table><tr><th>mean</th><th>std</th><th>max|·|</th><th>n</th><th>≤1% 占比</th></tr>
<tr><td>{inv['mean']:.5f}</td><td>{inv['std']:.5f}</td><td>{inv['max_abs']:.5f}</td><td>{inv['n']}</td><td>{inv['frac_within_1pct']:.3f}</td></tr></table>
<p style="font-size:13px;color:#666">cross_layer(L1−L25)≈0（max 0.043，90% 在 1% 内）→ 可行性分类在高度层度量下<strong>不变</strong>，支持 R10。</p>

<h2>C3 · β 解析闭式复核（z_t=10, h_u*=z_t/β, 限高卡 h_u*）</h2>
<table><tr><th>β</th><th>h_u*</th><th>at_cap_feasible</th><th>above_cap_blocked</th></tr>{beta_tbl}</table>
<p style="font-size:13px;color:#666">feasibility_gate 限高硬边界确认：β∈[0.50,0.75) 时，UAV 站 h_u* 通过、站 h_u*+0.5 被天花板裁——h_u*=z_t/β 即临界高度，与声明区间一致。</p>

<p style="font-size:12px;color:#999">产物：l2_vs_zt_real.csv / invariance.csv / critical_ceiling_zt5.csv / critical_ceiling_zt10.csv / structcrack_evidence.json（同目录）。
L3 图像级回流仅把 L2 双盲细胞从几何判定升级为渲染复核，结论方向不变。</p>
</body></html>'''

with open(os.path.join(OUT, "report.html"), "w", encoding="utf-8") as f:
    f.write(html)
print("report.html written:", os.path.join(OUT, "report.html"))
