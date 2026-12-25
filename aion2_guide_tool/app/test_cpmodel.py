"""動画で金額・装備に依存しない数例と、表示CPによる違いを固定する。"""

import unittest

from cpmodel import skill_cp, stat_cp, stigma_cp


class PowerTest(unittest.TestCase):
    def test_active_steps_and_video_example(self):
        def step(level):
            return skill_cp("Active", level) - skill_cp("Active", level - 1)

        self.assertEqual([100, 500, 900, 200, 1000], [step(i) for i in (8, 12, 16, 17, 20)])
        self.assertEqual(2 * step(16) + step(20), 2800)
        self.assertEqual(skill_cp("Active", 20), 4400)
        self.assertEqual(skill_cp("Passive", 20), 2600)
        self.assertEqual(
            [skill_cp("Passive", i) - skill_cp("Passive", i - 1) for i in (14, 15, 16, 20, 21)],
            [100, 200, 200, 200, 300],
        )
        with self.assertRaises(ValueError):
            skill_cp("Unknown", 9)

    def test_stigma_uses_points_and_all_crossed_milestones(self):
        self.assertEqual(stigma_cp(0), 0)
        self.assertEqual(stigma_cp(20), 12500)
        self.assertEqual(5 * stigma_cp(10) - stigma_cp(20), 2500)
        self.assertEqual(stigma_cp(20) + stigma_cp(15) - stigma_cp(19) - stigma_cp(16), 2000)
        self.assertEqual(5 * stigma_cp(20) + stigma_cp(10), 65500)
        with self.assertRaises(ValueError):
            stigma_cp(21)

    def test_personal_weights_are_not_fixed_to_200k(self):
        for cp, value in ((150000, 255.5), (200000, 334), (250000, 412.5)):
            self.assertAlmostEqual(stat_cp("戦闘速度 +1%", cp), value)
            self.assertEqual(stat_cp("再使用時間減少 +1.5%", cp), 450)
            self.assertEqual(stat_cp("移動速度 +1%", cp), 300)
        self.assertAlmostEqual(stat_cp("強打 +3%", 200000), 1002)
        self.assertAlmostEqual(stat_cp("追加攻撃力 +60", 200000), 1374)
        self.assertAlmostEqual(stat_cp("ボス ダメージ増幅 +1%", 200000), 103.54)
        self.assertAlmostEqual(stat_cp("PvEダメージ増幅 +4%", 200000), 881.76)
        self.assertAlmostEqual(stat_cp("知恵[ルミエル] +10", 200000), 484)
        self.assertAlmostEqual(stat_cp("破壊[ジケル] +10", 200000), 591)
        self.assertAlmostEqual(stat_cp("自由[バイゼル] +10", 200000), 42.4)

    def test_unknown_and_pvp_do_not_turn_into_positive_gains(self):
        for desc in ("", "戦闘速度 +1", "HP +10%", "後方ダメージ耐性 +3%", "追加攻撃力 +5x"):
            self.assertIsNone(stat_cp(desc, 200000))
        self.assertIsNone(stat_cp("HP +10", 0))
        self.assertEqual(stat_cp("PvP攻撃力 +5", 200000), 0.0)
