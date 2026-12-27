"""公開用の比較データ、付け替えの途中状態と取得経路の回帰テスト。"""

from collections import Counter
from copy import copy, deepcopy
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
    'azeyma': (18, 12, 6, '追加攻撃力', 8),
    'nimeiya': (32, 32, 15, '氷鎖', 4),
}

# 公開時点の通常盤開始位置。日次取得で増えた位置を混ぜず、付け替え順そのものを検証する。
NORMAL_START = {
    'nimeiya': {
        1: frozenset({
            (3, 3), (3, 4), (3, 7), (3, 8), (3, 9), (3, 11), (3, 12), (3, 13),
            (4, 3), (4, 5), (4, 6), (4, 7), (4, 9), (4, 10), (4, 11), (4, 13),
            (5, 3), (5, 4), (5, 5), (5, 7), (5, 8), (5, 9), (5, 11), (5, 12),
            (5, 13), (6, 4), (6, 9), (6, 11), (7, 3), (7, 4), (7, 6), (7, 7),
            (7, 8), (7, 9), (7, 10), (7, 11), (7, 12), (8, 3), (8, 8), (8, 10),
            (9, 3), (9, 4), (9, 5), (9, 6), (9, 7), (9, 8), (9, 9), (9, 10),
            (9, 11), (9, 12), (9, 13), (10, 3), (10, 7), (10, 9), (10, 12), (11, 3),
            (11, 4), (11, 7), (11, 8), (11, 9), (11, 11), (11, 12), (11, 13), (12, 3),
            (12, 5), (12, 6), (12, 7), (12, 9), (12, 10), (12, 13), (13, 3), (13, 4),
            (13, 5), (13, 7), (13, 8), (13, 9), (13, 11), (13, 12), (13, 13),
        }),
        2: frozenset({
            (3, 3), (3, 4), (3, 5), (3, 10), (3, 11), (3, 12), (3, 13), (4, 3),
            (4, 5), (4, 7), (4, 10), (4, 13), (5, 3), (5, 4), (5, 5), (5, 7),
            (5, 8), (5, 9), (5, 10), (5, 11), (5, 13), (6, 3), (6, 5), (6, 6),
            (6, 7), (6, 9), (6, 11), (7, 4), (7, 5), (7, 7), (7, 9), (7, 11),
            (7, 12), (8, 4), (8, 7), (8, 8), (8, 9), (9, 3), (9, 4), (9, 7),
            (9, 9), (9, 11), (9, 12), (9, 13), (10, 3), (10, 9), (10, 10), (10, 11),
            (11, 3), (11, 6), (11, 8), (11, 9), (11, 11), (12, 3), (12, 6), (12, 9),
            (12, 11), (13, 3), (13, 4), (13, 5), (13, 6), (13, 8), (13, 9), (13, 10),
            (13, 11),
        }),
        3: frozenset({
            (3, 3), (3, 4), (3, 5), (3, 7), (3, 9), (3, 10), (4, 3), (4, 5),
            (4, 6), (4, 7), (4, 9), (5, 4), (5, 5), (5, 7), (5, 8), (5, 9),
            (5, 10), (5, 11), (5, 12), (5, 13), (6, 7), (6, 9), (6, 12), (7, 3),
            (7, 8), (7, 9), (7, 10), (7, 11), (7, 12), (7, 13), (8, 3), (8, 8),
            (8, 13), (9, 3), (9, 4), (9, 5), (9, 6), (9, 7), (9, 8), (9, 9),
            (9, 10), (9, 11), (9, 12), (10, 4), (10, 9), (10, 12), (11, 9), (11, 13),
            (12, 5), (12, 7), (12, 9), (12, 10), (12, 11), (12, 13), (13, 5), (13, 6),
            (13, 7), (13, 8), (13, 9), (13, 11), (13, 12), (13, 13),
        }),
        4: frozenset({
            (2, 2), (2, 3), (2, 4), (2, 7), (2, 8), (3, 2), (3, 4), (3, 7),
            (3, 14), (4, 2), (4, 4), (4, 7), (4, 12), (4, 14), (5, 3), (5, 4),
            (5, 5), (5, 6), (5, 7), (5, 11), (5, 12), (5, 13), (5, 14), (6, 6),
            (6, 13), (7, 2), (7, 3), (7, 5), (7, 6), (7, 10), (7, 11), (7, 13),
            (7, 14), (8, 2), (8, 6), (8, 8), (8, 10), (8, 12), (8, 14), (9, 2),
            (9, 3), (9, 4), (9, 5), (9, 6), (9, 7), (9, 8), (9, 9), (9, 10),
            (9, 11), (9, 12), (9, 13), (9, 14), (10, 3), (10, 12), (11, 2), (11, 3),
            (11, 4), (11, 7), (11, 10), (11, 11), (11, 12), (11, 13), (11, 14), (12, 2),
            (12, 4), (12, 7), (12, 8), (12, 9), (12, 12), (13, 2), (13, 4), (13, 5),
            (13, 6), (13, 7), (13, 12), (14, 2), (14, 4), (14, 7), (14, 12), (14, 13),
            (14, 14),
        }),
    },
    'azeyma': {
        1: frozenset({
            (3, 3), (3, 4), (3, 5), (3, 9), (3, 13), (4, 5), (4, 6), (4, 7),
            (4, 9), (4, 10), (4, 11), (4, 13), (5, 5), (5, 7), (5, 8), (5, 9),
            (5, 11), (5, 12), (5, 13), (6, 4), (6, 7), (6, 11), (7, 4), (7, 5),
            (7, 6), (7, 7), (7, 8), (7, 10), (7, 11), (8, 6), (8, 8), (8, 10),
            (9, 3), (9, 4), (9, 5), (9, 6), (9, 7), (9, 8), (9, 9), (9, 10),
            (9, 11), (9, 12), (9, 13), (10, 3), (10, 7), (10, 12), (11, 3), (11, 7),
            (11, 12), (11, 13), (12, 3), (12, 7), (12, 13), (13, 3), (13, 7), (13, 13),
        }),
        2: frozenset({
            (3, 3), (3, 11), (3, 12), (3, 13), (4, 3), (4, 7), (4, 13), (5, 3),
            (5, 4), (5, 5), (5, 7), (5, 8), (5, 9), (5, 10), (5, 11), (5, 13),
            (6, 3), (6, 5), (6, 6), (6, 7), (6, 11), (6, 13), (7, 3), (7, 4),
            (7, 7), (7, 11), (7, 12), (7, 13), (8, 4), (8, 7), (8, 8), (8, 12),
            (9, 3), (9, 4), (9, 7), (9, 11), (9, 12), (10, 3), (10, 11), (11, 3),
            (11, 11), (12, 3), (12, 11), (13, 3), (13, 4), (13, 5), (13, 11), (13, 12),
            (13, 13),
        }),
        3: frozenset({
            (3, 3), (4, 3), (4, 5), (4, 6), (4, 7), (5, 3), (5, 4), (5, 5),
            (5, 7), (5, 10), (5, 11), (5, 12), (5, 13), (6, 7), (6, 9), (6, 12),
            (7, 7), (7, 8), (7, 9), (7, 10), (7, 11), (7, 12), (7, 13), (8, 8),
            (8, 10), (8, 13), (9, 4), (9, 5), (9, 6), (9, 7), (9, 8), (9, 12),
            (9, 13), (10, 4), (10, 12), (11, 4), (11, 5), (11, 12), (11, 13), (12, 5),
            (12, 13), (13, 5), (13, 6), (13, 13),
        }),
        4: frozenset({
            (2, 8), (2, 9), (3, 9), (3, 10), (3, 11), (3, 12), (4, 12), (5, 12),
            (5, 13), (5, 14), (6, 13), (7, 4), (7, 5), (7, 6), (7, 13), (7, 14),
            (8, 2), (8, 6), (8, 8), (8, 14), (9, 2), (9, 3), (9, 4), (9, 5),
            (9, 6), (9, 7), (9, 8), (9, 9), (9, 10), (9, 11), (9, 12), (9, 13),
            (9, 14), (10, 3), (10, 12), (11, 3), (11, 4), (11, 12), (12, 4), (12, 12),
            (13, 4), (13, 5), (13, 6), (13, 7), (13, 11), (13, 12), (13, 14), (14, 2),
            (14, 3), (14, 4), (14, 12), (14, 13), (14, 14),
        }),
    },
}


def original_normal_start(key, state):
    start = deepcopy(state['S0'])
    for b, r, c, delta, _ in study.PROFILES[key]["moves"]:
        (start[b].add if delta > 0 else start[b].discard)((r, c))
    for board, positions in NORMAL_START.get(key, {}).items():
        start[board] = set(positions)
    if key == 'nimeia':
        # 23手を作った時点のジケル。日次取得で増減した仕上げ2マスを混ぜない。
        start[2].discard((11, 12))
        start[2].add((8, 4))
    return start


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
                initial = original_normal_start(k, st)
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
        now = original_normal_start(k, st)
        boards = st['B']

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

    def test_nimeia_finish_only_moves_the_last_zikel_point(self):
        key = 'nimeia'
        st = planner.STATE[key]
        profile = study.PROFILES[key]
        boards = st['B']
        current = original_normal_start(key, st)

        for board, row, col, _delta, _effect in profile['moves']:
            current[board] ^= {(row, col)}
        self.assertEqual(('done', []), study.exchange(profile, boards, current, study.NORMAL, {}))

        # 19:35の公式配置。23手の目標との差はジケルのこの1点交換だけ。
        current[2].add((11, 12))
        current[2].remove((8, 4))
        status, steps = study.exchange(profile, boards, current, study.NORMAL, {})
        self.assertEqual('ready', status)
        self.assertEqual([
            (2, (11, 12), 1, 1),
            (2, (8, 4), -1, 0),
        ], steps)

        current[2].remove((11, 12))
        self.assertEqual(('changed', []), study.exchange(profile, boards, current, study.NORMAL, {}))
        current[2].add((8, 4))
        self.assertEqual(('done', []), study.exchange(profile, boards, current, study.NORMAL, {}))

        # 23手の元目標が未完了なら、同じ2マスの見た目だけで仕上げを出さない。
        current[2].add((11, 12))
        current[2].remove((8, 4))
        board, row, col, _delta, _effect = next(move for move in profile['moves'] if move[3] > 0)
        current[board].add((row, col))
        self.assertNotEqual('ready', study.exchange(profile, boards, current, study.NORMAL, {})[0])

    def test_nimeia_finish_note_is_used_instead_of_the_original_plan_note(self):
        st = planner.STATE['nimeia']
        profile = study.PROFILES['nimeia']
        partial = dict(st, C=dict(st['C'], study_status='ready'),
                       pnow={'steps': [(2, (11, 12), 1, 1), (2, (8, 4), -1, 0)]})
        html = study.panel('nimeia', partial)
        self.assertIn(profile['finish_note'], html)
        self.assertNotIn(profile['note'], html)

        original_tail = [(2, (4, 5), 2, 2), (1, (11, 8), -3, 0)]
        self.assertFalse(study.is_finish(profile, original_tail))
        partial['pnow'] = {'steps': original_tail}
        html = study.panel('nimeia', partial)
        self.assertNotIn(profile['finish_note'], html)

    def test_restarted_plan_does_not_repeat_original_checkpoint(self):
        st = planner.STATE["azeyma"]
        profile = study.PROFILES["azeyma"]
        status, steps = study.exchange(profile, st["B"], original_normal_start("azeyma", st),
                                       study.NORMAL, {})
        self.assertEqual("ready", status)
        partial = dict(st, C=dict(st["C"], study_status=status),
                       pnow={"steps": steps[profile["pause"]:]})
        html = study.panel("azeyma", partial)
        self.assertIn("残りの手順に番号を振り直しました", html)
        self.assertNotIn(profile["note"], html)
        extra = original_normal_start("azeyma", st)
        for b, pos, delta, _ in steps:
            if delta < 0:
                extra[b].add(pos)
        self.assertEqual(("done", []), study.exchange(profile, st["B"], extra, study.NORMAL, {}))

    def test_azeyma_revision_only_resumes_from_zero_balance_checkpoints(self):
        key = "azeyma"
        st = planner.STATE[key]
        profile = study.PROFILES[key]
        boards = st["B"]
        current = original_normal_start(key, st)

        self.assertEqual("2026-12-24 現装備・6枠で8手追記", profile["revision"])
        # 旧18手の伸びは12/27 15:55の装備・6枠・特殊盤で固定。日次取得による装備更新を混ぜない。
        model = copy(planner.RP._opt(key)[2])
        model.base = dict(
            pierce=900, sealAdd=40, wAmp=10, perfect=10.1, defense=3318, crit=304,
            baseAtk=505, atkPct=12.7, wMax=245, wMin=223, speed=10.6, multi=2,
            pveAmp=5.5, critPct=9, cdr=4.2, hard=0.5, addAtk=34, addDef=320,
        )
        model.skbase = dict.fromkeys(
            "連撃 飛脚 暴走 疾風撃 連環拳 台風連打 回転脚 地面強打 爆裂拳 昇天打 衝撃解除 "
            "戦線維持 正面突破 威勢 衝撃的中 巨大な怒り 蘇生の契約".split(), 10,
        )
        model.skbase.update({"鉄山靠": 1, "精神転換": 3, "暴走増幅": 11, "衝撃打": 3, "軽量化": 4})
        model.stg = {"激怒": 15, "全力": 15, "破砕": 10, "分身": 10, "空破斬": 10, "集中ガード": 5}
        model.equip = list(model.stg)
        model.enemy = {
            "boss": {"def": 8000, "res": 65, "critRes": 356},
            "pve": {"def": 1800, "res": 10, "critRes": 356},
        }
        current.update({5: {(8, 8), (7, 8)}, 6: {(8, 8)}, 7: {(8, 8)}})
        baseline = {mode: model.ev(current, mode) for mode in ("boss", "pve")}
        status, full = study.exchange(profile, boards, current, study.NORMAL, {})
        self.assertEqual("ready", status)
        self.assertEqual(18, len(full))

        for index, (board, row, col, _delta, _effect) in enumerate(profile["moves"], 1):
            current[board] ^= {(row, col)}
            status, remaining = study.exchange(profile, boards, current, study.NORMAL, {})
            if index in (5, 10, 12, 14, 16):
                self.assertEqual("ready", status, index)
                self.assertEqual(18 - index, len(remaining), index)
                self.assertEqual(0, remaining[-1][-1], index)
            elif index in (11, 13, 15, 17):
                self.assertEqual(("changed", []), (status, remaining), index)
        self.assertEqual(("done", []), study.exchange(profile, boards, current, study.NORMAL, {}))
        gain = sum(model.ev(current, mode) / value - 1 for mode, value in baseline.items()) / 2
        self.assertGreater(gain * 100, 1.8)

        partial = dict(
            st,
            C=dict(st["C"], study_status="ready"),
            pnow={"steps": full[12:]},
        )
        html = study.panel(key, partial)
        self.assertIn("2026-12-24 現装備・6枠で8手追記", html)
        self.assertIn("残り0点で中断・更新", html)

    def test_changed_status_does_not_present_a_change_plan(self):
        st = planner.STATE["azeyma"]
        changed = dict(
            st,
            C=dict(st["C"], study_status="changed"),
            pnow=None,
            S1=st["S0"],
        )

        html = study.panel("azeyma", changed)

        self.assertIn("現在の盤面を確認", html)
        self.assertIn("未配分の通常結晶は公式情報から取得できません", html)
        self.assertNotIn(study.PROFILES["azeyma"]["title"], html)
        self.assertNotIn("bs-diff up", html)
        self.assertNotIn("bs-change", html)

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
