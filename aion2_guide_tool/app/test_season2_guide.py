"""シーズン2の推奨・画面と計算エンジンの整合性。"""

import json
import shutil
import subprocess
import unittest
from unittest.mock import patch

import planner as guide
import synergy


class SeasonGuideTest(unittest.TestCase):
    def test_current_and_future_specializations(self):
        for job, name, levels in (
            ("TEMPLAR", "審判", {17: [3, 5], 20: [3, 5, 4]}),
            ("SORCERER", "冬の束縛", {15: [4, 3], 18: [4, 5], 20: [4, 5, 3]}),
            ("CHANTER", "岩撃砕", {14: [4, 3], 18: [4, 5], 20: [4, 5, 3]}),
            ("CLERIC", "断罪", {15: [4, 2], 16: [4, 5]}),
            ("CLERIC", "霹靂", {15: [4, 3], 16: [5, 4]}),
            ("RANGER", "狂風の矢", {15: [4, 1], 16: [5, 4], 20: [5, 4, 1]}),
            ("RANGER", "標的の矢", {15: [3, 4], 16: [3, 4], 20: [3, 4, 5]}),
        ):
            for level, expected in levels.items():
                for mode in ("boss", "pve"):
                    with self.subTest(job=job, level=level, mode=mode):
                        prefs = guide.RP.FX[job]["pref"][mode][name]
                        self.assertEqual(expected, guide.SITE.picks(prefs, level))
                        self.assertEqual(expected, guide.RP.FXM.picks(prefs, level))

    def test_sorcerer_manual_defense_chooses_resistance_when_unlocked(self):
        # 防御技は攻撃モデルに入れず、カードの選択肢を直接確認する。
        for pref in guide.gdata.P["SORCERER"]["衝撃解除"][:2]:
            for lv, expected in ((15, [3, 4]), (18, [3, 5]), (20, [3, 5, 4])):
                self.assertEqual(guide.SITE.picks(pref, lv), expected)

    def test_reuse_only_the_original_board_while_trying_stigmas(self):
        state = guide.STATE["nyr"]
        model = guide.RP._opt("nyr")[2]
        board = {i: set(nodes) for i, nodes in state["S0"].items()}
        changed = {i: nodes.copy() for i, nodes in board.items()}
        changed[next(i for i in changed if changed[i])].pop()
        expected = model.ev(changed)
        with patch.object(model, "bstats", wraps=model.bstats) as collect:
            baseline = model.ev(board)
            model.ev(board, mode="pve", stg=model.stig_cur)
            collect.assert_not_called()
            for i, nodes in changed.items():
                board[i].clear()
                board[i].update(nodes)
            self.assertEqual(expected, model.ev(board))
            collect.assert_called_once_with(board)
            self.assertEqual(baseline, model.ev(state["S0"]))

    def test_slots_match_calculated_attacks(self):
        for key, state in guide.STATE.items():
            char = state["C"]
            model = guide.RP.FX[char["cls"]]
            for mode in ("boss", "pvp"):
                with self.subTest(character=key, mode=mode):
                    slots = char["lay"][mode]["slots"]
                    placed = {skill for slot in slots for skill in slot[2]}
                    self.assertEqual(12, len(slots))
                    self.assertTrue(all(len(slot[2]) <= 6 for slot in slots))
                    # 氷結・グロッキー・ガード・回避などに依存する技は通常時の指数から除く。
                    attacks = placed.intersection(model["act"]) - {"氷結爆発", "台風連打", "回転脚", "鉄山靠"}
                    self.assertEqual(attacks, set(model["rot"][mode]))

    def test_marchutan_compares_equal_cost_paths_without_touching_normal_boards(self):
        for key in ("nime", "nimeya"):
            model = guide.RP._opt(key)[2]
            board = guide.STATE[key]["S1"]
            before = {i: set(nodes) for i, nodes in board.items()}
            _, number, path, cost, gain = guide.RP.BO.best_add(model, model.B, board, 6, boards=(7,))
            self.assertEqual(7, number)
            self.assertEqual(5, cost)
            self.assertEqual([(9, 8), (9, 7), (9, 6), (8, 6)], path)
            self.assertGreater(gain, 0)
            self.assertEqual(before, board)

    def test_guidance_and_checklist(self):
        for key, state in guide.STATE.items():
            selection = guide.RP.SEL[key]
            char = state["C"]
            panel = synergy.panel(state, guide.RP._opt(key)[2], selection, guide.SITE.picks)
            self.assertIn(synergy.PATCH_URL, panel)
            self.assertLessEqual(selection["used"], selection["budget"])
            self.assertEqual(set(selection["stg"]), set(char["equip"]["boss"]))
            if char["cls"] == "CHANTER":
                self.assertIn("滅火でまとめる", panel)
                self.assertIn("ペナルティなし", panel)
                self.assertNotIn("自身の治癒増幅が0%", panel)
        self.assertIn('data-c="a:断罪:4" data-target="s2"', guide.SITE.skill_cards("azema", "boss"))
        self.assertIn('data-c="a:冬の束縛:lv" data-target="s2-', guide.SITE.skill_cards("nimeiya", "boss"))
        self.assertNotIn("断罪のクリティカル時リセット", guide.RP.RESEARCH_HTML)
        self.assertNotIn("懲罰と霹靂は最大チャージ", guide.RP.RESEARCH_HTML)

    @unittest.skipUnless(shutil.which("node"), "ブラウザ用計算との突合にはNode.jsが必要")
    def test_javascript_matches_python(self):
        # ガイド本体の関数を、そのまま同じ入力で実行。テスト用の関数を公開ページに足さない。
        data = guide.build_data()
        cases, expected = [], []
        for key, char in data["chars"].items():
            model = guide.RP._opt(key)[2]
            for actual in (True, False):
                board = guide.STATE[key]["S0" if actual else "S1"]
                levels = char["stig_cur" if actual else "stig_plan"]
                equip = char["equipCur"] if actual else [name for name, level in levels.items() if level]
                stats = model.bstats(board)
                skills = guide.RP.BO.skill_bonus(model.B, board)
                formula = data["formula"]
                for mode in ("boss", "pve", "pvp"):
                    cases.append([key, stats, skills, levels, mode])
                    expected.append(guide.RP.FXM.evaluate(
                        model.X, char["base"], stats, skills, model.skbase, levels, equip,
                        mode, formula["params"], formula["enemy"][mode], formula["defaults"]["seal"],
                    ))
        js = guide.JS
        helpers = js[js.index("  function picks("):js.index("  const calcOf=")]
        runner = """
        const [D,cases]=JSON.parse(require('fs').readFileSync(0,'utf8'));
        const F=D.formula,TH4=[5,10,15,20];
        const results=cases.map(([key,stats,skills,levels,mode])=>{
            const C=D.chars[key],X=D.fx[C.cls],inp={...C.base,enemy:F.enemy,seal:F.defaults.seal};
        """ + helpers + """
            return calc1(stats,skills,levels,eqOf(levels),inp,mode).dps
        });
        console.log(JSON.stringify(results))
        """
        result = subprocess.run(
            ["node", "-e", runner], input=json.dumps([data, cases]), capture_output=True,
            encoding="utf-8", timeout=20, check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr[:600])
        for case, py, browser in zip(cases, expected, json.loads(result.stdout), strict=True):
            with self.subTest(character=case[0], mode=case[-1]):
                self.assertAlmostEqual(py, browser, places=7)
