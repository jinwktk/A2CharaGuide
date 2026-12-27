"""レンジャー（にめいあ）の前提を固定する回帰テスト。"""

import json
import unittest
from pathlib import Path

import builds
import fetch
import fx
import gdata
import refbuild
import stigsel

ROOT = Path(__file__).resolve().parent


class RangerTest(unittest.TestCase):
    def setUp(self):
        self.char = next(row for row in builds.CHARS if row["k"] == "nimeia")

    def test_character_is_a_ranger_with_six_stigmas(self):
        self.assertEqual(self.char["cls"], "RANGER")
        raw = json.loads((ROOT / "nimeia_equip.json").read_text(encoding="utf-8"))
        # 未装着でもLvが残り、未取得のLv0でもequip=1がある。両方で判定する。
        stigmas = [s for s in raw["skill"]["skillList"] if s["category"] == "Dp"]
        equipped = [s for s in stigmas if s["skillLevel"] > 0 and s["equip"] == 1]
        self.assertEqual(len(equipped), 6)
        self.assertEqual(len({s["name"] for s in equipped}), 6)
        self.assertTrue(all(s["acquired"] for s in equipped))
        self.assertCountEqual(stigsel.equipped_skills(raw["skill"]["skillList"]), [s["name"] for s in equipped])
        self.assertIn("大自然の息吹", {s["name"] for s in stigmas if s["acquired"]})
        self.assertIn("大自然の息吹", dict(refbuild.REF["RANGER"]["steps"]))

    def test_boards_are_the_seven_ranger_boards(self):
        self.assertEqual(list(fetch.BOARDS["RANGER"]), list(range(31, 38)))
        for number in range(1, 8):
            self.assertTrue((ROOT / f"nimeia_b{number}.json").is_file())

    def test_class_tables_cover_the_ranger(self):
        self.assertEqual(fx.CLS["14"], "RANGER")
        for table in (gdata.SPEC, gdata.STIG, gdata.P, builds.LAYOUT, builds.MACROS, refbuild.REF):
            self.assertIn("RANGER", table)

    def test_spec_priorities_are_permutations(self):
        for name, orders in gdata.P["RANGER"].items():
            for order in orders:
                self.assertEqual(sorted(order), [1, 2, 3, 4, 5], name)

    def test_reference_steps_only_use_known_stigmas(self):
        known = set(gdata.STIG["RANGER"])  # 大自然の息吹のような防御技も装着候補。
        for name, level in refbuild.REF["RANGER"]["steps"]:
            self.assertIn(name, known)
            self.assertTrue(1 <= level <= 20)

    def test_bind_passive_is_not_counted_without_a_slow_in_the_rotation(self):
        self.assertNotIn("捕縛の矢", str(builds.LAYOUT["RANGER"]["mob"]))
        self.assertEqual(fx.PROC["束縛の眼"], 0.0)

    def test_portrait_exists(self):
        self.assertTrue((ROOT.parent / "art" / "nimeia.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
