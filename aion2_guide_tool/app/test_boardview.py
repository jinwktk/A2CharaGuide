# -*- coding: utf-8 -*-
import re
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boardview


def node(desc):
    return {'effectList': [{'desc': desc}]}


class BoardViewTest(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.state = {
            'B': {
                1: {(3, 11): node('冷気召喚 +1'), (7, 5): node('氷鎖 +1')},
                2: {(13, 13): node('ダメージ耐性 +1.5%')},
                3: {(11, 5): node('氷鎖 +1')},
                4: {(2, 2): node('多段ヒット抵抗 +1.5%')},
                5: {
                    (7, 8): {**node('HP +100'), 'grade': 'Rare'},
                    (7, 9): {**node('ダメージ耐性 +1.5%'), 'grade': 'Rare'},
                    (6, 9): {**node('追加攻撃力 +3'), 'grade': 'Common'},
                    (5, 9): {**node('クリティカル +5'), 'grade': 'Legend'},
                },
            },
            'S0': {1: {(3, 11)}, 2: {(13, 13)}, 3: set(), 4: {(2, 2)}},
            'pnow': {
                'steps': [
                    (1, (3, 11), 2, 2),
                    (1, (7, 5), -3, -1),
                    (4, (2, 2), 4, 3),
                    (3, (11, 5), -3, 0),
                ],
                'addcost': 6,
                'removed': [(1, (3, 11)), (4, (2, 2))],
            },
        }

    def svg(self, k, board, base, added, removed, title, *, step_order=None):
        self.calls.append((k, board, base, added, removed, title, step_order))
        return f'<svg class="board"><g data-row="3" data-col="11"><title>{title}</title></g></svg>'

    def test_renders_static_sequence_and_all_four_boards(self):
        html = boardview.exchange('nimeiya', self.state, self.svg)
        self.assertEqual([call[1] for call in self.calls], [1, 2, 3, 4])
        self.assertIn('全4手', html)
        self.assertIn('開始時の残り結晶は0', html)
        self.assertIn('3行11列', html)
        self.assertIn('冷気召喚 +1', html)
        self.assertIn('氷鎖 +1', html)
        self.assertIn('<span class="bv-delta">+2結晶</span><b class="bv-balance">残り 2</b>', html)
        self.assertIn('<span class="bv-delta">−3結晶</span><b class="bv-balance">残り 0</b>', html)
        self.assertEqual(html.count('data-bv-step='), 4)
        self.assertEqual(html.count('data-bv-map '), 4)

    def test_shows_compact_current_step_without_javascript(self):
        html = boardview.exchange('nimeiya', self.state, self.svg)
        self.assertIn('data-bv-now-action>外す</strong>', html)
        self.assertIn('data-bv-now-place>ネザカン 3行11列</span>', html)
        self.assertIn('data-bv-now-effect>冷気召喚 +1</span>', html)
        self.assertIn('data-bv-now-delta>+2結晶</span>', html)
        self.assertIn('data-bv-now-balance>残り 2</span>', html)
        self.assertIn('青番号＝開ける／赤番号＝外す', html)
        self.assertNotIn('上下2番号', html)
        self.assertNotIn('赤×＝外す', html)

    def test_passes_global_open_step_numbers_and_removals_to_svg(self):
        boardview.exchange('nimeiya', self.state, self.svg)
        for call in self.calls:
            self.assertEqual(call[3], [(2, 1, (7, 5)), (4, 3, (11, 5))])
            self.assertEqual(call[4], [(1, (3, 11)), (4, (2, 2))])
        self.assertEqual(self.calls[0][2], {(3, 11)})

    def test_shows_exchange_points_fee_and_privacy_boundary(self):
        html = boardview.exchange('nimeiya', self.state, self.svg)
        self.assertIn('交換する結晶<b>6点</b>', html)
        self.assertIn('外すマス<b>2個</b>', html)
        self.assertIn('費用目安<b>1,000ギーナ</b>', html)
        self.assertIn('閲覧用です。ゲーム操作や進捗保存はしません', html)

    def test_cp_exchange_marks_a_temporary_removal_and_restore(self):
        pos = (3, 11)
        plan = {
            'swaps': [(1, pos, -2), (1, pos, 2)],
            'spent': 2,
            'gain': 100,
        }
        html = boardview.cp_exchange('nimeiya', self.state, self.svg, '通常4盤', plan)
        self.assertIn('全2手', html)
        self.assertIn('上下2番号＝一時解除→戻す', html)
        self.assertIn('赤の手順で一時解除して結晶を確保し、青の手順で必ず戻します', html)
        self.assertEqual(html.count('data-board="1" data-row="3" data-col="11"'), 2)
        self.assertEqual(self.calls[0][6], plan['swaps'])

    def test_empty_plan_is_lightweight(self):
        self.assertEqual(boardview.exchange('x', {'pnow': None}, self.svg), '')
        self.assertEqual(boardview.exchange('x', {'pnow': {'steps': []}}, self.svg), '')
        self.assertEqual(self.calls, [])

    def test_special_now_reuses_exchange_view_with_one_board(self):
        plan = {
            'current': {(8, 8), (7, 8)},
            'now': {(8, 8), (7, 9)},
            'steps': [(5, (7, 8), 2, 2), (5, (7, 9), -2, 0)],
            'future': [],
        }
        html = boardview.special('nimeiya', self.state, self.svg, 5, plan, 'now')
        self.assertIn('id="bv-nimeiya-5-now"', html)
        self.assertIn('data-special-phase="now" data-special-board="5"', html)
        self.assertIn('アリエル 現予算の付け替え手順', html)
        self.assertIn('残り結晶0', html)
        self.assertIn('解除費用<b>ゲーム内で確認</b>', html)
        self.assertNotIn('ギーナ', html)
        self.assertNotIn('data-bv-tab=', html)
        self.assertEqual(html.count('data-bv-map '), 1)
        self.assertEqual(self.calls[0][0:3], ('nimeiya', 5, {(8, 8), (7, 8)}))
        self.assertEqual(self.calls[0][3], [(2, 5, (7, 9))])
        self.assertEqual(self.calls[0][4], [(5, (7, 8))])

    def test_special_future_uses_now_as_base_and_cumulative_cost(self):
        plan = {
            'current': {(8, 8)},
            'now': {(8, 8), (7, 9)},
            'steps': [],
            'future': [(6, 9), (5, 9)],
        }
        html = boardview.special('real-key', self.state, self.svg, 5, plan, 'future')
        self.assertIn('id="bv-real-key-5-future"', html)
        self.assertIn('data-special-phase="future" data-special-board="5"', html)
        self.assertIn('アリエル 将来の追加手順', html)
        self.assertIn('費用／累計', html)
        self.assertIn('<span class="bv-delta">費用 1点</span><b class="bv-balance">必要1点</b>', html)
        self.assertIn('<span class="bv-delta">費用 3点</span><b class="bv-balance">必要4点</b>', html)
        self.assertIn('追加に必要<b>累計4点</b>', html)
        self.assertNotIn('class="bv-delta">−', html)
        self.assertNotIn('data-bv-tab=', html)
        self.assertEqual(self.calls[0][0:3], ('real-key', 5, {(8, 8), (7, 9)}))
        self.assertEqual(self.calls[0][3], [(1, 5, (6, 9)), (2, 5, (5, 9))])
        self.assertEqual(self.calls[0][4], [])

    def test_special_empty_and_invalid_inputs(self):
        plan = {'current': set(), 'now': set(), 'steps': [], 'future': []}
        self.assertEqual(boardview.special('x', self.state, self.svg, 5, plan, 'now'), '')
        self.assertEqual(boardview.special('x', self.state, self.svg, 5, plan, 'future'), '')
        self.assertEqual(self.calls, [])
        with self.assertRaises(ValueError):
            boardview.special('x', self.state, self.svg, 4, plan, 'now')
        with self.assertRaises(ValueError):
            boardview.special('x', self.state, self.svg, 5, plan, 'later')

    def test_special_accepts_each_special_board(self):
        for board, name in ((5, 'アリエル'), (6, 'アスフェル'), (7, 'マルクタン')):
            with self.subTest(board=board):
                plan = {
                    'current': {(8, 8)}, 'now': {(8, 8)},
                    'steps': [(board, (8, 8), 1, 1)], 'future': [],
                }
                html = boardview.special('x', self.state, self.svg, board, plan, 'now')
                self.assertIn(f'id="bv-x-{board}-now"', html)
                self.assertIn(f'{name} 現予算の付け替え手順', html)

    def test_escapes_effect_and_character_key(self):
        self.state['B'][1][(3, 11)] = node('<img src=x onerror=alert(1)>')
        html = boardview.exchange('bad" key', self.state, self.svg)
        self.assertNotIn('<img', html)
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;', html)
        self.assertIn('id="bv-bad-key"', html)
        self.assertIn('data-k="bad&quot; key"', html)

    def test_assets_are_inline_responsive_and_do_not_persist(self):
        self.assertTrue(boardview.CSS.startswith('<style>') and boardview.CSS.endswith('</style>'))
        self.assertTrue(boardview.JS.startswith('<script>') and boardview.JS.endswith('</script>'))
        self.assertIn('@media(max-width:900px)', boardview.CSS)
        self.assertIn('@media(min-width:1100px)', boardview.CSS)
        self.assertIn('prefers-reduced-motion', boardview.CSS)
        self.assertIn('top:calc(var(--bar,0px) + var(--jump,0px) + 4px)', boardview.CSS)
        self.assertIn('.bv-nav{bottom:auto;', boardview.CSS)
        self.assertIn('.bv-now-action.out,.bv-action.out{color:var(--rm,#dc2626)}', boardview.CSS)
        self.assertIn('.bv-now-action.open,.bv-action.open{color:var(--blu,#2563eb)}', boardview.CSS)
        self.assertNotIn('text-overflow:ellipsis', boardview.CSS)
        self.assertIn("g[data-row][data-col]", boardview.JS)
        self.assertIn('const matches = rows.filter(', boardview.JS)
        self.assertIn('matches[(current + 1) % matches.length]', boardview.JS)
        self.assertIn('wrap.scrollTop', boardview.JS)
        self.assertIn("classList.remove('inspected')", boardview.JS)
        self.assertIn("output.textContent = ''", boardview.JS)
        self.assertIn("inset = head?.offsetHeight || 0", boardview.JS)
        self.assertIn('top - inset', boardview.JS)
        self.assertIn("focus({preventScroll:true})", re.sub(r"\s+", "", boardview.JS))
        self.assertNotIn('scrollIntoView', boardview.JS)
        self.assertNotRegex(boardview.JS, re.compile(r'localStorage|sessionStorage|fetch\('))


if __name__ == '__main__':
    unittest.main()
