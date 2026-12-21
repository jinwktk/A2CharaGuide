"""ファイターの火力モデルで、公開値と未計測範囲の境界を固定する。"""

import copy
import json
import unittest
from pathlib import Path

import fx
import gdata


ROOT = Path(__file__).resolve().parent
FORMULA = json.loads((ROOT / "formula.json").read_text(encoding="utf-8"))


def built():
    return fx.build(gdata)["FIGHTER"]


def evaluate_chain(critical):
    model = copy.deepcopy(built())
    model["rot"]["boss"] = ["連環拳"]
    return fx.evaluate(
        model,
        {"wMin": 1000, "wMax": 1000, "baseAtk": 0, "crit": critical, "speed": 0, "cdr": 0},
        {}, {}, {"連環拳": 10}, {}, [], "boss", FORMULA["params"],
        {"def": 0, "res": 0, "critRes": 0}, 0, detail=True,
    )


class FighterModelTest(unittest.TestCase):
    def test_class_and_combo_data_are_loaded(self):
        self.assertEqual(fx.CLS["19"], "FIGHTER")
        model = built()
        self.assertEqual(len(model["act"]["連撃"]["ch"]), 2)
        self.assertEqual(len(model["act"]["飛脚"]["ch"]), 0)
        self.assertEqual(model["act"]["飛脚"]["c"][0], 225)
        self.assertEqual(model["act"]["爆裂拳"]["tc"], 2)
        self.assertEqual(model["act"]["昇天打"]["tc"], 2)
        self.assertEqual(model["pas"]["正面突破"]["crit"][0], 100)
        self.assertEqual(model["pas"]["暴走増幅"]["atkPct"][0], 1.5)

    def test_all_thirteen_stigmas_have_a_model_boundary(self):
        expected = {
            "激怒", "空破斬", "震脚", "破砕", "血流遮断", "分身", "集中ガード",
            "阻止不可", "全力", "強襲打撃", "拳気放出", "エリア召喚", "瞬歩",
        }
        self.assertEqual(set(built()["stig"]), expected)

    def test_normal_state_chain_fist_requires_a_critical_activation(self):
        self.assertEqual(built()["act"]["連環拳"]["availability"], "crit")
        no_critical = evaluate_chain(0)
        with_critical = evaluate_chain(500)
        self.assertEqual(no_critical["dps"], 0)
        self.assertGreater(with_critical["dps"], 0)

    def test_unmeasured_rage_and_fighting_spirit_are_explicitly_excluded(self):
        limits = " ".join(built()["limits"])
        self.assertIn("暴走", limits)
        self.assertIn("闘気", limits)
        self.assertIn("未算入", limits)


if __name__ == "__main__":
    unittest.main()
