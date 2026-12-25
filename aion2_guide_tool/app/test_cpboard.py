"""戦闘力優先ディーヴァニオン経路の回帰テスト。"""

import unittest

import bd
import cpboard
import gen


class CombatPowerBoardTest(unittest.TestCase):
    def raw_skills(self, state):
        return {skill["name"]: skill["base0"] for skill in state["skills"]}

    def assert_plan_operations(self, state, result, boards, extra):
        current = {board: set(state["S0"][board]) for board in boards}
        budget = result["spent"]
        self.assertEqual(cpboard._spent(state, current, boards), budget)
        for board, position, delta in result["swaps"]:
            self.assertIn(board, boards)
            self.assertEqual(abs(delta), bd.COST[state["B"][board][position]["grade"]])
            if delta < 0:
                self.assertIn(position, current[board])
                current[board].remove(position)
            else:
                self.assertNotIn(position, current[board])
                self.assertTrue(any(q in current[board] for q in bd.nb(position, state["B"][board])))
                current[board].add(position)
            self.assertTrue(bd.connected(state["B"][board], current[board]))
            self.assertLessEqual(cpboard._spent(state, current, boards), budget)
        self.assertEqual(current, result["now"])
        self.assertEqual(cpboard._spent(state, current, boards), budget)

        for board, position, delta in result["growth"]:
            self.assertGreater(delta, 0)
            self.assertEqual(delta, bd.COST[state["B"][board][position]["grade"]])
            self.assertNotIn(position, current[board])
            self.assertTrue(any(q in current[board] for q in bd.nb(position, state["B"][board])))
            current[board].add(position)
            self.assertTrue(bd.connected(state["B"][board], current[board]))
            self.assertLessEqual(cpboard._spent(state, current, boards), budget + extra)
        self.assertEqual(current, result["future"])
        self.assertEqual(result["remaining"], budget + extra - cpboard._spent(state, current, boards))

    def test_all_characters_have_valid_normal_and_special_routes(self):
        for key, state in gen.STATE.items():
            raw = self.raw_skills(state)
            with self.subTest(character=key, board="normal"):
                result = cpboard.plan(state, raw)
                self.assertFalse(result["locked"])
                self.assertGreaterEqual(result["gain"], 0)
                self.assertGreaterEqual(result["future_gain"], 0)
                self.assert_plan_operations(state, result, (1, 2, 3, 4), 20)
            for board in (5, 6, 7):
                with self.subTest(character=key, board=board):
                    result = cpboard.plan(state, raw, (board,))
                    unlocked = board in state["C"].get("open_boards", ())
                    self.assertEqual(result["locked"], not unlocked)
                    if board == 6 or not unlocked:
                        self.assertEqual(result["swaps"], [])
                        self.assertEqual(result["growth"], [])
                    self.assert_plan_operations(state, result, (board,), 20)

    def test_normal_swaps_keep_current_active_specialization_milestones(self):
        for key, state in gen.STATE.items():
            raw = self.raw_skills(state)
            protected = cpboard._protected_levels(state, raw, state["S0"])
            result = cpboard.plan(state, raw)
            combined = cpboard._global_sets(state, result["now"])
            with self.subTest(character=key):
                self.assertTrue(cpboard._keeps_specializations(state, raw, combined, protected))

    def test_joint_routes_capture_a_milestone_only_reached_on_two_boards(self):
        # 14→15だけならHPを引いて100未満。2盤まとめて16なら900以上伸びる。
        start, old, new = (8, 8), (8, 9), (8, 7)
        nodes = {start: dict(type="Start", grade="None", effectList=[])}
        state = {
            "B": {b: dict(nodes) for b in range(1, 5)},
            "S0": {b: {start} for b in range(1, 5)},
            "C": {"open_boards": [1, 2, 3, 4]},
            "info": {"profile": {"combatPower": 200000}},
            "skills": [dict(name="連打", cat="Active", base0=10, g=4)],
        }
        for b in (1, 2):
            state["B"][b][old] = dict(type="Stat", grade="Legend", effectList=[{"desc": "HP +100"}])
            state["B"][b][new] = dict(type="SkillLevel", grade="Legend", effectList=[{"desc": "連打 +1"}])
            state["S0"][b].add(old)
        p = cpboard.plan(state, {"連打": 10}, extra=0)
        self.assert_plan_operations(state, p, (1, 2, 3, 4), 0)
        self.assertAlmostEqual(p["gain"], 1000 - 200 * 0.196)
        self.assertEqual(p["stops"], [(4, p["gain"])])
        self.assertEqual([p["now"][b] for b in (1, 2)], [{start, new}] * 2)
        # 不明な既得効果の撤去は禁止。各盤1手ではCPの下限にも届かない。
        state["B"][1][old]["effectList"][0]["desc"] = "係数不明 +1"
        p = cpboard.plan(state, {"連打": 10}, extra=6)
        self.assertEqual(p["swaps"], [])
        self.assertEqual(p["future_gain"], 1000)
        self.assertEqual(p["remaining"], 0)

    def test_negative_extra_is_rejected_before_any_search(self):
        with self.assertRaises(ValueError):
            cpboard.plan({}, {}, extra=-1)

    def test_locked_board_does_not_offer_growth(self):
        actual = gen.STATE["nyr"]
        state = {**actual, "C": {**actual["C"], "open_boards": [1, 2, 3, 4, 5, 6]}}
        result = cpboard.plan(state, self.raw_skills(state), (7,))
        self.assertTrue(result["locked"])
        self.assertEqual(result["growth"], [])
        self.assertEqual(result["remaining"], 20)

    def test_invalid_mixed_budget_is_rejected(self):
        state = gen.STATE["nimeiya"]
        with self.assertRaises(ValueError):
            cpboard.plan(state, self.raw_skills(state), (1, 5))
        with self.assertRaises(ValueError):
            cpboard.plan(state, self.raw_skills(state), (5, 6))
        with self.assertRaises(ValueError):
            cpboard.plan(state, self.raw_skills(state), extra=-1)


if __name__ == "__main__":
    unittest.main()
