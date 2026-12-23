"""単一HTMLのナビゲーションと、端末に保存した設定の互換性。"""
from base64 import b64decode
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from planner import SITE, STATE


class GuideUiTest(unittest.TestCase):
    def test_storm_spell_uses_the_new_icon_and_timed_buff_description(self):
        for key in ("nime", "nimeya"):
            for mode in ("boss", "pvp"):
                with self.subTest(character=key, mode=mode):
                    cards = SITE.stig_cards(key, mode)
                    self.assertEqual(5, cards.count('class="sk st sgc"'))
                    if mode == "boss":
                        self.assertIn('data-c="s:滅火:lv"', cards)
                        self.assertIn('data-c="s:集中防御:lv"', cards)
                        self.assertNotIn('data-c="s:暴風の呪文:lv"', cards)
                        continue
                    self.assertIn('ic-ICONCHSKILL026', cards)
                    self.assertIn('治癒増幅が0%', cards)
                    self.assertIn('data-c="s:暴風の呪文:lv"', cards)
                    self.assertNotIn("疾走のマントラ", cards)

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
        with patch.dict(guard["stig_now"], {"集中防御": 0, "滅火": 3}), \
             patch.dict(guard["stig_plan"], {"集中防御": 3, "滅火": 0}):
            items = SITE.pending_items("nime")
            self.assertIn(("スティグマ", "集中防御", "Lv0→3（新しく装着）"), items)
            self.assertIn(("スティグマ", "滅火", "Lv3→0（外す）"), items)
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
