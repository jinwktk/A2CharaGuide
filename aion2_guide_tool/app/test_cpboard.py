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

    def test_minimum_gain_can_be_lowered_without_accepting_a_loss(self):
        state = gen.STATE["nimeia"]
        raw = self.raw_skills(state)
        strict = cpboard.plan(state, raw, extra=0, min_gain=10_000)
        permissive = cpboard.plan(state, raw, extra=0, min_gain=0)
        self.assertEqual(strict["swaps"], [])
        self.assertGreaterEqual(permissive["gain"], 0)
        if permissive["swaps"]:
            self.assertGreater(permissive["gain"], 0)
        with self.assertRaises(ValueError):
            cpboard.plan(state, raw, min_gain=-1)

    def test_route_removes_a_bridge_last_and_records_safe_stops(self):
        start, bridge, leaf, first, last = (8, 8), (8, 9), (8, 10), (7, 8), (7, 9)
        state = {
            "B": {},
            "S0": {},
            "C": {"open_boards": [1, 2, 3, 4]},
            "info": {"profile": {"combatPower": 200000}},
            "skills": [],
        }
        targets = {}
        for board in range(1, 5):
            state["B"][board] = {start: dict(type="Start", grade="None", effectList=[])}
            state["S0"][board] = {start}
            targets[board] = {start}
        state["B"][1].update(
            {
                bridge: dict(type="Stat", grade="Common", effectList=[{"desc": "追加攻撃力 +1"}]),
                leaf: dict(type="Stat", grade="Common", effectList=[{"desc": "HP +100"}]),
                first: dict(type="Stat", grade="Common", effectList=[{"desc": "クリティカル +5"}]),
                last: dict(type="Stat", grade="Common", effectList=[{"desc": "追加攻撃力 +1"}]),
            }
        )
        state["S0"][1].update((bridge, leaf))
        targets[1].update((first, last))

        result = cpboard.route(state, {}, targets, extra=0)
        self.assertIsNotNone(result)
        self.assertEqual(result["now"], targets)
        self.assertEqual(result["swaps"][0][:2], (1, leaf))
        self.assertEqual(result["swaps"][2][:2], (1, bridge))
        self.assertEqual([index for index, _ in result["stops"]], [2, 4])
        self.assert_plan_operations(state, result, (1, 2, 3, 4), 0)
        self.assertEqual(len({(b, p) for b, p, _ in result["swaps"]}), 4)

        # 不明な既得効果、別会計、古い座標や予算差は安全に拒否する。
        state["B"][1][leaf]["effectList"][0]["desc"] = "係数不明 +1"
        self.assertIsNone(cpboard.route(state, {}, targets))
        self.assertIsNone(cpboard.route(state, {}, {6: {start}}))
        stale = {board: set(cells) for board, cells in targets.items()}
        stale[1].add((1, 1))
        self.assertIsNone(cpboard.route(state, {}, stale))

    def test_reconnects_a_special_board_with_a_temporary_refund_and_restores_the_leaf(self):
        start, bridge, end, leaf, detour = (8, 8), (8, 9), (9, 9), (8, 7), (9, 8)
        nodes = {
            p: dict(type="Stat", grade="Common", effectList=[{"desc": "HP +100"}])
            for p in (bridge, end, leaf, detour)
        }
        nodes[start] = dict(type="Start", grade="None", effectList=[])
        nodes[detour]["effectList"] = [{"desc": "クリティカル +5"}]
        state = {
            "B": {7: nodes},
            "S0": {7: {start, bridge, end, leaf}},
            "C": {"open_boards": [7]},
            "skills": [],
            "info": {"profile": {"combatPower": 200000}},
        }
        target = {7: {start, detour, end, leaf}}
        result = cpboard.route(state, {}, target, extra=0)
        self.assert_plan_operations(state, result, (7,), 0)
        self.assertEqual(result["swaps"], [(7, leaf, -1), (7, detour, 1), (7, bridge, -1), (7, leaf, 1)])
        self.assertEqual(result["now"], target)
        self.assertEqual([n for n, _ in result["stops"]], [2, 4])
        nodes[leaf]["effectList"] = [{"desc": "係数不明 +1"}]
        nodes[end]["effectList"] = [{"desc": "係数不明 +1"}]
        self.assertIsNone(cpboard.route(state, {}, target))

    def test_route_returns_plan_shaped_result_for_stationary_forbidden_boards(self):
        state = gen.STATE["nyr"]
        raw = self.raw_skills(state)
        pvp = cpboard.route(state, raw, {6: set(state["S0"][6])})
        self.assertIsNotNone(pvp)
        self.assertFalse(pvp["locked"])
        self.assertEqual(pvp["swaps"], [])
        self.assertEqual(pvp["growth"], [])

        locked = cpboard.route(state, raw, {7: set(state["S0"][7])})
        self.assertIsNotNone(locked)
        self.assertTrue(locked["locked"])
        self.assertEqual(locked["remaining"], 20)
        changed = set(state["S0"][7]) | {next(iter(set(state["B"][7]) - state["S0"][7]))}
        self.assertIsNone(cpboard.route(state, raw, {7: changed}))
        self.assertIsNone(cpboard.route({}, {}, {6: {(8, 8)}}))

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
