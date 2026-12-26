"""装備調律の実測条件をキャラごとに分離できることを検査する。"""

import json
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class TuningConditionTests(unittest.TestCase):
    def test_character_conditions_are_loaded_saved_and_notified_separately(self):
        harness = r"""
class Element {
  constructor(dataset = {}) {
    this.dataset = dataset;
    this.children = [];
    this.listeners = {};
    this.textContent = '';
  }
  append(...children) { this.children.push(...children); }
  add(option) { this.children.push(option); }
  addEventListener(type, listener) { this.listeners[type] = listener; }
  setAttribute(name, value) { this[name] = value; }
}
const main = new Element({conditions: ''});
const nyr = new Element({conditions: 'nyr', conditionName: 'Nyrneia'});
global.document = {
  querySelectorAll: selector => selector === '[data-conditions]' ? [main, nyr] : [],
  createElement: () => new Element(),
  getElementById: () => null
};
global.Option = function(text, value) { return {text, value}; };
const storage = new Map([
  ['aion2guide:v1:nimeiya:conditions', JSON.stringify({precision:'broken', hard:'effective'})],
  ['aion2guide:v1:nyr:conditions', JSON.stringify({precision:'miss', hard:'broken'})]
]);
global.localStorage = {
  getItem: key => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value)
};
const events = [];
global.CustomEvent = class { constructor(type, options) { this.type = type; this.detail = options.detail; } };
global.window = {dispatchEvent: event => events.push(event)};
require(process.argv[1]);

const nyrGroup = nyr.children[0];
const nyrInputs = nyrGroup.children.filter(child => child.children?.[0]?.dataset?.condition)
  .map(label => label.children[0]);
const hard = nyrInputs.find(input => input.dataset.condition === 'hard');
hard.value = 'resisted';
hard.listeners.change();
console.log(JSON.stringify({
  states: window.A2ConditionsByCharacter,
  alias: window.A2Conditions === window.A2ConditionsByCharacter.nimeiya,
  mainLegend: main.children[0].children[0].textContent,
  nyrLegend: nyrGroup.children[0].textContent,
  mainNote: main.children[0].children.at(-1).textContent,
  nyrNote: nyrGroup.children.at(-1).textContent,
  savedNyr: JSON.parse(storage.get('aion2guide:v1:nyr:conditions')),
  event: events.at(-1)
}));
"""
        result = subprocess.run(
            ["node", "-e", harness, str(ROOT / "synergy.js")],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        data = json.loads(result.stdout)

        self.assertTrue(data["alias"])
        self.assertEqual(
            {"precision": "unknown", "hard": "effective"},
            data["states"]["nimeiya"],
        )
        self.assertEqual(
            {"precision": "miss", "hard": "resisted"}, data["states"]["nyr"]
        )
        self.assertEqual(data["states"]["nyr"], data["savedNyr"])
        self.assertEqual("にめいやの対ボス実測（PvE）", data["mainLegend"])
        self.assertEqual("Nyrneiaの対ボス実測（PvE）", data["nyrLegend"])
        self.assertIn("ペット理解度", data["mainNote"])
        self.assertIn("ペット④の対ボス比較", data["nyrNote"])
        self.assertEqual(
            {"type": "a2conditions", "detail": "nyr"}, data["event"]
        )


if __name__ == "__main__":
    unittest.main()
