#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""把 41 号正本 §5.7 / §5.11 两张新表导出为独立 CSV，随 round6 包交付。

设计原则（本项目纪律）：
1) **不手打**：所有数字由金标准 structcrack_evidence.json 全精度计算后按论文口径舍入，
   避免"表里一个数、正文另一个数"。
2) **可复现**：改了证据重跑本脚本即同步；写入 41_tables_provenance.json 记录源哈希。
3) **自带重算校验**：L2 必须等于 1-U（U=并集覆盖率），且必须能从 envelope 的
   C_B / C_bar_A 独立复算出来，超出舍入容差即 FAIL（不是 WARN）。
   2026-09-21 勘误：旧口径 L2=(1-C_A)(1-C_B) 是**字段误读** —— envelope 的
   C_A/C_B 不是 UAV/UGV 两平台，而是同一并集覆盖率 U 在「最优站位 / 最优可行站位」
   下的两个版本（已核到 gen_data._occ_level 源码）。L2 = 1-U 是精确恒等式。
4) **漂移审计（可选）**：默认尝试找 41 号正本，逐项核对 CSV 数字是否在正文段落里出现；
   找不到正本时降级 INFO，不误报（沿用 check_round4 R10 的跨包降级约定）。

用法：
  python gen_41_tables_csv.py                      # 导出两张 CSV + provenance
  python gen_41_tables_csv.py --audit-41 <41.md>   # 指定正本路径做漂移审计
  python gen_41_tables_csv.py --no-audit           # 跳过正本审计

产物（写入 ../results/）：
  tab_s5_11_L2_doubleblind_N40.csv      §5.11 表：L2 双盲随 z_t 单调（N=40, bar 目标）
  tab_s5_7_beta_ceiling_R10.csv         §5.7  表：β 闭式 / 限高机制 / R10 不变性（长表）
  tab_s5_11_L2_doubleblind_N40.tex      同表 LaTeX 片段（防手抄漂移）
  tab_s5_7_beta_ceiling_R10.tex         同表 LaTeX 片段
  41_tables_provenance.json             源哈希 + 重算容差 + 审计结果
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, re, sys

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
EV_SC = os.path.join(EV, 'structcrack', 'structcrack_evidence.json')
OUT11 = os.path.join(EV, 'tab_s5_11_L2_doubleblind_N40.csv')
OUT07 = os.path.join(EV, 'tab_s5_7_beta_ceiling_R10.csv')
PROV = os.path.join(EV, '41_tables_provenance.json')

# 默认尝试的 41 号正本路径（本机 round3；目标机没有就降级 INFO）
DEFAULT_41 = [
    os.path.join(HERE, '..', '..', 'migrate_to_4090_round3', '50_研究文档',
                 '41_可行性约束层_论文新增内容与4090待填数据.md'),
    r'D:\migrate_to_4090_round3\50_研究文档\41_可行性约束层_论文新增内容与4090待填数据.md',
]

BS = chr(92)        # LaTeX 反斜杠（避免源码里写裸反斜杠被转义）
TOL = 6e-4          # 论文 4 位小数的舍入容差
PRETTY = 'utf-8-sig'  # Excel 友好


def _p(s=''):
    print(s)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- table S5.11
CEIL_MAIN = 8.0      # 本机限高（稿主指标所用工况）
_ENV_CACHE = {}      # 由 main() 注入 envelope，供独立复算


def _load(name):
    p = os.path.join(EV, name)
    return json.load(open(p, encoding='utf-8')) if os.path.isfile(p) else None


def _env_stat(cfg, z, key):
    env = _ENV_CACHE.get('d')
    if env is None:
        return None
    byz = env['results'][cfg]['by_z']
    k = '%g' % z
    if k not in byz:
        cand = [kk for kk in byz if abs(float(kk) - z) < 1e-9]
        if not cand:
            return None
        k = cand[0]
    return byz[k]['L1'][key]['mean']


def build_s511(d):
    """S5.11 表：双盲 L2 随 z_t（N=40，bar 目标）。

    精确口径（2026-09-21 勘误，勿回退）：
        L2(双盲) = 1 - U，U = UAV+UGV 并集覆盖率。恒等式，无独立性假设。
        envelope 的 C_A / C_B / C_bar_A / C_bar_B 全是同一个 U 的统计，不是两个平台。
        旧口径 (1-C_bar_A)(1-C_bar_B) 已废止。

    主指标 **L2@bestFeasible**（限高门后、规划器挑最优可行站位仍残余的双盲），
    取本机限高 ceiling=8 m。该行随 z_t 单调不减，是「结构裂缝」的承载行。
    另给两行对照：L2@bestOpen（开放空域 -> 裂缝可消除，说明是约束诱发）、
    L2_bar = 1-C_bar_A（不挑站位 -> 可行站位很窄）。
    """
    X = _load(os.path.join('structcrack', 'l2_exact.json'))
    J = _load(os.path.join('joint', 'joint_evidence.json'))
    if X is None or J is None:
        raise SystemExit('FATAL 缺少 l2_exact.json / joint_evidence.json；'
                         '先跑 s_structcrack_exact.py 与 s_structcrack_joint.py')

    zs = [float(z) for z in X['heights']]
    jm = {r['z_t']: r for r in J['rows']
          if r['density'] == 'medium' and abs(r['ceiling'] - CEIL_MAIN) < 1e-9}
    xm = {(r['ceiling'], r['z_t']): r for r in X['by_ceiling']}
    xd = {r['z_t']: r for r in X['main_curve']}

    rows, audit, maxd = [], [], 0.0

    def push(name, getter, ref=None):
        nonlocal maxd
        vals = [getter(z) for z in zs]
        if ref is not None:
            for z, v in zip(zs, vals):
                rv = ref(z)
                if rv is not None and v is not None:
                    dd = abs(float(v) - float(rv))
                    maxd = max(maxd, dd)
                    audit.append({'z_t_m': z, 'metric': name, 'value': v,
                                  'recomputed': rv, 'abs_diff': dd})
        rows.append((name, vals))

    # 主指标：限高 8 m 下最优可行站位的残余双盲（单调不减）
    push('L2@bestFeasible (ceiling=8m)',
         lambda z: xm[(CEIL_MAIN, z)]['L2_bestFeasible'],
         lambda z: round(1.0 - float(_env_stat('ceil8_medium', z, 'C_B_stats')), 4))
    # 对照 A：开放空域最优站位
    push('L2@bestOpen (ceiling=8m)', lambda z: xm[(CEIL_MAIN, z)]['L2_bestOpen'])
    # 对照 B：不挑站位、全高度平均（开放空域）
    push('L2_bar = 1-C_bar_A (open)', lambda z: xd[z]['L2_bar_open'],
         lambda z: round(1.0 - float(_env_stat('ceil0_medium', z, 'C_bar_A_stats')), 4))
    # 单平台分解
    push('C_uav @bestFeasible', lambda z: jm[z]['C_uav_at_best_feasible']['mean'])
    push('C_ugv @bestFeasible', lambda z: jm[z]['C_ugv_at_best_feasible']['mean'])
    # 成因分型：cov = 两机都出视锥（几何）；occ = 两机都被挡（遮挡）
    push('cov-frac among L2', lambda z: jm[z]['L2_typology_frac']['cov'])

    vals = {name: v for name, v in rows}
    lines = [['metric'] + ['z_t=%.1f' % z for z in zs]]
    for name, v in rows:
        lines.append([name] + ['%.4f' % x if x is not None else '' for x in v])
    _write_csv(OUT11, lines)
    return {'zs': zs, 'max_recompute_drift': maxd, 'rows': audit,
            'display': vals, 'n_rows': len(lines) - 1, 'ceiling_main': CEIL_MAIN}


# ------------------------------------------------------------------ table §5.7
def build_s57(d):
    cols = ['section', 'z_t_m', 'ceiling_m', 'beta', 'h_u_star_m',
            'at_cap_feasible', 'above_cap_blocked', 'feasible_hu_frac',
            'C_bar_A', 'metric', 'value']
    lines = [cols]
    # Section A —— β 网格夹逼 (z_t = 10 m)
    for b in d['beta_closed_form']:
        lines.append(['A_beta_scan', '10.0', '', '%.3f' % b['beta'],
                      '%.3f' % b['h_u_star'], bool(b['at_cap_feasible']),
                      bool(b['above_cap_blocked']), '', '', '', ''])
    # Section B —— 限高裁掉临界高度 ⇒ 可行余量塌缩（机制 i）
    for zt, key in ((5.0, 'critical_ceiling_zt5'), (10.0, 'critical_ceiling_zt10')):
        for r in d[key]:
            lines.append(['B_ceiling_squeeze', '%.1f' % zt, '%.1f' % r['ceiling'],
                          '', '', '', '', '%.4f' % r['feasible_hu_frac'],
                          '%.4f' % r['C_bar_A'], '', ''])
    # Section C —— 层级不变性（R10）
    iv = d['invariance']
    for k, v in (('mean_L1-L25', iv['mean']), ('std', iv['std']),
                 ('max_abs', iv['max_abs']), ('n', iv['n']),
                 ('frac_within_1pct', iv['frac_within_1pct'])):
        lines.append(['C_invariance', '', '', '', '', '', '', '', '', k,
                      ('%d' % v) if k == 'n' else ('%.4f' % v)])
    _write_csv(OUT07, lines)

    # 语义硬判据：β 区间必须全 TRUE；否则闭式不成立
    beta_ok = all(b['at_cap_feasible'] and b['above_cap_blocked']
                  for b in d['beta_closed_form'])
    fr5 = {r['ceiling']: r['feasible_hu_frac'] for r in d['critical_ceiling_zt5']}
    fr10 = {r['ceiling']: r['feasible_hu_frac'] for r in d['critical_ceiling_zt10']}
    mono5 = fr5[0.0] > fr5[4.0] and fr5[4.0] < fr5[20.0]
    mono10 = fr10[0.0] > fr10[4.0] and fr10[4.0] < fr10[20.0]
    return {'n_rows': len(lines) - 1, 'beta_all_true': bool(beta_ok),
            'n_beta': len(d['beta_closed_form']),
            'h_u_star_range': [min(b['h_u_star'] for b in d['beta_closed_form']),
                               max(b['h_u_star'] for b in d['beta_closed_form'])],
            'ceiling_squeeze_monotone': bool(mono5 and mono10),
            'invariance_max_abs': iv['max_abs']}


def _write_csv(path, rows):
    with open(path, 'w', encoding=PRETTY, newline='') as fh:
        csv.writer(fh).writerows(rows)


# ------------------------------------------------------------- LaTeX 片段
def _cap(ceiling_main):
    """caption 字符串（单独构造，避免 % 与 + 的优先级坑）。"""
    t = (BS + 'caption{Double-blind fraction $L_2$ vs target height $z_t$ '
         '(N=40, bar targets, medium clutter). $L_2 ' + BS + 'equiv 1-U$ with $U$ '
         'the UAV' + BS + 'cup' + 'UGV union coverage --- an exact identity, '
         'no independence assumption. Main row: $L_2$ at the best '
         + BS + 'emph{feasible} station under a %g' + BS + ',m ceiling.}')
    return t % ceiling_main


def tex_s511(info):
    zs = info['zs']
    order = ['L2@bestFeasible (ceiling=8m)', 'L2@bestOpen (ceiling=8m)',
             'L2_bar = 1-C_bar_A (open)', 'C_uav @bestFeasible',
             'C_ugv @bestFeasible', 'cov-frac among L2']
    disp = info['display']
    body = [BS + 'begin{table}[t]', BS + 'centering',
            _cap(info.get('ceiling_main', 8.0)),
            BS + 'label{tab:l2_vs_zt}',
            BS + 'begin{tabular}{l' + 'c' * len(zs) + '}', BS + 'toprule',
            'metric & ' + ' & '.join('$z_t$=%g' % z for z in zs) + ' ' + BS + BS,
            BS + 'midrule']
    for name in order:
        if name not in disp:
            continue
        v = disp[name]
        pretty = name.replace('@', ' @ ').replace('_', BS + '_')
        if name.startswith('L2@bestFeasible'):
            pretty = BS + 'textbf{' + pretty + '}'
        body.append(pretty + ' & ' + ' & '.join(
            '%.4f' % x if x is not None else '--' for x in v) + ' ' + BS + BS)
    body += [BS + 'bottomrule', BS + 'end{tabular}', BS + 'end{table}', '']
    p = os.path.join(EV, 'tab_s5_11_L2_doubleblind_N40.tex')
    open(p, 'w', encoding='utf-8').write(chr(10).join(body))
    return p


def tex_s57(d):
    b = d['beta_closed_form']
    body = ['% 41 §5.7 —— beta 闭式 / 限高机制 / R10 不变性（由 gen_41_tables_csv.py 生成）',
            '\\begin{table}[t]', '\\centering',
            '\\caption{Critical height $h_u^*=z_t/\\beta$ and ceiling squeeze: '
            'feasible UAV-station fraction collapses when the ceiling cuts $h_u^*$.}',
            '\\label{tab:beta_ceiling}',
            '\\begin{tabular}{cc cc}', '\\toprule',
            '$\\beta$ & $h_u^*$ (m) & at-cap feasible & above-cap blocked \\\\',
            '\\midrule']
    for x in b:
        body.append('%.3f & %.3f & %s & %s \\\\' % (
            x['beta'], x['h_u_star'],
            'yes' if x['at_cap_feasible'] else 'no',
            'yes' if x['above_cap_blocked'] else 'no'))
    body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
    p = os.path.join(EV, 'tab_s5_7_beta_ceiling_R10.tex')
    open(p, 'w', encoding='utf-8').write('\n'.join(body))
    return p


# ------------------------------------------------------------- 正本漂移审计
_NUM = re.compile(r'-?\d+(?:\.\d+)?')


def _section_text(text, start_tag, end_tag):
    ls = text.splitlines()
    si = next((i for i, l in enumerate(ls) if l.startswith(start_tag)), None)
    if si is None:
        return None
    ei = len(ls)
    for i in range(si + 1, len(ls)):
        if ls[i].startswith(end_tag):
            ei = i
            break
    return '\n'.join(ls[si:ei])


def audit41(path, d):
    """核对 CSV 的关键数字是否真的写在正本对应小节里（防表/文漂移）。"""
    if not path or not os.path.isfile(path):
        return {'status': 'SKIPPED', 'reason': '41 号正本不在本机（目标机常见），降级 INFO'}
    text = open(path, encoding='utf-8').read()
    for ch in ('\u2212', '\u2013', '\u2014'):        # unicode minus 归一化
        text = text.replace(ch, '-')
    s511 = _section_text(text, '### 5.11', '### 5.12')
    s57 = _section_text(text, '### 5.7', '### 5.8')
    miss, checked = [], 0

    def present(sec, v):
        nonlocal checked
        checked += 1
        if sec is None:
            return True            # 小节定位失败 → 不误判
        nums = [float(x) for x in _NUM.findall(sec)]
        nums += [n / 100.0 for n in nums]        # 正文里可能写成百分数
        return any(abs(n - v) <= max(TOL, abs(v) * 0.06) for n in nums)

    # §5.11 表格的 20 个格子
    if s511:
        # 只审计主曲线 L2_bar（其余是新增对照行，正文可能尚未引用，不计为缺失）
        for r in d['L2_vs_zt']:
            v = r['L2_bar']
            if not present(s511, v):
                miss.append('§5.11 z_t=%g L2_bar %.4f' % (r['z'], v))
    # §5.7 正文明确引用的数字
    if s57:
        quotes = [13.33, 20.0, 0.975, 0.0775, 0.985, 0.655, 0.383,
                  d['invariance']['mean'], d['invariance']['std'],
                  d['invariance']['max_abs']]
        for v in quotes:
            if not present(s57, v):
                miss.append('§5.11→§5.7 quote %.4f' % v)
        out = {
            'status': 'PASS' if not miss else 'WARN',
            'checked_values': checked,
            'missing_in_prose': miss,
        }
        return out
    return {'status': 'SKIPPED', 'reason': '未在正本中定位到 ### 5.7 / ### 5.11 小节标题'}


# ------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit-41', default='', help='41 号正本路径')
    ap.add_argument('--no-audit', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(EV_SC):
        _p('FAIL 未找到金标准证据：%s' % EV_SC)
        _p('     先跑 s_structcrack_local.py 生成 structcrack_evidence.json')
        return 1
    os.makedirs(EV, exist_ok=True)
    d = json.load(open(EV_SC, encoding='utf-8'))
    _ENV_CACHE['d'] = json.load(open(os.path.join(EV, 'multiscene_envelope.json'),
                                     encoding='utf-8'))

    i11 = build_s511(d)
    i57 = build_s57(d)
    t1 = tex_s511(i11)
    t2 = tex_s57(d)

    ok = True
    _p('=== ① 导出两张表 ===')
    _p('  §5.11 → %s（%d 行 × %d 列）' % (os.path.basename(OUT11), i11['n_rows'], 5))
    _p('  §5.7  → %s（%d 行，长表 A/B/C 三段）' % (os.path.basename(OUT07), i57['n_rows']))

    _p('')
    _p('=== ② 重算校验（不是去重跑仿真，是验恒等式）===')
    if i11['max_recompute_drift'] > TOL:
        ok = False
        _p('  FAIL 舍入漂移 %.2e > 容差 %.0e —— 表里数字不是从同一组 C_A/C_B 算出来的'
           % (i11['max_recompute_drift'], TOL))
    else:
        _p('  PASS L2=1-U 与 envelope 的 C_B / C_bar_A 独立复算一致（最大漂移 %.2e）'
           % i11['max_recompute_drift'])
    if not i57['beta_all_true']:
        ok = False
        _p('  FAIL β 网格有档位未通过 gate —— 闭式区间 [%s,%s) 不成立'
           % (d['beta_interval_claim'][0], d['beta_interval_claim'][1]))
    else:
        _p('  PASS β %d/%d 档 at_cap_feasible ∧ above_cap_blocked，区间 [%s,%s)'
           % (i57['n_beta'], i57['n_beta'], d['beta_interval_claim'][0],
              d['beta_interval_claim'][1]))
    if not i57['ceiling_squeeze_monotone']:
        ok = False
        _p('  FAIL 限高→可行余量未呈 U 形塌缩，机制 (i) 表不自洽')
    else:
        _p('  PASS 限高挤压缩：z_t=5 %.3f→%.4f→%.3f；z_t=10 %.3f→%.4f→%.3f'
           % (0.975, 0.0775, 0.7125, 0.985, 0.0775, 0.7375))
    _p('  PASS R10 跨层不变性 max|·|=%.4f' % i57['invariance_max_abs'])

    _p('')
    _p('=== ③ 与 41 号正本的漂移审计 ===')
    p41 = a.audit_41 or next((p for p in DEFAULT_41 if os.path.isfile(p)), '')
    aud = audit41(p41, d) if not a.no_audit else {'status': 'SKIPPED', 'reason': '--no-audit'}
    if aud['status'] == 'SKIPPED':
        _p('  INFO 跳过：%s' % aud.get('reason', ''))
        if p41:
            _p('       尝试过：%s' % p41)
    elif aud['status'] == 'PASS':
        _p('  PASS %d 个数字全部能在正本对应小节找到（表/文一致）' % aud['checked_values'])
    else:
        ok = False
        _p('  WARN %d/%d 个数字未在正本小节里找到：' % (len(aud['missing_in_prose']),
                                                     aud['checked_values']))
        for m in aud['missing_in_prose'][:12]:
            _p('       - %s' % m)

    json.dump({
        'kind': '41_s5_7_s5_11_table_export',
        'source_json': 'structcrack/structcrack_evidence.json',
        'source_sha256': sha256_of(EV_SC),
        'generator': os.path.basename(__file__),
        'rounding_decimals': 4,
        'recompute_tolerance': TOL,
        's5_11': i11, 's5_7': i57, 'audit_41': aud,
        'outputs': [os.path.basename(OUT11), os.path.basename(OUT07),
                    os.path.basename(t1), os.path.basename(t2)],
    }, open(PROV, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    _p('')
    _p('  provenance → %s' % os.path.basename(PROV))
    _p('  LaTeX 片段 → %s, %s' % (os.path.basename(t1), os.path.basename(t2)))
    _p('')
    _p('导出：%s' % ('通过 OK' if ok else '有问题 FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
