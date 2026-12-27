"""単一HTMLのナビゲーションと、端末に保存した設定の互換性。"""
from base64 import b64decode
import re
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from planner import SITE, STATE


class GuideUiTest(unittest.TestCase):
    def test_allocated_stigma_without_equipment_flag_is_only_a_manual_check(self):
        rows = [
            dict(name="空破斬", category="Dp", acquired=1, skillLevel=9, equip=0),
            dict(name="空欄", category="Dp", acquired=1, skillLevel=0, equip=0),
            dict(name="未取得", category="Dp", acquired=0, skillLevel=1, equip=0),
            dict(name="装着値なし", category="Dp", acquired=1, skillLevel=1),
            dict(name="他の技", category="Active", acquired=1, skillLevel=9, equip=0),
        ]
        st = {"eq": {"skill": {"skillList": rows}},
              "C": {"lay": {"boss": {"slots": [("右4", "手動", ["空破斬"], "", "")]}}}}
        self.assertEqual(SITE.flagged_stigmas(st), {"空破斬": 9})
        html = SITE.slot_notice("azeyma", st)
        self.assertIn("空破斬 Lv9", html)
        self.assertIn("右4", html)
        self.assertIn("登録済みなら変更は不要", html)
        self.assertIn('href="#azeyma-boss-hotbar"', html)
        rows[0]["name"] = "<img>"
        self.assertNotIn("<img>", SITE.slot_notice("azeyma", st))
        rows[0]["equip"] = 1
        self.assertEqual(SITE.slot_notice("azeyma", st), "")
        self.assertEqual(SITE.flagged_stigmas({}), {})
        self.assertEqual(SITE.flagged_stigmas({"eq": {"skill": {"skillList": [
            {**rows[0], "equip": 0, "skillLevel": "不明"}
        ]}}}), {})

    def test_held_board_does_not_count_as_a_missed_respec(self):
        with patch.object(SITE, "pending_items", return_value=[("通常盤", "要確認", "旧案を保留")]), \
             patch.object(SITE, "flagged_stigmas", return_value={}):
            badge = SITE.pending_badge("nimeiya")
            self.assertIn("PvE保留", badge)
            self.assertNotIn("PvE差", badge)
            self.assertIn('href="#nimeiya-board">盤面を見る', SITE.pending_list("nimeiya"))

    def test_live_checks_keep_the_cp_and_pve_targets_separate_from_the_archive(self):
        home = SITE.pending_home()
        self.assertEqual(home.count('id="respec-20261225"'), 1)
        self.assertNotIn("未反映", home)
        for k in STATE:
            with self.subTest(character=k):
                panel = SITE.pending_char(k)
                self.assertLess(panel.index("戦闘力優先（CP）"), panel.index("実戦用（PvE）"))
                self.assertIn("PvE案に合わせて戻す必要はありません", panel)
                self.assertIn('href="#respec-20261225"', panel)
                self.assertNotIn("まだゲームに反映していない", panel)
                for target in ["cp-skill", "cp-stigma", "cp-board", "cp-title", "boss-changes"]:
                    self.assertIn(f'href="#{k}-{target}"', panel)
                    self.assertIn(f'href="#{k}-{target}"', home)

    def test_fire_rotation_follows_equipped_levels_even_if_the_plan_is_different(self):
        skills = {s["name"]: s for s in STATE["nimeiya"]["skills"]}
        for lv, stage, spec in [(11, "before", "③"), (15, "before", "③④"),
                                (16, "after", "④⑤"), (19, "after", "④⑤"), (20, "after", "③④⑤")]:
            with self.subTest(level=lv), patch.dict(skills["炎の矢"], d0=lv, d1=20 if lv < 16 else 15):
                html = SITE.preset("nimeiya", "boss", "PvE")
                self.assertEqual(1, html.count('id="nimeiya-boss-rotation"'))
                self.assertEqual(1, html.count('aria-current="step"'))
                self.assertIn(f'data-phase="{stage}" aria-current="step"', html)
                self.assertLess(html.index(f'data-phase="{stage}"'), html.rindex('data-phase='))
                self.assertIn(f"炎の矢 Lv{lv} {spec}", html)
                self.assertIn("Lv15以下", html)
                self.assertIn("Lv16以上", html)
                self.assertIn("炎の矢 → 炸裂 → 烈火", html)
                self.assertIn("火の印", html)
                self.assertNotIn("元素強化の直後", html)

    def test_fire_explosion_and_checkboxes_have_their_own_breakpoints(self):
        skills = {s["name"]: s for s in STATE["nimeiya"]["skills"]}
        for arrow, explosion, a, b in [(15, 16, "34", "35"), (16, 15, "45", "34"), (20, 20, "345", "345")]:
            with self.subTest(arrow=arrow, explosion=explosion), \
                    patch.dict(skills["炎の矢"], d0=arrow, d1=arrow), \
                    patch.dict(skills["炎爆発"], d0=explosion, d1=explosion):
                html = SITE.preset("nimeiya", "boss", "PvE")
                for name, numbers in (("炎の矢", a), ("炎爆発", b)):
                    self.assertEqual(numbers, "".join(re.findall(f'data-c="a:{name}:([1-5])"', html)))
                    if "5" in numbers:
                        self.assertIn(f'data-c="a:{name}:lv" data-target="', html)
                self.assertEqual(explosion >= 16, "命中ごとに集中の祈願の残り時間を3秒短縮" in html)
        for key, mode in [("nimeiya", "pvp"), ("nime", "boss")]:
            other = SITE.preset(key, mode, mode)
            self.assertNotIn("boss-rotation", other)
            self.assertNotIn("data-phase=", other)

    def test_sorting_display_numbers_preserves_existing_saved_checks(self):
        skills = {s["name"]: s for s in STATE["nimeiya"]["skills"]}
        with patch.dict(skills["炎の槍"], d1=20), patch.dict(skills["冬の束縛"], d1=15):
            cards = SITE.skill_cards("nimeiya", "boss")
        self.assertIn('data-c="a:炎の槍:lv" data-target="s2-20-452"', cards)
        self.assertIn('data-c="a:冬の束縛:lv" data-target="s2-15-43"', cards)
        self.assertEqual(["2", "4", "5"], re.findall('data-c="a:炎の槍:([1-5])"', cards))

    def test_missing_current_level_does_not_highlight_a_planned_level(self):
        for rows in ([], [{"name": "炎の矢", "d1": 16}, {"name": "炎爆発", "d0": None}]):
            html = SITE.sorcerer.rotation(rows, SITE.picks, SITE.ico)
            self.assertNotIn('aria-current="step"', html)
            self.assertIn("表示Lvを確認", html)
            self.assertNotIn('LvNone', html)

    def test_two_button_macro_depends_on_available_skills(self):
        skills = STATE["nimeiya"]["skills"]
        for selected in ([], ["鋼鉄のバリア"], ["火の障壁"]):
            html = SITE.sorcerer.rotation(skills, SITE.picks, SITE.ico, selected)
            self.assertNotIn("3 → 6 → 9", html)
        html = SITE.sorcerer.rotation(skills, SITE.picks, SITE.ico, ["火の障壁", "鋼鉄のバリア"])
        self.assertIn("3 → 6 → 9、各10ms", html)
        self.assertIn("冬の束縛・極寒の風・炎爆発", html)
        self.assertIn("同じ木人だけを60秒", html)

    def test_fire_pair_calls_out_missing_cooldown_specializations(self):
        skills = STATE["nimeiya"]["skills"]
        prayer = next(s for s in skills if s["name"] == "集中の祈願")
        with patch.dict(prayer, d0=15, d1=20):
            html = SITE.sorcerer.rotation(skills, SITE.picks, SITE.ico)
        self.assertIn("再使用が間に合う時だけ", html)
        self.assertNotIn("さらに10秒縮めます", html)

    def test_storm_spell_uses_the_new_icon_and_timed_buff_description(self):
        for key in ("nime", "nimeya"):
            for mode in ("boss", "pvp"):
                with self.subTest(character=key, mode=mode):
                    cards = SITE.stig_cards(key, mode)
                    self.assertEqual(6, cards.count('class="sk st sgc"'))
                    self.assertNotIn('その間は自分の治癒増幅が0%', cards)
                    for name in STATE[key]["C"]["equip"][mode]:
                        self.assertIn(f'data-c="s:{name}:lv"', cards)
                    if 'data-c="s:暴風の呪文:lv"' in cards:
                        self.assertIn('ic-ICONCHSKILL026', cards)
                        self.assertIn('治癒増幅が0%になる効果は2026年12月23日の変更で削除', cards)
                    self.assertNotIn("疾走のマントラ", cards)

    def test_stigma_table_shows_six_slots_and_all_four_specializations(self):
        self.assertEqual([1, 2, 3, 4], SITE.G.stig_picks([1, 2, 3, 4, 5], 20))
        self.assertEqual([1, 2, 3], SITE.G.stig_picks([5, 3, 2, 1, 4], 15))
        self.assertEqual([1], SITE.G.stig_picks(None, 5))
        for key, state in STATE.items():
            for mode in ("boss", "mob", "pvp"):
                with self.subTest(character=key, mode=mode):
                    slots = state["C"]["stig_slots"]
                    equipped = len(state["C"]["equip"][mode])
                    self.assertEqual(6, slots)
                    self.assertEqual(slots, equipped)
                    table = SITE.G.stig_table(key, mode)
                    page = SITE.preset(key, mode, mode)
                    self.assertIn(f"装着スティグマ（{equipped}/{slots}枠）", table)
                    self.assertIn(f"スティグマ（{equipped}/{slots}枠）", page)
                    self.assertIn("最大4つ", table)
                    self.assertEqual(4 * equipped, len(re.findall(r'<li class="(?:on|off)">', SITE.stig_cards(key, mode))))

    def test_stigma_cards_explain_an_unacquired_skill_and_an_empty_sixth_slot(self):
        state = STATE["nime"]
        equipped = state["C"]["equip"]["boss"]
        row = next(s for s in state["eq"]["skill"]["skillList"] if s["name"] == equipped[0])
        with patch.dict(row, acquired=0):
            self.assertIn("未取得", SITE.stig_cards("nime", "boss"))
        with patch.dict(state["C"]["equip"], boss=equipped[:5]):
            cards = SITE.stig_cards("nime", "boss")
            self.assertIn("現在は5/6枠", cards)
            self.assertIn("残り1枠", cards)

    def test_ice_chain_stays_in_pve_while_optional_ice_combo_leaves_the_checklist(self):
        pve = SITE.skill_cards("nimeiya", "boss")
        pvp = SITE.skill_cards("nimeiya", "pvp")
        self.assertIn('<b>氷鎖</b>', pve)
        self.assertIn('data-c="a:氷鎖:lv"', pve)
        for name in ("氷結", "氷結爆発"):
            self.assertIn(f'<b>{name}</b>', pve)
            self.assertNotIn(f'data-c="a:{name}:', pve)
        for name in ("氷鎖", "氷結", "氷結爆発"):
            self.assertIn(f'data-c="a:{name}:lv"', pvp)
        self.assertIn('data-c="a:地獄の火炎:lv"', pve)

    def test_personal_preferences_do_not_silence_real_changes(self):
        guard = STATE["nime"]["C"]
        # 取得結果から推奨を作る際、外れる技の推奨値は明示的に0になる。
        with patch.dict(guard, stig_equip_now=["滅火"]), \
             patch.dict(guard["stig_now"], {"集中防御": 0, "滅火": 3}), \
             patch.dict(guard["stig_plan"], {"集中防御": 3, "滅火": 0}):
            items = SITE.pending_items("nime")
            self.assertIn(("スティグマ", "集中防御", "Lv0→3（新しく装着）"), items)
            self.assertIn(("スティグマ", "滅火", "Lv3→0（外す）"), items)
            with patch.dict(guard, stig_equip_now=[]):
                self.assertIn(("スティグマ", "滅火", "Lv3→0（ポイントを戻す）"), SITE.pending_items("nime"))
        swap = {"added": [(1, 1, (1, 1))], "removed": [(2, (3, 3))]}
        with patch.dict(STATE["nimeiya"], {"pnow": swap}):
            self.assertIn(("通常盤", "付け替え", "1マス開ける／1マス外す"), SITE.pending_items("nimeiya"))

    def test_board_note_and_editor_use_the_opened_special_boards(self):
        data = SITE.ED.build_data()["chars"]
        for key, state in STATE.items():
            with self.subTest(character=key):
                page = SITE.G.board_section(key)
                for board, group in [(5, "ariel"), (6, "asfel")]:
                    used = SITE.G.spent(state["S0"], state["B"], (board,))
                    self.assertEqual(used, data[key]["budget"][group])
                    self.assertIn(f"{used}点", page)
                for board, slug in [(5, "ariel"), (6, "asfel"), (7, "marchutan")]:
                    plan = state["special"][board]
                    self.assertIn(f'id="{key}-{slug}"', page)
                    self.assertIn(f'href="#{key}-{slug}"', page)
                    self.assertEqual(plan["used"], data[key]["budget"][slug])
                    self.assertEqual(plan["unlocked"], board in data[key]["openBoards"])
                    self.assertEqual(plan["extra"], data[key]["special"][board]["extra"])

    def test_home_lists_each_character_and_each_class_once(self):
        home = SITE.home()
        self.assertEqual(home.count('href="#diff"'), 1)
        self.assertEqual(home.count('id="diff"'), 1)
        self.assertLess(home.index('id="diff"'), home.index('id="cp-overview"'))
        self.assertEqual(home.count('class="open-build"'), len(STATE))
        self.assertEqual(home.count('class="main-label"'), 1)
        self.assertIn('href="#nimeiya"', home.split('class="card-action"', 1)[0])
        for key, state in STATE.items():
            with self.subTest(character=key):
                self.assertEqual(home.count(f'class="open-build" href="#{key}"'), 1)
                self.assertEqual(home.count(f'href="#changes-{key}"'), 1)
                self.assertEqual(home.count(f'id="changes-{key}"'), 1)
                job = state["C"]["cls"]
                self.assertEqual(home.count(f'<option value="{job}">'), 1)

    def test_short_changes_only_show_payable_remaining_candidates(self):
        from types import SimpleNamespace

        impact = SimpleNamespace(gain=800, boss=0.12, mob=0.08)
        steps = [("素Lv", "火炎乱射", "10→8", 8), ("素Lv", "<極寒の風>", "8→10", -8)]

        def current_plan(key, *_):
            return (impact, steps) if key == "nimeiya" else None

        with patch.object(SITE.shortplan, "evaluate", side_effect=current_plan):
            html = SITE.short_changes()
        self.assertEqual(html.count('class="diff-row"'), 1)
        self.assertIn('id="diff-nimeiya"', html)
        self.assertIn("CP +800", html)
        self.assertIn("ボス +0.12%", html)
        self.assertIn("雑魚 +0.08%", html)
        self.assertLess(html.index("8点戻る"), html.index("8点使う"))
        self.assertIn("&lt;極寒の風&gt;", html)
        self.assertNotIn("<極寒の風>", html)
        with patch.object(SITE.shortplan, "evaluate", return_value=None):
            empty = SITE.short_changes()
        self.assertNotIn('class="diff-row"', empty)
        self.assertIn("実行できる変更はありません", empty)

    def test_copy_buttons_use_the_exact_character_and_short_server_names(self):
        expected = {
            "nyr": "Nyrneia[ユステ]",
            "nime": "にめ[ユステ]",
            "azema": "あーぜま[ユステ]",
            "nimeya": "にめーや[ユステ]",
            "nimeiya": "にめいや[ユステ]",
            "nimeia": "にめいあ[ユステ]",
            "azeyma": "Azeyma[ユステ]",
        }
        self.assertEqual(set(expected), set(STATE))
        for key, copy_name in expected.items():
            with self.subTest(character=key):
                button = f'type="button" class="copy-name" data-copy-name="{copy_name}"'
                self.assertEqual(SITE.card(key).count(button), 1)
                self.assertEqual(SITE.char_page(key).count(button), 1)

    def test_card_copy_button_is_outside_the_character_link(self):
        for key in STATE:
            with self.subTest(character=key):
                before_footer = SITE.card(key).split('<div class="card-foot">', 1)[0]
                self.assertEqual(before_footer.count('<a '), 1)
                self.assertIn('class="copy-name"', before_footer)
                self.assertLess(before_footer.index('</a>'), before_footer.index('class="copy-name"'))

    def test_missing_or_invalid_profile_level_is_optional(self):
        profile = STATE["nime"]["info"]["profile"]
        with patch.dict(profile):
            profile.pop("characterLevel", None)
            self.assertNotIn("Lv.", SITE.card("nime"))
            for value in [None, False, 0, -1, "4.5", "<img src=x>"]:
                with self.subTest(value=value):
                    profile["characterLevel"] = value
                    card = SITE.card("nime")
                    self.assertNotIn("Lv.", card)
                    self.assertNotIn("<img", card)
            for value in [42, "42"]:
                profile["characterLevel"] = value
                self.assertIn("Lv.42", SITE.card("nime"))

    def test_character_name_is_escaped_in_text_and_labels(self):
        with patch.dict(STATE["nime"]["C"], name='"><i>'):
            for fragment in [SITE.card("nime"), SITE.topbar(), SITE.pending_home()]:
                self.assertIn("&quot;&gt;&lt;i&gt;", fragment)
                self.assertNotIn('"><i>', fragment)
            for fragment in [SITE.card("nime"), SITE.char_page("nime")]:
                self.assertIn('data-copy-name="&quot;&gt;&lt;i&gt;[ユステ]"', fragment)
                self.assertNotIn('data-copy-name=""><i>[ユステ]"', fragment)

    def test_character_navigation_and_saved_checks(self):
        for key in STATE:
            with self.subTest(character=key):
                page = SITE.char_page(key)
                for target in ["combo", "grow", "pending", "board", "boss", "pvp", "edit"]:
                    self.assertIn(f'href="#{key}-{target}"', page)
                    self.assertEqual(page.count(f'id="{key}-{target}"'), 1)
                for tab in ["boss", "pvp"]:
                    self.assertIn(f'data-key="aion2guide:v1:{key}:chk:{tab}"', page)
                    for step in ["changes", "skills", "hotbar"]:
                        self.assertIn(f'href="#{key}-{tab}-{step}"', page)
                        self.assertEqual(page.count(f'id="{key}-{tab}-{step}"'), 1)

    def test_art_is_embedded_once_for_offline_use(self):
        styles = SITE.art_css(STATE)
        self.assertEqual(styles.count("data:image/webp;base64,"), 1)
        self.assertEqual(styles.count("data:image/jpeg;base64,"), len(STATE))
        self.assertNotIn("https:", styles)
        for key in STATE:
            self.assertIn(f'[data-portrait="{key}"]', styles)

    def test_tab_icon_is_a_standalone_embedded_logo(self):
        prefix, data = SITE.FAVICON.split(',', 1)
        self.assertEqual(prefix, 'data:image/svg+xml;base64')
        svg = ElementTree.fromstring(b64decode(data, validate=True))
        self.assertEqual(svg.tag, '{http://www.w3.org/2000/svg}svg')
        self.assertEqual(svg.attrib['viewBox'], '0 0 54 44')
        self.assertNotEqual(svg.attrib['fill'], 'currentColor')

    def test_offline_check_allows_only_the_embedded_icon(self):
        link = SITE.FAVICON_LINK
        self.assertTrue(SITE.offline_assets(link))
        self.assertFalse(SITE.offline_assets(''))
        for other in [link, '<link rel="icon" href="/favicon.ico">',
                      '<img src="photo.png">', '<SCRIPT SRC = "app.js"></SCRIPT>']:
            with self.subTest(tag=other[:25]):
                self.assertFalse(SITE.offline_assets(link + other))

    def test_both_update_paths_have_one_set_of_controls(self):
        header = SITE.topbar()
        for control in ["updBtn", "updSet", "updCfg", "updMsg", "updTok", "updDismiss"]:
            self.assertEqual(header.count(f'id="{control}"'), 1)
        self.assertIn('type="password" id="updTok"', header)
        self.assertIn('aria-labelledby="settings-title"', header)


if __name__ == "__main__":
    unittest.main()
