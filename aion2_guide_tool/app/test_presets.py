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
        self.assertEqual(["炎爆発", "極寒の風", "炎の槍", "炎の矢"], plan["m1"])
        self.assertEqual("地獄の火炎", right[0])
        self.assertEqual("氷鎖", right[1])
        self.assertEqual([], plan["m2"])
        boss_note = "".join(presets._TAIL[("SORCERER", "boss")])
        self.assertIn("冬の束縛 → 冬の幻影 → 遅延爆発 → 地獄の火炎", boss_note)
        self.assertIn("炎の槍 → 集中の祈願", boss_note)
        self.assertIn("火気の7秒", boss_note)
        self.assertIn("+150%", boss_note)
        self.assertIn("キャンセル", boss_note)
        self.assertNotIn("等分", boss_note)

        generated = character("nimeiya")["lay"]["boss"]
        guidance = "\n".join(generated["mac"])
        self.assertEqual(1, guidance.count("元素強化 → 冬の束縛"))
        self.assertLess(guidance.index("地獄の火炎"), guidance.index("集中の祈願"))
        self.assertNotIn("元素強化 → 集中の祈願", guidance)
        self.assertIn("1発目", generated["slots"][1][-1])
        self.assertIn("2発目", generated["slots"][5][-1])

    def test_sorcerer_adds_manual_ice_chain_without_replacing_fire_rotation(self):
        row = character("nimeiya")
        optional = {"氷結", "氷結爆発"}
        model = presets._current_model(row)
        # 装着中のLvとPvE案は独立。手動の氷鎖を追加しても従来の推奨配分を保つ。
        official = json.loads((ROOT / "nimeiya_equip.json").read_text(encoding="utf-8"))
        equipped = {
            skill["name"]: skill["skillLevel"]
            for skill in official["skill"]["skillList"]
            if skill["category"] == "Dp" and skill["skillLevel"] > 0
        }
        self.assertEqual(equipped, row["stig_now"])
        self.assertEqual(
            {"元素強化": 20, "冷気暴風": 20, "氷河強打": 20, "火の障壁": 20, "遅延爆発": 20, "鋼鉄のバリア": 10},
            presets.SEL["nimeiya"]["stg"],
        )
        boss, mob, pvp = presets.P["SORCERER"]["氷鎖"]
        self.assertEqual([2, 4], skill_picks(boss, 14))
        self.assertEqual([2, 4], skill_picks(mob, 14))
        self.assertEqual([2, 3], skill_picks(pvp, 14), "PvPの従来特化は維持する")
        self.assertEqual(optional, set(model.X["optional_pve"]))
        self.assertEqual(6, len(row["equip"]["boss"]))
        self.assertEqual(
            ["元素強化", "遅延爆発", "鋼鉄のバリア", "氷雪の甲冑", "冬眠", "魂凍結"],
            row["equip"]["pvp"],
        )
        for mode, purpose in (("boss", "boss"), ("pve", "mob")):
            layout = row["lay"][purpose]
            rotation = model.X["rot"][mode]
            self.assertFalse(optional.intersection(rotation))
            for name in ("地獄の火炎", "炎の矢", "冬の束縛", "氷鎖"):
                self.assertIn(name, rotation)
            self.assertEqual(["衝撃解除"], layout["slots"][11][2])
            self.assertEqual(["氷鎖"], layout["slots"][9][2])
            self.assertEqual(("手動", ["鋼鉄のバリア"]), layout["slots"][10][1:3])
            self.assertFalse(optional.intersection(n for s in layout["slots"] for n in s[2]))
            self.assertTrue(optional.issubset(n for n, _ in layout["off"]))
        self.assertNotIn("炎の矢", presets.UNUSED["SORCERER"])
        self.assertNotIn("氷鎖", presets.UNUSED["SORCERER"])
        self.assertIn("氷結", model.X["rot"]["pvp"])

    def test_chanters_keep_all_twelve_keys_and_manual_guard(self):
        nime = character("nime")
        nimeya = character("nimeya")
        self.assertEqual(nime["equip"]["pvp"], nimeya["equip"]["pvp"])
        self.assertEqual(nime["lay"]["pvp"]["slots"], nimeya["lay"]["pvp"]["slots"])
        for purpose in ("boss", "mob"):
            a, b = [c["lay"][purpose]["slots"] for c in (nime, nimeya)]
            self.assertEqual(12, len(a))
            self.assertEqual(12, len(b))
            self.assertEqual(a, b)
            self.assertEqual(("手動", ["集中防御"]), a[1][1:3])
            self.assertEqual("左2", a[1][0])
            self.assertEqual(("手動", ["守護の祝福"]), a[2][1:3])
            self.assertEqual(("手動", ["暴風の呪文"]), a[11][1:3])
            for c, slots in ((nime, a), (nimeya, b)):
                equipped = set(c["equip"][purpose])
                self.assertNotIn("残りの枠は空き", "".join(c["lay"][purpose]["mac"]))
                self.assertEqual(6, len(equipped))
                self.assertLessEqual(equipped, set(presets.SS.acquired(c["k"])))
                placed = [n for slot in slots for n in slot[2]]
                for skill in equipped:
                    self.assertEqual(1, placed.count(skill))
        for row in (nime, nimeya):
            self.assertGreaterEqual(row["stig_plan"]["集中防御"], 5)
            self.assertIn("滅火", row["equip"]["pvp"])
            self.assertNotIn("集中防御は未取得", row["notes"]["pvp"])
            battle = next(
                line for line in row["lay"]["boss"]["mac"] if line.startswith("戦い方:")
            )
            self.assertNotIn("滅火", battle)
            self.assertNotIn("集中防御", battle)
            self.assertIn("疾風の権能 → 連打マクロ", battle)

    def test_guard_stays_and_the_sixth_slot_is_reserved_before_upgrades(self):
        allowed = presets.SS.acquired("nime")
        for budget in (5, 6, 116, 155, 167, 171, 175, 343, 390, 450):
            with self.subTest(budget=budget):
                plan = presets.RB.plan("CHANTER", budget, allowed, presets.gdata.STIG_COST)
                self.assertIn("集中防御", plan)
                self.assertIn("暴風の呪文", plan)
                self.assertNotIn("滅火", plan)
                self.assertEqual(min(6, budget), len(plan))
                self.assertLessEqual(sum(presets.gdata.STIG_COST[x] for x in plan.values()), budget)
                if budget >= 170:
                    self.assertGreaterEqual(plan["守護の祝福"], 15)
                    self.assertGreaterEqual(plan["暴風の呪文"], 10)
                    self.assertEqual(plan["疾風の権能"], 20)
        allowed.remove("集中防御")
        fallback = presets.RB.plan("CHANTER", 155, allowed, presets.gdata.STIG_COST)
        self.assertEqual(6, len(fallback))
        self.assertIn("暴風の呪文", fallback)
        self.assertIn("滅火", fallback)
        self.assertNotIn("集中防御", fallback)

    def test_storm_spell_is_manual_in_both_presets_and_preserves_official_levels(self):
        self.assertEqual(
            "暴風の呪文",
            presets.SS.stigma_name({"id": 18160000, "name": "疾走のマントラ"}),
        )
        self.assertEqual(
            "将来の別スキル",
            presets.SS.stigma_name({"id": 18160000, "name": "将来の別スキル"}),
        )
        self.assertEqual(
            ["命中+100", "完璧+10%", "武器ダメージ増幅+10%", "攻撃力+10%", ""],
            presets.gdata.STIG["CHANTER"]["暴風の呪文"],
        )
        self.assertFalse(presets.FX["CHANTER"]["stig"]["暴風の呪文"]["tog"])
        for key in ("nime", "nimeya"):
            with self.subTest(key=key):
                row = character(key)
                skills = json.loads((ROOT / f"{key}_equip.json").read_text("utf-8"))["skill"]["skillList"]
                expected = next(s["skillLevel"] for s in skills if s["id"] == 18160000)
                self.assertEqual(expected, row["stig_now"].get("暴風の呪文", 0))
                self.assertGreaterEqual(row["stig_plan"]["暴風の呪文"], 10)
                self.assertNotIn("疾走のマントラ", row["stig_plan"])
                self.assertIn("暴風の呪文", presets.SS.acquired(key))
                for purpose in ("boss", "mob", "pvp"):
                    layout = row["lay"][purpose]
                    placed = [slot for slot in layout["slots"] if "暴風の呪文" in slot[2]]
                    self.assertEqual(1, len(placed))
                    self.assertEqual("手動", placed[0][1])
                    self.assertNotIn("常時ON", placed[0][4])

    def chanter_without_guard(self, key):
        return {
            purpose: ["滅火" if n == "集中防御" else n for n in character(key)["equip"][purpose]]
            for purpose in ("boss", "mob")
        }

    def test_only_the_untrained_chanter_uses_storm_in_the_guard_slot(self):
        for guard_key, storm_key in (("nime", "nimeya"), ("nimeya", "nime")):
            with self.subTest(guard_key=guard_key), patch.dict(
                character(storm_key)["equip"], self.chanter_without_guard(storm_key)
            ):
                for purpose in ("boss", "mob"):
                    a, b = [
                        presets.make_lay(character(k), purpose)["slots"] for k in (guard_key, storm_key)
                    ]
                    self.assertEqual(["左2", "右4"], [x[0] for x, y in zip(a, b) if x != y])
                    self.assertEqual(("手動", ["滅火"]), b[11][1:3])
                    self.assertEqual(("手動", ["集中防御"]), a[1][1:3])
                    self.assertEqual(("手動", ["暴風の呪文"]), b[1][1:3])

    def test_chanter_stigma_level_differences_keep_the_shared_hotbar(self):
        # 左2に暴風を置く場合も、滅火のLvにかかわらず2人の右4をそろえる。
        with patch.dict(character("nime")["equip"], self.chanter_without_guard("nime")), \
             patch.dict(character("nimeya")["equip"], self.chanter_without_guard("nimeya")):
            self.check_shared_hotbar()

    def check_shared_hotbar(self):
        for first, second in ((3, 1), (1, 3), (1, 1), (3, 3)):
            with self.subTest(first=first, second=second):
                selections = {}
                for key, level in (("nime", first), ("nimeya", second)):
                    current = presets.SEL[key]
                    shared_levels = {n: v for n, v in current["stg"].items() if n != "集中防御"}
                    selections[key] = dict(
                        current, stg={**shared_levels, "暴風の呪文": 5, "滅火": level},
                        idle=["滅火"] if level == 1 else [],
                    )
                with patch.dict(presets.SEL, selections):
                    for purpose in ("boss", "mob"):
                        a, b = [presets.make_lay(character(k), purpose) for k in selections]
                        self.assertEqual(a["slots"], b["slots"])
                        placed = [s for s in a["slots"] if "滅火" in s[2]]
                        self.assertEqual(len(placed), 1)
                        self.assertEqual("右4", placed[0][0])
                        self.assertEqual("手動", placed[0][1])
                        self.assertEqual(["暴風の呪文"], a["slots"][1][2])
                        if min(first, second) == 1:
                            self.assertIn("Lv1", placed[0][4])
                            if first != second:
                                self.assertIn("Lv2以上", placed[0][4])
                                for level, layout in ((first, a), (second, b)):
                                    self.assertEqual(level > 1, "滅火はLv3" in "".join(layout["mac"]))
                        else:
                            self.assertNotIn("装着のみ", placed[0][4])

    def test_research_text_separates_december_12_and_14_decisions(self):
        self.assertNotIn("特化（クレリック）:</b> 変更なし", presets.TOP_HTML)
        self.assertIn("12月12日の試算", presets.TOP_HTML)
        self.assertIn("12月14日に日本語効果を基準", presets.TOP_HTML)
        self.assertNotIn("最後は火力計算で選び直しました", presets.RESEARCH_HTML)
        self.assertIn("推奨構成を自動で置き換えません", presets.RESEARCH_HTML)

    def test_nimeiya_surface_pvp_uses_six_acquired_stigmas_once(self):
        pvp = presets.PVP["nimeiya"]
        self.assertEqual(
            ["元素強化", "遅延爆発", "鋼鉄のバリア", "氷雪の甲冑", "冬眠", "魂凍結"],
            pvp["equip"],
        )
        skill_list = json.loads(
            (ROOT / "nimeiya_equip.json").read_text(encoding="utf-8")
        )["skill"]["skillList"]
        acquired = {row["name"] for row in skill_list if row.get("acquired")}
        self.assertLessEqual(set(pvp["equip"]), acquired)
        self.assertIn("魂凍結", acquired)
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
