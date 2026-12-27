# -*- coding: utf-8 -*-
# 装着するスティグマとLvを同時に選ぶ（火力計算: 対ボスと雑魚狩りの平均）。取得済みのスティグマだけ・合計点は現在と同じ
import sys
import json
import itertools
sys.path.insert(0, '.')
import builds
import gdata
from bd import opened
COST = gdata.STIG_COST
STIGMA_SLOTS = getattr(builds, 'STIGMA_SLOTS', 6)
_COARSE_LEVELS = (0, 5, 10, 15, 20)
_EXACT_LIMIT = 50_000
_BEAM_WIDTH = 192


def run(M, cur, acquired, cur_equip, lock=(), fillers=(), budget=None, floor=None, slots=STIGMA_SLOTS):
    floor = dict(floor or {})

    def lo(name):
        """同じジョブで装着をそろえる時も、このLvより下げない。"""
        return max(floor.get(name, 0), 1 if name in lock else 0)

    budget = max(0, budget if budget is not None else sum(COST[v] for v in cur.values()))
    S0 = {b: opened(M.B[b]) for b in M.B}
    slots = min(STIGMA_SLOTS, max(0, int(slots)))
    cand = [n for n in acquired if n in M.X['stig']]
    fillers = tuple(dict.fromkeys(fillers))
    base = {}
    for mode, eq in cur_equip.items():
        M.equip = eq
        base[mode] = M.ev(S0, mode=mode, stg=cur)
    cache = {}

    def val(stg):
        key = tuple(stg.get(n, 0) for n in cand)
        if key in cache:
            return cache[key]
        eq = [n for n in cand if stg.get(n, 0) > 0]
        M.equip = eq
        cache[key] = sum(M.ev(S0, mode=mode, stg=stg) / base[mode] for mode in ('boss', 'pve')) / 2
        return cache[key]

    filler_names = [n for n in fillers if n not in cand]
    target_slots = min(slots, len(cand) + len(filler_names), budget)  # Lv1でも1点必要

    def nf(stg):
        """火力モデルにない技を、使える枠が埋まるまでLv1で予約する数。"""
        return min(len(filler_names), max(0, target_slots - sum(1 for x in stg.values() if x)))

    def used(stg):
        return sum(COST[v] for v in stg.values()) + nf(stg)

    required = [n for n in cand if lo(n)]
    if len(required) > slots:
        raise ValueError(f'固定するスティグマ{len(required)}個に対して装着枠が{slots}枠しかありません')

    def feasible(stg, final=False):
        if sum(1 for v in stg.values() if v) > slots or sum(COST[v] for v in stg.values()) > budget:
            return False
        if any(stg[n] < lo(n) for n in cand):
            return False
        return not final or used(stg) <= budget

    best = None
    coarse_choices = [tuple(sorted(set(_COARSE_LEVELS + ((lo(n),) if lo(n) else ())))) for n in cand]
    search_size = 1
    for choices in coarse_choices:
        search_size *= len(choices)
    # 候補が少ない間は従来どおり特化の境目を全探索する。候補が増えた職は
    # 各候補を順に足すビーム探索へ切り替え、5^N の爆発を避ける。
    if search_size <= _EXACT_LIMIT:
        coarse = (dict(zip(cand, combo)) for combo in itertools.product(*coarse_choices))
    else:
        states = [dict.fromkeys(cand, 0)]
        for i, name in enumerate(cand):
            remain_required = sum(lo(n) > 0 for n in cand[i + 1:])
            expanded = []
            choices = tuple(x for x in coarse_choices[i] if x >= lo(name))
            for state in states:
                for level in choices:
                    trial = dict(state)
                    trial[name] = level
                    if sum(v > 0 for v in trial.values()) + remain_required > slots:
                        continue
                    if sum(COST[v] for v in trial.values()) > budget:
                        continue
                    expanded.append((val(trial), -used(trial), tuple(trial[n] for n in cand), trial))
            expanded.sort(key=lambda row: row[:3], reverse=True)
            states = [row[3] for row in expanded[:_BEAM_WIDTH]]
        coarse = iter(states)
    for stg in coarse:
        if not feasible(stg, final=True):
            continue
        v = val(stg)
        if best is None or (v, -used(stg), tuple(stg[n] for n in cand)) > (best[0], -used(best[1]), tuple(best[1][n] for n in cand)):
            best = (v, stg)
    if best is None:
        raise ValueError(f'所持{budget}点・装着{slots}枠では固定条件を満たせません')
    v, stg = best
    improved = True
    while improved:   # 余った点を足す・1〜5Lvの移し替えで細かく詰める
        improved = False
        trials = {}
        for n in cand:
            for d in (1, 2, 3, 4, 5):
                if stg[n] + d <= 20 and (stg[n] > 0 or sum(1 for x in stg.values() if x) < slots):
                    s2 = dict(stg)
                    s2[n] += d
                    if feasible(s2, final=True):
                        trials[tuple(s2[x] for x in cand)] = s2
                for m in cand:
                    for e in (1, 2, 3, 4, 5):
                        if m != n and stg[m] - e >= lo(m) and stg[n] + d <= 20:
                            s2 = dict(stg)
                            s2[m] -= e
                            s2[n] += d
                            if feasible(s2, final=True):
                                trials[tuple(s2[x] for x in cand)] = s2
        ranked = [(val(s2), -used(s2), key, s2) for key, s2 in trials.items()]
        if ranked:
            v2, _, _, s2 = max(ranked)
            if v2 > v + 1e-9:
                v, stg, improved = v2, s2, True
    # 空き枠が残り、Lv0の取得済みスティグマがあれば、Lv1で入れて枠を埋める
    while sum(1 for x in stg.values() if x) + nf(stg) < target_slots:
        opts = []
        for n in cand:
            if stg[n]:
                continue
            for m in cand:
                if stg[m] > lo(m) and stg[m] > 1:
                    s2 = dict(stg)
                    s2[m] -= 1
                    s2[n] = 1
                    if used(s2) <= budget:
                        opts.append((val(s2), s2))
            s2 = dict(stg)
            s2[n] = 1
            if used(s2) <= budget:
                opts.append((val(s2), s2))
        if not opts:
            break
        v2, s2 = max(opts, key=lambda x: (round(x[0], 6), max(cur.get(n, 0) for n in x[1] if x[1][n] and not stg[n])))
        v, stg = v2, s2   # 使える枠は埋める。Lv1の攻撃スティグマは装着のみ（回しに入れない）なので、損は1点ぶんだけ
    # 5刻みの粗探索と±5Lvの局所探索では、特化の直前まで一度弱くなる
    # 7Lv以上の移し替えを越えられない。選ばれた最大6枠だけに絞り、片方の
    # Lv1〜20ごとに残予算で取れる相方の最大Lvを比較して谷をまたぐ。
    active = [n for n in cand if stg[n] > 0]
    for _pass in range(max(1, len(active) * 2)):
        pair_best = None
        for i, n in enumerate(active):
            for m in active[i + 1:]:
                fixed_cost = used(stg) - COST[stg[n]] - COST[stg[m]]
                for n_level in range(max(1, lo(n)), 21):
                    left = budget - fixed_cost - COST[n_level]
                    m_level = next((level for level in range(20, max(1, lo(m)) - 1, -1)
                                    if COST[level] <= left), None)
                    if m_level is None:
                        continue
                    s2 = dict(stg)
                    s2[n] = n_level
                    s2[m] = m_level
                    if not feasible(s2, final=True):
                        continue
                    key = (val(s2), -used(s2), tuple(s2[x] for x in cand))
                    if pair_best is None or key > pair_best[0]:
                        pair_best = (key, s2)
        if pair_best is None:
            break
        (v2, neg_used2, _levels), s2 = pair_best
        if v2 > v + 1e-9 or (abs(v2 - v) <= 1e-9 and -neg_used2 < used(stg)):
            v, stg = v2, s2
            continue
        break
    out = {n: L for n, L in stg.items() if L}
    for n in filler_names[:nf(stg)]:
        out[n] = 1
    return out, (v - 1) * 100, budget, used(stg), val
LOCK = {'nyr': ('挑発', '高潔の甲冑', '戦場の旗')}   # 盾役の要。戦場の旗は主効果（防御力に比例した攻撃力）が数値化できないので外さない
def stigma_name(s):
    """同一IDで置換されたスティグマを、旧・新どちらの公式データでも現行名にそろえる。"""
    if s.get('id') == 18160000 and s['name'] in ('疾走のマントラ', '嵐の呪文'):
        return '暴風の呪文'
    return s['name']


def equipped_skills(skills):
    """装着枠を超える時だけ情報室の装着値を優先する。クイックスロットとは分ける。"""
    rows = [s for s in skills if s.get('category') == 'Dp' and s.get('skillLevel', 0) > 0]
    if len(rows) <= STIGMA_SLOTS:
        return [stigma_name(s) for s in rows]
    # 旧データに装着値が無い場合も、高Lv・元の並びの順で上限内に収める。
    ranked = sorted(
        enumerate(rows),
        key=lambda item: (item[1].get('equip') == 1, item[1]['skillLevel'], -item[0]),
        reverse=True,
    )
    return [stigma_name(s) for _, s in ranked[:STIGMA_SLOTS]]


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
    slots = C.get('stig_slots', STIGMA_SLOTS)
    now_eq = list(C.get('stig_equip_now', C['stig_now']))
    prev_equip = {'boss': list(C['equip']['boss']), 'pve': list(C['equip']['mob'])}
    cur_equip = {'boss': now_eq, 'pve': now_eq}
    keep = M.equip
    budget = max(C['declared']['stig'], sum(COST[v] for v in cur.values()))
    floor = {'破滅のシールド': 15} if k == 'nyr' and budget >= COST[15] + max(0, slots - 1) * COST[5] else {}
    stg, gain, budget, used, val = run(M, cur, acq, cur_equip, lock=LOCK.get(k, ()), fillers=tuple(fillers), budget=budget, floor=floor, slots=slots)
    plan = {**{n: 0 for n in cur}, **C['stig_plan']}
    M.equip = None

    def score(st, eqs):
        S0 = {b: opened(M.B[b]) for b in M.B}
        t = 0
        for mode in ('boss', 'pve'):
            M.equip = cur_equip[mode]
            b0 = M.ev(S0, mode=mode, stg=cur)
            M.equip = eqs[mode]
            t += M.ev(S0, mode=mode, stg=st) / b0
        return (t / 2 - 1) * 100
    prev_gain = score(plan, prev_equip)
    opt = dict(stg=dict(stg), gain=gain)
    if fixed is not None:
        if len(fixed) > slots:
            raise ValueError(f'{k} の固定案が装着{slots}枠を超えています: {len(fixed)}個')
        stg = dict(fixed)
        used = sum(COST[v] for v in stg.values())
        fillers = [n for n in stg if n not in M.X['stig']]
        if used > budget:
            raise ValueError(f'{k} の固定案が所持{budget}点を超えています: {used}点')
        gain = score({**{n: 0 for n in cur}, **stg}, {'boss': list(stg), 'pve': list(stg)})
    M.equip = keep
    return dict(opt=opt, stg=stg, gain=gain, prev_gain=prev_gain, budget=budget, used=used, dropped=[n for n in cur if cur[n] > 0 and n not in stg], fillers=[n for n in stg if n in fillers],
                idle=[n for n in stg if stg[n] == 1 and n in M.X['stig'] and M.X['stig'][n].get('dmg')])
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    import research_patch as R
    import builds
    for C in builds.CHARS:
        r = R.SEL[C['k']]
        print('==', C['k'], '選び直し %+.2f%%（これまでの推奨 %+.2f%%） 使用%d/%d' % (r['gain'], r['prev_gain'], r['used'], r['budget']), r['stg'], '| 外れる', r['dropped'], '| 枠埋め', r['fillers'], '| 装着のみ', r['idle'])
