"""育成プランのアリエル以降への導線を固定する軽い回帰テスト。"""

import unittest

import growplan


class SpecialGrowthTest(unittest.TestCase):
    def test_special_boards_are_optional_and_link_to_their_own_editors(self):
        self.assertIn("const s=C.special&&C.special[b];if(!s)return '';", growplan.JS)
        for board in (5, 6, 7):
            self.assertIn(f"specialCard({board})", growplan.JS)
        self.assertIn("a.useGrowthBudget('special',null,Number(guide.dataset.gpB))", growplan.JS)

    def test_special_crystals_stay_separate_from_normal_growth(self):
        self.assertIn("付け替え後、追加", growplan.JS)
        self.assertIn("C.plans.cur[b]", growplan.JS)
        self.assertIn("s.goal||[a.cost(b,s.future[0]),s.future[0]]", growplan.JS)
        self.assertNotIn("s.extra+'点で '", growplan.JS)
        self.assertIn("未解放", growplan.JS)
        self.assertIn("未配分", growplan.JS)
        self.assertIn("要確認", growplan.JS)
        self.assertIn("付け替え", growplan.JS)
        self.assertNotIn("専用結晶待ち", growplan.JS)
        self.assertNotIn("次を開けられます", growplan.JS)

    def test_special_cards_link_from_each_board_name(self):
        self.assertIn("""'<a data-gp-editor="special" data-gp-b="'+b+'" href="#'+k+'-edit">'+esc(D.bn[b])""", growplan.JS)
        self.assertNotIn(" — 今やること", growplan.JS)


if __name__ == "__main__":
    unittest.main()
