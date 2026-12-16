"""単一HTMLのナビゲーションと、端末に保存した設定の互換性。"""
import unittest
from unittest.mock import patch

from planner import SITE, STATE


class GuideUiTest(unittest.TestCase):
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

    def test_both_update_paths_have_one_set_of_controls(self):
        header = SITE.topbar()
        for control in ["updBtn", "updSet", "updCfg", "updMsg", "updTok", "updDismiss"]:
            self.assertEqual(header.count(f'id="{control}"'), 1)
        self.assertIn('type="password" id="updTok"', header)
        self.assertIn('aria-labelledby="settings-title"', header)


if __name__ == "__main__":
    unittest.main()
