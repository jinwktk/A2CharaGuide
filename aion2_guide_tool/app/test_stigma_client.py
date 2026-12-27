"""調整・育成画面がキャラ別のスティグマ枠数と保存互換性を守る回帰テスト。"""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

import builds
import gdata
import planner
import research_patch as RP
import stigsel


class StigmaClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = planner.build_data()

    def test_editor_receives_each_characters_unlocked_slot_count(self):
        for key, data in self.data["chars"].items():
            with self.subTest(character=key):
                expected = planner.STATE[key]["C"].get(
                    "stig_slots", getattr(builds, "STIGMA_SLOTS", 6)
                )
                self.assertEqual(expected, data["stigSlots"])
                self.assertLessEqual(len(data["equipCur"]), expected)
                self.assertEqual(list(planner.STATE[key]["stig_equip"]), data["equipCur"])
                for mode in ("boss", "pve", "pvp"):
                    self.assertLessEqual(len(data["equipM"][mode]), expected)

    def test_equipment_flag_only_breaks_ties_when_levels_exceed_six_slots(self):
        six = [
            {"name": f"技{i}", "category": "Dp", "skillLevel": i, "equip": int(i != 1)}
            for i in range(1, 7)
        ]
        self.assertEqual([f"技{i}" for i in range(1, 7)], stigsel.equipped_skills(six))

        seven = six + [{"name": "追加", "category": "Dp", "skillLevel": 20, "equip": 1}]
        self.assertEqual(
            ["追加", "技6", "技5", "技4", "技3", "技2"],
            stigsel.equipped_skills(seven),
        )

        equipped_low = [
            {"name": f"装着{i}", "category": "Dp", "skillLevel": 20 - i, "equip": 1}
            for i in range(5)
        ]
        equipped_low.append(
            {"name": "装着Lv1", "category": "Dp", "skillLevel": 1, "equip": 1}
        )
        equipped_low.append(
            {"name": "未装着Lv20", "category": "Dp", "skillLevel": 20, "equip": 0}
        )
        self.assertIn("装着Lv1", stigsel.equipped_skills(equipped_low))
        self.assertNotIn("未装着Lv20", stigsel.equipped_skills(equipped_low))

        for row in seven:
            row.pop("equip")
        self.assertEqual(
            ["追加", "技6", "技5", "技4", "技3", "技2"],
            stigsel.equipped_skills(seven),
        )

    def test_reference_steps_reserve_unlocked_slots_before_leveling(self):
        for key, data in self.data["chars"].items():
            with self.subTest(character=key):
                slots = data["stigSlots"]
                allowed = RP.ACQUIRED[key]
                steps = RP.RB.steps_for(data["cls"], allowed)
                eligible = [
                    name for name in dict.fromkeys(name for name, _ in steps)
                    if name in allowed
                ]
                self.assertEqual(
                    [(name, level) for name, level in steps if name in {
                        row[0] for row in data["refSteps"]
                    }],
                    data["refSteps"],
                )
                for points in range(slots + 1):
                    plan = RP.RB.plan(data["cls"], points, allowed, gdata.STIG_COST, slots)
                    self.assertEqual(min(points, slots, len(eligible)), len(plan))
                    self.assertTrue(set(plan).issubset(set(eligible)))
                    self.assertLessEqual(
                        sum(gdata.STIG_COST[level] for level in plan.values()), points
                    )

    def test_current_reference_plan_matches_the_python_allocator(self):
        for key, data in self.data["chars"].items():
            with self.subTest(character=key):
                expected = RP.RB.plan(
                    data["cls"], data["budget"]["stig"], RP.ACQUIRED[key],
                    gdata.STIG_COST, data["stigSlots"],
                )
                actual = {name: level for name, level in data["stig_plan"].items() if level}
                self.assertEqual(expected, actual)

    def test_javascript_has_no_five_slot_fallback(self):
        source = planner.JS
        for old in (
            "slice(0,5)",
            "const STIG_MAX=5*",
            "v<5)return refRoute",
            "D.stigCost[15]+4?15",
            "Lvの高い5つ",
        ):
            with self.subTest(old=old):
                self.assertNotIn(old, source)
        for current in (
            "slice(0,C.stigSlots)",
            "stigMax=C.stigSlots*D.stigCost[20]",
            "v<C.stigSlots",
        ):
            with self.subTest(current=current):
                self.assertIn(current, source)

    def test_growth_plan_uses_the_shared_slot_aware_functions(self):
        source = Path("growplan.py").read_text(encoding="utf-8")
        self.assertIn("a.stigRoute(a.stigUsed0()+V.st)", source)
        self.assertIn("eq=a.eqOf(stg)", source)
        self.assertNotIn("slice(0,5)", source)

    def test_storage_status_and_negative_remainder_are_explicit(self):
        source = planner.JS
        for text in (
            "以前の保存は保留（公式の現在）",
            "✓ 試算を記憶中",
            "未取得分は一時試算",
            "belowCurrent?'試算予算':'所持'",
            "rest>=0?'余り'+rest+'点':'追加'+(-rest)+'点必要'",
        ):
            with self.subTest(text=text):
                self.assertIn(text, source)

    @staticmethod
    def _js_function(name):
        """planner.JS から実際の関数宣言を抜き、Node回帰テストで実行する。"""
        source = planner.JS
        start = source.index(f"function {name}(")
        brace = source.index("{", start)
        depth = 0
        for index in range(brace, len(source)):
            if source[index] == "{":
                depth += 1
            elif source[index] == "}":
                depth -= 1
                if depth == 0:
                    return source[start:index + 1]
        raise AssertionError(f"JavaScript function is not closed: {name}")

    def _run_node(self, script):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed")
        result = subprocess.run(
            [node, "-"], input=script, text=True, encoding="utf-8",
            capture_output=True, check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr or result.stdout)
        return json.loads(result.stdout)

    def test_javascript_stigma_storage_ignores_legacy_and_stale_baselines(self):
        sig = next(
            line.strip() for line in planner.JS.splitlines()
            if line.strip().startswith("const stigSig=")
        )
        trial = next(
            line.strip() for line in planner.JS.splitlines()
            if line.strip().startswith("const stigTrial=")
        )
        script = f"""
const mem=new Map(),KEY=g=>g;
function store(key,val){{if(val===undefined){{const v=mem.get(key);return v?JSON.parse(v):null}}mem.set(key,JSON.stringify(val));return true}}
function defaults(){{return {{}}}} function gBoards(){{return []}}
const C={{stigSlots:6,budget:{{stig:390}},stig_cur:{{a:20,b:20,c:20,d:20,e:20,f:20,z:0}},
 stigs:['a','b','c','d','e','f'].map(n=>({{n,a:1}})).concat([{{n:'z',a:0}}])}};
const S={{seq:{{}}}};
{sig}
{trial}
{self._js_function('loadGroup')}
{self._js_function('save')}
mem.set('stig',JSON.stringify({{lv:{{a:1,b:1,c:1,d:1,e:1}},budget:343}}));
const legacy=mem.get('stig');loadGroup('stig');
if(S.stigBudget!==390||S.stig.a!==20||S.stigSaved||!S.stigStale||mem.get('stig')!==legacy)throw Error('legacy save was applied or changed');
S.stig={{...C.stig_cur,a:15,z:20}};S.stigBudget=350;save('stig');
const saved=JSON.parse(mem.get('stig'));
if(saved.v!==2||saved.budget!==350||saved.lv.a!==15||Object.hasOwn(saved.lv,'z')||!S.stigSaved||S.stigStale)throw Error('new save is invalid');
S.stig={{}};S.stigBudget=0;loadGroup('stig');
if(S.stig.a!==15||S.stig.z!==0||S.stigBudget!==350||!S.stigSaved||!stigTrial())throw Error('compatible trial was not restored');
C.stigs.at(-1).a=1;loadGroup('stig');
if(S.stigBudget!==390||S.stigSaved||!S.stigStale)throw Error('changed acquisition state did not invalidate save');
C.stigs.at(-1).a=0;
C.stig_cur.a=16;C.budget.stig=391;loadGroup('stig');
if(S.stig.a!==16||S.stigBudget!==391||S.stigSaved||!S.stigStale)throw Error('changed official state did not invalidate save');
console.log(JSON.stringify(saved));
"""
        saved = self._run_node(script)
        self.assertEqual(6, len(saved["lv"]))

    def test_javascript_uses_official_equipment_for_unchanged_levels(self):
        script = f"""
const C={{stigSlots:6,equipCur:['a','b','c','d','e','low'],
 stig_cur:{{a:20,b:20,c:20,d:20,e:20,low:1,high:20}},
 stigs:['a','b','c','d','e','low','high'].map(n=>({{n}}))}};
{self._js_function('sameStigmaLevels')}
{self._js_function('eqOf')}
const same=eqOf({{a:20,b:20,c:20,d:20,e:20,low:1,high:20}});
if(JSON.stringify(same)!==JSON.stringify(C.equipCur))throw Error('official equipment was replaced');
const changed=eqOf({{a:20,b:20,c:20,d:20,e:20,low:2,high:20}});
if(changed.includes('low')||!changed.includes('high'))throw Error('changed allocation was not ranked');
console.log(JSON.stringify({{same,changed}}));
"""
        result = self._run_node(script)
        self.assertEqual(["a", "b", "c", "d", "e", "low"], result["same"])

    def test_javascript_combat_allocator_reserves_slots_and_nyrneia_floor(self):
        costs = json.dumps(self.data["stigCost"], ensure_ascii=False)
        script = f"""
const D={{stigCost:{costs}}},S={{mode:'boss'}},TH=[5,10,15,20];
let k='other';
const names=['破滅のシールド','a','b','c','d','e','f'];
const C={{stigSlots:6,stigs:names.map(n=>({{n,a:1}})),refSteps:[['破滅のシールド',15],['a',20],['b',20],['c',20],['d',20],['e',20]],stig_plan:Object.fromEntries(names.map(n=>[n,0]))}};
const boardStats=()=>({{}}),skillSum=()=>({{}}),nowOf=()=>({{}});
const eqOf=stg=>names.filter(n=>stg[n]>0).slice(0,C.stigSlots);
let calc=(bs,sb,stg)=>({{dps:100+names.reduce((t,n,i)=>t+(stg[n]||0)*(names.length-i),0)}});
{self._js_function('refRoute')}
{self._js_function('stigRoute')}
const low=stigRoute(6),lowEquipped=names.filter(n=>low[n]>0);
if(lowEquipped.length!==6||lowEquipped.some(n=>low[n]!==1))throw Error('six Lv1 reservations were not kept');
k='nyr';const nyr=stigRoute(40),nyrEquipped=names.filter(n=>nyr[n]>0);
const used=names.reduce((t,n)=>t+D.stigCost[nyr[n]||0],0);
if(nyr['破滅のシールド']<15||nyrEquipped.length!==6||used>40)throw Error('Nyrneia floor or budget failed');
// Lv15までは効果が出ない技を貪欲法だけで落とさない。
k='other';
calc=(bs,sb,stg)=>({{dps:100+(stg['破滅のシールド']>=15?100:0)+stg.a}});
for(const mode of ['boss','pve','pvp']){{
 S.mode=mode;
 if(stigRoute(40)['破滅のシールド']!==15||S.mode!==mode)throw Error('weaker than reference in '+mode);
}}
calc=()=>({{dps:100}});
if(JSON.stringify(stigRoute(390))!==JSON.stringify(refRoute(390)))throw Error('defense lost on a tie');
console.log(JSON.stringify({{low,nyr,used}}));
"""
        result = self._run_node(script)
        self.assertEqual(40, result["used"])


if __name__ == "__main__":
    unittest.main()
