# -*- coding: utf-8 -*-
# 装着するスティグマとLvを同時に選ぶ（火力計算: 対ボスと雑魚狩りの平均）。取得済みのスティグマだけ・合計点は現在と同じ・最大5枠
import sys, json, itertools
sys.path.insert(0, '.')
import gdata
from bd import opened
COST = gdata.STIG_COST
def run(M, cur, acquired, cur_equip, lock=(), fillers=(), budget=None, floor=None):
    floor = dict(floor or {}); lo = lambda n: max(floor.get(n, 0), 1 if n in lock else 0)   # floor: これより下げないLv（同じジョブでそろえる時に使う）
    budget = budget if budget is not None else sum(COST[v] for v in cur.values()); S0 = {b: opened(M.B[b]) for b in M.B}
    cand = [n for n in acquired if n in M.X['stig']]
    base = {}
    for mode, eq in cur_equip.items(): M.equip = eq; base[mode] = M.ev(S0, mode=mode, stg=cur)
    def val(stg):
        eq = [n for n in cand if stg.get(n, 0) > 0]; M.equip = eq
        return sum(M.ev(S0, mode=mode, stg=stg) / base[mode] for mode in ('boss', 'pve')) / 2
    nf = lambda stg: min(len(fillers), 5 - sum(1 for x in stg.values() if x))   # 空き枠は火力に出ないスティグマをLv1で埋める
    used = lambda stg: sum(COST[v] for v in stg.values()) + nf(stg)
    best = None
    for combo in itertools.product((0, 5, 10, 15, 20), repeat=len(cand)):   # 粗い格子（特化の境目）で全通り
        stg = dict(zip(cand, combo))
        if sum(1 for v in combo if v) > 5 or used(stg) > budget or any(stg[n] < lo(n) for n in cand): continue
        v = val(stg)
        if best is None or v > best[0]: best = (v, stg)
    v, stg = best
    improved = True
    while improved:   # 余った点を足す・1〜5Lvの移し替えで細かく詰める
        improved = False; cands = []
        for n in cand:
            for d in (1, 2, 3, 4, 5):
                if stg[n] + d <= 20 and (stg[n] > 0 or sum(1 for x in stg.values() if x) < 5):
                    s2 = dict(stg); s2[n] += d
                    if used(s2) <= budget: cands.append(s2)
                for m in cand:
                    for e in (1, 2, 3, 4, 5):
                        if m != n and stg[m] - e >= lo(m) and stg[n] + d <= 20:
                            s2 = dict(stg); s2[m] -= e; s2[n] += d
                            if used(s2) <= budget and sum(1 for x in s2.values() if x) <= 5: cands.append(s2)
        for s2 in cands:
            v2 = val(s2)
            if v2 > v + 1e-9: v, stg, improved = v2, s2, True
    # 空き枠が残り、Lv0の取得済みスティグマがあれば、Lv1で入れて5枠を埋める
    while sum(1 for x in stg.values() if x) + nf(stg) < 5:
        opts = []
        for n in cand:
            if stg[n]: continue
            for m in cand:
                if stg[m] > lo(m) and stg[m] > 1:
                    s2 = dict(stg); s2[m] -= 1; s2[n] = 1
                    if used(s2) <= budget: opts.append((val(s2), s2))
            s2 = dict(stg); s2[n] = 1
            if used(s2) <= budget: opts.append((val(s2), s2))
        if not opts: break
        v2, s2 = max(opts, key=lambda x: (round(x[0], 6), max(cur.get(n, 0) for n in x[1] if x[1][n] and not stg[n])))
        v, stg = v2, s2   # 5枠は必ず埋める。Lv1の攻撃スティグマは装着のみ（回しに入れない）なので、損は1点ぶんだけ
    out = {n: L for n, L in stg.items() if L}
    for n in fillers[:nf(stg)]: out[n] = 1
    return out, (v - 1) * 100, budget, used(stg), val
LOCK = {'nyr': ('挑発', '高潔の甲冑', '戦場の旗')}   # 盾役の要。戦場の旗は主効果（防御力に比例した攻撃力）が数値化できないので外さない
def stigma_name(s):
    """同一IDで置換されたスティグマを、旧・新どちらの公式データでも現行名にそろえる。"""
    if s.get('id') == 18160000 and s['name'] in ('疾走のマントラ', '嵐の呪文'):
        return '暴風の呪文'
    return s['name']
def acquired(k):
    with open(f'{k}_equip.json', encoding='utf-8') as f:
        eqj = json.load(f)
    return [stigma_name(s) for s in eqj['skill']['skillList'] if s['category'] == 'Dp' and s.get('acquired')]
def choose(C, M, only=None, fixed=None):   # only: 装着の候補をこの中に限る（同じジョブのキャラで装着をそろえる時）。fixed: 参考ビルドの {スティグマ: Lv}（渡すとこれを採り、火力計算の最良案は opt に残す）
    k = C['k']
    cur = M.stig_cur
    acq = [n for n in acquired(k) if only is None or n in only]
    prev = list(C['equip']['boss'])
    fillers = sorted([n for n in acq if n not in M.X['stig']], key=lambda n: (n not in prev, -cur.get(n, 0)))
    now_eq = [n for n in C['stig_now'] if cur.get(n, 0) > 0]   # 基準＝今Lvが入っている5つを装着している状態
    prev_equip = {'boss': list(C['equip']['boss']), 'pve': list(C['equip']['mob'])}
    cur_equip = {'boss': now_eq, 'pve': now_eq}
    keep = M.equip
    budget = max(C['declared']['stig'], sum(COST[v] for v in cur.values()))
    floor = {'破滅のシールド': 15} if k == 'nyr' and budget >= COST[15] + 4 * COST[5] else {}
    stg, gain, budget, used, val = run(M, cur, acq, cur_equip, lock=LOCK.get(k, ()), fillers=tuple(fillers), budget=budget, floor=floor)
    plan = {**{n: 0 for n in cur}, **C['stig_plan']}; M.equip = None
    def score(st, eqs):
        S0 = {b: opened(M.B[b]) for b in M.B}; t = 0
        for mode in ('boss', 'pve'):
            M.equip = cur_equip[mode]; b0 = M.ev(S0, mode=mode, stg=cur); M.equip = eqs[mode]; t += M.ev(S0, mode=mode, stg=st) / b0
        return (t / 2 - 1) * 100
    prev_gain = score(plan, prev_equip)
    opt = dict(stg=dict(stg), gain=gain)
    if fixed is not None:
        stg = dict(fixed); used = sum(COST[v] for v in stg.values()); fillers = [n for n in stg if n not in M.X['stig']]
        gain = score({**{n: 0 for n in cur}, **stg}, {'boss': list(stg), 'pve': list(stg)})
    M.equip = keep
    return dict(opt=opt, stg=stg, gain=gain, prev_gain=prev_gain, budget=budget, used=used, dropped=[n for n in cur if cur[n] > 0 and n not in stg], fillers=[n for n in stg if n in fillers],
                idle=[n for n in stg if stg[n] == 1 and n in M.X['stig'] and M.X['stig'][n].get('dmg')])
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    import research_patch as R, builds
    for C in builds.CHARS:
        r = R.SEL[C['k']]
        print('==', C['k'], '選び直し %+.2f%%（これまでの推奨 %+.2f%%） 使用%d/%d' % (r['gain'], r['prev_gain'], r['used'], r['budget']), r['stg'], '| 外れる', r['dropped'], '| 枠埋め', r['fillers'], '| 装着のみ', r['idle'])
