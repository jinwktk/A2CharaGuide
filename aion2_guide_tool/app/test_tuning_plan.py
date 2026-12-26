"""全職の装備調律で交換元・目標・保存単位を取り違えないための検査。"""

import json
import unittest
from copy import deepcopy

import builds
import tuning
import tuning_model as model
import tuning_plan as plan


class ExampleModel:
    def __init__(self):
        self.base = {"crit": 42, "critAtk": 62, "speed": 0, "defense": 100, "atkPct": 3}
        self.skbase = {"炎の矢": 8, "岩撃砕": 10}

    def ev(self, board):
        return (board + self.base["crit"] + self.base["critAtk"] / 4 + self.base["speed"] * 4
                + self.base["defense"] / 10 + self.base["atkPct"] + self.skbase["岩撃砕"])


class TuningPlanTests(unittest.TestCase):
    def setUp(self):
        self.item = {
            "id": 1, "name": "ガーダー", "level": 70, "grade": "Unique", "subStatCount": 2,
            "subStatRandom": True, "subSkillCountMax": 2,
            "subStats": [{"name": "クリティカル", "value": "42"},
                         {"name": "クリティカル攻撃力", "value": "62"}],
        }
        self.listed = {"id": 1, "name": "ガーダー"}
        self.model = ExampleModel()

    def group(self, **kwargs):
        return plan._group("SubHand", self.listed, {**self.item, **kwargs},
                           {"cls": "CLERIC"}, {}, set(), None, self.model, 100)

    def test_calculate_which_option_costs_less_and_keep_the_original(self):
        original = deepcopy(vars(self.model))
        gear = self.group()
        self.assertEqual("クリティカル攻撃力", gear["source"])
        targets = model.evaluate({"gear": [gear]}, {"SubHand": self.item}, model=self.model, board=100)[0]["targets"]
        self.assertEqual({"クリティカル攻撃力 62"}, {t["replace"] for t in targets})
        self.assertEqual("戦闘速度", targets[0]["name"])
        self.assertEqual(round((7.56 * 4 - 62 / 4) / self.model.ev(100) * 100, 2), targets[0]["gain"])
        self.assertEqual(original, vars(self.model))

    def test_added_slot_is_not_a_magic_stone(self):
        more = self.item["subStats"] + [{"name": "威力", "value": "16", "added": True}]
        gear = self.group(subStats=more, magicStoneStat=[{"name": "戦闘速度", "value": "+3%"}])
        self.assertEqual(3, len(gear["targets"]))
        self.assertIn("追加の1枠", gear["hint"])
        self.assertNotIn("戦闘速度 +3%", gear["currentOptions"])
        self.assertEqual("missing", self.group(subStats=more, subStatCount=3)["status"])
        more[0]["added"] = True
        self.assertEqual("missing", self.group(subStats=more, subStatCount=1)["status"])

    def test_no_equipment_stale_details_and_unreliable_data(self):
        self.assertEqual("changed", self.group(id=2)["status"])
        self.assertEqual("changed", self.group(name="古い装備")["status"])
        self.assertEqual("fixed", self.group(subStatRandom=False)["status"])
        self.assertEqual("fixed", self.group(subStatCount=0)["status"])
        self.assertEqual("later", self.group(grade="Legend")["status"])
        for invalid in ({"subStatCount": "2"}, {"subStatCount": False}, {"subStats": None},
                        {"subStats": [None]}, {"subStats": self.item["subStats"][:1] * 2},
                        {"subSkillCountMax": "1"}, {"subSkills": [{"name": "断罪", "level": -1}]}):
            with self.subTest(invalid=invalid):
                g = self.group(**invalid)
                self.assertEqual("missing", g["status"])
                self.assertEqual([], g["targets"])
        empty = plan.build({"C": builds.CHARS[0], "eq": {}, "S0": {}}, {}, None)
        self.assertEqual(len(plan.SLOTS), len(empty))
        self.assertTrue(all(g["status"] == "unequipped" for g in empty))

    def test_threshold_and_protected_skills_also_apply_to_original_sorcerer_gear(self):
        prior = next(g for g in tuning.MAIN_PLAN["gear"] if g["slot"] == "MainHand")
        item = dict(self.item, name=prior["item"], subStatCount=4,
                    subStats=[{"name": "威力", "value": "32"}, {"name": "戦闘速度", "value": "13%"},
                              {"name": "ダメージ増幅", "value": "7.3%"}])
        for name, level in [("炎の矢", 17)] + [("氷鎖", n) for n in (8, 12, 16, 20)]:
            with self.subTest(name=name, level=level):
                item["subSkills"] = [{"name": name, "level": 1}]
                gear = plan._group("MainHand", item, item, {"cls": "SORCERER"}, {name: level}, {name}, prior)
                group = model.evaluate({"gear": [gear]}, {"MainHand": item})[0]
                pending = [t for t in group["targets"] if not t["value"]]
                self.assertEqual(["武器ダメージ増幅"], [t["name"] for t in pending])
                self.assertTrue(pending[0]["hold"])
                self.assertFalse(pending[0]["replace"])
                if name == "氷鎖":
                    self.assertIn(f"Lv{level}→{level - 1}", pending[0]["hold"])

    def test_job_and_survival_choices(self):
        for job, names in (("RANGER", ["クリティカル", "正確"]), ("TEMPLAR", ["ガード", "防御力", "HP"]),
                           ("CLERIC", ["治癒力強化", "治癒の光"]), ("CHANTER", ["岩撃砕", "風の約束"])):
            options = {n: ("1", n + " 1") for n in names}
            with self.subTest(job=job):
                self.assertEqual("", plan._source(options, set(), job, {}, set())[0])
        options = model._options({"subStats": [{"id": "HPMax", "name": "HP", "value": "185"},
                                               {"id": "CON", "name": "HP", "value": "25"},
                                               {"name": "クリティカル抵抗", "value": "48"}]})
        self.assertEqual({"HP", "HP（基本能力）", "クリティカル抵抗"}, set(options))
        self.assertEqual("クリティカル抵抗", plan._source(options, set(), "CLERIC", {}, set())[0])

    def test_secondary_stats_and_flag_only_change_the_trial(self):
        for display, key, expected in (("威力 16", "atkPct", 1.4), ("防御力 60", "defense", 40),
                                       ("正確 10", "critPct", -1), ("炎の矢 Lv1", "skill", 7)):
            trial = model.without_option(self.model, display)
            self.assertIsNot(trial, self.model)
            self.assertEqual(expected, trial.skbase["炎の矢"] if key == "skill" else trial.base[key])
        self.assertEqual(8, self.model.skbase["炎の矢"])
        self.assertIsNone(model.without_option(self.model, "前方攻撃力 94"))

    def test_cost_is_the_change_in_displayed_level_not_just_the_item_bonus(self):
        options = model._options({"subSkills": [{"name": "抵抗の恩恵", "level": 1}]})
        note = plan._cost_note("抵抗の恩恵", options, {"抵抗の恩恵": 22})
        self.assertIn("Lv22→21", note)
        self.assertIn("精神系・衝撃系の抵抗", note)
        self.assertEqual("", plan._cost_note("", options, {}))

    def test_stat_and_skill_pools_exclude_all_current_lines(self):
        for slot in plan.SLOTS:
            self.assertAlmostEqual(100, sum(model.weights(slot).values()), msg=slot)
        item = {"subSkills": [{"name": "百裂撃", "level": 1}], "subSkillCountMax": 1,
                "subStats": [{"name": "HP", "value": "20"}]}
        self.assertIsNone(model._roll_chance("Ring1", item, "百裂撃", True, "百裂撃 Lv1"))
        self.assertIsNone(model._roll_chance("Ring1", item, "岩撃砕", True, "HP 20"))
        self.assertAlmostEqual(.2 / 11, model._roll_chance("Ring1", item, "岩撃砕", True, "百裂撃 Lv1"))
        self.assertAlmostEqual(.8 * 6 / 90.5, model._roll_chance("Ring2", item, "クリティカル", False))
        self.assertIsNone(model._roll_chance("Ring2", item, "HP", False))
        bracelet = {"subStats": [{"name": n} for n in plan.BRACELET_GOALS[:3]]}
        self.assertAlmostEqual(1 / 5, model._roll_chance("Bracelet1", bracelet, "死[トリニエル]", False))
        self.assertIsNone(model._roll_chance("Bracelet2", bracelet, "百裂撃", True))

    def test_all_characters_use_only_their_own_items_skills_and_links(self):
        keys = {c["k"] for c in builds.CHARS}
        self.assertEqual(keys, set(tuning.ADVICE))
        self.assertEqual(len(keys), len({tuning.anchor(k) for k in keys}))
        for char in builds.CHARS:
            k, job = char["k"], char["cls"]
            with self.subTest(character=k):
                eq = json.loads((tuning.APP / f"{k}_equip.json").read_text(encoding="utf-8"))
                html = tuning.view({"C": char, "eq": eq, "S0": {}}, None, builds.CHARS)
                self.assertIn(f'data-tu-character="{k}"', html)
                self.assertIn(f'href="#{tuning.anchor(k)}" aria-current="page"', html)
                for key in keys:
                    self.assertIn(f'href="#{tuning.anchor(key)}"', html)
                groups = json.loads(html.split("data-tu-data>", 1)[1].split("</script>", 1)[0])
                self.assertEqual(list(plan.SLOTS), [g["slot"] for g in groups])
                ids = {e["slotPosName"]: e["id"] for e in eq["equipment"]["equipmentList"]}
                learned = {s["name"]: s["category"] for s in eq["skill"]["skillList"]}
                for group in groups:
                    slot = group["slot"]
                    if group["status"] != "ok":
                        self.assertFalse(group["targets"])
                        continue
                    self.assertEqual(ids[slot], group["itemId"])
                    self.assertEqual(len(group["currentOptions"]), len({t["name"] for t in group["targets"]}))
                    for target in group["targets"]:
                        name = target["name"]
                        if name not in model.weights(slot):
                            self.assertIn(name, plan.RINGS[job] + plan.PASSIVES[job])
                            self.assertEqual("Active" if slot.startswith("Ring") else "Passive", learned[name])
                        if target["replace"]:
                            self.assertIn(target["replace"], group["currentOptions"])
                            self.assertFalse(target["value"])


if __name__ == "__main__":
    unittest.main()
