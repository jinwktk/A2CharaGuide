# -*- coding: utf-8 -*-
# スキルLv別の威力（gaming.tools のスキル詳細ページ、Lv1〜26）と再使用時間から、火力計算用のスキルモデルを作る
import json, re, sys
sys.path.insert(0, '.')
RAW = json.load(open('skills_lv.json', encoding='utf-8'))
CLS = {'12': 'TEMPLAR', '18': 'CHANTER', '17': 'CLERIC'}
CD = dict(x.split(':') for x in ('12010000:- 12040000:- 12130000:15 12100000:10 12240000:5 12340000:- 12270000:10 12350000:30 12430000:20 12300000:20 12090000:30 12260000:60 '
     '18010000:- 18040000:- 18090000:15 18060000:15 18100000:5 18300000:- 18150000:10 18120000:15 18210000:20 18080000:20 18290000:30 18200000:60 '
     '17010000:- 17040000:- 17080000:10 17150000:30 17070000:20 17370000:- 17090000:30 17350000:3 17100000:6 17120000:12 17060000:45 17240000:60').split())
NL = 26
TICKS = {'神聖な気': 5}  # 5秒間維持・一定間隔で攻撃（間隔は非公開のため1秒ごとと仮定）
def rows(s):
    if not s['same']: return [r.split(' | ')[0] for r in s['alt']]
    t = s['t']; toks = list(re.finditer(r'\d+(?:\.\d+)?', t)); out = []
    for L in range(s['lv']):
        r = t
        for j, ser in sorted(s['vary'], reverse=True):
            m = toks[j]; r = r[:m.start()] + ('%g' % ser[L]) + r[m.end():]
        out.append(r.split(' | ')[0])
    return out
PAS = [(r'PvEダメージ増幅が([\d.]+)%', 'pveAmp'), (r'PvPダメージ増幅が([\d.]+)%', 'pvpAmp'), (r'クリティカル ダメージ増幅が([\d.]+)%', 'critAmp'),
       (r'(?<![A-Za-z方])クリティカルが([\d.]+)(?:、|増加)', 'crit'), (r'強打が([\d.]+)%', 'hard'), (r'完璧が([\d.]+)%', 'perfect'),
       (r'前方ダメージ増幅が([\d.]+)%', 'dirAmp'), (r'攻撃力が([\d.]+)%増加', 'atkPct'),
       (r'対象のPvEダメージ耐性を([\d.]+)%', 'pveAmp'), (r'PvPダメージ耐性を([\d.]+)%減少', 'pvpAmp')]
PROC = {'断罪の加護': 0.4, '神の恩恵': 0.8, '風の約束': 'crit'}  # 1秒あたりの発動回数の目安（再発動1s・確率・攻撃している時間8割）
SKM = {c: dict(act={}, pas={}, proc={}) for c in CLS.values()}
for sid, s in RAW.items():
    cls = CLS[sid[:2]]; R = rows(s); assert len(R) == NL, (sid, len(R))
    if int(sid[2:5]) < 700:
        ms = [re.findall(r'([\d.]+) \+ 攻撃力の([\d.]+)%', r) for r in R]
        if not ms[0]: continue
        F = [float(m[-1][0]) for m in ms]; c = [float(m[-1][1]) for m in ms]   # チャージ技は最大チャージの値
        tk = re.search(r'([\d.]+)s間、([\d.]+)s間隔', R[0]); ticks = round(float(tk.group(1)) / float(tk.group(2))) if tk else TICKS.get(s['n'], 1)
        SKM[cls]['act'][s['n']] = dict(F=F, c=c, cd=0 if CD[sid] == '-' else float(CD[sid]), ticks=ticks)
    else:
        st = {}
        for rx, key in PAS:
            v = [(lambda m: float(m.group(1)) if m else 0)(re.search(rx, r)) for r in R]
            if any(v): st[key] = [a + b for a, b in zip(st.get(key, [0] * NL), v)]
        if st: SKM[cls]['pas'][s['n']] = st
        if s['n'] in PROC:
            ms = [re.search(r'([\d.]+) \+ 攻撃力の([\d.]+)%', r) for r in R]
            SKM[cls]['proc'][s['n']] = dict(F=[float(m.group(1)) for m in ms], c=[float(m.group(2)) for m in ms], rate=PROC[s['n']])
def rotation(gdata):
    rot = {}
    for cls in SKM:
        rot[cls] = {}
        for mode, pu in (('boss', 'boss'), ('pve', 'mob'), ('pvp', 'pvp')):
            text = ' '.join(str(row[1]) for row in gdata.LAYOUT[cls][pu])
            rot[cls][mode] = [n for n in SKM[cls]['act'] if n in text]
    return rot
def rates(cls, names):
    """1秒あたりの使用回数の目安: 再使用時間のある技は 1/再使用時間、無い技（基本攻撃）は残り時間を等分"""
    A = SKM[cls]['act']; cdn = [n for n in names if A[n]['cd']]; fl = [n for n in names if not A[n]['cd']]
    r = {n: 1 / A[n]['cd'] for n in cdn}; rest = max(0.25, 1 - sum(r.values()))
    for n in fl: r[n] = rest / len(fl)
    return r
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); import builds as gdata
    rot = rotation(gdata)
    for cls in SKM:
        print('==', cls); print(' rot', {m: len(v) for m, v in rot[cls].items()}, rot[cls]['boss'])
        print(' rates', {n: round(v, 3) for n, v in rates(cls, rot[cls]['boss']).items()})
        for n, a in SKM[cls]['act'].items(): print('  A', n, a['cd'], a['ticks'], a['F'][13], a['c'][13], '| Lv15', a['F'][14], 'Lv20', a['F'][19])
        for n, p in SKM[cls]['pas'].items(): print('  P', n, {k: (v[9], v[14]) for k, v in p.items()})
        print('  proc', list(SKM[cls]['proc']))
