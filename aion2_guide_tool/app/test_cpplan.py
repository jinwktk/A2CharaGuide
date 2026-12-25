"""戦闘力案を公式スナップショットと小さなタイトルfixtureで統合検証する。"""

from __future__ import annotations

import unittest
from functools import lru_cache

import cpmodel
import cpplan
import cpview
import gen
import research_patch as rp
from gdata import SKILL_COST, STIG_COST


@lru_cache(maxsize=1)
def plans():
    """全テストで共通の読み取り専用スナップショットを使う。"""
    return tuple((key, state, cpplan.build(state, rp._opt(key)[2])) for key, state in gen.STATE.items())


class CpPlanIntegrationTest(unittest.TestCase):
    def test_all_allocations_stay_within_official_used_points(self):
        for key, state, result in plans():
            for label in ("main", "kept"):
                with self.subTest(character=key, allocation=label):
                    allocation = result[label]
                    skill_used = sum(SKILL_COST[level] for level in allocation.raw.values())
                    stigma_used = sum(STIG_COST[level] for level in allocation.stigmas.values())
                    self.assertLessEqual(skill_used, state["sk0"])
                    self.assertLessEqual(stigma_used, state["st0"])

    def test_all_allocations_use_only_learned_skills_and_valid_levels(self):
        for key, state, result in plans():
            learned = {row["name"] for row in state["eq"]["skill"]["skillList"] if row.get("acquired")}
            for label in ("main", "kept"):
                allocation = result[label]
                with self.subTest(character=key, allocation=label):
                    self.assertTrue(set(allocation.stigmas).issubset(learned))
                    self.assertTrue(all(1 <= level <= 10 for level in allocation.raw.values()))
                    self.assertTrue(all(1 <= level <= 20 for level in allocation.stigmas.values()))

    def test_templar_plan_keeps_required_destruction_shield_level(self):
        for key, _state, result in plans():
            for label in ("main", "kept"):
                allocation = result[label]
                if "破滅のシールド" in allocation.stigmas:
                    with self.subTest(character=key, allocation=label):
                        self.assertGreaterEqual(allocation.stigmas["破滅のシールド"], 15)

    def test_total_gain_equals_the_three_reported_categories(self):
        for key, _state, result in plans():
            for label in ("main", "kept"):
                allocation = result[label]
                with self.subTest(character=key, allocation=label):
                    expected = allocation.skill_gain + allocation.stigma_gain + round(allocation.board_gain)
                    self.assertEqual(allocation.gain, expected)

    def test_board_skill_levels_are_counted_once(self):
        for key, state, result in plans():
            main = result["main"]
            boards = dict(state["S0"])
            for board_plan in result["boards"].values():
                boards.update(board_plan["now"])
            independent = {skill["name"]: main.raw[skill["name"]] + skill["g"] for skill in state["skills"]}
            for board in (1, 2, 3, 4):
                for position in boards[board]:
                    node = state["B"][board][position]
                    if node["type"] != "SkillLevel":
                        continue
                    for effect in node["effectList"]:
                        name, _, amount = effect["desc"].rpartition(" +")
                        if name in independent:
                            independent[name] += int(amount)
            with self.subTest(character=key):
                self.assertEqual(main.shown, independent)

    def test_protected_plan_keeps_existing_skill_milestones(self):
        thresholds = (8, 12, 16, 20)
        for key, state, result in plans():
            kept = result["kept"]
            for skill in state["skills"]:
                old = skill["d0"]
                new = kept.shown[skill["name"]]
                floor = (
                    old
                    if skill["cat"] == "Passive"
                    else max((level for level in thresholds if old >= level), default=1)
                )
                with self.subTest(character=key, skill=skill["name"]):
                    self.assertGreaterEqual(new, floor)

    def test_protected_plan_keeps_existing_stigma_milestones(self):
        for key, state, result in plans():
            kept = result["kept"]
            for name, old in state["stig_cur"].items():
                if not old:
                    continue
                floor = max((level for level in (5, 10, 15, 20) if old >= level), default=1)
                with self.subTest(character=key, stigma=name):
                    self.assertGreaterEqual(kept.stigmas.get(name, 0), floor)


class TitleComparisonTest(unittest.TestCase):
    @staticmethod
    def info(title_list=None):
        return {
            "profile": {"combatPower": 200_000},
            "title": {"titleList": title_list or []},
        }

    def test_title_score_uses_equipped_effects_only(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "現在の防御",
            "equipStatList": [{"desc": "HP +1000"}],
            "possessStatList": [{"desc": "追加防御力 +99999"}],
        }
        defense = cpplan.titles(self.info([equipped]))["Defense"]
        self.assertAlmostEqual(defense["known"], cpmodel.stat_cp("HP +1000", 200_000))

    def test_missing_equipped_title_has_no_claimed_delta(self):
        result = cpplan.titles(self.info())
        for slot in result.values():
            with self.subTest(options=slot["options"]):
                self.assertTrue(all(option[-1] is None for option in slot["options"]))

    def test_empty_slots_and_partial_effects_do_not_break_the_guide(self):
        info = self.info(
            [
                None,
                {},
                {"name": "空枠"},
                {"equipCategory": "Defense", "equipStatList": [None, {}, {"desc": "HP +1000"}]},
            ]
        )
        result = cpplan.titles(info)
        self.assertEqual(result["Defense"]["unknown"], ["効果不明", "効果不明"])
        self.assertIn("装着不明", cpview._titles(result))
        info["title"] = None
        self.assertEqual(cpplan.titles(info)["Attack"]["effects"], [])

    def test_unknown_current_effect_is_reported_separately(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "未知を含む防御",
            "equipStatList": [
                {"desc": "HP +1000"},
                {"desc": "未知能力 +7%"},
            ],
        }
        defense = cpplan.titles(self.info([equipped]))["Defense"]
        self.assertEqual(defense["unknown"], ["未知能力 +7%"])

    def test_unknown_current_effect_is_not_rendered_as_definitive_gain(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "未知を含む防御",
            "equipStatList": [
                {"desc": "HP +1000"},
                {"desc": "未知能力 +7%"},
            ],
        }
        html = cpview._titles(cpplan.titles(self.info([equipped])))
        self.assertIn("係数が不明", html)
        self.assertIn("既知分", html)
        self.assertIn("装着前後の表示で判断", html)
        self.assertNotIn('推定差 <span class="cp-up"', html)

    def test_title_candidates_link_to_their_database_entry(self):
        html = cpview._titles(cpplan.titles(self.info()))
        for candidates in cpplan.TITLES.values():
            for title_id, name, *_rest in candidates:
                with self.subTest(title=name):
                    self.assertIn(f"achievement-{title_id}", html)
                    self.assertIn(name, html)


if __name__ == "__main__":
    unittest.main()
