"""Azeymaの育成途中と、装着枠・盤が増えた後の回帰テスト。"""

import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlparse

import builds
import gdata
import planner as guide
import refbuild
import synergy


class FighterGuideTests(unittest.TestCase):
    def test_identity_and_skill_coverage(self):
        state = guide.STATE["azeyma"]
        char, profile = state["C"], state["info"]["profile"]
        self.assertEqual(("Azeyma", "ファイター", 1505),
                         (profile["characterName"], profile["className"], profile["serverId"]))
        self.assertEqual("FIGHTER", char["cls"])
        self.assertEqual("CLERIC", guide.STATE["azema"]["C"]["cls"])
        self.assertEqual(profile["characterId"], unquote(urlparse(char["url"]).path.split("/")[-1]))
        self.assertIn("nd-FIGHTER", guide.SITE.SYMS)
        items = state["eq"]["skill"]["skillList"]
        self.assertEqual(set(builds.FIGHTER_LEVELS), {s["name"] for s in items if s["category"] != "Dp"})
        self.assertEqual(set(gdata.STIG["FIGHTER"]), {s["name"] for s in items if s["category"] == "Dp"})
        for skill in items:
            self.assertIn(("FIGHTER", skill["name"]), guide.SITE.ICON)

    def test_level_one_placeholders_do_not_become_current_skills(self):
        skills = [{"name": "爆裂拳", "category": "Active", "skillLevel": 1}]
        locked, slots = builds.fighter_progress(6, skills)
        self.assertEqual(0, slots)
        self.assertEqual(12, locked["爆裂拳"])
        self.assertNotIn("連環拳", locked)
        self.assertNotIn("戦線維持", locked)
        skills[0]["skillLevel"] = 2
        self.assertNotIn("爆裂拳", builds.fighter_progress(6, skills)[0])
        char = guide.STATE["azeyma"]["C"]
        active = {s["name"] for s in guide.STATE["azeyma"]["skills"]}
        self.assertEqual(set(builds.FIGHTER_LEVELS) - set(char["locked"]), active)
        self.assertEqual(active, set(guide.build_data()["chars"]["azeyma"]["skRaw"]))
        for mode in ("boss", "pvp"):
            cards = guide.SITE.skill_cards("azeyma", mode) + guide.SITE.passive_cards("azeyma", mode)
            for name in char["locked"]:
                self.assertNotIn(f'aria-label="{name}"', cards)
            for pool in ("pas", "proc"):
                self.assertTrue(set(guide.RP.FX["FIGHTER"][pool]).isdisjoint(char["locked"]))

    def test_unlocks_and_point_budgets_constrain_both_presets(self):
        all_names = list(gdata.STIG["FIGHTER"])
        for level, slots in ((1, 0), (11, 0), (21, 0), (22, 1), (27, 2), (32, 3), (37, 4), (39, 4), (40, 5), (44, 5), (45, 6), (46, 6)):
            locked, actual = builds.fighter_progress(level, [])
            self.assertEqual(slots, actual)
            for learned in ([], ["瞬歩", "全力"], all_names):
                for points in (0, 1, 12, 49, 375, 390, 450):
                    with self.subTest(level=level, learned=len(learned), points=points):
                        stg = refbuild.plan("FIGHTER", points, learned, gdata.STIG_COST, slots)
                        self.assertEqual(min(points, len(learned), slots), len(stg))
                        self.assertLessEqual(sum(gdata.STIG_COST[v] for v in stg.values()), points)
                        char = dict(locked=locked, stig_slots=slots, equip={"boss": list(stg)}, notes={"boss": ""})
                        for mode in ("boss", "pvp"):
                            preset = guide.RP.fighter_preset(char, mode, learned)
                            bar = guide.RP._slots(preset["L"], preset["m"], preset["R"])
                            placed = [n for slot in bar for n in slot[2]]
                            self.assertEqual(12, len(bar))
                            self.assertLessEqual(len(preset["m"]), 4)
                            self.assertTrue(all(len(slot[2]) <= 6 for slot in bar))
                            self.assertTrue(set(placed).isdisjoint(locked))
                            allowed = set(learned) & set(placed)
                            self.assertEqual(allowed, set(preset["equip"]))
                            expected = min(slots, len(learned)) if mode == "pvp" else len(stg)
                            self.assertEqual(expected, len(allowed))
        used = [{"category": "Dp", "name": n, "skillLevel": 1} for n in all_names[:2]]
        self.assertEqual(2, builds.fighter_progress(22, used)[1])

    def test_current_swaps_dont_cross_into_a_locked_board(self):
        opt = guide.RP.BO
        boards, cur = guide.RP._model_inputs("azeyma")
        for b, nodes in boards.items():
            for point, node in nodes.items():
                node["open"] = int(b == 1 and point in ((7, 8), (9, 8)))
        with patch.object(opt, "best_add", wraps=opt.best_add) as find:
            now, future, _ = opt.optimize(
                "azeyma", "FIGHTER", boards, extra=3, X=guide.RP.FX["FIGHTER"],
                stg={}, equip=[], stig_cur=cur, open_boards=[1, 7],
            )
        self.assertEqual((1,), find.call_args_list[0].kwargs["boards"])
        if now:
            self.assertTrue(all(b == 1 for _, b, _ in now["added"]))
        self.assertLessEqual(future["addcost"], 3)
        self.assertEqual("", synergy.marchutan_hint({"C": {"k": "azeyma", "open_boards": [1]}}, None))

    def test_owned_but_unallocated_is_distinct_from_unowned(self):
        state = guide.STATE["azeyma"]
        char = dict(state["C"], stig_slots=1, open_boards=[], equip={"boss": [], "pvp": ["激怒"]})
        skills = [{"name": "激怒", "category": "Dp", "acquired": 1}]
        copy = dict(state, C=char, eq=dict(state["eq"], skill={"skillList": skills}))
        selection = {"stg": {}, "opt": {"stg": {}}, "budget": 0, "used": 0}
        html = synergy.panel(copy, guide.RP._opt("azeyma")[2], selection, guide.SITE.picks)
        self.assertIn("取得済みのスティグマは未配分", html)
        self.assertNotIn("マルクタン盤 ›", html)
        self.assertNotIn("スティグマは未取得", html)

    def test_leveling_target_is_shared_with_the_browser(self):
        data = guide.build_data()["chars"]["azeyma"]
        model = guide.RP._opt("azeyma")[2]
        self.assertEqual(model.enemy, data["enemy"])
        for mode in ("boss", "pve"):
            self.assertEqual(model.enemy[mode]["critRes"], data["critRes0"])
            if model.X.get("leveling"):
                self.assertEqual(0, model.enemy[mode]["def"])
                self.assertEqual(0, model.enemy[mode]["res"])
        self.assertEqual(8000, guide.RP.BO.F["enemy"]["boss"]["def"])
