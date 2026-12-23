"""公開用の比較データ、付け替えの途中状態と取得経路の回帰テスト。"""

from collections import Counter
from copy import deepcopy
from unittest import TestCase

import bd
import boardstudy as study
import planner

EXPECTED = {
    'nyr': (15, 16, 8, 'ダメージ耐性', 2),
    'nime': (24, 23, 12, '打撃砕', 1),
    'nimeya': (54, 36, 26, '快癒の呪文', 2),
    'azema': (18, 17, 9, '苦痛の連鎖', 2),
    'nimeia': (23, 18, 10, '標的の矢', 2),
    'azeyma': (24, 20, 11, 'ダメージ増幅', 1),
    'nimeiya': (32, 32, 15, '氷鎖', 4),
}


class BoardStudyTests(TestCase):
    def test_rank_cohorts_and_examples(self):
        self.assertEqual(set(planner.STATE), set(study.PROFILES))
        self.assertEqual(set(EXPECTED), set(study.PROFILES))
        self.assertEqual(6, len(study.RANKS))
        for field, total in [('asia', 519), ('yus', 59), ('unique', 552)]:
            self.assertEqual(total, sum(rank[field] for rank in study.RANKS.values()))
        for k, st in planner.STATE.items():
            job = st['C']['cls']
            rank = study.RANKS[job]
            self.assertEqual(19 if job == 'FIGHTER' else 100, rank['asia'])
            self.assertLessEqual(rank['asia'], rank['unique'])
            self.assertLessEqual(rank['unique'], rank['asia'] + rank['yus'])
            cap = study.counts(st['B'], {b: set(grid) for b, grid in st['B'].items()})
            profile = study.PROFILES[k]
            names = profile['focus']
            for name in names:
                maximum, full, empty, yfull, yempty = rank['effects'][name]
                self.assertEqual(cap[name], maximum)
                self.assertLessEqual(full + empty, rank['asia'])
                self.assertLessEqual(yfull + yempty, rank['yus'])
            self.assertEqual(1, profile['examples'][0]['rank'])
            for player in profile['examples']:
                self.assertLessEqual(player['rank'], rank['asia'])
                self.assertEqual(len(names), len(player['counts']))
                for name, value in zip(names, player['counts']):
                    self.assertTrue(0 <= value <= cap[name])
        self.assertEqual([4, 41, 8, 4, 2], study.RANKS['SORCERER']['effects']['氷鎖'])

    def test_all_published_sequences_preserve_points_and_connectivity(self):
        for k, st in planner.STATE.items():
            with self.subTest(key=k):
                profile = study.PROFILES[k]
                moves = profile['moves']
                steps, amount, refunds, focus, gain = EXPECTED[k]
                self.assertEqual(steps, len(moves))
                self.assertEqual(amount, sum(d for *_, d, _ in moves if d > 0))
                self.assertEqual(refunds, sum(d > 0 for *_, d, _ in moves))
                # 日次更新で既に選択が済んでいても、元の順序を再現する。
                initial = deepcopy(st['S0'])
                for b, r, c, d, _ in moves:
                    if d > 0:
                        initial[b].add((r, c))
                    else:
                        initial[b].discard((r, c))
                current = deepcopy(initial)
                balance = 0
                change = Counter()
                for i, (b, r, c, delta, name) in enumerate(moves, 1):
                    self.assertIn(b, (1, 2, 3, 4))
                    q = (r, c)
                    node = st['B'][b][q]
                    self.assertEqual(name, bd.eff(node))
                    self.assertEqual(abs(delta), bd.COST[node['grade']])
                    self.assertEqual(delta > 0, q in current[b])
                    self.assertNotEqual('Start', node['type'])
                    current[b] ^= {q}
                    self.assertTrue(bd.connected(st['B'][b], current[b]), (k, i))
                    change[name.split(' +')[0]] += 1 if delta < 0 else -1
                    balance += delta
                    self.assertGreaterEqual(balance, 0)
                    if i == profile['pause']:
                        self.assertEqual(0, balance)
                self.assertEqual(0, balance)
                self.assertEqual(gain, change[focus])
                for b in (5, 6, 7):
                    self.assertEqual(initial[b], st['S1'][b])
                    self.assertEqual(initial[b], st['fut']['S'][b])

    def test_daily_update_skips_applied_steps_and_rejects_unsafe_changes(self):
        k = 'nimeiya'
        st = planner.STATE[k]
        profile = deepcopy(study.PROFILES[k])
        now = deepcopy(st['S0'])
        boards = st['B']
        for b, r, c, d, _ in profile['moves']:
            if d > 0:
                now[b].add((r, c))
            else:
                now[b].discard((r, c))

        def check():
            return study.exchange(profile, boards, now, (1, 2, 3, 4), {})

        self.assertEqual(('locked', []), study.exchange(profile, boards, now, (1, 2, 3), {}))
        self.assertEqual('ready', check()[0])
        for step, (b, r, c, _, _) in enumerate(profile['moves'], 1):
            now[b] ^= {(r, c)}
            if step == 1:
                self.assertEqual(('changed', []), check())
            if step in (5, 10):
                status, remaining = check()
                self.assertEqual('ready', status)
                self.assertEqual(32 - step, len(remaining))
                self.assertEqual(0, remaining[-1][-1])
        self.assertEqual(('done', []), check())
        profile['moves'][0][-1] = '別の効果 +1'
        self.assertEqual(('layout', []), check())

    def test_specialization_threshold_and_invalid_removals(self):
        grid = {
            (8, 8): dict(type='Start', grade='None', effectList=[]),
            (8, 9): dict(type='SkillLevel', grade='Legend', effectList=[dict(desc='捕獲 +1')]),
            (8, 7): dict(type='SkillLevel', grade='Legend', effectList=[dict(desc='審判 +1')]),
            (8, 10): dict(type='Stat', grade='Common', effectList=[dict(desc='HP +100')]),
        }
        boards = dict.fromkeys(study.NORMAL, grid)
        current = {b: {(8, 8)} for b in boards}
        current[1].add((8, 9))
        profile = {'moves': [[1, 8, 9, 3, '捕獲 +1'], [1, 8, 7, -3, '審判 +1']]}

        def status(base):
            return study.exchange(profile, boards, current, study.NORMAL, {'捕獲': base})[0]

        for base in (7, 11, 15, 19):
            self.assertEqual('levels', status(base))
        self.assertEqual('ready', status(8))
        current[1].add((8, 10))
        self.assertEqual('changed', status(8))
        current[1].remove((8, 10))
        profile['moves'].reverse()
        self.assertEqual('changed', status(8))

    def test_avoided_skills_and_unique_nodes_do_not_return_in_future(self):
        data = planner.ED.build_data()
        for k, st in planner.STATE.items():
            model = planner.RP._opt(k)[2]
            avoid = data['chars'][k]['boardAvoid']
            nodes = data['boards'][st['C']['cls']]
            for b, pos in model.avoid:
                self.assertNotIn(pos, st['fut']['S'][b] - st['S1'][b])
                self.assertIn(list(pos), [nodes[b][i][:2] for i in avoid[b]])
            if st['C']['study_status'] == 'ready':
                self.assertEqual(st['n0'], st['n1'])
                self.assertEqual(st['pnow']['rmcost'], st['pnow']['addcost'])
                self.assertEqual(0, st['pnow']['steps'][-1][3])
