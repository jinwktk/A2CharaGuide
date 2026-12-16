"""調律表と公式データの照合、更新時の退行を検査する。"""

import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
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
    def test_winter_level_cannot_be_spent_twice(self):
        gear = [
            {"slot": slot, "item": "指輪", "targets": [
                {"name": name, "replace": "冬の束縛 Lv1"}
            ]} for slot, name in (("Ring1", "炎爆発"), ("Ring2", "炎の槍"))
        ]
        rings = {
            g["slot"]: {"name": "指輪", "subSkills": [{"name": "冬の束縛", "level": 1}]}
            for g in gear
        }

        def holds(level):
            data = evaluate({"gear": gear}, rings, winter_level=level)
            return [g["targets"][0].get("hold") for g in data]

        self.assertIsNone(holds(17)[0])
        self.assertIn("Lv16", holds(16)[0])
        self.assertIn("未確認", holds(None)[1])
        rings["Ring1"]["subSkills"][0]["name"] = "炎爆発"
        self.assertIn("Lv16", holds(16)[1])
        self.assertIsNone(holds(17)[1])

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
        by_slot = {g["slot"]: g for g in plan["gear"]}
        self.assertEqual(
            "強化の恩恵 Lv1", by_slot["Shoulder"]["targets"][3]["replace"]
        )
        self.assertNotIn("防御力 314", json.dumps(by_slot["Necklace"], ensure_ascii=False))
        self.assertEqual("攻撃力 22", by_slot["Earring1"]["targets"][1]["replace"])

    def test_new_necklace_and_earring_use_equipped_options(self):
        plan = json.loads((ROOT / "tuning_nimeiya.json").read_text(encoding="utf-8"))
        gear = {g["slot"]: g for g in plan["gear"]}
        items = {
            "Necklace": {
                "name": gear["Necklace"]["item"],
                "subStats": [{"name": "戦闘速度", "value": "4.1%"},
                             {"name": "攻撃力", "value": "36"},
                             {"name": "クリティカル", "value": "46"}],
                "subSkills": [{"name": "冷気のローブ", "level": 1}],
            },
            "Earring1": {
                "name": gear["Earring1"]["item"],
                "subStats": [{"name": "移動速度", "value": "5.7%"},
                             {"name": "正確", "value": "8"},
                             {"name": "攻撃力", "value": "22"}],
                "subSkills": [{"name": "抵抗の恩恵", "level": 1}],
            },
        }
        result = {g["slot"]: g["targets"] for g in evaluate(plan, items)}
        self.assertEqual(result["Necklace"][1]["value"], "46")
        self.assertEqual(result["Necklace"][1]["replace"], "")
        self.assertEqual(result["Necklace"][2]["replace"], "冷気のローブ Lv1")
        self.assertEqual(result["Earring1"][1]["replace"], "抵抗の恩恵 Lv1")
        self.assertEqual(result["Earring1"][2]["replace"], "抵抗の恩恵 Lv1")
        self.assertEqual(result["Earring1"][3]["value"], "8")
        for acquired, remaining in (("クリティカル", 2), ("炎のローブ", 1)):
            with self.subTest(acquired=acquired):
                updated = copy.deepcopy(items)
                ear = updated["Earring1"]
                ear["subSkills"].clear()
                if acquired == "クリティカル":
                    ear["subStats"].append({"name": acquired, "value": "37"})
                else:
                    ear["subSkills"].append({"name": acquired, "level": 1})
                targets = next(g["targets"] for g in evaluate(plan, updated)
                               if g["slot"] == "Earring1")
                self.assertEqual(targets[remaining]["replace"], "攻撃力 22")

    def test_earring_keeps_attack_after_a_non_damage_reroll(self):
        plan = json.loads((ROOT / "tuning_nimeiya.json").read_text(encoding="utf-8"))
        ear = next(g for g in plan["gear"] if g["slot"] == "Earring1")
        for stat in ("HP自然回復", "防御力", "命中", "未知の能力"):
            with self.subTest(stat=stat):
                item = {"name": ear["item"], "subStats": [
                    {"name": "移動速度", "value": "5.7%"},
                    {"name": "攻撃力", "value": "22"},
                    {"name": "正確", "value": "8"},
                    {"name": stat, "value": "53"},
                ]}
                group = evaluate({"gear": [ear]}, {"Earring1": item})[0]
                replacements = [t["replace"] for t in group["targets"] if t["replace"]]
                if stat in ("命中", "未知の能力"):
                    self.assertNotIn("keep", group)
                    self.assertEqual(replacements, ["攻撃力 22", stat + " 53"])
                else:
                    self.assertEqual(replacements, [stat + " 53"] * 2)
                    self.assertEqual(group["keep"], "攻撃力 22")

    def test_waist_keeps_both_attack_stats_and_uses_the_actual_resistance(self):
        plan = json.loads((ROOT / "tuning_nimeiya.json").read_text(encoding="utf-8"))
        waist = next(g for g in plan["gear"] if g["slot"] == "Pants")
        item = {"name": waist["item"], "subStats": [
            {"name": "攻撃力", "value": "30"},
            {"name": "ダメージ耐性", "value": "10.9%"},
            {"name": "状態異常抵抗", "value": "7.2%"},
            {"name": "攻撃力増加", "value": "2.3%"},
        ]}
        data = evaluate({"gear": [waist]}, {"Pants": item})[0]["targets"]
        acquired = {t["name"]: t["value"] for t in data if t["value"]}
        self.assertEqual({"攻撃力": "30", "ダメージ耐性": "10.9%", "攻撃力増加": "2.3%"}, acquired)
        self.assertEqual([("クリティカル", "状態異常抵抗 7.2%")],
                         [(t["name"], t["replace"]) for t in data if t["replace"]])

    def test_repricing_subtracts_the_equipped_value_and_preserves_the_model(self):
        class Model:
            def __init__(self):
                self.base = {"crit": 5, "baseAtk": 22}
                self.skbase = {"炎のローブ": 3, "強化の恩恵": 5}

            def ev(self, board):
                return (board + self.base["crit"] + self.base["baseAtk"]
                        + self.skbase["炎のローブ"] * 3 + self.skbase["強化の恩恵"])

        model = Model()
        original = copy.deepcopy(vars(model))
        plan = {"gear": [{"slot": "Earring1", "item": "耳", "targets": [
            {"name": "クリティカル", "range": [33, 45], "replace": "攻撃力 22"},
            {"name": "炎のローブ", "replace": "強化の恩恵 Lv1"},
        ]}]}
        item = {"name": "耳", "subStats": [{"name": "攻撃力", "value": "22"}],
                "subSkills": [{"name": "強化の恩恵", "level": 1}]}

        def calculate():
            return evaluate(plan, {"Earring1": item}, model=model, board=59)[0]["targets"]

        crit, robe = calculate()
        self.assertAlmostEqual(crit["gain"], 11)
        self.assertAlmostEqual(robe["gain"], 2)
        self.assertAlmostEqual(crit["chance"], 0.048 * 80 / (80 - 4.8))
        self.assertAlmostEqual(robe["chance"], .2 / 9)
        item["subStats"][0] = {"name": "HP自然回復", "value": "53"}
        updated, _ = calculate()
        self.assertAlmostEqual(updated["gain"], 33)
        self.assertGreater(updated["chance"], crit["chance"])
        self.assertEqual(vars(model), original)

    def test_unpriced_or_loss_making_swaps_are_held(self):
        plan = {"gear": [{"slot": "Cape", "item": "マント", "targets": [
            {"name": "クリティカル", "range": [22, 32], "gain": 2, "chance": 0.04}
        ]}]}
        model = SimpleNamespace(base={"baseAtk": 23}, skbase={}, ev=lambda board: 100)
        for stat in ("不明な効果", "攻撃力"):
            item = {"name": "マント", "subStats": [{"name": stat, "value": "23"}]}
            t = evaluate(plan, {"Cape": item}, model=model, board={})[0]["targets"][0]
            self.assertTrue(t["hold"])
            self.assertFalse(t.get("gain"))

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

    def test_changed_shoulder_and_neck_replacements_are_detected(self):
        shoulder = match(
            {
                "name": "マント",
                "subStats": [
                    {"name": "クリティカル ダメージ増幅", "value": "12.2%"},
                    {"name": "強打", "value": "1.7%"},
                ],
                "subSkills": [
                    {"name": "炎のローブ", "level": 1},
                    {"name": "強化の恩恵", "level": 1},
                ],
            },
            {"name": "クリティカルダメージ増幅"},
            {"name": "強打"},
            {"name": "炎のローブ"},
            {"name": "クリティカル", "replace": "火の印 Lv1"},
        )
        self.assertEqual("強化の恩恵 Lv1", shoulder["targets"][3]["replace"])

        neck = match(
            {
                "name": "マント",
                "subStats": [
                    {"name": "戦闘速度", "value": "4.1%"},
                    {"name": "攻撃力", "value": "36"},
                    {"name": "防御力", "value": "314"},
                ],
                "subSkills": [{"name": "冷気のローブ", "level": 1}],
            },
            {"name": "戦闘速度"},
            {"name": "クリティカル", "replace": "蘇生の契約 Lv1"},
            {"name": "炎のローブ", "replace": "冷気のローブ Lv1"},
            {"name": "攻撃力"},
        )
        self.assertEqual("防御力 314", neck["targets"][1]["replace"])
        self.assertEqual("冷気のローブ Lv1", neck["targets"][2]["replace"])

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
        self.assertIn("data-conditions", html)

    def test_plan_does_not_claim_fixed_global_boss_thresholds(self):
        raw = (ROOT / "tuning_nimeiya.json").read_text(encoding="utf-8")
        self.assertNotIn("強打抵抗30", raw)
        self.assertNotIn("命中1400", raw)
        self.assertIn("aion2maps.com/guides/accuracy-and-crit/", raw)
        self.assertIn("aion2maps.com/guides/soul-binding/", raw)

    def test_browser_contract_reacts_to_shared_combat_conditions(self):
        script = tuning.JS
        for contract in (
            "window.A2Conditions",
            "a2conditions",
            "data-tu-next",
            "Gloves/炎のローブ",
            "Ring1/炎爆発",
        ):
            self.assertIn(contract, script)


if __name__ == "__main__":
    unittest.main()
