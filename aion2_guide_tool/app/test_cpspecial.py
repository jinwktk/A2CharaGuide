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


def sub_cases():
    return tuple(row for row in plans() if row[0] != "nimeiya")


def unknown_effects(state, board, position):
    cp = state["info"]["profile"]["combatPower"]
    return [
        effect["desc"]
        for effect in state["B"][board][position].get("effectList") or ()
        if cpplan.stat_cp(effect["desc"], cp) is None
    ]


def zero_budget_state(*, unlocked):
    start, first = (8, 8), (8, 9)
    return {
        "B": {
            7: {
                start: {"type": "Start", "grade": "None", "effectList": []},
                first: {"type": "Stat", "grade": "Common", "effectList": [{"desc": "HP +100"}]},
            }
        },
        "S0": {7: {start}},
        "C": {"k": "fixture", "open_boards": [7] if unlocked else []},
        "info": {"profile": {"combatPower": 100_000}},
        "skills": [],
    }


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
    def test_every_character_has_a_special_only_plan(self):
        actual = {key: result.get("special_only") for key, _state, result in plans()}
        self.assertEqual(set(actual), {key for key, _state, _result in plans()})
        self.assertTrue(all(value is not None for value in actual.values()))

    def test_special_only_plan_uses_each_independent_board_in_requested_order(self):
        _key, _state, result = main_case()
        self.assertEqual(list(result["special_only"]), [7, 5, 6])

    def test_sub_cp_optimizer_is_not_applied_to_main_full_asfel_plan(self):
        _key, state, result = main_case()
        route = result["boards"]["アスフェル"]
        self.assertEqual(route["swaps"], [])
        self.assertEqual(route["now"][6], state["S0"][6])

    def test_sub_special_only_plan_uses_ariel_marchutan_asfel_order(self):
        for key, _state, result in sub_cases():
            with self.subTest(character=key):
                self.assertEqual(list(result["special_only"]), [5, 7, 6])

    def test_sub_special_only_targets_match_full_cp_plan(self):
        for key, _state, result in sub_cases():
            for board, name in ((5, "アリエル"), (7, "マルクタン"), (6, "アスフェル")):
                with self.subTest(character=key, board=board):
                    standalone = result["special_only"][board]
                    full = result["boards"][name]
                    self.assertEqual(standalone["now"], full["now"])
                    self.assertEqual(standalone["swaps"], full["swaps"])
                    self.assertAlmostEqual(standalone["gain"], full["gain"])
                    self.assertEqual(standalone["future"], full["future"])
                    self.assertEqual(standalone["growth"], full["growth"])
                    self.assertAlmostEqual(standalone["future_gain"], full["future_gain"])

    def test_sub_special_board_plan_does_not_change_normal_boards(self):
        for key, state, result in sub_cases():
            for board, route in result["special_only"].items():
                boards = {b: set(cells) for b, cells in state["S0"].items()}
                boards[board] = set(route["now"][board])
                with self.subTest(character=key, board=board):
                    self.assertTrue(all(boards[b] == state["S0"][b] for b in (1, 2, 3, 4)))

    def test_sub_special_board_gain_and_firepower_are_independently_recalculated(self):
        for key, state, result in sub_cases():
            model = rp._opt(key)[2]
            raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
            stigmas = {name: level for name, level in state["stig_cur"].items() if level}
            for board, route in result["special_only"].items():
                boards = {b: set(cells) for b, cells in state["S0"].items()}
                boards[board] = set(route["now"][board])
                actual = cpplan.allocation(state, model, raw, stigmas, boards)
                with self.subTest(character=key, board=board):
                    self.assertAlmostEqual(route["gain"], actual.board_gain)
                    self.assertAlmostEqual(route["boss"], actual.boss)
                    self.assertAlmostEqual(route["mob"], actual.mob)

    def test_sub_special_board_cumulative_values_are_recalculated_in_display_order(self):
        for key, state, result in sub_cases():
            model = rp._opt(key)[2]
            raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
            stigmas = {name: level for name, level in state["stig_cur"].items() if level}
            boards = {b: set(cells) for b, cells in state["S0"].items()}
            for board, route in result["special_only"].items():
                boards[board] = set(route["now"][board])
                actual = cpplan.allocation(state, model, raw, stigmas, boards)
                with self.subTest(character=key, board=board):
                    self.assertEqual(route["total_gain"], actual.gain)
                    self.assertAlmostEqual(route["total_boss"], actual.boss)
                    self.assertAlmostEqual(route["total_mob"], actual.mob)

    def test_sub_special_board_swaps_preserve_budget_and_connection(self):
        for key, state, result in sub_cases():
            for board, route in result["special_only"].items():
                with self.subTest(character=key, board=board):
                    current = replay(state, route, {b: set(cells) for b, cells in state["S0"].items()})
                    self.assertEqual(current[board], route["now"][board])
                    self.assertEqual(
                        route["spent"], cpplan.cpboard._spent(state, {board: state["S0"][board]}, (board,))
                    )
                    self.assertEqual(
                        route["spent"], cpplan.cpboard._spent(state, {board: current[board]}, (board,))
                    )

    def test_sub_special_board_growth_stays_within_twenty_extra_crystals(self):
        for key, state, result in sub_cases():
            for board, route in result["special_only"].items():
                current = {board: set(route["now"][board])}
                spent = route["spent"]
                swapped = {(actual, position) for actual, position, _amount in route["swaps"]}
                seen = set()
                for actual_board, position, amount in route["growth"]:
                    with self.subTest(character=key, board=board, position=position):
                        self.assertEqual(actual_board, board)
                        self.assertNotIn(position, seen)
                        self.assertNotIn((actual_board, position), swapped)
                        self.assertGreater(amount, 0)
                        self.assertEqual(amount, bd.COST[state["B"][board][position]["grade"]])
                        self.assertNotIn(position, current[board])
                        current[board].add(position)
                        self.assertTrue(bd.connected(state["B"][board], current[board]))
                        self.assertLessEqual(cpplan.cpboard._spent(state, current, (board,)), spent + 20)
                        seen.add(position)
                self.assertEqual(current, route["future"])
                self.assertEqual(
                    route["remaining"],
                    spent + 20 - cpplan.cpboard._spent(state, current, (board,)),
                )

    def test_sub_special_board_future_gain_matches_the_acquired_growth_positions(self):
        for key, state, result in sub_cases():
            raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
            for board, route in result["special_only"].items():
                before = cpplan.cpboard._score(
                    state, raw, cpplan.cpboard._global_sets(state, {board: route["now"][board]})
                )
                after = cpplan.cpboard._score(
                    state, raw, cpplan.cpboard._global_sets(state, {board: route["future"][board]})
                )
                with self.subTest(character=key, board=board):
                    self.assertAlmostEqual(route["future_gain"], after - before)

    def test_sub_special_board_never_reduces_an_existing_unknown_effect(self):
        for key, state, result in sub_cases():
            for board, route in result["special_only"].items():
                current = set(state["S0"][board])
                original = Counter(
                    effect for position in current for effect in unknown_effects(state, board, position)
                )
                for step, (actual, position, amount) in enumerate(route["swaps"], 1):
                    (current.remove if amount < 0 else current.add)(position)
                    counts = Counter(
                        effect
                        for candidate in current
                        for effect in unknown_effects(state, board, candidate)
                    )
                    with self.subTest(character=key, board=board, step=step):
                        self.assertTrue(all(counts[effect] >= count for effect, count in original.items()))

    def test_sub_special_board_keeps_other_unknown_effect_positions_fixed(self):
        replaceable = {"PvE回避 +5"}
        for key, state, result in sub_cases():
            for board, route in result["special_only"].items():
                removed = {
                    position
                    for actual, position, amount in route["swaps"]
                    if actual == board
                    and amount < 0
                    and any(effect not in replaceable for effect in unknown_effects(state, board, position))
                }
                with self.subTest(character=key, board=board):
                    self.assertFalse(removed)

    def test_sub_special_board_cp_gain_is_at_least_the_previous_planner(self):
        for key, state, result in sub_cases():
            raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
            for board, route in result["special_only"].items():
                previous = cpplan.cpboard.plan(state, raw, (board,), cpplan.EXTRA_CRYSTALS)
                with self.subTest(character=key, board=board):
                    self.assertGreaterEqual(route["gain"], previous["gain"])

    def test_locked_zero_budget_sub_special_board_defers_its_first_step(self):
        state = zero_budget_state(unlocked=False)
        route = cpplan.cpboard.sub_plan(state, {}, 7)
        self.assertTrue(route["locked"])
        self.assertEqual(route["growth"], [])
        self.assertEqual(route["future_gain"], 0)
        self.assertEqual(route["after_unlock"], [(7, (8, 9), 1)])

    def test_unlocked_zero_budget_sub_special_board_offers_growth(self):
        state = zero_budget_state(unlocked=True)
        route = cpplan.cpboard.sub_plan(state, {}, 7)
        self.assertFalse(route["locked"])
        self.assertEqual(route["growth"], [(7, (8, 9), 1)])
        self.assertGreater(route["future_gain"], 0)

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
