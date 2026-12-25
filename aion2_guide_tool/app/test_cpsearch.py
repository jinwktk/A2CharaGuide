"""メインの火力制約と、毎日の公式データ更新に対する退避を確認する。"""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cpplan
import cpsearch
import cpview


class PowerGuardTest(unittest.TestCase):
    def test_rejects_even_a_tiny_loss_in_either_mode_before_rounding(self):
        for pair in ((-0.00001, 9), (10, -0.00001), (float("inf"), 3), (0, float("nan"))):
            with self.subTest(pair=pair):
                self.assertFalse(cpplan.meets_floor(*pair))
        self.assertTrue(cpplan.meets_floor(0, 0))

    def test_cp_first_then_weaker_mode_then_total_and_skip_lower_scores(self):
        candidates = {
            5: [("only", [(1, 0), (0, 20)], {})],
            8: [("lost", [(12, -0.0001), (-1, 15)], {})],
            4: [("skip", [(30, 30)], {})],
            6: [("best", [(0.1, 8), (0.2, 0.2), (0.3, 0.2)], {})],
        }
        seen = []

        def power(raw, trial, boards):
            seen.append(raw)
            return trial

        best, excluded = cpplan._choose(candidates, power)
        self.assertEqual(best, ("best", (0.3, 0.2), {}))
        self.assertEqual(excluded, ("lost", (12, -0.0001), {}))
        self.assertEqual(set(seen), {"lost", "best"})

    def test_unchanged_is_valid_when_all_increases_fail(self):
        candidates = {0: [("current", [(0, 0)], {})], 1: [("bad", [(0.5, -0.2)], {})]}
        best, rejected = cpplan._choose(candidates, lambda raw, trial, cells: trial)
        self.assertEqual(best[0], "current")
        self.assertEqual(rejected[0], "bad")
        self.assertEqual(cpplan._choose({}, lambda *_: None), (None, None))

    def test_new_raw_levels_that_block_the_route_do_not_prevent_a_safe_second_choice(self):
        cells = {1: {"start", "new"}}
        st = {"S0": {1: {"start", "old"}}, "stig_cur": {}}
        candidates = {10: [({"a": 2}, [{}, {"b": 1}], cells)], 9: [({"a": 1}, [{}], cells)]}

        def route(state, raw, target, extra):
            return None if raw["a"] == 2 else {"now": target}

        with (
            patch.object(cpplan, "GROUPS", {"通常": (1,)}),
            patch.object(cpplan.synergy, "scores", return_value=(1, 1)),
            patch.object(cpplan, "_power", return_value=(0, 0)),
            patch.object(cpplan, "_candidates", return_value=candidates),
            patch.object(cpplan.cpboard, "route", side_effect=route) as checked,
            patch.object(
                cpplan,
                "allocation",
                side_effect=lambda _, m, raw, s, b: SimpleNamespace(raw=raw, boss=0, mob=0),
            ),
        ):
            chosen, plans, excluded = cpplan._guarded(st, None, None, None, None)
        self.assertEqual(checked.call_count, 2)
        self.assertEqual(chosen.raw, {"a": 1})
        self.assertEqual(plans["通常"]["now"], cells)
        self.assertIsNone(excluded)

    def test_checkpoints_keep_independent_copies_when_a_temporary_leaf_is_restored(self):
        st = {"S0": {7: {"start", "leaf", "bridge"}}}
        plan = {
            "now": {7: {"start", "leaf", "new"}},
            "swaps": [(7, "leaf", -1), (7, "new", 1), (7, "bridge", -1), (7, "leaf", 1)],
            "stops": [(2, 0), (4, 3)],
        }
        first, last = cpsearch.checkpoints(st, plan)
        self.assertEqual(first, (2, {7: {"start", "bridge", "new"}}))
        self.assertEqual(last, (4, plan["now"]))
        self.assertEqual(st["S0"][7], {"start", "bridge", "leaf"})

    def test_invalid_stigma_candidates_are_skipped_and_same_cp_permutations_kept(self):
        current = {"A": 5, "B": 1}
        st = {
            "C": {"stig_slots": 2, "stig_plan": {"A": 5, "B": 10}},
            "st0": 6,
            "stig_cur": current,
            "eq": {"skill": {"skillList": [{"name": n, "acquired": 1, "category": "Dp"} for n in current]}},
        }
        kept = SimpleNamespace(stigmas={"C": 1})
        self.assertEqual(cpsearch.stigma_options(st, current, kept), [current, {"A": 1, "B": 5}])

    def test_stage_order_defers_the_loss_and_includes_preceding_boards(self):
        st = {"S0": {1: set(), 5: set(), 7: set()}}
        plans = {
            "通常": {"now": {1: {1}}, "swaps": [1]},
            "専用": {"now": {7: {2}}, "swaps": [2]},
            "固定": {"now": {5: set()}, "swaps": []},
        }

        def allocate(state, model, raw, stigmas, cells):
            value = 3 * len(cells[7]) - 2 * len(cells[1])
            return SimpleNamespace(gain=sum(map(len, cells.values())), boss=value, mob=value * 2)

        with patch.object(cpplan, "allocation", allocate):
            main = SimpleNamespace(raw={}, stigmas={})
            order, stages = cpplan._stages(st, None, main, plans)
        self.assertEqual(order, ["専用", "通常"])
        self.assertEqual([row["gain"] for row in stages], [0, 1, 2])
        self.assertEqual([row["boss"] for row in stages], [0, 3, 1])
        self.assertEqual(stages[-1]["mob"], 2)

    def test_earlier_stop_counts_prior_boards_once_and_requires_both_modes_to_improve(self):
        route = {
            "prior_gain": 11.75,
            "stops": [(2, 1.75), (4, 6), (6, 9.25)],
            "stop_power": {2: (1.5, 1.2), 4: (0.1, 2), 6: (0.2, 0.1)},
        }
        main = SimpleNamespace(gain=121, skill_gain=100, stigma_gain=0, boss=0.2, mob=0.1)
        plan = {"guarded": True, "main": main, "order": ["通常4盤"], "boards": {"通常4盤": route}}
        note = cpview._earlier_stop({"info": {"profile": {"combatPower": 200000}}}, plan)
        self.assertIn("通常4盤の2手目", note)
        self.assertIn("200,114 CP", note)
        self.assertIn("7 CP低く", note)


if __name__ == "__main__":
    unittest.main()
