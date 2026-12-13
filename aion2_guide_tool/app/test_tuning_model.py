"""調律表と公式データの照合、更新時の退行を検査する。"""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import tuning
from tuning_model import evaluate

ROOT = Path(__file__).resolve().parent


def match(item, *targets):
    plan = {"gear": [{"slot": "Cape", "item": "マント", "targets": list(targets)}]}
    original = copy.deepcopy((plan, item))
    result = evaluate(plan, {"Cape": item})[0]
    assert (plan, item) == original
    return result


class TuningTests(unittest.TestCase):
    def test_plan(self):
        plan = json.loads((ROOT / "tuning_nimeiya.json").read_text(encoding="utf-8"))
        self.assertEqual(len({g["slot"] for g in plan["gear"]}), 14)
        self.assertEqual(sum(len(g["targets"]) for g in plan["gear"]), 57)
        for g in plan["gear"]:
            self.assertEqual(len({t["name"] for t in g["targets"]}), len(g["targets"]))
            for t in g["targets"]:
                self.assertIn(t["priority"], (1, 2, 3))
                if "chance" in t:
                    self.assertTrue(0 < t["chance"] <= 1)

    def test_stats_only_and_display_spaces(self):
        result = match(
            {
                "name": "マント",
                "subStats": [{"name": "クリティカル ダメージ増幅", "value": "12.2%"}],
            },
            {"name": "クリティカルダメージ増幅"},
        )
        self.assertEqual("12.2%", result["targets"][0]["value"])

    def test_current_value_wins_over_obsolete_hint(self):
        result = match(
            {"name": "マント", "subSkills": [{"name": "強化の恩恵", "level": 1}]},
            {"name": "クリティカル", "replace": "火の印 Lv1"},
        )
        self.assertEqual("強化の恩恵 Lv1", result["targets"][0]["replace"])

    def test_two_missing_targets_use_their_own_replacement(self):
        result = match(
            {
                "name": "マント",
                "subSkills": [{"name": "精気吸収", "level": 2}],
                "subStats": [{"name": "完璧", "value": "3.2%"}],
            },
            {"name": "炎のローブ", "replace": "完璧 3%"},
            {"name": "クリティカル", "replace": "精気吸収 Lv1"},
        )
        self.assertEqual(
            ["完璧 3.2%", "精気吸収 Lv2"], [t["replace"] for t in result["targets"]]
        )

    def test_ambiguous_extras_prefix_and_magic_stones(self):
        result = match(
            {
                "name": "マント",
                "subStats": [
                    {"name": "攻撃力", "value": "23"},
                    {"name": "完璧", "value": "3%"},
                ],
                "magicStoneStat": [{"name": "クリティカル", "value": "+15"}],
            },
            {"name": "クリティカル", "replace": "攻撃力増加 2%"},
            {"name": "強打"},
        )
        self.assertEqual("ok", result["status"])
        self.assertTrue(
            all(not t["replace"] and not t["value"] for t in result["targets"])
        )

    def test_protect_acquired_target(self):
        result = match(
            {
                "name": "マント",
                "subStats": [
                    {"name": "攻撃力", "value": "23"},
                    {"name": "命中", "value": "34"},
                ],
            },
            {"name": "クリティカル", "replace": "攻撃力 23"},
            {"name": "攻撃力"},
        )
        self.assertEqual("命中 34", result["targets"][0]["replace"])
        self.assertEqual("23", result["targets"][1]["value"])

    def test_unusable_data_is_not_scored(self):
        for item in (
            None,
            "broken",
            {},
            {"name": "マント"},
            {"name": "マント", "subStats": []},
            {"name": "マント", "subSkills": ["broken"]},
            {"name": "マント", "subStats": [{"name": "攻撃力"}]},
        ):
            with self.subTest(item=item):
                self.assertEqual("missing", match(item, {"name": "強打"})["status"])
        self.assertEqual(
            "changed", match({"name": "新マント"}, {"name": "強打"})["status"]
        )

    def test_script_data_escapes_html(self):
        plan = {
            "gear": [
                {"slot": "Test", "item": "旧装備", "targets": [{"name": "攻撃力"}]}
            ],
            "asOf": "2026-12-13",
            "tips": [],
            "sources": [],
            "examples": [],
        }
        with patch.object(
            tuning, "_load", side_effect=[plan, {"name": "</script><img>"}, {}]
        ):
            html = tuning.view()
        self.assertNotIn("</script><img>", html)
        self.assertIn(r"\u003c/script>", html)


if __name__ == "__main__":
    unittest.main()
