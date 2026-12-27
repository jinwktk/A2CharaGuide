"""少ない手数の案を、最新状態からだけ案内する回帰テスト。"""

from copy import deepcopy
import unittest
from unittest.mock import patch

import cpplan
import gen
from gdata import SKILL_COST, STIG_COST
import research_patch as rp
import shortplan


def fixture(key):
    """日次データに依存せず、手順の前提と接続・収支を検証する小さな盤面。"""
    skills = [
        {"name": name, "base0": before}
        for name, (before, _after) in shortplan._SKILL.get(key, {}).items()
    ]
    stigmas = {
        name: before for name, (before, _after) in shortplan._STIGMA.get(key, {}).items()
    }
    if key == "nimeia":
        stigmas["矢嵐"] = 2  # ポイントは使用済み、装着枠には入っていない技。

    boards = {}
    opened = {}
    for board, *_rest in shortplan._BOARD.get(key, ()):
        if board in boards:
            continue
        nodes = {}
        for row in range(1, 16):
            for col in range(1, 16):
                nodes[row, col] = {
                    "type": "Start" if (row, col) == (8, 8) else "Stat",
                    "grade": "None" if (row, col) == (8, 8) else "Common",
                    "effectList": [],
                }
        boards[board] = nodes
        opened[board] = set(nodes)
    board_costs = {
        "nimeiya": (3, 3),
        "nime": (1, 1, 2, 4),
        "nimeya": (3, 3),
        "nimeia": (1, 1, 1, 1, 2, 2, 1, 1),
    }
    grades = {1: "Common", 2: "Rare", 3: "Legend", 4: "Unique"}
    for (board, row, col, final_open, effect), cost in zip(
        shortplan._BOARD.get(key, ()), board_costs.get(key, ()), strict=True
    ):
        boards[board][row, col]["effectList"] = [{"desc": part} for part in effect.split(";")]
        boards[board][row, col]["grade"] = grades[cost]
        if final_open:
            opened[board].remove((row, col))

    acquired = set(shortplan._SKILL.get(key, ())) | set(shortplan._STIGMA.get(key, ()))
    equipped = tuple(shortplan._STIGMA.get(key, ()))
    return {
        "C": {"open_boards": tuple(boards)},
        "B": boards,
        "S0": opened,
        "skills": skills,
        "stig_cur": stigmas,
        "stig_equip": equipped,
        "eq": {"skill": {"skillList": [
            {"name": name, "acquired": 1, "category": "Dp" if name in stigmas else "Active"}
            for name in acquired
        ]}},
        "sk0": sum(SKILL_COST[skill["base0"]] for skill in skills),
        "st0": sum(STIG_COST[level] for level in stigmas.values()),
    }


def allocation(_state, _model, raw, stigmas, _boards):
    return cpplan.Allocation(raw, stigmas, {}, 1, 0, 0, 1.0, 1.0)


class ShortPlanTests(unittest.TestCase):
    def fixed_evaluate(self, key, state=None):
        with patch.object(shortplan.cpplan, "allocation", side_effect=allocation):
            return shortplan.evaluate(key, state or fixture(key), object())

    def test_fixed_six_plans_are_payable_and_do_not_mutate_state(self):
        expected = {
            "nimeiya": [4, 4, -8, 3, -3],
            "azema": [40, -40],
            "nime": [1, 1, 2, -4],
            "nimeya": [3, -3],
            "nimeia": [1, -1, 1, -1, 2, -2, 1, -1],
            "azeyma": [20, -20],
        }
        for key, deltas in expected.items():
            state = fixture(key)
            before = deepcopy(state)
            with self.subTest(character=key):
                result = self.fixed_evaluate(key, state)
                self.assertIsNotNone(result)
                allocation_result, steps = result
                self.assertEqual(deltas, [step[3] for step in steps])
                self.assertGreaterEqual(allocation_result.gain, 0)
                self.assertGreaterEqual(allocation_result.boss, 0)
                self.assertGreaterEqual(allocation_result.mob, 0)
                for group in ("ネザカン", "アリエル", "マルクタン"):
                    self.assertEqual(0, sum(step[3] for step in steps if step[1].startswith(group)))
                self.assertEqual(before, state)

    def test_live_data_is_safe_when_a_candidate_still_applies(self):
        for key, state in gen.STATE.items():
            before = deepcopy(state["S0"]), dict(state["stig_cur"])
            with self.subTest(character=key):
                result = shortplan.evaluate(key, state, rp._opt(key)[2])
                if result is not None:
                    allocation_result, steps = result
                    self.assertGreaterEqual(allocation_result.gain, 0)
                    self.assertGreaterEqual(allocation_result.boss, 0)
                    self.assertGreaterEqual(allocation_result.mob, 0)
                    self.assertTrue(steps)
                self.assertEqual(before, (state["S0"], state["stig_cur"]))

    def test_templar_and_unknown_character_have_no_short_plan(self):
        self.assertIsNone(self.fixed_evaluate("nyr", {"unused": True}))
        self.assertIsNone(shortplan.evaluate("unknown", {}, object()))

    def test_applied_or_partially_applied_plan_is_not_repeated(self):
        for key in ("nimeiya", "azema", "nime", "nimeya", "nimeia", "azeyma"):
            state = fixture(key)
            with self.subTest(character=key):
                if key in shortplan._SKILL:
                    next(iter(state["skills"]))["base0"] = 9
                elif key in shortplan._STIGMA:
                    name, (_before, after) = next(iter(shortplan._STIGMA[key].items()))
                    state["stig_cur"][name] = after
                else:
                    board, row, col, final_open, _effect = shortplan._BOARD[key][0]
                    (state["S0"][board].add if final_open else state["S0"][board].discard)((row, col))
                self.assertIsNone(self.fixed_evaluate(key, state))

    def test_stale_effect_closed_board_and_unpayable_route_are_rejected(self):
        state = fixture("nime")
        state["B"][5][12, 10]["effectList"][0]["desc"] = "変更済み"
        self.assertIsNone(self.fixed_evaluate("nime", state))

        state = fixture("nime")
        state["C"]["open_boards"] = ()
        self.assertIsNone(self.fixed_evaluate("nime", state))

        state = fixture("nimeiya")
        state["S0"][1].discard((8, 13))
        self.assertIsNone(self.fixed_evaluate("nimeiya", state))

    def test_unacquired_skill_unequipped_or_seventh_stigma_are_rejected(self):
        state = fixture("nimeiya")
        next(row for row in state["eq"]["skill"]["skillList"] if row["name"] == "極寒の風")["acquired"] = 0
        self.assertIsNone(self.fixed_evaluate("nimeiya", state))

        state = fixture("azema")
        state["stig_equip"] = ("保護の光",)
        self.assertIsNone(self.fixed_evaluate("azema", state))

        state = fixture("azema")
        for index in range(5):
            state["stig_cur"][f"追加{index}"] = 1
            state["st0"] += 1
        self.assertIsNone(self.fixed_evaluate("azema", state))

    def test_unequipped_invested_stigma_remains_in_the_budget(self):
        allocation_result, _ = self.fixed_evaluate("nimeia")
        self.assertEqual(2, allocation_result.stigmas["矢嵐"])
        self.assertNotIn("矢嵐", fixture("nimeia")["stig_equip"])


if __name__ == "__main__":
    unittest.main()
