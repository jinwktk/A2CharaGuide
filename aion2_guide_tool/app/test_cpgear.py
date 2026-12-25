"""表示戦闘力用の装備助言を、欠損を含む公式応答で検査する。"""

import unittest
from unittest.mock import patch

import cpgear


def state(equipment=None, petwing=None):
    return {
        "C": {"k": "mock"},
        "info": {"profile": {"combatPower": 200000}},
        "eq": {
            "equipment": {"equipmentList": equipment or []},
            "petwing": petwing or {},
        },
    }


class CpGearTests(unittest.TestCase):
    def test_mirror_subtracts_the_old_four_skills_and_keeps_set_cp_separate(self):
        names = ["不屈の聖杯", "懲罰の羊皮紙", "懲罰のコンパス", "懲罰の鐘", "守護の鏡", "不屈の天秤"]
        cards = [dict(name=n, slotPosName=f"Arcana{i}", enchantLevel=5) for i, n in enumerate(names, 1)]
        cards[4]["id"] = 810530006
        now = state(cards)
        now["info"]["profile"]["combatPower"] = 308275
        skills = {"大地のローブ": 16, "炎のローブ": 20, "精気吸収": 16, "強化の恩恵": 8, "生気蒸発": 21}
        rolls = {"大地のローブ": 2, "炎のローブ": 1, "精気吸収": 2, "生気蒸発": 4}
        detail = {"id": cards[4]["id"], "subSkills": [dict(name=k, level=v) for k, v in rolls.items()]}
        with patch.object(cpgear, "_item", return_value=detail):
            self.assertEqual(
                cpgear.mirror_case(now, skills),
                {
                    "wisdom": 1017,
                    "attack": 2050,
                    "min": -500,
                    "max": 200,
                    "evaporation": 4,
                },
            )
            detail["subSkills"].append(detail["subSkills"][0])
            self.assertIsNone(cpgear.mirror_case(now, skills))
            detail["subSkills"].pop()
            for bad in (None, True, 0, 5, "4"):
                detail["subSkills"][-1]["level"] = bad
                self.assertIsNone(cpgear.mirror_case(now, skills))
            detail["subSkills"][-1]["level"] = 4
            cards[4]["enchantLevel"] = 3
            self.assertIsNone(cpgear.mirror_case(now, skills))
            cards[4]["enchantLevel"] = 5
            cards[1]["name"] = "ほかの札"
            self.assertIsNone(cpgear.mirror_case(now, skills))
        self.assertIsNone(cpgear.mirror_case({}, skills))

    def test_stone_example_is_a_difference_after_removing_the_old_stone(self):
        rows = [{"id": 19, "slotPosName": "Gloves"}]
        detail = {"id": 19, "magicStoneStat": [{"name": "追加回避", "value": "7"}]}
        with patch.object(cpgear, "_item", return_value=detail):
            text = dict(cpgear.actions(state(rows)))["魔石"]
            self.assertIn("約+223CP", text)
            self.assertIn("約+210CP", text)

    def test_always_returns_plain_five_actions_with_partial_data(self):
        result = cpgear.actions(state())
        self.assertIn("解放済みの枠", dict(result)["アルカナ"])
        self.assertNotIn("6枠を埋め", dict(result)["アルカナ"])
        self.assertEqual(5, len(result))
        self.assertEqual(5, len({heading for heading, _ in result}))
        for heading, text in result:
            self.assertIsInstance(heading, str)
            self.assertIsInstance(text, str)
            self.assertNotIn("<", heading + text)

    def test_uses_specific_weak_bind_stone_and_arcana_slot(self):
        equipment = [
            {"id": 1, "slotPosName": "MainHand", "name": "武器", "enchantLevel": "10"},
            {"id": 2, "slotPosName": "SubHand", "name": "ガーダー", "enchantLevel": 8},
            {"id": 3, "slotPosName": "Ring1", "name": "指輪", "enchantLevel": 5},
            {"slotPosName": "Arcana1", "name": "聖杯", "enchantLevel": 2},
        ]
        details = {
            "MainHand": {
                "id": 1,
                "soulBindRate": "50",
                "subStats": [{"name": "戦闘速度", "value": "5%"}],
                "magicStoneSlotCount": 2,
                "magicStoneStat": [{"name": "HP", "value": "+30"}],
            },
            "SubHand": {
                "id": 2,
                "soulBindRate": 100,
                "subStats": [{"name": "HP自然回復", "value": "30"}],
            },
            "Ring1": {
                "id": 3,
                "soulBindRate": 100,
                "subStats": [{"name": "攻撃力", "value": "10"}],
                "magicStoneSlotCount": 1,
                "magicStoneStat": [{"name": "攻撃力", "value": "+3"}],
            },
        }
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertIn("魂刻印完成度", result["魂刻印"])
        self.assertIn("50%", result["魂刻印"])
        self.assertIn("HP自然回復 +30", result["魂刻印"])
        self.assertIn("アルカナ1 聖杯Lv2", result["アルカナ"])
        self.assertIn("武器・防具の魔石は武器に空き", result["魔石"])
        self.assertIn("装飾品の霊石", result["魔石"])

    def test_ignores_stale_detail_and_decodes_magic_percent(self):
        equipment = [
            {"id": 10, "slotPosName": "MainHand", "name": "武器", "enchantLevel": 20},
            {
                "id": 20,
                "slotPosName": "SubHand",
                "name": "ガーダー",
                "enchantLevel": 15,
            },
        ]
        details = {
            "MainHand": {
                "id": 99,
                "soulBindRate": "20",
                "subStats": [{"name": "HP", "value": "1"}],
            },
            "SubHand": {
                "id": 20,
                "maxEnchantLevel": 20,
                "maxExceedEnchantLevel": 5,
                "magicStoneSlotCount": "1",
                "magicStoneStat": [{"name": "ダメージ増幅", "value": "+10"}],
            },
        }
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertNotIn("20%", result["魂刻印"])
        self.assertIn("ガーダーを通常強化上限+20まで", result["装備強化"])
        self.assertIn("ダメージ増幅 +0.1%", result["魔石"])
        for raw in ("+100", "1%", "+1%"):
            self.assertEqual(
                cpgear._desc({"name": "武器ダメージ増幅", "value": raw}, magic=True),
                "武器ダメージ増幅 +1%",
            )

    def test_uses_exceed_level_and_skips_the_completed_weapon(self):
        equipment = [
            {"id": 1, "slotPosName": "MainHand", "enchantLevel": 15, "exceedLevel": 5},
            {"id": 2, "slotPosName": "SubHand", "enchantLevel": 20, "exceedLevel": 2},
        ]
        details = {
            "MainHand": {"id": 1, "maxEnchantLevel": 15, "maxExceedEnchantLevel": 5},
            "SubHand": {"id": 2, "maxEnchantLevel": 20, "maxExceedEnchantLevel": 5},
        }
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertIn("武器+15・突破5/5", result["装備強化"])
        self.assertIn("ガーダー+20・突破2/5", result["装備強化"])
        self.assertIn("ガーダーの突破3段階目", result["装備強化"])
        self.assertNotIn("武器の突破", result["装備強化"])

    def test_missing_exceed_level_stays_unknown(self):
        equipment = [
            {"id": 1, "slotPosName": "MainHand", "enchantLevel": 15},
            {"id": 2, "slotPosName": "SubHand", "enchantLevel": 15, "exceedLevel": 5},
        ]
        details = {
            slot: {"id": item_id, "maxEnchantLevel": 15, "maxExceedEnchantLevel": 5}
            for slot, item_id in (("MainHand", 1), ("SubHand", 2))
        }
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertIn("武器+15・突破不明/5", result["装備強化"])
        self.assertIn("突破段階が取得できない", result["装備強化"])

    def test_five_level_five_cards_still_says_sixth_is_missing(self):
        equipment = [
            {"slotPosName": "MainHand", "enchantLevel": 1},
            {"slotPosName": "SubHand", "enchantLevel": 1},
        ] + [{"slotPosName": f"Arcana{i}", "name": f"札{i}", "enchantLevel": "5"} for i in range(1, 6)]
        result = dict(cpgear.actions(state(equipment)))
        self.assertIn("6枠目", result["アルカナ"])
        self.assertIn("装着中の5枚", result["アルカナ"])
        self.assertNotIn("全枠", result["アルカナ"])

    def test_arcana_respects_the_cards_own_grade_cap(self):
        equipment = [
            {"id": 1, "slotPosName": "MainHand", "enchantLevel": 1},
            {"id": 2, "slotPosName": "SubHand", "enchantLevel": 1},
            {"id": 3, "slotPosName": "Arcana1", "name": "一般札", "enchantLevel": 2},
        ]
        details = {"Arcana1": {"id": 3, "maxEnchantLevel": 2}}
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertIn("この札は上限Lv2", result["アルカナ"])
        self.assertIn("上位等級", result["アルカナ"])

    def test_separates_armour_magic_stones_from_accessory_spirit_stones(self):
        equipment = [
            {"id": 1, "slotPosName": "MainHand", "enchantLevel": 1},
            {"id": 2, "slotPosName": "SubHand", "enchantLevel": 1},
            {"id": 3, "slotPosName": "Ring1", "enchantLevel": 1},
        ]
        details = {
            "MainHand": {"id": 1, "magicStoneSlotCount": 1, "magicStoneStat": []},
            "Ring1": {"id": 3, "magicStoneSlotCount": 1, "magicStoneStat": []},
        }
        with patch.object(cpgear, "_item", side_effect=lambda _, slot: details.get(slot, {})):
            result = dict(cpgear.actions(state(equipment)))
        self.assertIn("魔石は武器に空き", result["魔石"])
        self.assertIn("霊石はリングAに空き", result["魔石"])

    def test_invalid_equipment_payload_is_treated_as_empty(self):
        invalid = state()
        invalid["eq"]["equipment"]["equipmentList"] = "通信失敗"
        result = dict(cpgear.actions(invalid))
        self.assertIn("公式データを更新", result["装備強化"])

    def test_reports_completed_main_collection_without_inventing_progress(self):
        petwing = {
            "pet": {"name": "知性ペット", "level": 3},
            "wing": {"name": "深淵の波の翼"},
        }
        result = dict(cpgear.actions(state(petwing=petwing)))
        self.assertIn("装着済み", result["翼・ペット理解度"])
        self.assertIn("知性ペットLv3", result["翼・ペット理解度"])

    def test_rejects_missing_identity(self):
        with self.assertRaises(ValueError):
            cpgear.actions({"C": {}, "info": {}, "eq": {}})


if __name__ == "__main__":
    unittest.main()
