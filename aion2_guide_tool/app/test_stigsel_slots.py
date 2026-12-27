"""6枠化したスティグマ選択と盤面比較の回帰テスト。"""

import types
import unittest

import boardopt
import gdata
import stigsel


class FakeModel:
    def __init__(self, weights):
        self.B = {}
        self.X = {'stig': {name: {'dmg': 1} for name in weights}}
        self.stig_cur = {}
        self.equip = []
        self.weights = weights

    def ev(self, _boards, mode='boss', stg=None):
        mode_weight = 1 if mode == 'boss' else 0.9
        return 100 + mode_weight * sum(self.weights[name] * stg.get(name, 0) for name in self.equip)


class ThresholdModel(FakeModel):
    """A needs a seven-level transfer before its specialization is valuable."""

    def __init__(self):
        super().__init__({'A': 0, 'B': 0})

    def ev(self, _boards, mode='boss', stg=None):
        return 100 + (100 if 'A' in self.equip and stg.get('A', 0) >= 17 else 0) + (
            stg.get('A', 0) * 0.1 if 'A' in self.equip else 0
        ) + (
            stg.get('B', 0) if 'B' in self.equip else 0
        )


class StigmaSlotTests(unittest.TestCase):
    @staticmethod
    def select(weights, budget, slots=6, **kwargs):
        model = FakeModel(weights)
        names = list(weights)
        cur = {name: 0 for name in names}
        result = stigsel.run(
            model, cur, names, {'boss': [], 'pve': []}, budget=budget, slots=slots, **kwargs,
        )
        return result[0], result

    def test_sixth_damage_stigma_is_evaluated(self):
        names = list('ABCDEFG')
        selected, result = self.select(dict(zip(names, range(7, 0, -1))), budget=6)
        self.assertEqual(6, len(selected))
        self.assertEqual(set('ABCDEF'), set(selected))
        self.assertEqual(6, result[3])
        self.assertNotIn('G', selected)

    def test_low_budget_and_locked_floor_stay_feasible(self):
        selected, result = self.select({'A': 4, 'B': 3, 'C': 2, 'D': 1}, budget=3)
        self.assertEqual(3, len(selected))
        self.assertEqual(3, result[3])

        required = gdata.STIG_COST[15] + 5
        selected, result = self.select(
            dict(zip('ABCDEF', range(6, 0, -1))), budget=required,
            lock=('B', 'C'), floor={'A': 15},
        )
        self.assertGreaterEqual(selected['A'], 15)
        self.assertGreaterEqual(selected['B'], 1)
        self.assertGreaterEqual(selected['C'], 1)
        self.assertEqual(6, len(selected))
        self.assertLessEqual(result[3], required)

    def test_fillers_reserve_one_point_for_all_six_slots(self):
        selected, result = self.select(
            {'A': 10}, budget=6, fillers=('F1', 'F2', 'F3', 'F4', 'F5'),
        )
        self.assertEqual({'A', 'F1', 'F2', 'F3', 'F4', 'F5'}, set(selected))
        self.assertEqual({1}, set(selected.values()))
        self.assertEqual(6, result[3])

    def test_pair_refinement_can_cross_a_seven_level_specialization_gap(self):
        model = ThresholdModel()

        selected, _gain, _budget, used, _value = stigsel.run(
            model,
            {'A': 0, 'B': 0},
            ['A', 'B'],
            {'boss': [], 'pve': []},
            budget=78,
            slots=2,
        )

        self.assertEqual({'A': 17, 'B': 13}, selected)
        self.assertEqual(78, used)

    def test_zero_slots_and_impossible_fixed_conditions(self):
        selected, result = self.select({'A': 1}, budget=10, slots=0)
        self.assertEqual({}, selected)
        self.assertEqual(0, result[3])
        with self.assertRaisesRegex(ValueError, '装着枠'):
            self.select({'A': 1, 'B': 1}, budget=10, slots=1, lock=('A', 'B'))

    def test_slot_argument_cannot_exceed_global_limit(self):
        selected, _ = self.select(dict.fromkeys('ABCDEFG', 1), budget=7, slots=99)
        self.assertEqual(6, len(selected))

    def test_board_baseline_includes_six_current_stigmas(self):
        model = boardopt.Model.__new__(boardopt.Model)
        model.B = {}
        model.stig_cur = {name: level for name, level in zip('ABCDEFG', (20, 19, 18, 17, 16, 15, 1))}
        model.stig_equip = list('BCDEFG')
        model.equip = ['recommended']
        calls = []

        def ev(self, _boards, mode='boss', stg=None):
            calls.append((mode, tuple(self.equip)))
            return 100

        model.ev = types.MethodType(ev, model)
        self.assertEqual(100, model.dps({}))
        baseline = [equip for _, equip in calls if equip != ('recommended',)]
        self.assertTrue(baseline)
        self.assertEqual([tuple('BCDEFG')] * 2, baseline)
        self.assertEqual(['recommended'], model.equip)


if __name__ == '__main__':
    unittest.main()
