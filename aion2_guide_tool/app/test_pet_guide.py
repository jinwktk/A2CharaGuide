"""ペットの表示、グローバル版のスロットと推奨の検算。"""

import json
import re
import unittest

import pet_guide as pets


class PetGuideTests(unittest.TestCase):
    def test_sorcerer_tab_uses_requested_order_and_keeps_saved_keys(self):
        html = pets.view({})
        self.assertEqual(
            re.findall(r'data-genus="([^"]+)"><b>([^<]+)</b>', html),
            [
                ("cogni", "知性"),
                ("fera", "野生"),
                ("natura", "自然"),
                ("varian", "変形"),
                ("special", "特殊"),
            ],
        )
        self.assertIn("ソーサラー", html)
        self.assertIn("にめいや", html)
        for other in ("テンプラー", "クレリック", "チャンター", "全5キャラ"):
            self.assertNotIn(other, html)

    def test_embedded_plans_cover_each_slot_once(self):
        html = pets.view({})
        raw = html.split('id="pet-goals">')[1].split("</script>")[0]
        plans = json.loads(raw)
        self.assertEqual(set(plans), {"both", "pve", "pvp"})
        self.assertCountEqual(re.findall(r'data-slot="(\d)"', html), list("123456789"))
        self.assertNotIn(" src=", html)
        for plan in plans.values():
            slots = [s for group in plan["order"] for s in pets.SLOTS[group]]
            self.assertCountEqual(slots, range(1, 10))
            self.assertEqual(len(plan["goals"]), 5)
            for goals in plan["goals"].values():
                self.assertEqual(set(goals), {str(g) for g in plan["order"]})
                for target, hint in goals.values():
                    self.assertTrue(target and hint)

    def test_global_goals_distinguish_species_and_modes(self):
        for mode, (_, _, order) in pets.MODES.items():
            self.assertEqual(order[0], 7 if mode == "pvp" else 4)
            for genus in pets.GENERA:
                goals = pets.targets(mode, genus)
                if mode != "pve":
                    for target, _ in goals.values():
                        self.assertNotIn("PvE", target)
                        self.assertNotIn("ボス", target)
                if genus == "special":
                    self.assertNotIn("PvE", goals[4][0] + goals[7][0])
                else:
                    self.assertNotIn("強打", goals[4][0])
        self.assertEqual(pets.targets("both", "special")[4][0], "強打")
        self.assertEqual(pets.targets("both", "natura")[7][0], "鉄壁")
        self.assertEqual(pets.targets("pve", "natura")[4][0], "PvEダメージ増幅")
        self.assertEqual(pets.targets("pvp", "natura")[4][0], "状態異常的中")

    def test_sorcerer_priorities(self):
        for genus in pets.GENERA:
            self.assertEqual(pets.targets("pve", genus)[3][0], "クリティカル")
            self.assertEqual(pets.targets("pvp", genus)[3][0], "追加命中")
            self.assertIn("鋼鉄のバリア", pets.targets("pvp", genus)[2][1])
        self.assertEqual(pets.targets("both", "natura")[4][0], "多段ヒット的中")
        self.assertEqual(pets.targets("pve", "varian")[4][0], "PvEダメージ増幅")
        self.assertEqual(pets.targets("pvp", "varian")[4][0], "前方ダメージ増幅")
        for genus in ("varian", "natura"):
            self.assertEqual(pets.targets("pvp", genus)[7][0], "状態異常抵抗")

    def test_only_nimeiya_pet_is_shown_without_assuming_genus_level(self):
        state = {
            "nimeya": {
                "eq": {"petwing": {"pet": {"name": "他キャラのペット", "level": 1}}}
            },
            "nimeiya": {"eq": {"petwing": {"pet": {"name": "九尾狐", "level": 3}}}},
        }
        html = pets.view(state)
        self.assertNotIn("他キャラのペット", html)
        self.assertIn("九尾狐 個体Lv3", html)
        self.assertNotIn('<option value="3" selected', html)
        del state["nimeiya"]
        self.assertIn("取得情報なし", pets.equipped(state))

    def test_equipment_data_unavailable(self):
        eq: dict
        for eq in (
            {},
            {"petwing": None},
            {"petwing": {"pet": None}},
            {"petwing": []},
            {"petwing": {"pet": ["invalid"]}},
        ):
            state: dict = {"nimeiya": {"eq": eq}}
            self.assertIn("取得情報なし", pets.equipped(state))

    def test_untrusted_names_are_escaped(self):
        state = {
            "nimeiya": {
                "eq": {"petwing": {"pet": {"name": "乙<>&</script>", "level": 1}}}
            },
        }
        result = pets.equipped(state)
        self.assertIn("&lt;/script&gt;", result)
        self.assertIn("乙&lt;&gt;&amp;", result)


if __name__ == "__main__":
    unittest.main()
