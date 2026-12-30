"""Browser recommendation helper regression tests (no live account)."""
from pathlib import Path
import subprocess
import shutil
import unittest


def extract(source, name):
    start = source.index("function " + name + "(")
    brace = source.index("{", start)
    depth = 0
    for i in range(brace, len(source)):
        depth += (source[i] == "{") - (source[i] == "}")
        if not depth:
            return source[start:i+1]
    raise AssertionError(name)


@unittest.skipUnless(shutil.which("node"), "Node.js required")
class InteractiveGrowthTest(unittest.TestCase):
    def run_js(self, file, fn, assertions):
        script = extract(Path(file).read_text(encoding="utf-8"), fn)
        result = subprocess.run(["node", "-e", "const assert=require('node:assert/strict');\n" + script + "\n" + assertions],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)

    def test_stigma_next_budget_and_full_plan(self):
        self.run_js("growplan.py", "nextStigmaRecommendation", """
const rows=[{n:'A'},{n:'B'}],route=x=>x>=16?{A:5,B:2}:{A:5,B:1};
assert.deepEqual(nextStigmaRecommendation(route,13,rows,route(13)),{more:3,changes:[['B',1,2]]});
assert.equal(nextStigmaRecommendation(route,16,rows,route(16)),null);
""")

    def test_only_one_adjacent_step_and_shared_budget(self):
        self.run_js("planner.py", "firstSuggestedStep", """
const sug=[{i:2,p:[1,2],c:5}], open=new Set([0]);
const nb=i=>i===1?[0,2]:[1],cost=i=>i===1?2:3;
assert.deepEqual(firstSuggestedStep(sug,open,nb,cost,1),{i:1,amount:2,need:1,goal:2,total:5});
assert.equal(firstSuggestedStep(sug,open,nb,cost,2).need,0);
assert.equal(firstSuggestedStep([{i:2,p:[2],c:3}],open,nb,cost,9),null);
assert.equal(firstSuggestedStep(sug,new Set([0,1]),nb,cost,9),null);
assert.equal(firstSuggestedStep([],open,nb,cost,9),null);
""")
