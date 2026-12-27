"""Regression coverage for the common PvE decisions and equipment units."""
import unittest
from types import SimpleNamespace

import fx
import gdata
import refbuild
import stats
import synergy


class EquipmentUnitsTest(unittest.TestCase):
    def test_stone_uses_hundredths_only_for_unformatted_amplification(self):
        for stat, value, expected in [
            ("AmplifyCriticalDamage", "+100", 1),
            ("AmplifyWeaponDamage", "+30", 0.3),
            ("AmplifyWeaponDamage", "+0.3%", 0.3),
            ("Critical", "+10", 10),
            ("WeaponFixingDamage", "+5", 5),
        ]:
            with self.subTest(stat=stat, value=value):
                self.assertEqual(stats.stone_value(stat, value), expected)

    def test_general_amplification(self):
        self.assertEqual(stats.IDMAP["AmplifyAllDamage"], "amp")


class AllocationTest(unittest.TestCase):
    def test_fill_six_before_upgrading(self):
        for job, ref in refbuild.REF.items():
            names = {name for name, level in ref["steps"]}
            for budget in (5, 17, 86, 116, 145, 343):
                with self.subTest(job=job, points=budget):
                    plan = refbuild.plan(job, budget, list(names), gdata.STIG_COST)
                    self.assertEqual(len(plan), min(6, budget, len(names)))
                    self.assertLessEqual(sum(gdata.STIG_COST[i] for i in plan.values()), budget)

    def test_jobs_can_fill_six_at_the_cap(self):
        for job, ref in refbuild.REF.items():
            names = [name for name, level in ref["steps"]]
            points = 6 * gdata.STIG_COST[20]
            plan = refbuild.plan(job, points, names, gdata.STIG_COST)
            self.assertEqual(list(plan.values()), [20] * 6, job)

    def test_templar_retains_damage_and_party_buff(self):
        names = ["破滅のシールド", "神の懲罰", "高潔の甲冑", "挑発", "戦場の旗", "保護のシールド"]
        plan = refbuild.plan("TEMPLAR", 167, names, gdata.STIG_COST)
        self.assertEqual(plan, {
            "破滅のシールド": 15,
            "保護のシールド": 15,
            "高潔の甲冑": 15,
            "神の懲罰": 15,
            "戦場の旗": 11,
            "挑発": 6,
        })

    def test_unlearned_skills_are_never_allocated(self):
        plan = refbuild.plan("SORCERER", 343, ["元素強化"], gdata.STIG_COST)
        self.assertEqual(plan, {"元素強化": 20})


class SynergyTest(unittest.TestCase):
    def test_current_chanter_and_sorcerer_reasons_are_explicit(self):
        self.assertIn("6枠", synergy.REASONS["CHANTER"])
        self.assertIn("守護の祝福", synergy.REASONS["CHANTER"])
        self.assertIn("集中防御", synergy.REASONS["CHANTER"])
        self.assertIn("炎の矢", synergy.REASONS["SORCERER"])
        self.assertIn("鋼鉄のバリア", synergy.REASONS["SORCERER"])
        self.assertIn("通常時の目安", synergy.REASONS["FIGHTER"])
        self.assertIn("激怒・全力・破砕・分身・集中ガード", synergy.REASONS["FIGHTER"])

    def test_chanter_reason_matches_the_owned_sixth_skill(self):
        core = {"不敗のマントラ": 20, "集中防御": 10, "守護の祝福": 15}
        storm = synergy.chanter_reason({**core, "暴風の呪文": 10}, {"暴風の呪文"})
        self.assertIn("暴風の呪文", storm)
        self.assertIn("ペナルティなし", storm)
        fire = synergy.chanter_reason({**core, "滅火": 10}, {"滅火"})
        self.assertIn("右4の滅火", fire)
        missing = synergy.chanter_reason({}, set())
        self.assertIn("取得済みのスティグマだけ", missing)
        self.assertNotIn("暴風の呪文", missing)

    def test_build_notes_follow_unlocks_and_funding(self):
        self.assertNotIn("大自然の息吹", synergy.build_reason("RANGER", {"祝福のボウ": 18}, set()))
        self.assertNotIn("鋼鉄のバリア", synergy.build_reason("SORCERER", {"氷河強打": 20}, set()))
        skills = {"激怒": 10, "全力": 5, "破砕": 10, "分身": 5, "集中ガード": 5}
        for level in range(1, 5):
            with self.subTest(level=level):
                text = synergy.build_reason("FIGHTER", {**skills, "空破斬": level}, set())
                self.assertIn(f"あと{5 - level}点", text)
        self.assertNotIn("あと", synergy.build_reason("FIGHTER", {**skills, "空破斬": 5}, set()))

    def test_comparison_keeps_the_original_budget_and_separates_boards(self):
        evaluated = []

        class Example(SimpleNamespace):
            def ev(self, board, mode, stg):
                evaluated.append((board, stg.copy()))
                return 100 + board + sum(stg.values())

        current = {"不敗のマントラ": 20, "疾風の権能": 15}
        chosen = {"不敗のマントラ": 15, "疾風の権能": 20}
        model = Example(stig_cur=current, equip=[], base={})
        state = {"S0": 0, "S1": 1, "eq": {"skill": {"skillList": []}}}
        html = synergy.compare(state, model, {"stg": chosen, "opt": {"stg": chosen}})
        for label in ("通常盤だけ変更", "スティグマだけ変更", "不敗のマントラLv20"):
            self.assertIn(label, html)
        for board in (0, 1):
            for levels in (current, chosen):
                self.assertIn((board, levels), evaluated)
        self.assertEqual(chosen["不敗のマントラ"], 15)
        self.assertTrue(all(sum(gdata.STIG_COST[n] for n in lv.values()) == 110 for _, lv in evaluated))

    def test_fighter_uses_current_progress_without_borrowing_another_jobs_gear(self):
        state = {
            "C": {"cls": "FIGHTER", "k": "azeyma"},
            "info": {"profile": {"characterLevel": 5}},
            "eq": {"equipment": {"equipmentList": [{"slotPosName": "MainHand", "id": 1}]}},
            "skills": [{"name": "連撃", "d1": 1}],
        }
        gear = synergy.equipment(state, None, None)
        self.assertIn("Lv5・装備1部位", gear)
        self.assertIn("育成装備のため調律は保留", gear)
        self.assertNotIn("mobalytics", gear)
        use, note = synergy.tactics(state, lambda priority, level: [])
        self.assertIn("連撃 Lv1", use)
        self.assertNotIn("爆裂拳", use)
        self.assertIn("交換予定", note)

    def test_home_uses_the_actual_number_of_characters(self):
        states = {
            "nimeiya": {"C": {"name": "にめいや"}},
            "azeyma": {"C": {"name": "Azeyma"}},
        }
        html = synergy.home(states)
        self.assertIn("特殊④の増幅と強打を2人で比較", html)
        self.assertIn('scope="row">2人平均', html)
        self.assertEqual(html.count("data-fourth-k="), 2)

    def test_zero_stigma_progress_still_has_a_comparison(self):
        class Model(SimpleNamespace):
            def ev(self, board, mode, stg):
                return 100 + board + sum(self.base.values())

        model = Model(stig_cur={}, stg={}, equip=[], base={})
        state = {
            "S0": 0,
            "S1": 0,
            "eq": {"skill": {"skillList": []}},
        }
        html = synergy.compare(state, model, {"stg": {}, "opt": {"stg": {}}})
        self.assertIn("現在", html)
        self.assertIn("推奨", html)
        self.assertIn("対ボス 100.00 ／ 雑魚 100.00", html)

    def test_tactics_keep_guard_and_use_ice_chain_without_the_optional_combo(self):
        def picks(priority, level):
            return []

        chanter = {
            "C": {"cls": "CHANTER", "k": "nime",
                  "lay": {"boss": {"slots": [(), ("左2", "手動", ["集中防御"])]}}},
            "skills": [
                {"name": "岩撃砕", "d1": 16},
                {"name": "百裂撃", "d1": 16},
            ],
        }
        sorcerer = {
            "C": {"cls": "SORCERER", "k": "nimeiya"},
            "skills": [
                {"name": "炎の矢", "d0": 15, "d1": 16},
                {"name": "炎爆発", "d0": 16, "d1": 16},
                {"name": "炎の槍", "d1": 20},
                {"name": "冬の束縛", "d1": 20},
                {"name": "炎のローブ", "d1": 20},
                {"name": "強化の恩恵", "d1": 20},
            ],
        }
        use, _ = synergy.tactics(chanter, picks)
        self.assertIn("左2の集中防御でガード", use)
        chanter["C"]["lay"]["boss"]["slots"][1] = ("左2", "手動", ["暴風の呪文"])
        use, _ = synergy.tactics(chanter, picks)
        self.assertIn("左2の暴風の呪文", use)
        use, _ = synergy.tactics(sorcerer, picks)
        self.assertIn("炎の矢 Lv15", use)
        self.assertIn("再使用が明けたら", use)
        self.assertNotIn("元素強化・集中の祈願を先に", use)
        sorcerer["skills"][0]["d0"] = 16
        use, _ = synergy.tactics(sorcerer, picks)
        self.assertIn("炎の矢 Lv16", use)
        self.assertIn("烈火が当たったら", use)
        self.assertIn("2発目", use)

    def test_templar_does_not_offer_an_already_equipped_shield(self):
        state = {
            "C": {
                "cls": "TEMPLAR",
                "k": "nyr",
                "equip": {"boss": ["神の懲罰", "保護のシールド"]},
            },
            "eq": {"skill": {"skillList": [{"name": "保護のシールド", "acquired": True}]}},
            "skills": [
                {"name": "審判", "d1": 16},
                {"name": "激昂", "d1": 15},
                {"name": "侮辱の咆哮", "d1": 15},
            ],
        }
        use, _ = synergy.tactics(state, lambda priority, level: [])
        self.assertIn("保護のシールドを大技に合わせ", use)
        self.assertNotIn("神の懲罰を保護のシールドに替え", use)

    def test_cleric_party_swaps_only_use_known_alternatives(self):
        current = {"保護の光": 15, "大地の懲罰": 20}
        text = synergy.party_swap(current, {"免罪", "救援"})
        self.assertIn("不敗のマントラLv15以上", text)
        self.assertIn("35点を免罪Lv15", text)
        self.assertNotIn("破滅の声", text)
        self.assertEqual(synergy.party_swap(current, set()), "")
        self.assertEqual(synergy.party_swap({"免罪": 15}, {"破滅の声"}), "")

    def test_all_equipment_slots_and_milestones(self):
        self.assertEqual(len({row[0] for row in synergy.GEAR}), 14)
        for _, _, _, counts in synergy.GEAR:
            for i, sample in synergy.SAMPLES.values():
                if not sample:  # 同職の装備を集計していない職（レンジャー）は人数を出さない
                    self.assertEqual(0, counts[i])
                    continue
                self.assertTrue(0 < counts[i] <= sample)

    def test_projection_skips_skills_already_on_both_rings(self):
        self.assertEqual(synergy.ring_room("岩撃砕", [{"岩撃砕"}, {"岩撃砕"}]), 0)
        self.assertEqual(synergy.ring_room("岩撃砕", [{"岩撃砕"}, {"回転撃"}]), 1)
        self.assertEqual(synergy.ring_room("岩撃砕", [None, None]), 0)

    def test_best_ring_pairs_can_differ_from_the_best_single_slot(self):
        def gain(added):
            if added == ("B", "B"):
                return 10
            return added.count("A") * 3 + added.count("B")

        choices = synergy.ring_choices([{"A"}, set()], ["A", "B"], gain)
        self.assertEqual(choices[1], (3, (None, "A")))
        self.assertEqual(choices[2], (10, ("B", "B")))
        self.assertEqual(synergy.ring_choices([None, {"A"}], ["A", "B"], gain), {1: (1, (None, "B"))})
        self.assertEqual(synergy.ring_choices([None, None], ["A", "B"], gain), {})

    def test_valid_and_unavailable_equipment(self):
        item = {
            "id": 23, "subStats": [{"name": "戦闘速度"}, {"name": "命中"}],
            "subSkills": [{"name": "激昂"}],
        }
        self.assertIsNone(synergy.options(None, 23))
        self.assertIsNone(synergy.options(item, 45))
        self.assertIsNone(synergy.options({}, None))
        self.assertIsNone(synergy.options({"id": 23}, 23))
        self.assertEqual(synergy.options(item, 23), {"戦闘速度", "命中", "激昂"})

    def test_comparisons_do_not_change_global_model(self):
        class Example(SimpleNamespace):
            def ev(self, board, mode, stg):
                return 100 + board + sum(stg[n] for n in self.equip) + sum(self.base.values())

        model = Example(base={"amp": 9}, equip=["別の技"])
        result = synergy.scores(model, 4, {"有効": 2, "対象外": 0}, {"amp": 3})
        self.assertEqual(result, (118, 118))
        self.assertEqual(model.equip, ["別の技"])
        self.assertEqual(model.base, {"amp": 9})

    def test_current_levels_ignore_zero_entries_when_selecting_actual_equipment(self):
        class Example(SimpleNamespace):
            def ev(self, board, mode, stg):
                return 100 + board + sum(stg[n] for n in self.equip)

        model = Example(
            base={}, equip=["別の技"], stig_cur={"有効": 2, "未装着": 0}, stig_equip=[]
        )
        self.assertEqual(synergy.scores(model, 4, {"有効": 2}), (104, 104))
        self.assertEqual(model.equip, ["別の技"])

    def test_guard_loadout_keeps_level(self):
        plan = {"神の懲罰": 15, "挑発": 7}
        self.assertIsNone(synergy.defensive(plan, {"挑発"}))
        self.assertEqual(synergy.defensive(plan, {"保護のシールド"}),
                         {"保護のシールド": 15, "挑発": 7})
        self.assertEqual(plan, {"神の懲罰": 15, "挑発": 7})
        both = {"神の懲罰": 15, "保護のシールド": 15, "挑発": 7}
        self.assertIsNone(synergy.defensive(both, {"保護のシールド"}))

    def test_storm_comparison_reflects_the_removed_penalty(self):
        class Example(SimpleNamespace):
            def ev(self, board, mode, stg):
                return 100 + sum(stg.values())

        model = Example(stig_cur={"滅火": 5}, equip=[], base={})
        state = {
            "S0": 0,
            "S1": 0,
            "eq": {"skill": {"skillList": [{"name": "暴風の呪文", "acquired": True}]}},
        }
        chosen = {"滅火": 5}
        html = synergy.compare(state, model, {"stg": chosen, "opt": {"stg": chosen}})
        self.assertIn("暴風で攻める", html)
        self.assertIn("治癒増幅0%のペナルティなし", html)
        self.assertNotIn("自身の治癒増幅が0%", html)

        model.stig_cur = {"暴風の呪文": 5}
        state["eq"]["skill"]["skillList"].append({"name": "滅火", "acquired": True})
        chosen = {"暴風の呪文": 5}
        html = synergy.compare(state, model, {"stg": chosen, "opt": {"stg": chosen}})
        self.assertIn("滅火でまとめる", html)
        self.assertIn("範囲3ヒットと転倒", html)

    def test_mode_specific_effects(self):
        def effect(job, skill, index):
            return fx.spec_effect(skill, gdata.SPEC[job][skill][index - 1])["st"]

        winter = effect("SORCERER", "冬の束縛", 3)
        self.assertAlmostEqual(winter["pveAmp"], 7 * 10 / 45)
        self.assertAlmostEqual(winter["pvpAmp"], 3.5 * 10 / 45)
        chain = effect("CLERIC", "苦痛の連鎖", 4)
        self.assertAlmostEqual(chain["pveAmp"], 4)
        self.assertAlmostEqual(chain["pvpAmp"], 2)


class GeneratedCombinationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import research_patch
        import gen

        cls.rp = research_patch
        cls.gen = gen

    def test_pain_debuff_combines_base_and_fourth_specialty(self):
        pain = self.rp.FX["CLERIC"]["act"]["苦痛の連鎖"]
        base, chain = pain["st"], pain["sp"][3]["st"]
        self.assertAlmostEqual(base["pveAmp"], 2)
        self.assertAlmostEqual(base["pvpAmp"], 1)
        self.assertAlmostEqual(base["pveAmp"] + chain["pveAmp"], 6)
        self.assertAlmostEqual(base["pvpAmp"] + chain["pvpAmp"], 3)

    def test_all_characters_have_budgeted_and_comparable_builds(self):
        home = synergy.home(self.gen.STATE)
        self.assertIn("data-fourth-avg", home)
        for key, state in self.gen.STATE.items():
            with self.subTest(key=key):
                selection = self.rp.SEL[key]
                model = self.rp._opt(key)[2]
                before = (model.equip[:], model.skbase.copy(), model.base.copy())
                html = synergy.panel(state, model, selection, self.gen.picks)
                self.assertIn(f'href="#{key}-combo"', home)
                self.assertIn(f'id="{key}-combo"', html)
                self.assertIn('同じ装備で比較', html)
                self.assertEqual(len(selection["stg"]), state["C"]["stig_slots"])
                self.assertLessEqual(selection["used"], selection["budget"])
                self.assertEqual(before, (model.equip, model.skbase, model.base))
                if key == "nimeiya":
                    self.assertIn("data-conditions", html)
                    self.assertIn('href="#pets-pve"', html)
                    self.assertIn('data-tu-next', html)
                elif state["C"]["cls"] == "FIGHTER":
                    self.assertIn("同職の上位装備との比較", html)
                    if state["C"]["locked"]:
                        self.assertIn("育成中は取得済み効果を維持", html)
                else:
                    self.assertIn("14部位", html)
                    self.assertIn("指輪A", html)
                    self.assertIn("指輪B", html)
                for name, level in selection["stg"].items():
                    self.assertIn(f"<span>{name} <b>{level}</b></span>", html)
                if key == "nyr":
                    self.assertGreaterEqual(selection["opt"]["stg"]["破滅のシールド"], 15)
                if key == "nime":
                    levels = {s["name"]: s["d1"] for s in state["skills"]}
                    if levels["百裂撃"] == 15 and levels["岩撃砕"] >= 16:
                        self.assertIn("指輪A</th><td>百裂撃 <small>2/6人", html)
                if key == "nimeya":
                    self.assertIn("指輪の個人火力", html)
                    if any(s["name"] == "岩撃砕" and s["d1"] < 16 for s in state["skills"]):
                        self.assertIn("連打を優先するなら岩撃砕Lv16", html)
