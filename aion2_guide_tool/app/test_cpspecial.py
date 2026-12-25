"""メインのスキルと通常盤を保つ、特別盤だけの戦闘力案を検証する。"""

from __future__ import annotations

import unittest
from collections import Counter
from copy import deepcopy
from itertools import product

import bd
import cpplan
import cpsearch
import research_patch as rp
from specialboard import changes
from test_cpplan import plans


def main_case():
    return next(row for row in plans() if row[0] == "nimeiya")


def replay(state, route, boards):
    """現在盤から交換を再生し、結晶残高と接続を各手で検証する。"""
    current = {board: set(cells) for board, cells in boards.items()}
    balance = 0
    for board, position, amount in route["swaps"]:
        node = state["B"][board][position]
        if amount < 0:
            current[board].remove(position)
        else:
            current[board].add(position)
        balance -= amount
        if balance < 0:
            raise AssertionError("交換途中で専用結晶が不足しています")
        if not bd.connected(state["B"][board], current[board]):
            raise AssertionError("交換途中で中央との接続が切れています")
        if abs(amount) != bd.COST[node["grade"]]:
            raise AssertionError("交換量がマスの費用と一致しません")
    if balance:
        raise AssertionError("交換完了時の専用結晶残高が0ではありません")
    return current


class SpecialOnlyPlanTest(unittest.TestCase):
    def test_special_only_plan_is_available_only_for_the_main_sorcerer(self):
        actual = {key: result.get("special_only") for key, _state, result in plans()}
        self.assertIsNotNone(actual.pop("nimeiya"))
        self.assertTrue(all(value is None for value in actual.values()))

    def test_special_only_plan_uses_each_independent_board_in_requested_order(self):
        _key, _state, result = main_case()
        self.assertEqual(list(result["special_only"]), [7, 5, 6])

    def test_special_only_plan_maximizes_cp_among_reachable_fire_safe_candidates(self):
        key, state, result = main_case()
        model = rp._opt(key)[2]
        raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
        stigmas = {name: level for name, level in state["stig_cur"].items() if level}
        current_plans = {
            bd.BN[board]: cpplan.cpboard.plan(state, raw, (board,), cpplan.EXTRA_CRYSTALS)
            for board in (5, 7)
        }
        options = cpsearch.special_layouts(state, cpplan.GROUPS, current_plans, raw)
        ranks = []
        for marchutan, ariel in product(options[7], options[5]):
            route7 = cpplan.cpboard.route(state, raw, marchutan, extra=0)
            route5 = cpplan.cpboard.route(state, raw, ariel, extra=0)
            stage7 = cpplan.allocation(state, model, raw, stigmas, {**state["S0"], **marchutan})
            final = cpplan.allocation(state, model, raw, stigmas, {**state["S0"], **marchutan, **ariel})
            if route7 and route5 and min(stage7.boss, stage7.mob, final.boss, final.mob) >= 0:
                ranks.append(
                    (
                        final.board_gain,
                        min(final.boss, final.mob),
                        final.boss + final.mob,
                        -len(route7["swaps"]) - len(route5["swaps"]),
                    )
                )
        selected = result["special_only"]
        chosen = cpplan.allocation(
            state,
            model,
            raw,
            stigmas,
            {
                **state["S0"],
                7: selected[7]["now"][7],
                5: selected[5]["now"][5],
            },
        )
        actual = (
            chosen.board_gain,
            min(chosen.boss, chosen.mob),
            chosen.boss + chosen.mob,
            -len(selected[7]["swaps"]) - len(selected[5]["swaps"]),
        )
        self.assertEqual(actual, max(ranks))

    def test_special_only_plan_does_not_change_normal_boards(self):
        _key, state, result = main_case()
        boards = {board: set(cells) for board, cells in state["S0"].items()}
        for board, route in result["special_only"].items():
            boards[board] = set(route["now"][board])
        self.assertTrue(all(boards[board] == state["S0"][board] for board in (1, 2, 3, 4)))

    def test_every_special_only_route_preserves_budget_and_connection_at_each_step(self):
        _key, state, result = main_case()
        boards = {board: set(cells) for board, cells in state["S0"].items()}
        for board, route in result["special_only"].items():
            with self.subTest(board=board):
                boards = replay(state, route, boards)
                self.assertEqual(boards[board], route["now"][board])
                self.assertEqual(route["spent"], cpplan.cpboard._spent(state, route["now"], (board,)))

    def test_each_special_only_route_reports_its_independent_cp_and_firepower(self):
        key, state, result = main_case()
        model = rp._opt(key)[2]
        current_raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
        current_stigmas = {name: level for name, level in state["stig_cur"].items() if level}
        for board, route in result["special_only"].items():
            boards = {b: set(cells) for b, cells in state["S0"].items()}
            boards[board] = set(route["now"][board])
            actual = cpplan.allocation(state, model, current_raw, current_stigmas, boards)
            with self.subTest(board=board):
                self.assertAlmostEqual(route["gain"], actual.board_gain)
                self.assertAlmostEqual(route["boss"], actual.boss)
                self.assertAlmostEqual(route["mob"], actual.mob)

    def test_each_completed_special_board_keeps_cumulative_firepower_at_or_above_current(self):
        _key, _state, result = main_case()
        for board, route in result["special_only"].items():
            with self.subTest(board=board):
                self.assertGreaterEqual(route["total_boss"], 0)
                self.assertGreaterEqual(route["total_mob"], 0)

    def test_each_completed_special_board_reports_recalculated_cumulative_totals(self):
        key, state, result = main_case()
        model = rp._opt(key)[2]
        raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
        stigmas = {name: level for name, level in state["stig_cur"].items() if level}
        boards = {board: set(cells) for board, cells in state["S0"].items()}
        for board, route in result["special_only"].items():
            boards[board] = set(route["now"][board])
            actual = cpplan.allocation(state, model, raw, stigmas, boards)
            with self.subTest(board=board):
                self.assertEqual(route["total_gain"], actual.gain)
                self.assertAlmostEqual(route["total_boss"], actual.boss)
                self.assertAlmostEqual(route["total_mob"], actual.mob)

    def test_asfel_route_restores_every_temporarily_removed_shared_cell(self):
        _key, state, result = main_case()
        route = result["special_only"][6]
        if not route["swaps"]:
            self.skipTest("アスフェルは公式状態のまま維持されています")
        operations = Counter(
            (position, -1 if amount < 0 else 1) for _board, position, amount in route["swaps"]
        )
        restored = {
            position
            for position in state["S0"][6] & route["now"][6]
            if operations[position, -1] and operations[position, 1]
        }
        self.assertTrue(restored)

    def test_asfel_route_trades_only_pvp_evasion_for_mp(self):
        _key, state, result = main_case()
        route = result["special_only"][6]
        if not route["swaps"]:
            self.assertEqual(route["now"][6], state["S0"][6])
            self.assertEqual(route["gain"], 0)
            return
        actual = {
            (name, value, percent)
            for name, value, percent in changes(state["B"][6], state["S0"][6], route["now"][6])
        }
        self.assertEqual(actual, {("MP", 50.0, False), ("PvP回避", -3.0, False)})

    def test_asfel_route_is_skipped_when_a_required_effect_has_changed(self):
        key, state, result = main_case()
        changed = deepcopy(state)
        changed["B"][6][9, 8]["effectList"] = [{"desc": "HP +100"}]
        prior = {
            board: route["now"][board] for board, route in result["special_only"].items() if board != 6
        }
        raw = {skill["name"]: skill["base0"] for skill in changed["skills"]}
        stigmas = {name: level for name, level in changed["stig_cur"].items() if level}
        route = cpplan._asfel_special_only(changed, rp._opt(key)[2], raw, stigmas, prior)
        self.assertFalse(route["swaps"])
        self.assertEqual(route["now"][6], state["S0"][6])

    def test_asfel_route_is_skipped_after_the_target_is_already_applied(self):
        key, state, result = main_case()
        selected = result["special_only"][6]
        if not selected["swaps"]:
            self.skipTest("アスフェルは公式状態のまま維持されています")
        applied = deepcopy(state)
        applied["S0"][6] = set(selected["now"][6])
        for position, node in applied["B"][6].items():
            node["open"] = int(position in applied["S0"][6])
        prior = {
            board: route["now"][board] for board, route in result["special_only"].items() if board != 6
        }
        raw = {skill["name"]: skill["base0"] for skill in applied["skills"]}
        stigmas = {name: level for name, level in applied["stig_cur"].items() if level}
        route = cpplan._asfel_special_only(applied, rp._opt(key)[2], raw, stigmas, prior)
        self.assertFalse(route["swaps"])
        self.assertEqual(route["now"][6], applied["S0"][6])


if __name__ == "__main__":
    unittest.main()
