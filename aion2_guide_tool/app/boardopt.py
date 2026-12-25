# -*- coding: utf-8 -*-
# 通常盤の付け替えと将来案。調査済みのキャラは本人の盤と照合し、火力指数を別に評価する。
import json, re, sys
sys.path.insert(0, ".")
from bd import COST, connected, dist_from, eff, nb, opened, path
import stats as ST
import boardstudy
import builds
F = json.load(open('formula.json', encoding='utf-8'))
REMOVABLE: dict[str, list[str]] = {
    'TEMPLAR': ['MP +50'],
    'CHANTER': ['MP +50', '追加防御力 +30', 'クリティカル抵抗 +5'],
    'CLERIC': ['MP +50', '追加防御力 +30', 'クリティカル抵抗 +5'],
    'SORCERER': ['MP +50', '追加防御力 +30', 'クリティカル抵抗 +5'],
    'RANGER': ['MP +50', '追加防御力 +30', 'クリティカル抵抗 +5'],
    'FIGHTER': ['追加防御力 +30', 'クリティカル抵抗 +5'],
}
FUTURE_EXTRA = 20; CRIT_BASE = 0.25  # 計画時の前提: クリティカル率は25%付近（0%にも上限50%にも張り付いていない）
BOARDS = (1, 2, 3, 4)
def nstat(n):
    st = {}
    if n['type'] != 'Stat': return st
    for e in n.get('effectList') or []:
        key, v = ST.parse_desc(e['desc'])
        if key: st[key] = st.get(key, 0) + v
    return st
import functools
@functools.lru_cache(maxsize=None)
def _skl(t):
    x = re.match(r'^(.+) \+(\d+)$', t)
    return (x.group(1), int(x.group(2))) if x else None
_SBC: dict[tuple[int, frozenset], dict[str, int]] = {}  # 盤ごとの集計を記憶し、変更のない盤は再利用する
def _sb1(Bb, Sb):
    key = (id(Bb), frozenset(Sb)); m = _SBC.get(key)
    if m is None:
        m = {}
        for p in Sb:
            n = Bb[p]
            if n['type'] == 'SkillLevel':
                x = _skl(eff(n))
                if x: m[x[0]] = m.get(x[0], 0) + x[1]
        _SBC[key] = m
    return m
def skill_bonus(B, S):
    m = {}
    for b in B:
        for a, v in _sb1(B[b], S[b]).items(): m[a] = m.get(a, 0) + v
    return m
import fx as FXM
class Model:
    """火力モデル（スキルLv＋特化＋スティグマ）。stg=計算に使うスティグマLv、equip=対ボスの装着"""
    def __init__(self, k, B, cls, X, stg, equip, stig_cur):
        self.avoid = set()
        self.study_status = ''
        self._bsc = {}; self.base, _, self.board0 = ST.collect(k); self.B = B; self.cls = cls; self.X = X; self.stg = stg; self.equip = equip; self.stig_cur = stig_cur
        S0 = {b: opened(B[b]) for b in B}; b0 = skill_bonus(B, S0)
        # 6枠の配分を探す間は公式の盤を何度も使う。探索中にマスを開閉しても判別できるよう値を固定する。
        self._opened_cells = {b: frozenset(nodes) for b, nodes in S0.items()}
        self._opened_stats = self.bstats(S0)
        self._opened_skills = b0
        with open(f'{k}_equip.json', encoding='utf-8') as equipment_file:
            eq = json.load(equipment_file)
        self.skbase = {s['name']: s['skillLevel'] - b0.get(s['name'], 0) for s in eq['skill']['skillList'] if s['category'] != 'Dp'}  # 素Lv＋装備
        # 付け替え前の基準値は、推奨に含まれない現在装着中の効果も反映する。
        self.equip = [name for name, level in stig_cur.items() if level > 0]
        self.enemy = F['enemy']
        self.crit0 = self.ev(S0, stg=stig_cur, shift=None, detail=True)['critval']
        self.crit_res = max(0, round(self.crit0 - CRIT_BASE * F['params']['critDiv']))
        if cls == 'FIGHTER':
            # 育成序盤の攻撃を高防御のボスで下限に張り付かせない。調整タブにも同じ敵を渡す。
            self.enemy = {mode: dict(values) for mode, values in F['enemy'].items()}
            for mode in ('boss', 'pve'):
                self.enemy[mode]['critRes'] = self.crit_res
                if X.get('leveling'):
                    self.enemy[mode].update({'def': 0, 'res': 0})
        self.equip = equip
    def bstats(self, S):
        m = {}
        for b in self.B:
            key = (b, frozenset(S[b])); mb = self._bsc.get(key)
            if mb is None:
                mb = {}
                for p in S[b]:
                    for a, v in nstat(self.B[b][p]).items(): mb[a] = mb.get(a, 0) + v
                self._bsc[key] = mb
            for a, v in mb.items(): m[a] = m.get(a, 0) + v
        return m
    def ev(self, S, mode='boss', stg=None, shift='c0', detail=False):
        if S == self._opened_cells:
            stats, skills = self._opened_stats, self._opened_skills
        else:
            stats, skills = self.bstats(S), skill_bonus(self.B, S)
        return FXM.evaluate(self.X, self.base, stats, skills, self.skbase, self.stg if stg is None else stg, self.equip, mode,
                            F['params'], self.enemy[mode], F['defaults']['seal'],
                            crit_shift=(self.crit0 if shift == 'c0' and self.cls != 'FIGHTER' else None), detail=detail)
    def dps(self, S, mode='hyb', detail=False):
        if mode != 'hyb' or detail:
            r = self.ev(S, 'boss' if mode == 'hyb' else mode, detail=detail)
            return (r['dps'], {n: (L, v) for n, L, h, v in r['det']}) if detail else r
        if not hasattr(self, '_b0'):   # 基準＝公式の現在の盤面・今Lvが入っているスティグマ
            keep = self.equip; S0 = {b: opened(self.B[b]) for b in self.B}
            self.equip = sorted([n for n, v in self.stig_cur.items() if v > 0], key=lambda n: -self.stig_cur[n])[:builds.STIGMA_SLOTS]
            self._b0 = {m: self.ev(S0, mode=m, stg=self.stig_cur) for m in ('boss', 'pve')}; self.equip = keep
        return sum(self.ev(S, mode=m) / self._b0[m] for m in ('boss', 'pve')) / 2 * 100

    def auto_path(self, board, prev, source, target):
        """通常回しから外した技を開ける道は採らず、結晶のかかる迂回もしない。"""
        steps = path(prev, source, target)
        if any((board, pos) in self.avoid for pos in steps):
            return []
        optional = self.X.get('optional_pve', ())
        if optional:
            for pos in steps:
                node = self.B[board][pos]
                if node['type'] == 'SkillLevel' and eff(node).split(' +')[0] in optional:
                    return []
        return steps

def minimum_paths(nodes, distances, target):
    """マルクタン盤は同コストでも途中の効果が異なる。距離が下がる枝だけをたどる。"""
    if distances[target] == 0:
        yield []
        return
    before = distances[target] - COST[nodes[target]['grade']]
    for neighbor in nb(target, nodes):
        if before < distances[target] and distances.get(neighbor) == before:
            for prefix in minimum_paths(nodes, distances, neighbor):
                yield prefix + [target]


def best_add(M, B, S, maxcost, boards=BOARDS, excluded=()):
    base = M.dps(S)
    best = None
    for b in boards:
        N = B[b]; D, prev = dist_from(N, S[b])
        for p, n in N.items():
            if p in S[b] or n['type'] == 'Start' or p not in D or (b, p) in excluded:
                continue
            paths = minimum_paths(N, D, p) if b == 7 else (M.auto_path(b, prev, S[b], p),)
            for pth in paths:
                c = D[p]
                if not pth or c > maxcost or c == 0:
                    continue
                trial = {**S, b: S[b] | set(pth)}
                gain = M.dps(trial) / base - 1
                if gain <= 1e-7:
                    continue
                key = (round(gain / c, 12), -c, -b, -p[0], -p[1])
                if best is None or key > best[0]:
                    best = (key, b, pth, c, gain)
    return best
def removable(cls, B, S, protect, boards=BOARDS):
    out = []
    for pref in REMOVABLE[cls]:
        for b in boards:
            for p in sorted(S[b]):
                n = B[b][p]
                if n['type'] == 'Start' or (b, p) in protect or eff(n) != pref: continue
                if connected(B[b], S[b] - {p}): out.append((b, p))
    return out
def optimize(k, cls, B, extra=FUTURE_EXTRA, X=None, stg=None, equip=None, stig_cur=None, prio=(), open_boards=BOARDS, study=None):
    # 現予算の付け替えだけを解放済みの通常盤に限る。将来案は4盤解放後の試算。
    current_boards = tuple(b for b in BOARDS if b in open_boards)
    M = Model(k, B, cls, X, stg, equip, stig_cur); S = {b: set(opened(B[b])) for b in B}; S0 = {b: set(s) for b, s in S.items()}
    d0 = M.dps(S); added = []; removed = []; protect = set()
    if study is not None:
        M.study_status, steps = boardstudy.exchange(study, B, S0, current_boards, M.skbase)
        M.avoid = boardstudy.exclusions(study, B)
        for i, (b, pos, delta, _) in enumerate(steps, 1):
            if delta > 0:
                S[b].remove(pos)
                removed.append((b, pos))
            else:
                S[b].add(pos)
                added.append((i, b, pos))
    while study is None:  # 個別調査のないキャラのみ、従来の期待値による等価交換を使う。
        # 外せる総数の上限を求める（1つずつ外して数える）
        T = {b: set(s) for b, s in S.items()}
        cap = 0
        while True:
            r = removable(cls, B, T, protect, current_boards)
            if not r: break
            b, p = r[0]
            T[b].discard(p)
            cap += COST[B[b][p]['grade']]
        # 追加経路が元の末端を通ると、そのマスはもう外せない。等価交換できた案だけを採用する。
        skipped = set()
        while True:
            cand = best_add(M, B, S, cap, boards=current_boards, excluded=skipped)
            if not cand:
                break
            _, b, pth, need, _ = cand
            trial = {i: set(s) for i, s in S.items()}
            trial[b].update(pth)
            keep = protect | {(b, q) for q in pth}
            refund = []
            while need:
                choices = removable(cls, B, trial, keep, current_boards)
                choice = next(((i, p) for i, p in choices if COST[B[i][p]['grade']] <= need), None)
                if not choice:
                    break
                rb, rp = choice
                trial[rb].remove(rp)
                refund.append(choice)
                need -= COST[B[rb][rp]['grade']]
            if not need:
                break
            skipped.add((b, pth[-1]))
        if not cand:
            break
        S, protect = trial, keep
        removed.extend(refund)
        for q in pth:
            added.append((len(added) + 1, b, q))
    for b in B: assert connected(B[b], S[b]), (k, b)
    addcost = sum(COST[B[b][q]['grade']] for _, b, q in added); rmcost = sum(COST[B[b][p]['grade']] for b, p in removed)
    assert addcost == rmcost, (k, addcost, rmcost)
    now = {'k': k, 'B': B, 'S': {b: set(s) for b, s in S.items()}, 'added': added, 'removed': removed, 'addcost': addcost, 'rmcost': rmcost, 'budget': 0,
           'gain': (M.dps(S) / d0 - 1) * 100} if added else None
    if now and study is not None:
        now['steps'] = steps
    d1 = M.dps(S); fadded = []; left = extra  # 将来: 上位プレイヤーと同じマス（prio の順・近い順）→ 追加結晶で伸びの大きい順
    ftop = []
    for pre in prio:
        while True:
            best = None
            for b in BOARDS:
                N = B[b]; D, prev = dist_from(N, S[b])
                for p, n in N.items():
                    if p in S[b] or p not in D or not eff(n).startswith(pre): continue
                    pth = M.auto_path(b, prev, S[b], p)
                    c = sum(COST[N[q]['grade']] for q in pth)
                    if 0 < c <= left and (best is None or (c, b, p) < best[0]): best = ((c, b, p), b, pth, c)
            if best is None: break
            _, b, pth, c = best
            for q in pth: S[b].add(q); fadded.append((len(fadded) + 1, b, q))
            ftop.append((b, pth[-1])); left -= c
    while left > 0:
        cand = best_add(M, B, S, left)
        if not cand: break
        _, b, pth, c, gain = cand
        for q in pth: S[b].add(q); fadded.append((len(fadded) + 1, b, q))
        left -= c
    fut = {'k': k, 'B': B, 'S': S, 'added': fadded, 'removed': [], 'addcost': sum(COST[B[b][q]['grade']] for _, b, q in fadded), 'rmcost': 0,
           'base': now, 'gain': (M.dps(S) / d1 - 1) * 100, 'top': ftop}
    return now, fut, M
