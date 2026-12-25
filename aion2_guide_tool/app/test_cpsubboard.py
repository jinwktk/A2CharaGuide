"""サブ用経路の許可範囲、同一効果の移し替え、PvPを保つ分岐を検証する。"""

from unittest import TestCase
from unittest.mock import patch

import bd
import cpboard
import cpplan
from test_cpplan import plans


def _state(board):
    def node(*effects):
        return dict(type="Stat", grade="Common", effectList=[{"desc": text} for text in effects])

    grid = {
        (8, 8): dict(type="Start", grade="None", effectList=[]),
        (8, 9): node("PvE回避 +5"),
        (7, 8): node("MP +50"),
        (9, 8): node("PvE回避 +5", "PvE命中 +5"),
        (8, 7): node("HP +100"),
    }
    return dict(
        C=dict(k="nyr", open_boards=[board]),
        skills=[],
        info={"profile": {"combatPower": 130000}},
        B={board: grid},
        S0={board: {(8, 8), (8, 9), (7, 8)}},
    )


class SubBoardTest(TestCase):
    def test_relocation_requires_replacement_first_and_restores_the_loan(self):
        state = _state(5)
        target = {5: {(8, 8), (7, 8), (9, 8)}}
        self.assertIsNone(cpboard.route(state, {}, target))
        route = cpboard.route(state, {}, target, 0, sub_special=True)
        self.assertEqual(
            route["swaps"],
            [(5, (7, 8), -1), (5, (9, 8), 1), (5, (8, 9), -1), (5, (7, 8), 1)],
        )
        self.assertAlmostEqual(route["gain"], cpplan.stat_diff(state, target))
        self.assertEqual(route["now"], target)

    def test_identical_final_evasion_is_not_enough_without_safe_intermediate_steps(self):
        state = _state(5)
        state["S0"][5].remove((7, 8))
        target = {5: {(8, 8), (9, 8)}}
        self.assertIsNone(cpboard.route(state, {}, target, 0, sub_special=True))

    def test_cannot_remove_an_unpriced_effect_or_replace_it_with_another_effect(self):
        state = _state(5)
        target = {5: {(8, 8), (7, 8), (8, 7)}}
        self.assertIsNone(cpboard.route(state, {}, target, sub_special=True))
        with self.assertRaises(ValueError):
            cpplan.stat_diff(state, target)
        state["B"][5][8, 9]["effectList"].append({"desc": "係数不明 +1"})
        target = {5: {(8, 8), (7, 8), (9, 8)}}
        self.assertIsNone(cpboard.route(state, {}, target, sub_special=True))
        with self.assertRaises(ValueError):
            cpplan.stat_diff(state, target)

    def test_asfel_changes_require_a_sub_and_an_unlocked_board(self):
        state = _state(6)
        state["B"][6][8, 9]["effectList"][0]["desc"] = "PvP攻撃力 +3"
        target = {6: {(8, 8), (7, 8), (8, 7)}}
        self.assertIsNone(cpboard.route(state, {}, target))
        self.assertGreater(cpboard.route(state, {}, target, sub_special=True)["gain"], 0)
        state["C"]["open_boards"] = []
        self.assertIsNone(cpboard.route(state, {}, target, sub_special=True))
        state["C"].update(k="nimeiya", open_boards=[6])
        self.assertIsNone(cpboard.route(state, {}, target, sub_special=True))
        with self.assertRaises(ValueError):
            cpboard.sub_plan(state, {}, 6)

    def test_missing_or_stale_result_cannot_change_current_asfel(self):
        state = _state(6)
        for target in (None, {(8, 8)}, {(8, 8), (0, 0), (7, 8)}):
            with self.subTest(target=target), patch("cpsolver.best", return_value=target):
                result = cpboard.sub_plan(state, {}, 6, extra=0)
                self.assertEqual(result["now"], state["S0"])
                self.assertEqual(result["swaps"], [])

    def test_asfel_variants_are_separate_and_preserve_their_own_budget(self):
        for key, state, plan in plans():
            if plan["guarded"]:
                continue
            primary = plan["special_only"][6]
            alt = primary.get("pvp_keep")
            if not alt:
                continue
            with self.subTest(key=key):
                nodes = state["B"][6]
                current = set(state["S0"][6])
                protected = {
                    p
                    for p in current
                    if bd.eff(nodes[p]).startswith(("PvPダメージ耐性 ", "PvPダメージ増幅 "))
                }
                self.assertTrue(protected - primary["now"][6])
                balance = 0
                for board, pos, delta in alt["swaps"]:
                    self.assertEqual(board, 6)
                    self.assertEqual(abs(delta), bd.COST[nodes[pos]["grade"]])
                    self.assertEqual(pos in current, delta < 0)
                    current ^= {pos}
                    balance -= delta
                    self.assertGreaterEqual(balance, 0)
                    self.assertTrue(bd.connected(nodes, current))
                self.assertEqual(balance, 0)
                self.assertEqual(current, alt["now"][6])
                self.assertTrue(protected <= current)
                self.assertAlmostEqual(cpplan.stat_diff(state, {6: current}), alt["gain"])
                self.assertTrue(0 < alt["gain"] <= primary["gain"])
