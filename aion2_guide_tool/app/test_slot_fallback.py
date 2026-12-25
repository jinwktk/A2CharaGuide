"""未取得スティグマと低予算でもホットバーを生成できることを検証する。"""

from copy import deepcopy
import unittest
from unittest.mock import patch

import research_patch as presets


def character(key):
    return next(row for row in presets.builds.CHARS if row["k"] == key)


class SlotFallbackTests(unittest.TestCase):
    def assert_layout(self, layout, equipped):
        self.assertEqual(12, len(layout["slots"]))
        placed = [name for slot in layout["slots"] for name in slot[2]]
        for name in equipped:
            self.assertEqual(1, placed.count(name), name)
        for slot in layout["slots"]:
            if slot[1] == "マクロ":
                self.assertLessEqual(len(slot[2]), 6, slot)

    def test_sorcerer_defensive_fallback_uses_free_middle_slot(self):
        for missing in ("氷河強打", "火の障壁", "冷気暴風"):
            with self.subTest(missing=missing):
                row = deepcopy(character("nimeiya"))
                equipped = [
                    "氷雪の甲冑" if name == missing else name
                    for name in row["equip"]["boss"]
                ]
                row["equip"]["boss"] = equipped
                layout = presets.make_lay(row, "boss")
                self.assert_layout(layout, equipped)
                fallback = [slot for slot in layout["slots"] if "氷雪の甲冑" in slot[2]]
                self.assertEqual(1, len(fallback))
                self.assertEqual("マクロ", fallback[0][1])
                self.assertIn("単独", fallback[0][4])

    def test_seven_skill_macro_is_split_at_six(self):
        names = [f"スキル{i}" for i in range(7)]
        slots = presets._slots([], [("代替枠", names, "0.1s", "手動")], [])
        self.assertEqual([names[:6], names[6:]], [s[2] for s in slots if s[2]])

    def test_cleric_resurrection_is_not_part_of_damage_macro(self):
        row = deepcopy(character("azema"))
        equipped = [
            "権能爆発", "増幅の祈り", "召喚復活",
            "大地の懲罰", "保護の光", "破滅の声",
        ]
        row["equip"]["boss"] = equipped
        layout = presets.make_lay(row, "boss")
        self.assert_layout(layout, equipped)
        self.assertIn(["召喚復活"], [s[2] for s in layout["slots"]])

    def test_six_point_plans_fit_for_each_character(self):
        for original in presets.builds.CHARS:
            key, cls = original["k"], original["cls"]
            row = deepcopy(original)
            levels = presets.RB.plan(cls, 6, presets.ACQUIRED[key], presets.gdata.STIG_COST)
            idle = [n for n, lv in levels.items() if lv == 1 and presets.FX[cls]["stig"].get(n, {}).get("dmg")]
            selected = dict(presets.SEL[key], idle=idle, stg=levels)
            with self.subTest(key=key), patch.dict(presets.SEL, {key: selected}):
                for mode in ("boss", "mob"):
                    row["equip"][mode] = list(levels)
                    self.assert_layout(presets.make_lay(row, mode), levels)

    def test_six_points_with_partial_acquisition_separate_idle_attacks(self):
        for key, choices in (
            ("azema", ["保護の光", "大地の懲罰", "増幅の祈り", "ユスティエルの権能", "権能爆発", "免罪"]),
            ("nimeiya", ["元素強化", "遅延爆発", "火の障壁", "冷気暴風", "氷河強打", "神聖爆発"]),
        ):
            row = deepcopy(character(key))
            attacks = presets.FX[row["cls"]]["stig"]
            idle = [n for n in choices if attacks.get(n, {}).get("dmg")]
            selected = dict(presets.SEL[key], idle=idle, stg=dict.fromkeys(choices, 1))
            with self.subTest(key=key), patch.dict(presets.SEL, {key: selected}):
                for mode in ("boss", "mob"):
                    row["equip"][mode] = choices
                    layout = presets.make_lay(row, mode)
                    self.assert_layout(layout, choices)
                    reserve = [s for s in layout["slots"] if set(s[2]).intersection(idle) and s[1] == "マクロ"]
                    self.assertEqual(1, len(reserve))
                    self.assertTrue(set(reserve[0][2]).issubset(idle))
                    self.assertIn("装着のみ", reserve[0][4])

    def test_cleric_healing_and_resurrection_stay_separate_with_one_idle_attack(self):
        row = deepcopy(character("azema"))
        names = ["保護の光", "大地の懲罰", "増幅の祈り", "ユスティエルの権能", "免罪", "召喚復活"]
        selected = dict(presets.SEL["azema"], idle=["大地の懲罰"], stg=dict.fromkeys(names, 1))
        row["equip"]["boss"] = names
        with patch.dict(presets.SEL, {"azema": selected}):
            layout = presets.make_lay(row, "boss")
        self.assert_layout(layout, names)
        for name in ("免罪", "召喚復活", "ユスティエルの権能", "大地の懲罰"):
            self.assertIn([name], [s[2] for s in layout["slots"]])

    def test_surface_fallback_places_every_equipped_skill_once(self):
        for key in ("nyr", "nime", "azema", "nimeiya", "nimeia"):
            row = character(key)
            template = presets.PVP[key]
            acquired = set(presets.ACQUIRED[key])
            for missing in template["equip"]:
                with self.subTest(key=key, missing=missing):
                    available = acquired - {missing}
                    fallback = presets.surface_preset(row, template, available)
                    slots = presets._slots(fallback["L"], fallback["m"], fallback["R"])
                    layout = {"slots": slots}
                    self.assert_layout(layout, fallback["equip"])

    def test_fighter_air_slash_is_manual_and_full_power_starts_stigma_macro(self):
        row = character("azeyma")
        layout = row["lay"]["boss"]
        self.assertEqual(["集中ガード"], layout["slots"][10][2])
        self.assertEqual(["空破斬"], layout["slots"][11][2])
        self.assertIn("接敵", layout["slots"][11][4])
        stigma = next(slot for slot in layout["slots"] if "全力" in slot[2])
        self.assertEqual("マクロ", stigma[1])
        self.assertEqual("全力", stigma[2][0])
        self.assertNotIn("空破斬", stigma[2])
        self.assertIn("暴走直前", stigma[4])

    def test_fighter_without_air_slash_keeps_full_power_manual(self):
        row = deepcopy(character("azeyma"))
        equipped = [name for name in row["equip"]["boss"] if name != "空破斬"]
        row["equip"]["boss"] = equipped
        layout = presets.make_lay(row, "boss")
        self.assert_layout(layout, equipped)
        self.assertEqual(["全力"], layout["slots"][11][2])


if __name__ == "__main__":
    unittest.main()
