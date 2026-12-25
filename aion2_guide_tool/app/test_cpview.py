"""戦闘力用の入口・差分表・実測と従来の実戦ガイドを分けて保つ。"""

import re
import unittest
from types import SimpleNamespace

import cpview
from planner import SITE, STATE


class CombatPowerViewTest(unittest.TestCase):
    def test_main_special_board_option_has_separate_maps_and_cumulative_totals(self):
        k = "nimeiya"
        st = STATE[k]
        cp = st["info"]["profile"]["combatPower"]
        plan = SITE.power_plan(k)
        pages = SITE.char_page(k)
        self.assertIn('href="#nimeiya-cp-special"', SITE.home())
        self.assertNotIn("nime-cp-special", SITE.char_page("nime"))
        self.assertEqual(pages.count('id="nimeiya-cp-special"'), 1)
        self.assertIn("スキル・スティグマ・通常4盤は変えません", pages)
        self.assertIn("上の全体案とは併用しません", pages)
        measurement = cpview._measure(st, plan)
        for b, route in plan["special_only"].items():
            with self.subTest(board=b):
                anchor = f"nimeiya-cp-special-{b}"
                self.assertEqual(pages.count(f'id="{anchor}"'), int(bool(route["swaps"])))
                if not route["swaps"]:
                    continue
                self.assertIn(f'href="#{anchor}"', pages)
                section = pages.split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]
                self.assertEqual(section.count("data-bv-step="), len(route["swaps"]))
                self.assertIn(f'id="{anchor}-map-{b}"', section)
                self.assertIn(f"{cp + route['total_gain']:,}", pages)
                self.assertIn(cpview._rate(route["total_boss"]), pages)
                self.assertIn(cpview._rate(route["total_mob"]), pages)
                self.assertIn(f'<option value="{route["total_gain"]}">特別盤のみ', measurement)
                if route["boss"] < 0 or route["mob"] < 0:
                    self.assertIn("この盤だけだと", pages)
                if b == 6:
                    self.assertIn("PvP回避を残すなら", pages)
                    self.assertIn("PvP回避 -3", pages)

    def test_main_special_board_option_omits_maps_for_unchanged_or_locked_boards(self):
        stays = {b: {"locked": b == 7, "swaps": [], "spent": 0, "total_gain": 0} for b in (7, 5, 6)}
        html = cpview._special_only("nimeiya", STATE["nimeiya"], stays, None)
        self.assertIn("未解放", html)
        self.assertIn("維持", html)
        self.assertNotIn("data-bv-step", html)
        self.assertNotIn("PvP回避を残すなら", html)
        self.assertNotIn("href=", html)
        self.assertEqual(cpview._special_only("nime", STATE["nime"], None, None), "")

    def test_all_routes_use_the_same_plan_and_current_cp(self):
        home = SITE.home()
        self.assertEqual(home.count('id="cp-overview"'), 1)
        self.assertEqual(home.count('id="cp-method"'), 1)
        self.assertEqual(home.count('href="https://jinwktk.github.io/A2CharaGuide/cp-20261225.html"'), 1)
        for k, st in STATE.items():
            with self.subTest(character=k):
                page = SITE.char_page(k)
                plan = SITE.power_plan(k)
                cp = st["info"]["profile"]["combatPower"]
                target = f"{cp + plan['main'].gain:,}"
                self.assertIn(f'class="cp-row" href="#{k}-cp"', home)
                self.assertIn(target, home)
                self.assertIn(target, page)
                self.assertLess(page.index(f'id="{k}-cp"'), page.index(f'id="{k}-combo"'))
                for suffix in ("", "-skill", "-stigma", "-board", "-keep", "-title", "-gear"):
                    self.assertEqual(page.count(f'id="{k}-cp{suffix}"'), 1)
                self.assertEqual(page.count('class="cp-measure"'), 1)
                self.assertIn(f'data-before value="{cp}"', page)
                self.assertIn(f'<option value="{plan["main"].gain}">振り直し全体', page)
                self.assertIn("戦闘力優先の配分を使うと差が残ります", page)

    def test_home_distinguishes_main_policy_and_shows_both_firepower_deltas(self):
        home = SITE.home()
        self.assertEqual(home.count("メイン・火力を下げない"), 1)
        self.assertEqual(home.count("サブ・戦闘力優先"), 6)
        self.assertEqual(home.count('class="cp-row-impact"'), 7)
        for k, st in STATE.items():
            plan = SITE.power_plan(k)
            row = home.split(f'class="cp-row" href="#{k}-cp"', 1)[1].split("</a>", 1)[0]
            self.assertIn("ボス", row)
            self.assertIn("雑魚", row)
            self.assertIn(cpview._rate(plan["main"].boss), row)
            self.assertIn(cpview._rate(plan["main"].mob), row)

    def test_main_page_explains_the_guard_and_sub_pages_allow_power_loss(self):
        main = SITE.power_plan("nimeiya")
        self.assertTrue(main["guarded"])
        page = SITE.char_page("nimeiya")
        self.assertIn("丸める前の値で両方とも現在以上", page)
        self.assertIn("探索した候補の中で戦闘力が最大", page)
        self.assertIn("実測DPSを保証しません", page)
        self.assertIn("メインの火力条件で選んだ案ではありません", page)
        self.assertIn(f"スキル {STATE['nimeiya']['sk0']}点", page)
        self.assertIn(f"スティグマ {STATE['nimeiya']['st0']}点", page)
        for k in STATE:
            if k == "nimeiya":
                continue
            with self.subTest(character=k):
                self.assertFalse(SITE.power_plan(k)["guarded"])
                self.assertIn("火力指数が下がる候補も含みます", SITE.char_page(k))

    def test_character_accepts_a_plan_without_the_new_guard_fields(self):
        st = STATE["nime"]
        legacy = dict(SITE.power_plan("nime"))
        legacy.pop("guarded", None)
        legacy.pop("unconstrained", None)
        legacy["boards"] = {
            name: {key: value for key, value in board.items() if key != "stop_power"}
            for name, board in legacy["boards"].items()
        }
        html = cpview.character("nime", st, legacy, SITE.svg_board, SITE.picks)
        self.assertIn("サブの選定条件", html)
        self.assertIn('id="nime-cp-board"', html)

    def test_board_steps_are_in_the_map_and_the_final_balance_is_zero(self):
        for k, st in STATE.items():
            plan = SITE.power_plan(k)
            body = cpview._boards(k, st, plan, SITE.svg_board)
            labels = re.findall(r'data-bv-step="(\d+)"', body)
            self.assertEqual(len(labels), sum(len(p["swaps"]) for p in plan["boards"].values()))
            for p in plan["boards"].values():
                if not p["swaps"]:
                    continue
                self.assertEqual(p["stops"][-1], (len(p["swaps"]), p["gain"]))
                for i, _ in p["stops"]:
                    self.assertEqual(sum(v for _, _, v in p["swaps"][:i]), 0)
                first = min(b for b, _, _ in p["swaps"])
                section = body.split(f'id="{k}-cp-swap-{first}"', 1)[1].split("</section>", 1)[0]
                operations = {}
                for b, pos, op_cost in p["swaps"]:
                    operations.setdefault((b, pos), []).append(op_cost)
                for i, (b, (r, c), cost) in enumerate(p["swaps"], 1):
                    svg = section.split(f'id="{k}-cp-swap-{first}-map-{b}"', 1)[1].split("</svg>", 1)[0]
                    ops = operations[b, (r, c)]
                    if any(value < 0 for value in ops) and any(value > 0 for value in ops):
                        cell = svg.split(f'class="redo" data-row="{r}" data-col="{c}"', 1)[1].split(
                            "</g>", 1
                        )[0]
                        label = "rm-step" if cost < 0 else "ad-step"
                        self.assertIn(f'class="{label}"', cell)
                        self.assertIn(f">{i}</text>", cell)
                    else:
                        action = "rm" if cost < 0 else "ad"
                        cell = svg.split(f'class="{action}" data-row="{r}" data-col="{c}"', 1)[1].split(
                            "</g>", 1
                        )[0]
                        self.assertIn(f">{i}</text>", cell)

    def test_main_board_sections_follow_the_safe_cumulative_order(self):
        plan = SITE.power_plan("nimeiya")
        self.assertEqual(len(plan["stages"]), len(plan["order"]) + 1)
        body = cpview._boards("nimeiya", STATE["nimeiya"], plan, SITE.svg_board)
        self.assertIn("この順で反映", body)
        self.assertIn("全区分を反映した最終状態で判定", body)
        positions = []
        for name in plan["order"]:
            board = min(board for board, _, _ in plan["boards"][name]["swaps"])
            positions.append(body.index(f'id="nimeiya-cp-swap-{board}"'))
        self.assertEqual(positions, sorted(positions))
        for stage in plan["stages"]:
            self.assertIn(stage["name"], body)
            self.assertIn(cpview._rate(stage["boss"]), body)
            self.assertIn(cpview._rate(stage["mob"]), body)
        sub = SITE.power_plan("nime")
        self.assertNotIn("この順で反映", cpview._boards("nime", STATE["nime"], sub, SITE.svg_board))

    def test_svg_shows_both_steps_when_a_current_node_is_temporarily_removed(self):
        k = "nimeiya"
        st = STATE[k]
        board, pos = next(
            (board, pos)
            for board, cells in st["S0"].items()
            for pos in cells
            if st["B"][board][pos]["type"] != "Start"
        )
        moves = [(board, pos, -1), (board, pos, 1)]
        svg = SITE.svg_board(
            k,
            board,
            st["S0"][board],
            [(2, board, pos)],
            [(board, pos)],
            "一時解除テスト",
            step_order=moves,
        )
        row, col = pos
        cell = svg.split(f'class="redo" data-row="{row}" data-col="{col}"', 1)[1].split("</g>", 1)[0]
        self.assertIn('class="rm-step"', cell)
        self.assertIn('class="ad-step"', cell)
        self.assertIn(">1</text>", cell)
        self.assertIn(">2</text>", cell)
        self.assertIn("1手目に一時解除し2手目に戻す", cell)

        unchanged = SITE.svg_board(k, board, st["S0"][board], title="通常表示")
        self.assertNotIn('class="redo"', unchanged)

    def test_cp_summary_shows_the_real_final_level_and_escapes_text(self):
        skill = dict(name="<技>", cat="Active", d0=7, g=5, b0=1)
        a = SimpleNamespace(raw={"<技>": 10}, shown={"<技>": 18})
        html = cpview._priority({"skills": [skill]}, a)
        self.assertIn("&lt;技&gt; 7→16→18", html)
        self.assertNotIn("<技>", html)

    def test_partial_route_subtracts_only_its_own_losses_after_skill_reallocation(self):
        old, new = (1, 1), (1, 2)
        hp, increase = (2, 1), (2, 2)
        nodes = {
            old: {"type": "Stat", "effectList": [{"desc": "クリティカル抵抗 +5"}]},
            new: {"type": "SkillLevel", "effectList": [{"desc": "主力 +1"}]},
            hp: {"type": "Stat", "effectList": [{"desc": "HP +100"}]},
            increase: {"type": "Stat", "effectList": [{"desc": "攻撃力 +10"}]},
        }
        st = {
            "info": {"profile": {"combatPower": 150000}},
            "skills": [{"name": "主力", "g": 5}],
            "S0": {1: {old, hp}, 2: set(), 3: set(), 4: set()},
            "B": {1: nodes},
        }
        a = SimpleNamespace(raw={"主力": 10}, skill_gain=500, stigma_gain=1000)
        route = {
            "swaps": [(1, old, -1), (1, new, 1), (1, hp, -1), (1, increase, 1)],
            "stops": [(2, 894.75), (4, 1070.1)],
            "stop_power": {2: (0.004, 0.006), 4: (-1.234, 2.345)},
        }
        html = cpview._checkpoints(st, a, route)
        self.assertIn("<b>2手目</b>", html)
        self.assertIn("152,395 CP", html)
        self.assertIn("152,570", html)
        self.assertEqual(html.count("HP -100"), 1)
        self.assertEqual(html.count("クリティカル抵抗 -5"), 2)
        self.assertIn("±0.00%", html)
        self.assertIn("+0.01%", html)
        self.assertIn("-1.23%", html)
        self.assertIn("+2.35%", html)
        self.assertEqual(st["S0"][1], {old, hp})

    def test_missing_arcana_list_does_not_imply_an_unlocked_empty_slot(self):
        st = {"info": {"profile": {"combatPower": 180001}}, "eq": {"equipment": None}}
        self.assertEqual(cpview._arcana(st, SimpleNamespace(shown={})), "")

    def test_measurement_never_describes_an_unknown_delta_as_zero(self):
        st = {"info": {"profile": {"combatPower": 100000}}}
        plan = {
            "main": SimpleNamespace(gain=1200, skill_gain=1200, stigma_gain=0, board_gain=0),
            "kept": SimpleNamespace(gain=100),
            "titles": {"Defense": {"unknown": ["後方"], "options": [(123, "<仮>", "", (), 200, 120)]}},
        }
        html = cpview._measure(st, plan)
        self.assertIn('<option value="">タイトルを「&lt;仮&gt;」', html)
        self.assertIn('<option value="0">スティグマだけ', html)
        self.assertNotIn("<仮>", html)

    def test_equal_cp_stigma_swap_explains_firepower_tiebreak_and_lost_effects(self):
        st = STATE["nimeiya"]
        target = dict(st["stig_cur"])
        target["鋼鉄のバリア"] = 10
        target["氷河強打"] = 20
        a = SimpleNamespace(stigmas=target, stigma_gain=0)
        html = cpview._stigmas(st, a, guarded=True)
        self.assertIn("CPは同点です", html)
        self.assertIn("低い方の火力上昇を優先", html)
        self.assertIn("防御・支援などの自動効果は失う", html)
        self.assertIn("変わる自動効果", html)
        self.assertIn("鋼鉄のバリア", html)
        self.assertNotIn("空き枠を埋める場合", html)

    def test_gust_uses_per_character_gear_and_the_live_specialization(self):
        html = SITE.G.gust_section()
        self.assertIn(SITE.SPEC["CHANTER"]["疾風乱舞"][4], html)
        for k in ("nime", "nimeya"):
            skill = next(s for s in STATE[k]["skills"] if s["name"] == "疾風乱舞")
            self.assertIn(f"素{skill['base0']}＋盤{skill['b0']}＋装備{skill['g']}＝{skill['d0']}", html)
            self.assertIn(f'href="#{k}-cp"', html)

    def test_no_minus_zero_in_firepower_estimate(self):
        html = cpview._impact(SimpleNamespace(boss=-0.004, mob=-0.03))
        self.assertIn("±0.00%", html)
        self.assertIn("-0.03%", html)


if __name__ == "__main__":
    unittest.main()
