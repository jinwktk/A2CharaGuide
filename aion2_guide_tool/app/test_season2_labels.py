"""シーズン2で変更された特化・スティグマ表示の回帰テスト。"""

import unittest

import gdata
from planner import SITE


class Season2LabelTests(unittest.TestCase):
    def test_common_stagger_specialty_targets_mastery_cooldowns(self):
        for cls, name in (
            ('TEMPLAR', '閃光乱舞'),
            ('CHANTER', '疾風乱舞'),
            ('CLERIC', '稲妻乱射'),
            ('SORCERER', '火炎乱射'),
        ):
            with self.subTest(cls=cls, name=name):
                self.assertEqual('的中でマスタリーCD-0.5s', gdata.SPEC[cls][name][4])

    def test_build_defining_specialties_use_season2_effects(self):
        expected = {
            ('TEMPLAR', '審判', 2): '連続使用でダメ+25〜100%',
            ('TEMPLAR', '審判', 3): 'スキルクリティカル+30%',
            ('TEMPLAR', '審判', 4): '連続+2・3連続後に審判の権能10s',
            ('TEMPLAR', '懲罰', 2): '多段ヒット+50%',
            ('CHANTER', '岩撃砕', 2): 'スキルクリティカル+200',
            ('CLERIC', '断罪', 3): 'スキルクリティカル+300',
            ('CLERIC', '断罪', 4): 'CDなし',
            ('SORCERER', '冬の束縛', 2): '冬の欠片（PvE+7%・PvP+3.5%・水+7%）',
        }
        for (cls, name, index), label in expected.items():
            with self.subTest(cls=cls, name=name, index=index):
                self.assertEqual(label, gdata.SPEC[cls][name][index])

    def test_stigma_specialties_do_not_show_replaced_effects(self):
        self.assertEqual('クリダメ増幅+5%', gdata.STIG['CHANTER']['不敗のマントラ'][1])
        self.assertEqual('移動速度+15%', gdata.STIG['CHANTER']['不敗のマントラ'][2])
        self.assertEqual('完璧+10%', gdata.STIG['CHANTER']['不敗のマントラ'][3])
        self.assertEqual('ガードで審判初期化・5s活性', gdata.STIG['TEMPLAR']['保護のシールド'][2])
        self.assertEqual('持続ダメージ間隔半減', gdata.STIG['CLERIC']['大地の懲罰'][0])

    def test_level_scaled_auras_use_season2_values(self):
        for cls, name in (('CHANTER', '不敗のマントラ'), ('CLERIC', '保護の光')):
            rows = SITE.stig_desc_rows(cls, name)
            self.assertIn('5.5%', rows[0])
            self.assertIn('2.75%', rows[0])
            self.assertIn('15%', rows[19])
            self.assertIn('7.5%', rows[19])
            self.assertNotIn('10.5%', rows[0])

    def test_gale_duration_depends_on_level(self):
        rows = SITE.stig_desc_rows('CHANTER', '疾風の権能')
        for lv, duration in ((15, '17秒間'), (16, '17.5秒間'), (20, '20秒間')):
            self.assertTrue(rows[lv - 1].startswith(duration))

    def test_stale_saved_descriptions_are_overridden(self):
        cases = {
            ('CHANTER', '疾風の権能'): ('戦闘速度が10%増加', '戦闘速度20%'),
            ('TEMPLAR', '破滅のシールド'): ('再使用時間は45秒', '30秒'),
            ('CLERIC', '破滅の声'): ('受ける治癒量を100%', '60%'),
            ('SORCERER', '氷河強打'): ('150%の追加ダメージ', None),
        }
        for key, (fresh, stale) in cases.items():
            with self.subTest(key=key):
                desc = SITE.stig_desc_rows(*key)[0]
                self.assertIn(fresh, desc)
                if stale:
                    self.assertNotIn(stale, desc)

    def test_sorcerer_stigma_changes_are_not_mixed_with_mastery_changes(self):
        cold_storm = SITE.stig_desc_rows('SORCERER', '冷気暴風')[0]
        self.assertIn('移動しながら使用できます', cold_storm)
        self.assertNotIn('20回', cold_storm)
        self.assertNotIn('半分', cold_storm)

        arctic_armor = SITE.stig_desc_rows('SORCERER', '氷雪の甲冑')[0]
        self.assertIn('持続時間は6秒', arctic_armor)
        self.assertIn('HP・MP置換率は40%／10%', arctic_armor)


if __name__ == '__main__':
    unittest.main()
