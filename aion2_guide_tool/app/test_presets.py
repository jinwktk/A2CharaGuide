"""PvE/PvPプリセットの重要な前提を固定する回帰テスト。"""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

import research_patch as presets


ROOT = Path(__file__).resolve().parent


def character(key):
    return next(row for row in presets.builds.CHARS if row["k"] == key)


def skill_picks(priority, level):
    """gen.picks と同じ解放条件で、選ばれる特化番号だけを返す。"""
    if level < 8:
        return []
    slots = 1 if level < 12 else 2 if level < 20 else 3
    available = {1, 2, 3}
    if level >= 12:
        available.add(4)
    if level >= 16:
        available.add(5)
    return [number for number in priority if number in available][:slots]


class PresetTests(unittest.TestCase):
    def test_sorcerer_fire_spear_breakpoints(self):
        boss, mob, _ = presets.P["SORCERER"]["炎の槍"]
        self.assertEqual([4, 5], skill_picks(boss, 16))
        self.assertEqual([4, 5, 2], skill_picks(boss, 20))
        self.assertEqual([4, 5], skill_picks(mob, 16))
        self.assertEqual([4, 5, 2], skill_picks(mob, 20))

    def test_cleric_debuff_breakpoints(self):
        for purpose in (0, 1):
            pain = presets.P["CLERIC"]["苦痛の連鎖"][purpose]
            weak = presets.P["CLERIC"]["弱化の烙印"][purpose]
            self.assertEqual([4, 2], skill_picks(pain, 14))
            self.assertEqual([4, 5], skill_picks(pain, 16))
            self.assertEqual([4, 5, 2], skill_picks(pain, 20))
            self.assertEqual(2, skill_picks(weak, 14)[0])

    def test_sorcerer_boss_sequence_and_manual_slots(self):
        plan = presets.PLAN["SORCERER"]
        left = [name for name, _ in plan["L"]]
        right = [name for name, _ in plan["R"]]
        self.assertEqual(
            ["元素強化", "集中の祈願", "冬の束縛", "遅延爆発"], left
        )
        self.assertEqual("地獄の火炎", right[0])
        self.assertEqual([], plan["m2"])
        boss_note = "".join(presets._TAIL[("SORCERER", "boss")])
        self.assertIn("遅延爆発の4秒", boss_note)
        self.assertIn("冬の束縛③の増幅5秒", boss_note)
        self.assertIn("地獄の火炎（3段溜め）", boss_note)

        generated = character("nimeiya")["lay"]["boss"]
        guidance = [
            line
            for line in generated["mac"]
            if line.startswith(("戦い方:", "ボスの開幕（手動）:"))
        ]
        self.assertEqual(1, len(guidance))
        self.assertIn(
            "元素強化 → 集中の祈願 → 冬の束縛 → 遅延爆発 → 地獄の火炎（3段溜め）",
            guidance[0],
        )
        self.assertNotIn("戦い方: 元素強化 → 遅延爆発", "\n".join(generated["mac"]))

    def test_chanters_share_five_slots_layout_and_macros(self):
        nime = character("nime")
        nimeya = character("nimeya")
        for purpose in ("boss", "mob", "pvp"):
            self.assertEqual(nime["equip"][purpose], nimeya["equip"][purpose])
            self.assertEqual(nime["lay"][purpose]["slots"], nimeya["lay"][purpose]["slots"])

        for row in (nime, nimeya):
            battle = next(
                line for line in row["lay"]["boss"]["mac"] if line.startswith("戦い方:")
            )
            self.assertNotIn("滅火", battle)
            self.assertIn("疾風の権能 → 連打マクロ", battle)

    def test_chanter_stigma_level_differences_keep_the_shared_hotbar(self):
        for first, second in ((3, 1), (1, 3), (1, 1), (3, 3)):
            with self.subTest(first=first, second=second):
                selections = {}
                for key, level in (("nime", first), ("nimeya", second)):
                    current = presets.SEL[key]
                    selections[key] = dict(
                        current, stg={**current["stg"], "滅火": level},
                        idle=["滅火"] if level == 1 else [],
                    )
                with patch.dict(presets.SEL, selections):
                    for purpose in ("boss", "mob"):
                        a, b = [presets.make_lay(character(k), purpose) for k in selections]
                        self.assertEqual(a["slots"], b["slots"])
                        placed = [s for s in a["slots"] if "滅火" in s[2]]
                        self.assertEqual(len(placed), 1)
                        if min(first, second) == 1:
                            self.assertEqual("左1", placed[0][0])
                            self.assertEqual(["疾風の権能"], a["slots"][1][2])
                            self.assertIn("Lv1", placed[0][4])
                            if first != second:
                                self.assertIn("Lv2以上", placed[0][4])
                                for level, layout in ((first, a), (second, b)):
                                    self.assertEqual(level > 1, "滅火はLv3" in "".join(layout["mac"]))
                        else:
                            self.assertEqual("マクロ", placed[0][1])

    def test_research_text_separates_december_12_and_14_decisions(self):
        self.assertNotIn("特化（クレリック）:</b> 変更なし", presets.TOP_HTML)
        self.assertIn("12月12日の試算", presets.TOP_HTML)
        self.assertIn("12月14日に日本語効果を基準", presets.TOP_HTML)
        self.assertNotIn("最後は火力計算で選び直しました", presets.RESEARCH_HTML)
        self.assertIn("現在の5枠を自動で置き換えません", presets.RESEARCH_HTML)

    def test_nimeiya_surface_pvp_uses_five_acquired_stigmas_once(self):
        pvp = presets.PVP["nimeiya"]
        self.assertEqual(
            ["元素強化", "遅延爆発", "鋼鉄のバリア", "氷雪の甲冑", "冬眠"],
            pvp["equip"],
        )
        skill_list = json.loads(
            (ROOT / "nimeiya_equip.json").read_text(encoding="utf-8")
        )["skill"]["skillList"]
        acquired = {row["name"] for row in skill_list if row.get("acquired")}
        self.assertLessEqual(set(pvp["equip"]), acquired)
        self.assertNotIn("魂凍結", acquired)
        self.assertNotIn("呪い：木", acquired)

        slots = presets._slots(pvp["L"], pvp["m"], pvp["R"])
        placed = [name for _, _, names, _, _ in slots for name in names]
        for name in pvp["equip"]:
            self.assertEqual(1, placed.count(name), name)
        self.assertEqual(1, placed.count("氷結爆発"))

    def test_surface_rendering_is_normalized_at_level_20(self):
        site = (ROOT / "site.py").read_text(encoding="utf-8")
        gen = (ROOT / "gen.py").read_text(encoding="utf-8")
        compile(site, "site.py", "exec")
        compile(gen, "gen.py", "exec")
        self.assertGreaterEqual(site.count("lv = 20 if pur == 'pvp'"), 2)
        self.assertNotIn("lv = 25 if pur == 'pvp'", site)
        self.assertGreaterEqual(gen.count("lv = 20 if pur == 'pvp'"), 2)
        self.assertNotIn("lv = 25 if pur == 'pvp'", gen)
        self.assertIn("Lv20に正規化", gen)


if __name__ == "__main__":
    unittest.main()
