"""戦闘力用の入口・差分表・実測と従来の実戦ガイドを分けて保つ。"""

import re
import unittest
from copy import deepcopy
from types import SimpleNamespace

import cpview
from planner import SITE, STATE


class CombatPowerViewTest(unittest.TestCase):
    def test_unworn_stigma_only_refunds_its_points(self):
        st = dict(STATE["nime"], stig_cur={"滅火": 1, "不敗のマントラ": 15}, stig_equip=("不敗のマントラ",))
        html = cpview._stigmas(st, SimpleNamespace(stigmas={"不敗のマントラ": 15}, stigma_gain=-100))
        self.assertIn("滅火<small>ポイントを戻す</small>", html)
        self.assertNotIn("滅火<small>外す</small>", html)

    def test_one_more_point_avoids_lowering_a_current_stigma_milestone(self):
        st = deepcopy(STATE["nimeya"])
        st["st0"] = 178
        st["C"]["declared"]["stig"] = 179
        st["stig_cur"] = {
            "集中防御": 5,
            "不敗のマントラ": 16,
            "暴風の呪文": 10,
            "マルクタンの怒り": 5,
            "疾風の権能": 20,
            "守護の祝福": 15,
        }
        chosen = dict.fromkeys(st["stig_cur"], 15)
        chosen["集中防御"] = 4
        plan = {
            "main": SimpleNamespace(stigmas=chosen, stigma_gain=1600),
            "next_stigma": cpview.cpplan.next_stigma(chosen, 179),
        }
        page = cpview._stigma_plan(st, plan)
        self.assertIn("計180点になったら、集中防御はLv5のまま", page)
        self.assertLess(page.index("+2,200"), page.index("+1,600"))
        self.assertIn("現在の使用 178点 ＋ 未使用 1点", page)
        st["stig_cur"]["集中防御"] = 4
        self.assertNotIn("あと1点待って振り直す場合", cpview._stigma_plan(st, plan))

    def test_allocation_check_separates_current_cp_differences_from_future_options(self):
        key = "nyr"
        st = deepcopy(STATE[key])
        plan = deepcopy(SITE.power_plan(key))
        plan["main"].raw = {skill["name"]: skill["base0"] for skill in st["skills"]}
        plan["main"].stigmas = {name: level for name, level in st["stig_cur"].items() if level}
        for route in plan["boards"].values():
            route["now"] = {board: set(st["S0"][board]) for board in route["now"]}
            route["locked"] = False
        plan["boards"]["アスフェル"]["spent"] = 0
        plan["boards"]["マルクタン"]["locked"] = True

        html = cpview.allocation_check(key, st, plan)
        self.assertIn("今すぐ直す必要がある差はありません", html)
        self.assertIn("現在0点", html)
        self.assertIn("未解放", html)
        self.assertIn("解放後の育成順は漏れ判定に含めません", html)
        self.assertIn("所持不明の候補は漏れ判定外", html)
        for anchor in ("cp-skill", "cp-stigma", "cp-board", "cp-title"):
            self.assertIn(f'href="#{key}-{anchor}"', html)

        first_skill = st["skills"][0]["name"]
        plan["main"].raw[first_skill] -= 1
        board, cells = next(iter(plan["boards"]["通常4盤"]["now"].items()))
        cells.remove(next(iter(cells - {next(iter(st["S0"][board]))})))
        html = cpview.allocation_check(key, st, plan)
        self.assertIn("CP案との差が2項目あります", html)
        self.assertIn("1技差", html)
        self.assertIn("外す1・開ける0", html)

    def test_allocation_check_treats_fighter_waiting_one_point_as_optional(self):
        st = deepcopy(STATE["azeyma"])
        st["st0"] = 88
        st["C"]["declared"]["stig"] = 89
        st["stig_cur"] = dict.fromkeys(("破砕", "激怒", "分身", "全力", "集中ガード"), 10)
        st["stig_cur"]["空破斬"] = 9
        plan = deepcopy(SITE.power_plan("azeyma"))
        plan["main"].raw = {skill["name"]: skill["base0"] for skill in st["skills"]}
        plan["main"].stigmas = cpview.cpalloc.stigmas(st)
        plan["main"].stigma_gain = 100
        for route in plan["boards"].values():
            route["now"] = {board: set(st["S0"][board]) for board in route["now"]}

        html = cpview.allocation_check("azeyma", st, plan)
        self.assertIn("今は維持可（3技差）", html)
        self.assertIn("あと1点待つ案があります", html)
        self.assertIn("今すぐ直す必要がある差はありません", html)

    def test_fighter_can_wait_for_the_last_point_instead_of_resetting(self):
        st = deepcopy(STATE["azeyma"])
        st["st0"] = 88
        st["C"]["declared"]["stig"] = 89
        st["stig_cur"] = dict.fromkeys(("破砕", "激怒", "分身", "全力", "集中ガード"), 10)
        st["stig_cur"]["空破斬"] = 9
        st["C"]["stig_plan"] = st["stig_cur"].copy()
        note = cpview._next_without_reset(st, 89, 100)
        self.assertIn("あと1点待つ", note)
        self.assertIn("空破斬 Lv9→10", note)
        self.assertIn("+1,200", note)
        plan = {
            "main": SimpleNamespace(stigmas=cpview.cpalloc.stigmas(st), stigma_gain=100),
            "stigma_only": SimpleNamespace(boss=2.72, mob=2.32),
        }
        page = cpview._stigma_plan(st, plan)
        self.assertLess(page.index("+1,200"), page.index("今すぐ振り直す場合"))
        self.assertIn("推定 +100 CP", re.sub(r"<[^>]*>", "", page.split("<table", 1)[0]))
        self.assertIn("現在の使用 88点 ＋ 未使用 1点", page)
        st["st0"] = 90
        st["stig_cur"]["空破斬"] = 10
        self.assertEqual(cpview._next_without_reset(st, 90, 0), "")

    def test_stigma_totals_distinguish_free_points_from_the_after_balance(self):
        for key, used, total, levels, left in (
            ("azeyma", 49, 50, (5, 10, 10, 5, 5, 5), 0),
            ("nimeia", 234, 237, (15, 15, 11, 15, 20, 15), 3),
        ):
            with self.subTest(key=key):
                st = deepcopy(STATE[key])
                st["st0"] = used
                st["C"]["declared"]["stig"] = total
                levels_by_name = dict(zip(("甲", "乙", "丙", "丁", "戊", "己"), levels))
                a = SimpleNamespace(stigmas=levels_by_name, stigma_gain=600)
                page = cpview._stigmas(st, a)
                self.assertIn(f"現在の使用 {used}点 ＋ 未使用 {total - used}点", page)
                self.assertIn(f"{total - left} / {total}点", page)
                self.assertIn(f"配分後の残り {left}点", page)
                note = cpview._stigma_plan(
                    st, {"main": a, "next_stigma": cpview.cpplan.next_stigma(a.stigmas, total)}
                )
                if left:
                    self.assertIn("残り3点は温存", note)
                    self.assertIn("あと1点で丙 Lv11→12", note)
                    self.assertIn("あと13点", note)
                    self.assertIn("計250点", note)
                else:
                    self.assertNotIn("温存", note)
                    self.assertIn("計60点", note)

    def test_main_special_board_option_has_separate_maps_and_cumulative_totals(self):
        k = "nimeiya"
        st = STATE[k]
        cp = st["info"]["profile"]["combatPower"]
        plan = SITE.power_plan(k)
        pages = SITE.char_page(k)
        self.assertIn('href="#nimeiya-cp-special"', SITE.home())
        self.assertIn(f"{cpview._signed(cpview._special_total(plan['special_only']))} CP", SITE.home())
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

    def test_sub_special_board_option_distinguishes_cp_fire_losses_and_growth(self):
        st = deepcopy(STATE["nimeiya"])
        st["C"] = dict(st["C"], k="nime", name="にめ")
        routes = deepcopy(SITE.power_plan("nimeiya")["special_only"])
        sample = next(route for board, route in routes.items() if board != 5 and route["swaps"])
        empty_board = 5
        position = next(
            position
            for position, node in st["B"][empty_board].items()
            if node["type"] != "Start"
            and node["grade"] == "Common"
            and position not in st["S0"][empty_board]
        )
        routes[empty_board] = {
            "locked": False,
            "swaps": [],
            "spent": 0,
            "gain": 0,
            "total_gain": sample["total_gain"],
            "boss": 0,
            "mob": 0,
            "total_boss": sample["total_boss"],
            "total_mob": sample["total_mob"],
            "growth": [(empty_board, position, 1)],
            "future_gain": 1.25,
            "remaining": cpview.cpplan.EXTRA_CRYSTALS - 1,
        }
        locked_board = 6
        locked_position = next(
            position
            for position, node in st["B"][locked_board].items()
            if node["type"] != "Start" and node["grade"] == "Common"
        )
        routes[locked_board] = {
            "locked": True,
            "swaps": [],
            "spent": 0,
            "gain": 0,
            "total_gain": sample["total_gain"],
            "boss": 0,
            "mob": 0,
            "total_boss": sample["total_boss"],
            "total_mob": sample["total_mob"],
            "growth": [],
            "future_gain": 0,
            "remaining": cpview.cpplan.EXTRA_CRYSTALS,
            "after_unlock": [(locked_board, locked_position, 1)],
        }
        ordered = {board: routes[board] for board in (5, 7, 6) if board in routes}
        html = cpview._special_only("nime", st, ordered, SITE.svg_board)
        self.assertIn("特別盤だけの戦闘力案", html)
        self.assertIn("上の全体案と同じ特別盤", html)
        self.assertIn("上の合計へ重ねて加算しません", html)
        self.assertIn("この盤だけの火力", html)
        self.assertIn("減る能力", html)
        self.assertIn("現在0点・追加結晶で育成", html)
        self.assertIn("最初に開けるマスから確認", html)
        self.assertIn("未解放・解放後の取得先あり", html)
        self.assertIn("現在の公式CPから差を計算できない", html)
        self.assertIn("最初の取得先だけを参考表示", html)
        self.assertNotIn("PvP回避を残すなら", html)

    def test_method_separates_normal_and_special_sub_board_thresholds(self):
        html = cpview._method()
        self.assertIn("サブの通常4盤は1回20結晶以内で100CP以上", html)
        self.assertIn("サブの特別3盤は100CP未満も採用", html)
        self.assertIn("係数不明効果の既得量を維持", html)
        self.assertIn("同じ不明効果を先に取れる場合だけ位置の交換", html)

    def test_asfel_pvp_keep_shows_stop_and_independent_alternative(self):
        st = STATE["nimeiya"]
        board = 6
        removed = next(
            position
            for position in st["S0"][board]
            if "PvPダメージ耐性" in cpview.bd.eff(st["B"][board][position])
        )
        price = cpview.bd.COST[st["B"][board][removed]["grade"]]
        route = {
            "swaps": [(board, removed, -price)],
            "pvp_keep": {
                "swaps": [(board, removed, -price), (board, removed, price)],
                "gain": 18.4,
            },
        }
        html = cpview._pvp_keep(st, board, route, 313_765, 100.4)
        self.assertIn("PvPダメージ耐性・増幅を残す場合", html)
        self.assertIn("313,865 CP", html)
        self.assertIn("主案とは併用しません", html)
        self.assertIn("アリエル・マルクタンの変更後", html)
        self.assertIn("PvPダメージ耐性を残す代替2手", html)
        self.assertIn("+18", html)
        self.assertIn("313,884 CP", html)
        self.assertIn(f"{removed[0]}行{removed[1]}列", html)
        self.assertIn("残り", html)

        no_alternative = dict(route)
        no_alternative.pop("pvp_keep")
        stopped = cpview._pvp_keep(st, board, no_alternative, 313_765, 100.4)
        self.assertIn("増幅・耐性を残すなら、アスフェルは現在のまま", stopped)
        self.assertNotIn("主案とは併用しません", stopped)

    def test_actual_sub_pvp_alternatives_are_rendered_without_entering_main_totals(self):
        found = 0
        for k in STATE:
            if k == "nimeiya":
                continue
            plan = SITE.power_plan(k)
            route = plan["special_only"][6]
            alternative = route.get("pvp_keep")
            if not alternative:
                continue
            found += 1
            page = SITE.char_page(k)
            self.assertIn(f"PvPダメージ耐性を残す代替{len(alternative['swaps'])}手", page)
            self.assertIn("主案とは併用しません", page)
            self.assertIn("アリエル・マルクタンの変更後", page)
            self.assertIn(cpview._signed(alternative["gain"]), page)
            alert = page.index("アスフェル主案で")
            self.assertLess(alert, page.index(f'id="{k}-cp-special-6"'))
            self.assertIn("PvPも重視する場合は、下の代替案で減る能力も確認", page[alert:])
            self.assertEqual(page.count(f'id="{k}-cp-special-6"'), 1)
        self.assertEqual(found, 4)

    def test_home_links_every_available_special_plan_without_overwriting(self):
        home = SITE.home()
        expected = []
        for k in STATE:
            if SITE.power_plan(k).get("special_only"):
                expected.append(k)
                self.assertEqual(home.count(f'href="#{k}-cp-special"'), 1)
        special_links = home.split('class="cp-special-links"', 1)[1].split("</div>", 1)[0]
        self.assertEqual(special_links.count('class="cp-link" href="#'), len(expected))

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
                if plan.get("special_only"):
                    self.assertEqual(page.count(f'id="{k}-cp-special"'), 1)
                    for board, route in plan["special_only"].items():
                        expected_maps = int(bool(route.get("swaps")))
                        self.assertEqual(page.count(f'id="{k}-cp-special-{board}"'), expected_maps)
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
        # 公式で振り替え済みでも、同点の交換前後を同じ条件で再現する。
        base = STATE["nimeiya"]
        st = {**base, "stig_cur": {**base["stig_cur"], "鋼鉄のバリア": 20, "氷河強打": 10}}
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
