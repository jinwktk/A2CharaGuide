"""Season 2 combat-model regressions from the December 16 class update."""

import copy
import json
import math
import unittest
from pathlib import Path

import fx
import gdata


ROOT = Path(__file__).resolve().parent
FORMULA = json.loads((ROOT / "formula.json").read_text(encoding="utf-8"))


def built():
    """Build from the currently patched Japanese skill descriptions."""
    return fx.build(gdata)


def evaluate(job, rotation, levels, mode="boss", stats=None, preferences=None, enemy=None):
    model = copy.deepcopy(built()[job])
    model["rot"][mode] = list(rotation)
    model["pref"][mode].update(preferences or {})
    base = {
        "wMin": 1000, "wMax": 1000, "baseAtk": 0, "crit": 0,
        "speed": 0, "cdr": 0,
    }
    base.update(stats or {})
    target = {"def": 0, "res": 0, "critRes": 0}
    target.update(enemy or {})
    return fx.evaluate(
        model, base, {}, {}, levels, {}, [], mode,
        FORMULA["params"], target, 0, detail=True,
    )


def detail(result, name):
    return next(row for row in result["det"] if row[0] == name)


class SeasonDamageDataTest(unittest.TestCase):
    def test_mode_multipliers_are_attached_to_the_changed_skills(self):
        model = built()
        self.assertEqual(model["TEMPLAR"]["act"]["審判"]["pve"], 1.30)
        self.assertEqual(model["TEMPLAR"]["act"]["審判"]["pvp"], 1.10)
        self.assertEqual(model["SORCERER"]["act"]["冬の束縛"]["pve"], 3.50)
        self.assertEqual(model["SORCERER"]["act"]["冬の束縛"]["pvp"], 1.05)

    def test_december_23_sorcerer_pve_multipliers(self):
        sorcerer = built()["SORCERER"]["act"]
        active_expected = {
            "地獄の火炎": 0.80,
            "極寒の風": 0.80,
            "氷結": 1.20,
            "炎の矢": 1.05,
        }
        for name, multiplier in active_expected.items():
            with self.subTest(skill=name):
                self.assertEqual(sorcerer[name]["pve"], multiplier)
                self.assertNotIn("pvp", sorcerer[name])

        delayed_blast = built()["SORCERER"]["stig"]["遅延爆発"]
        self.assertEqual(delayed_blast["pve"], 1.10)
        self.assertNotIn("pvp", delayed_blast)

        fire_arrow = sorcerer["炎の矢"]
        self.assertNotIn("pve", fire_arrow["ch"][0], "炸裂へ二重適用しない")
        self.assertNotIn("pve", fire_arrow["ch"][1], "烈火へ二重適用しない")

    def test_sorcerer_fire_specialization_breakpoints_keep_pvp_unchanged(self):
        model = built()["SORCERER"]
        fire_arrow = model["pref"]["boss"]["炎の矢"]
        fire_explosion = model["pref"]["boss"]["炎爆発"]
        self.assertEqual(fire_arrow, model["pref"]["pve"]["炎の矢"])
        self.assertEqual(fire_explosion, model["pref"]["pve"]["炎爆発"])
        self.assertEqual([4, 3], fx.picks(fire_arrow, 15))
        self.assertEqual([4, 5], fx.picks(fire_arrow, 16))
        self.assertEqual([4, 5, 3], fx.picks(fire_arrow, 20))
        self.assertEqual([3, 4], fx.picks(fire_explosion, 15))
        self.assertEqual([3, 5], fx.picks(fire_explosion, 16))
        self.assertEqual([3, 5, 4], fx.picks(fire_explosion, 20))
        self.assertEqual([3, 4, 5], fx.picks(model["pref"]["pvp"]["炎の矢"], 20))
        self.assertEqual([3, 4, 5], fx.picks(model["pref"]["pvp"]["炎爆発"], 20))

    def test_gale_extension_never_exceeds_full_coverage(self):
        for level, expected in ((15, 1.0525), (16, 1.0665), (20, 1.07)):
            with self.subTest(level=level):
                result = evaluate("RANGER", ["狂風の矢"], {"狂風の矢": level})
                self.assertAlmostEqual(result["rate"], expected)

    def test_fire_arrow_activation_wording_keeps_the_amplification_model(self):
        effect = fx.spec_effect("炎の矢", gdata.SPEC["SORCERER"]["炎の矢"][3])
        self.assertEqual({"amp": 5}, effect["st"])
        cooldown = fx.spec_effect("炎爆発", gdata.SPEC["SORCERER"]["炎爆発"][4])
        self.assertEqual(["集中の祈願", 3, 1], cooldown["cdo"])

    def test_templar_reduction_is_limited_to_the_second_combo_skill(self):
        attack = built()["TEMPLAR"]["act"]["連続乱打"]
        self.assertNotIn("pve", attack)
        self.assertEqual(len(attack["ch"]), 1)
        self.assertEqual(attack["ch"][0]["pve"], 0.90)

    def test_season_passives_use_per_level_values(self):
        model = built()
        self.assertEqual(model["TEMPLAR"]["pas"]["激昂"]["pveAmp"][19], 10)
        self.assertEqual(model["TEMPLAR"]["pas"]["激昂"]["pvpAmp"][19], 5)
        self.assertEqual(model["SORCERER"]["proc"]["強化の恩恵"]["pve"], 1.50)
        self.assertEqual(model["CHANTER"]["proc"]["風の約束"]["pve"], 1.20)
        self.assertEqual(model["CLERIC"]["proc"]["神の恩恵"]["pve"], 1.50)
        self.assertAlmostEqual(model["CLERIC"]["stig"]["高潔な気"]["pve"], 1.65)
        self.assertEqual(model["FIGHTER"]["stig"]["全力"]["pve"], 0.85)
        self.assertEqual(model["FIGHTER"]["act"]["地面強打"]["pve"], 1.20)
        self.assertEqual(model["FIGHTER"]["act"]["飛脚"]["pve"], 1.10)
        self.assertNotIn("pve", model["FIGHTER"]["act"]["連撃"])

    def test_stigma_bonus_applies_to_the_matching_passive_hit(self):
        for job, buff, skill, threshold in (
            ("CHANTER", "守護の祝福", "風の約束", 15),
            ("SORCERER", "元素強化", "強化の恩恵", 15),
            ("CLERIC", "増幅の祈り", "神の恩恵", 10),
        ):
            with self.subTest(job=job):
                x = copy.deepcopy(built()[job])
                # 同じパッシブが与えるクリティカル等は除き、追加攻撃そのものの倍率だけを比較。
                x["pas"].pop(skill, None)
                source = x["stig"][buff]
                stats = {"wMin": 1000, "wMax": 1000, "baseAtk": 0, "crit": 250, "speed": 0, "cdr": 0}
                enemy = {"def": 0, "res": 0, "critRes": 0}

                def hit():
                    result = fx.evaluate(x, stats, {}, {}, {skill: 10}, {buff: threshold}, [buff],
                                         "boss", FORMULA["params"], enemy, 0, detail=True)
                    return detail(result, skill + "（追加）")[2]

                boosted = hit()
                source["spec"][threshold // 5 - 1] = {}
                uptime = 1 if source["tog"] else min(1, source["dur"][threshold - 1] / source["cd"])
                self.assertGreater(uptime, 0)
                self.assertAlmostEqual(boosted / hit(), 1 + 0.5 * uptime)


class ActivationWindowTest(unittest.TestCase):
    def test_judgment_has_only_the_two_unconditional_activation_sources(self):
        sources = built()["TEMPLAR"]["gate"]["審判"]
        self.assertEqual(sources, {"シールド強打": 5, "破滅のシールド": 5})
        self.assertNotIn("庇護の一撃", sources)
        self.assertNotIn("保護のシールド", sources)

    def test_judgment_is_not_cast_without_an_activation_source(self):
        result = evaluate("TEMPLAR", ["審判"], {"審判": 20})
        self.assertEqual(detail(result, "審判")[3], 0)

    def test_shield_smite_opens_three_judgment_casts(self):
        result = evaluate("TEMPLAR", ["シールド強打", "審判"],
                          {"シールド強打": 10, "審判": 20})
        judgment = detail(result, "審判")
        self.assertAlmostEqual(judgment[3] / judgment[2], 3 / 7)

    def test_condemnation_uses_both_two_and_three_second_sources(self):
        model = built()["CLERIC"]
        self.assertEqual(model["gate"]["断罪"], {"弱化の烙印": 2, "苦痛の連鎖": 3})
        result = evaluate("CLERIC", ["弱化の烙印", "苦痛の連鎖", "断罪"],
                          {"弱化の烙印": 10, "苦痛の連鎖": 10, "断罪": 15})
        self.assertGreater(detail(result, "断罪")[3], 0)

    def test_condemnation_is_not_cast_without_a_debuff_opener(self):
        result = evaluate("CLERIC", ["断罪"], {"断罪": 15})
        self.assertEqual(detail(result, "断罪")[3], 0)


class CalculationBoundaryTest(unittest.TestCase):
    def test_skill_critical_bonus_recovers_from_negative_base_chance(self):
        plain = evaluate("CHANTER", ["岩撃砕"], {"岩撃砕": 14},
                         stats={"crit": 0}, preferences={"岩撃砕": [4, 1, 2, 5, 3]},
                         enemy={"critRes": 100})
        boosted = evaluate("CHANTER", ["岩撃砕"], {"岩撃砕": 14},
                           stats={"crit": 0}, preferences={"岩撃砕": [3, 4, 1, 2, 5]},
                           enemy={"critRes": 100})
        self.assertGreater(detail(boosted, "岩撃砕")[2], detail(plain, "岩撃砕")[2])

    def test_water_amplification_applies_only_to_water_damage(self):
        cold = evaluate("SORCERER", ["冬の束縛"], {"冬の束縛": 10},
                        stats={"waterAmp": 7})
        fire = evaluate("SORCERER", ["炎爆発"], {"炎爆発": 10},
                        stats={"waterAmp": 7})
        cold0 = evaluate("SORCERER", ["冬の束縛"], {"冬の束縛": 10})
        fire0 = evaluate("SORCERER", ["炎爆発"], {"炎爆発": 10})
        fragment = 7 * 10 / 45 / 100
        expected = (1 + 2 * fragment + 0.07) / (1 + 2 * fragment)
        self.assertAlmostEqual(detail(cold, "冬の束縛")[2] / detail(cold0, "冬の束縛")[2], expected)
        self.assertAlmostEqual(detail(fire, "炎爆発")[2] / detail(fire0, "炎爆発")[2], 1.0)

    def test_fixed_summon_damage_does_not_scale_with_combat_speed(self):
        normal = evaluate("SORCERER", ["極寒の風"], {"極寒の風": 10})
        fast = evaluate("SORCERER", ["極寒の風"], {"極寒の風": 10}, stats={"speed": 100})
        self.assertAlmostEqual(normal["dps"], fast["dps"])

    def test_extreme_negative_speed_stays_finite_and_nonnegative(self):
        result = evaluate("SORCERER", ["炎爆発"], {"炎爆発": 10}, stats={"speed": -200})
        self.assertTrue(math.isfinite(result["dps"]))
        self.assertGreaterEqual(result["dps"], 0)


class DocumentedAssumptionTest(unittest.TestCase):
    def test_winter_fragment_uses_the_ten_second_reference_duration(self):
        effect = fx.spec_effect("冬の束縛", gdata.SPEC["SORCERER"]["冬の束縛"][2])
        self.assertAlmostEqual(effect["st"]["pveAmp"], 7 * 10 / 45)
        self.assertAlmostEqual(effect["st"]["waterAmp"], 7 * 10 / 45)

    def test_instant_punishment_uses_old_first_stage_as_provisional_damage(self):
        punishment = built()["TEMPLAR"]["act"]["懲罰"]
        self.assertEqual(punishment["c"][9], 430.5)
        self.assertEqual(punishment["F"][9], 4300)
        self.assertEqual(punishment["tc"], 1)


if __name__ == "__main__":
    unittest.main()
