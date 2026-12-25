"""特殊盤の厳密CP探索を、小さい盤の総当たりと安全条件で検証する。"""

from itertools import combinations
import unittest
from unittest.mock import patch

import bd
import cpmodel
import cpsolver


def node(position, effect="", *, grade="Common", kind="Stat"):
    return {
        "row": position[0],
        "col": position[1],
        "type": kind,
        "grade": "None" if kind == "Start" else grade,
        "effectList": [{"desc": effect}] if effect else [],
    }


class CombatPowerSolverTest(unittest.TestCase):
    def test_saved_layout_requires_exact_inputs_and_falls_back_to_search(self):
        root, old, new = (8, 8), (8, 9), (7, 8)
        grid = {
            root: node(root, kind="Start"),
            old: node(old, "MP +50"),
            new: node(new, "HP +100"),
        }
        current = {root, old}
        cp = 120_000
        key = cpsolver._study_key(grid, current, cp, 6, set())
        saved = {key: [list(root), list(new)]}
        cpsolver._best_cached.cache_clear()
        self.addCleanup(cpsolver._best_cached.cache_clear)
        with (
            patch("cpsolver._studied", return_value=saved),
            patch("cpsolver._solve", wraps=cpsolver._solve) as solve,
        ):
            self.assertEqual(cpsolver.best(grid, current, cp, 6), {root, new})
            solve.assert_not_called()
            # 固定位置、CP、マスの効果が変われば、以前の配置を使い回さない。
            self.assertEqual(cpsolver.best(grid, current, cp, 6, pinned={old}), current)
            self.assertTrue(solve.called)
            solve.reset_mock()
            self.assertEqual(cpsolver.best(grid, current, cp + 1, 6), {root, new})
            self.assertTrue(solve.called)
            grid[new] = node(new, "PvP攻撃力 +3")
            self.assertEqual(cpsolver.best(grid, current, cp, 6), current)

    def test_invalid_saved_coordinates_do_not_disable_live_calculation(self):
        root, leaf = (1, 1), (1, 2)
        nodes = {root: node(root, kind="Start"), leaf: node(leaf, "HP +100")}
        current = {root, leaf}
        key = cpsolver._study_key(nodes, current, 120_000, 6, set())
        for saved in ([[12, 12]], [[1, 2, 3]], [[]], None):
            with self.subTest(saved=saved), patch("cpsolver._studied", return_value={key: saved}):
                cpsolver._best_cached.cache_clear()
                self.assertEqual(cpsolver.best(nodes, current, 120_000, 6), current)

    def test_matches_brute_force_for_connected_same_budget_sets(self):
        root = (2, 2)
        nodes = {
            root: node(root, kind="Start"),
            (2, 1): node((2, 1), "HP +100"),
            (2, 3): node((2, 3), "追加攻撃力 +3"),
            (1, 1): node((1, 1), "クリティカル +10"),
            (1, 2): node((1, 2), "MP +50"),
            (1, 3): node((1, 3), "ボス攻撃力 +3"),
        }
        current = {root, (2, 1), (1, 1)}
        actual = cpsolver.best(nodes, current, 150_000, 7)
        budget = sum(bd.COST[nodes[position]["grade"]] for position in current)
        candidates = []
        others = set(nodes) - {root}
        for count in range(len(others) + 1):
            for group in combinations(others, count):
                cells = {root, *group}
                if sum(bd.COST[nodes[p]["grade"]] for p in cells) == budget and bd.connected(nodes, cells):
                    score = sum(
                        cpmodel.stat_cp(effect["desc"], 150_000) or 0
                        for p in cells
                        for effect in nodes[p]["effectList"]
                    )
                    candidates.append((score, cells))
        expected = max(score for score, _cells in candidates)
        actual_score = sum(
            cpmodel.stat_cp(effect["desc"], 150_000) or 0
            for p in actual
            for effect in nodes[p]["effectList"]
        )
        self.assertAlmostEqual(expected, actual_score)

    def test_unknown_effect_position_is_fixed(self):
        root = (2, 2)
        nodes = {
            root: node(root, kind="Start"),
            (2, 1): node((2, 1), "係数不明 +1"),
            (2, 3): node((2, 3), "追加攻撃力 +3"),
        }
        self.assertEqual({root, (2, 1)}, cpsolver.best(nodes, {root, (2, 1)}, 150_000, 7))

    def test_ariel_can_move_pve_evasion_without_reducing_its_quantity(self):
        root = (2, 2)
        nodes = {
            root: node(root, kind="Start"),
            (2, 1): node((2, 1), "PvE回避 +5"),
            (2, 3): {
                **node((2, 3), "PvE回避 +5"),
                "effectList": [{"desc": "PvE回避 +5"}, {"desc": "追加攻撃力 +3"}],
            },
        }
        current = {root, (2, 1)}
        self.assertEqual({root, (2, 3)}, cpsolver.best(nodes, current, 150_000, 5))
        self.assertEqual(current, cpsolver.best(nodes, current, 150_000, 7))

    def test_asfel_requires_all_positive_nodes_when_the_budget_reaches_them(self):
        root = (2, 2)
        nodes = {
            root: node(root, kind="Start"),
            (2, 1): node((2, 1), "HP +100"),
            (2, 3): node((2, 3), "MP +50"),
            (1, 2): node((1, 2), "PvP攻撃力 +3"),
        }
        actual = cpsolver.best(nodes, {root, (2, 1), (1, 2)}, 150_000, 6)
        self.assertEqual({root, (2, 1), (2, 3)}, actual)

    def test_pinned_current_node_is_kept(self):
        root = (2, 2)
        nodes = {
            root: node(root, kind="Start"),
            (2, 1): node((2, 1), "HP +100"),
            (2, 3): node((2, 3), "追加攻撃力 +3"),
        }
        current = {root, (2, 1)}
        self.assertEqual(current, cpsolver.best(nodes, current, 150_000, 5, pinned={(2, 1)}))
        self.assertIsNone(cpsolver.best(nodes, current, 150_000, 5, pinned={(2, 3)}))

    def test_invalid_input_is_rejected_and_cached_result_is_not_mutable(self):
        root = (2, 2)
        nodes = {root: node(root, kind="Start"), (2, 1): node((2, 1), "HP +100")}
        current = {root, (2, 1)}
        self.assertIsNone(cpsolver.best(nodes, {root}, 0, 5))
        first = cpsolver.best(nodes, current, 150_000, 5)
        first.clear()
        self.assertEqual(current, cpsolver.best(nodes, current, 150_000, 5))

    def test_budget_and_state_caps_fail_closed(self):
        root = (1, 0)
        nodes = {root: node(root, kind="Start")}
        nodes.update({(1, col): node((1, col), "HP +100", grade="Unique") for col in range(1, 102)})
        self.assertIsNone(cpsolver.best(nodes, set(nodes), 150_001, 5))

        small = {root: nodes[root], (1, 1): nodes[1, 1]}
        before = cpsolver.MAX_STATES
        try:
            cpsolver.MAX_STATES = 0
            cpsolver._best_cached.cache_clear()
            self.assertIsNone(cpsolver.best(small, set(small), 150_002, 5))
        finally:
            cpsolver.MAX_STATES = before
            cpsolver._best_cached.cache_clear()


if __name__ == "__main__":
    unittest.main()
