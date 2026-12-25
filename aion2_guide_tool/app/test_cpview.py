"""戦闘力用の入口・差分表・実測と従来の実戦ガイドを分けて保つ。"""

import re
import unittest
from types import SimpleNamespace

import cpview
from planner import SITE, STATE


class CombatPowerViewTest(unittest.TestCase):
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
                for i, (b, (r, c), cost) in enumerate(p["swaps"], 1):
                    svg = section.split(f'id="{k}-cp-swap-{first}-map-{b}"', 1)[1].split("</svg>", 1)[0]
                    action = "rm" if cost < 0 else "ad"
                    cell = svg.split(f'class="{action}" data-row="{r}" data-col="{c}"', 1)[1].split(
                        "</g>", 1
                    )[0]
                    self.assertIn(f">{i}</text>", cell)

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
        }
        html = cpview._checkpoints(st, a, route)
        self.assertIn("<b>2手目</b>", html)
        self.assertIn("152,395 CP", html)
        self.assertIn("152,570", html)
        self.assertEqual(html.count("HP -100"), 1)
        self.assertEqual(html.count("クリティカル抵抗 -5"), 2)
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
