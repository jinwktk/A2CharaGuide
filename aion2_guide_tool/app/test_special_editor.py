"""特殊ディーヴァニオン3盤の調整データとJS接続の回帰テスト。"""

import subprocess
import unittest
import json
from unittest.mock import patch

import planner


class SpecialPlanEncodingTest(unittest.TestCase):
    def setUp(self):
        self.nodes = [
            [1, 1, "", 0, 2, ""],
            [1, 2, "N", 1, 0, "攻撃力 +1"],
            [2, 1, "N", 1, 0, "防御力 +1"],
            [2, 2, "R", 2, 0, "HP +100"],
        ]
        self.raw = {
            "current": {(1, 1), (1, 2)},
            "now": {(1, 1), (2, 1)},
            "steps": [(5, (1, 2), -1, 1), (5, (2, 1), 1, 0)],
            "future": [(2, 2)],
            "popularity": {(1, 2): 7, (2, 1): 5, (2, 2): 3},
            "unlocked": True,
            "used": 1,
            "extra": 2,
            "status": "ready",
        }

    def test_valid_plan_preserves_future_order_and_public_shape(self):
        plan = planner._special_plan(self.raw, 5, self.nodes, [0, 1])
        self.assertEqual(
            {
                "now": [0, 2],
                "future": [3],
                "popularity": {1: 7, 2: 5, 3: 3},
                "extra": 2,
                "steps": 2,
                "unlocked": True,
                "status": "ready",
            },
            plan,
        )

    def test_hold_has_no_fixed_plan_or_popularity_advice(self):
        plan = planner._special_plan(dict(self.raw, status="hold", popularity=None), 5, self.nodes, [0, 1])
        self.assertEqual([0, 1], plan["now"])
        self.assertEqual(([], 0, 0, {}), (plan["future"], plan["extra"], plan["steps"], plan["popularity"]))

    def test_invalid_plan_falls_back_without_partial_data(self):
        bad = dict(self.raw, extra=3)
        self.assertIsNone(planner._special_plan(bad, 5, self.nodes, [0, 1]))
        bad = dict(self.raw, current={(1, 1), (2, 1)})
        self.assertIsNone(planner._special_plan(bad, 5, self.nodes, [0, 1]))
        bad = dict(self.raw, future=[(9, 9)])
        self.assertIsNone(planner._special_plan(bad, 5, self.nodes, [0, 1]))
        bad = dict(self.raw)
        bad.pop("popularity")
        self.assertIsNone(planner._special_plan(bad, 5, self.nodes, [0, 1]))
        bad = dict(self.raw, popularity={(1, 2): 7})
        self.assertIsNone(planner._special_plan(bad, 5, self.nodes, [0, 1]))
        self.assertIsNone(planner._special_plan(None, 5, self.nodes, [0, 1]))

    def test_optional_goal_and_high_sample_are_published(self):
        raw = dict(
            self.raw,
            stops=[(1, 2, (2, 2)), (2, 4, (1, 2))],
            sample={"asia": {"high": 232}},
        )
        plan = planner._special_plan(raw, 5, self.nodes, [0, 1])
        self.assertEqual([2, 3], plan["goal"])
        self.assertEqual(232, plan["high"])

        plan = planner._special_plan(dict(self.raw, stops="bad", sample={}), 5, self.nodes, [0, 1])
        self.assertNotIn("goal", plan)
        self.assertNotIn("high", plan)

    def test_build_data_publishes_a_valid_special_plan(self):
        base = planner._orig_build()
        key = next(iter(base["chars"]))
        char = base["chars"][key]
        board = 5
        nodes = base["boards"][char["cls"]][board]
        current = char["plans"]["cur"][board]
        coords = {(nodes[i][0], nodes[i][1]) for i in current}
        used = sum(0 if nodes[i][4] == 2 else nodes[i][3] for i in current)
        raw = {
            "current": coords,
            "now": set(coords),
            "steps": [],
            "future": [],
            "popularity": {
                (node[0], node[1]): 0 for node in nodes if node[4] != 2
            },
            "unlocked": board in planner.STATE[key]["C"].get("open_boards", range(1, 8)),
            "used": used,
            "extra": 0,
            "status": "keep",
        }
        with patch.dict(planner.STATE[key], {"special": {board: raw}}):
            encoded = planner.build_data()["chars"][key]["special"]
        self.assertEqual(sorted(current), encoded[board]["now"])
        self.assertEqual("keep", encoded[board]["status"])
        self.assertNotIn("current", encoded[board])
        self.assertNotIn("used", encoded[board])
        self.assertEqual(len(nodes) - 1, len(encoded[board]["popularity"]))


class SpecialEditorJavascriptTest(unittest.TestCase):
    def test_javascript_is_valid_and_keeps_special_groups_independent(self):
        result = subprocess.run(
            ["node", "-e", "new Function(require('fs').readFileSync(0,'utf8'))"],
            input=planner.JS,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual("", result.stderr)
        self.assertEqual(0, result.returncode)
        for group in ("ariel", "asfel", "marchutan"):
            self.assertIn("'aion2guide:v1:'+k+':'+g", planner.JS)
            self.assertIn(group, planner.JS)
        self.assertIn("const specialPlan=bl=>", planner.JS)
        self.assertIn("specialSteps(special,bl[0])", planner.JS)
        self.assertIn("plan.popularity", planner.JS)
        self.assertIn("specialNext(special,b,O)", planner.JS)
        self.assertIn("while(true){const next=specialChoices", planner.JS)
        self.assertIn("special.future.forEach(i=>o.add(i))", planner.JS)
        self.assertIn("PvP用途", planner.JS)
        self.assertIn("hashBoard", planner.JS)

    def test_manual_special_allocation_does_not_rewrite_owned_budget(self):
        self.assertNotIn("S.budget[g]=group?used(g)", planner.JS)
        self.assertNotIn("S.budget[g]=k==='g'?used(g)", planner.JS)
        self.assertNotIn("if(need>S.budget[g])S.budget[g]=need", planner.JS)
        self.assertIn("u+step[2]>S.budget[grpOf(b)]", planner.JS)
        self.assertIn("plusDisabled?'disabled':''", planner.JS)

    def test_special_plus_preserves_manual_nodes_and_uses_plan_prefix(self):
        helper = planner.JS[
            planner.JS.index("const specialPlan=bl=>"):
            planner.JS.index("// 兼用の通常4盤")
        ]
        step = planner.JS[
            planner.JS.index("function stepUsed(bl,d)"):
            planner.JS.index("// ---------- 点数に合わせたおすすめ配分")
        ]
        setter = planner.JS[
            planner.JS.index("function setUsed(bl,v)"):
            planner.JS.index("function stepUsed(bl,d)")
        ]
        plan = {
            "now": [0],
            "future": [1],
            "popularity": {"1": 1, "2": 5, "3": 10},
            "extra": 1,
            "steps": 0,
        }
        script = f"""
const BD={{5:[[1,1,'',0,2],[1,2,'',1,0],[2,1,'',186,0],[2,2,'',2,0]]}};
const C={{special:{{5:{json.dumps(plan)}}}}};
const nbs=(b,i)=>BD[b].map((n,j)=>Math.abs(n[0]-BD[b][i][0])+Math.abs(n[1]-BD[b][i][1])===1?j:null).filter(j=>j!==null);
const cost=(b,i)=>BD[b][i][4]===2?0:BD[b][i][3];
const grpOf=b=>'ariel';
const S={{open:{{5:new Set([0,2])}},budget:{{ariel:205}}}};
{helper}
{setter}
{step}
const before=[...S.open[5]],used=stepUsed([5],1);
if(used<=186||!S.open[5].has(2)||S.open[5].size!==3)throw new Error('manual plus regressed: '+used+' '+[...S.open[5]]);
S.open[5]=new Set([0]);
if(stepUsed([5],1)!==1||!S.open[5].has(1))throw new Error('future prefix was skipped');
S.open[5]=new Set([0,1]);
if(stepUsed([5],1)!==3||!S.open[5].has(3))throw new Error('popularity continuation was not used');
const line=Array.from({{length:59}},(_,i)=>[1,i+1,'',i?4:0,i?0:2]);
BD[5]=line;const popularity={{}};for(let i=1;i<line.length;i++)popularity[i]=line.length-i;
C.special[5]={{now:[0],future:[1],popularity,extra:4,steps:0}};S.open[5]=new Set([0]);S.budget.ariel=232;
if(setUsed([5],232)!==232||S.open[5].size!==59)throw new Error('could not grow to 232');
if(setUsed([5],0)!==0||S.open[5].size!==1)throw new Error('could not return to zero');
"""
        result = subprocess.run(
            ["node", "-e", script],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual("", result.stderr)
        self.assertEqual(0, result.returncode)

    def test_later_suggestion_uses_the_displayed_order_and_total_cost(self):
        handlers = planner.JS[planner.JS.index("function clickNode(b,i,orderedPath)"):
                              planner.JS.index("// ---------- 描画 ----------")]
        script = """
const S={open:{6:new Set([0])}, budget:{asfel:41}}, BD={6:Array.from({length:4},()=>['','',0,0,0])};
const specialPlan=()=>({}),grpOf=()=>'asfel',used=()=>36,cost=(b,i)=>[0,1,4,1][i];
function specialNext(_,b,open){const i=open.size;return i>3?null:[b,[i],cost(b,i),true]}
function pathTo(){throw new Error('a different path was used')}
let undo=0,saves=0;function pushUndo(){undo++}function save(){saves++}
""" + handlers + """
let row=suggestions(6)[2];
if(row.ok||row.c!==6||row.p.join()!=='1,2,3')throw new Error('incorrect price');
clickNode(6,row.i,row.p);
if(undo||saves||S.open[6].size!==1)throw new Error('saved while short');
S.budget.asfel=42;
row=suggestions(6)[2];clickNode(6,row.i,row.p);
if(!row.ok||undo!==1||saves!==1||[...S.open[6]].join()!=='0,1,2,3')throw new Error('wrong order');
"""
        subprocess.run(["node", "-e", script], check=True, capture_output=True)
        self.assertIn("clickNode(S.b,i,ordered)", planner.JS)
        self.assertIn("所持を", planner.JS)

    def test_special_future_and_trial_are_distinguished(self):
        self.assertIn("if(a==='bd-fut')special.future.forEach", planner.JS)
        self.assertIn("planned:step[3]", planner.JS)
        self.assertIn("同職上位プレイヤーの採用人数", planner.JS)
        self.assertIn("trial:!!special&&guided", planner.JS)
        self.assertIn("const specialSeq=new Map()", planner.JS)
        self.assertIn("specialSeq.set(plan,steps)", planner.JS)

    def test_budget_below_current_does_not_claim_a_swap(self):
        rec_open = planner.JS[
            planner.JS.index("function recOpen(bl,v)"):
            planner.JS.index("function refRoute(points)")
        ]
        script = f"""
const C={{plans:{{cur:{{5:[0,1]}}}},study:{{steps:99}}}};
const plan={{now:[0,2],future:[3],extra:4,steps:7}};
const specialPlan=()=>plan,useStudy=()=>false,curUsed=()=>180,cost=()=>1;
const route=()=>({{down:[[5,1]],up:[]}}),specialSteps=()=>[],studySteps=()=>[];
{rec_open}
const result=recOpen([5],179);
if(result.swap!==0||result.u!==179||result.O[5].has(1))throw new Error(JSON.stringify(result));
"""
        result = subprocess.run(
            ["node", "-e", script],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual("", result.stderr)
        self.assertEqual(0, result.returncode)

    def test_tab_anchor_and_save_failure_regressions(self):
        self.assertNotIn('id="${k}-${gg}"', planner.JS)
        self.assertNotIn('class="btab" id=', planner.JS)
        self.assertNotRegex(planner.JS, r'<button[^>]*id="[^\"]+"[^>]*data-a="tab"')
        self.assertIn("""href="#${k}-${special?g:'board'}" """.strip(), planner.JS)
        self.assertIn("savedView=store(KEY('view'))", planner.JS)
        self.assertIn("store(KEY('view'),{b:S.b})", planner.JS)
        self.assertIn("return ok", planner.JS)
        self.assertIn("if(save(g)){S.msg=", planner.JS)

    def test_switching_to_a_special_board_cancels_pending_refresh(self):
        kick = planner.JS[planner.JS.index("function kick()"):planner.JS.index("window.addEventListener('hashchange'")]
        script = """
const S={b:1,seq:{}},root={offsetParent:true};
const specialPlan=([b])=>b>=5,grpOf=b=>0,gBoards=g=>[1,2,3,4];
let later,redraws=0;
const setTimeout=fn=>later=fn,route=()=>{redraws++},document={activeElement:null};
""" + kick + """
kick();S.b=5;later();
if(redraws!==0||S.pre)throw new Error('stale refresh');
later=null;kick();if(later)throw new Error('special board refresh scheduled');
"""
        subprocess.run(["node", "-e", script], check=True, capture_output=True)
        self.assertIn("if(!specialPlan(bl)&&!S.seq[key])", planner.JS)

    def test_normal_board_plan_path_remains_separate(self):
        self.assertIn("g==='normal'", planner.JS)
        self.assertIn("C.plans[a==='bd-now'?'now':'fut']", planner.JS)
        self.assertIn("C.plans.cur[b]", planner.JS)


if __name__ == "__main__":
    unittest.main()
