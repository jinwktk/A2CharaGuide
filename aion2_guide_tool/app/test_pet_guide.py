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
            self.assertEqual(set(map(int, plan["costs"])), set(range(9)))
            for goals in plan["goals"].values():
                self.assertEqual(set(goals), {str(g) for g in plan["order"]})
                for target, hint in goals.values():
                    self.assertTrue(target and hint)
                    self.assertIn(target, plan["values"])

    def test_lock_costs_and_roll_targets_are_exposed(self):
        html = pets.view({})
        self.assertEqual(set(pets.LOCK_COSTS), set(range(9)))
        self.assertEqual(pets.LOCK_COSTS[0], (4, 1_000))
        self.assertEqual(pets.LOCK_COSTS[8], (400, 100_000))
        self.assertEqual(pets.TARGET_VALUES["強打"], (1.5, 3.0, "%"))
        self.assertEqual(pets.TARGET_VALUES["PvEダメージ増幅"], (2.0, 4.0, "%"))
        self.assertTrue(
            all(
                a[0] < b[0] and a[1] < b[1]
                for a, b in zip(
                    pets.LOCK_COSTS.values(), list(pets.LOCK_COSTS.values())[1:]
                )
            )
        )
        self.assertEqual(html.count("data-pet-roll="), 9)
        self.assertIn("data-pet-locks", html)
        self.assertIn("data-pet-cost", html)
        self.assertIn("data-conditions", html)
        for mode in pets.MODES:
            self.assertIn(f'id="pets-{mode}" data-pet-mode="{mode}"', html)

    def test_condition_variants_keep_separate_progress_keys(self):
        source = pets.JS
        self.assertIn("/@' + key", source)
        self.assertIn("precision-miss", source)
        self.assertIn("precision-cap", source)
        self.assertIn("hard-resisted", source)
        self.assertIn("window.addEventListener('a2conditions', render)", source)
        self.assertIn("window.addEventListener('hashchange'", source)
        self.assertIn("saved.rolls", source)
        self.assertIn("saved.locks", source)
        self.assertIn("renderNext('pve')", source)
        self.assertIn("renderNext('pvp')", source)
        self.assertIn("'[data-pet-next=\"' + modeName + '\"]'", source)
        self.assertIn("goalFor(mode, g, order[0])", source)
        self.assertIn("root.querySelector('[data-pet-level]')", source)
        self.assertIn("? '唯一以上' : '目安'", source)

    def test_surface_pvp_is_not_described_as_gear_sensitive(self):
        html = pets.view({})
        self.assertIn("装備差が出る通常PvP", html)
        self.assertIn("表層では能力値が統一", html)
        self.assertNotIn("表層の集団戦向け", html)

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
