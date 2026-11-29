# -*- coding: utf-8 -*-
import json, sys
sys.path.insert(0, '.')
from bd import *

def mkstate(k):
    return {b: load(k, b) for b in range(1, 7)}

def plan(k, adds, budget=0, remove_pref=('MP +50', 'クリティカル抵抗 +5', '追加防御力 +30'), boards_rm=(1, 2, 3, 4)):
    """adds: list of ('pos',b,r,c) or ('eff',b_or_None,effect,count)
    budget: 追加で使える結晶（0=付け替えのみ）"""
    B = mkstate(k)
    S = {b: opened(N) for b, N in B.items()}
    added = []  # (order,b,(r,c))
    for a in adds:
        if a[0] == 'pos':
            _, b, r, c = a
            N = B[b]; D, prev = dist_from(N, S[b])
            for q in path(prev, S[b], (r, c)):
                S[b].add(q); added.append((len(added) + 1, b, q))
        else:
            _, bs, effect, cnt = a
            for _i in range(cnt):
                best = None
                for b in ([bs] if bs else [1, 2, 3, 4]):
                    N = B[b]; D, prev = dist_from(N, S[b])
                    for p, n in N.items():
                        if p in S[b] or eff(n) != effect: continue
                        if best is None or D[p] < best[0]: best = (D[p], b, p, prev)
                d, b, p, prev = best
                for q in path(prev, S[b], p):
                    S[b].add(q); added.append((len(added) + 1, b, q))
    addcost = sum(COST[B[b][q]['grade']] for _, b, q in added)
    need = addcost - budget
    removed = []
    addset = {(b, q) for _, b, q in added}
    while need > 0:
        cand = None
        for pref in remove_pref:
            if cand: break
            for b in boards_rm:
                N = B[b]
                for p in sorted(S[b]):
                    n = N[p]
                    if n['type'] == 'Start' or (b, p) in addset or eff(n) != pref or COST[n['grade']] > need: continue
                    T = S[b] - {p}
                    if connected(N, T):
                        cand = (b, p); break
                if cand: break
        if not cand: break
        b, p = cand
        S[b].remove(p); removed.append((b, p)); need -= COST[B[b][p]['grade']]
    assert need == 0, (k, need)
    for b in B: assert connected(B[b], S[b]), (k, b)
    return {'k': k, 'B': B, 'S': S, 'added': added, 'removed': removed, 'addcost': addcost,
            'rmcost': sum(COST[B[b][p]['grade']] for b, p in removed), 'budget': budget}

PLANS = {}
def build_all():
    PLANS['nyr_now'] = plan('nyr', [('pos', 2, 3, 3), ('pos', 2, 13, 13)], remove_pref=('MP +50', 'クリティカル +5'))
    PLANS['nime_now'] = plan('nime', [('pos', 2, 11, 4), ('pos', 2, 7, 10), ('pos', 3, 11, 3), ('pos', 4, 7, 12)], remove_pref=('MP +50', '衝撃解除 +1', 'クリティカル抵抗 +5', '追加防御力 +30', 'HP +100'))
    PLANS['nimeya_now'] = None
    PLANS['azema_now'] = None
    return PLANS

def future(k, base_plan, adds):
    """現予算案の上に、追加結晶で開ける"""
    B = mkstate(k)
    S = {b: set(s) for b, s in (base_plan['S'].items() if base_plan else {b: opened(N) for b, N in B.items()}.items())}
    added = []
    for a in adds:
        if a[0] == 'pos':
            _, b, r, c = a
            D, prev = dist_from(B[b], S[b])
            for q in path(prev, S[b], (r, c)):
                S[b].add(q); added.append((len(added) + 1, b, q))
        else:
            _, bs, effect, cnt = a
            for _i in range(cnt):
                best = None
                for b in ([bs] if bs else [1, 2, 3, 4]):
                    D, prev = dist_from(B[b], S[b])
                    for p, n in B[b].items():
                        if p in S[b] or eff(n) != effect: continue
                        if best is None or D[p] < best[0]: best = (D[p], b, p, prev)
                d, b, p, prev = best
                for q in path(prev, S[b], p):
                    S[b].add(q); added.append((len(added) + 1, b, q))
    for b in B: assert connected(B[b], S[b])
    return {'k': k, 'B': B, 'S': S, 'added': added, 'removed': [],
            'addcost': sum(COST[B[b][q]['grade']] for _, b, q in added), 'rmcost': 0,
            'base': base_plan}
