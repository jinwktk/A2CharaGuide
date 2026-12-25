"""表示戦闘力優先のポイント配分を、外部データなしで検証する。"""

import unittest

import cpalloc
import gdata
from cpmodel import skill_cp, stigma_cp


def sample_state():
    skills = [
        dict(name="主力", cat="Active", d0=16, g=2, b0=4, base0=10),
        dict(name="補助", cat="Active", d0=7, g=0, b0=0, base0=7),
        dict(name="常時", cat="Passive", d0=12, g=1, b0=2, base0=9),
    ]
    stigma = {"甲": 10, "乙": 10, "丙": 10, "丁": 10, "戊": 10, "己": 10}
    skill_list = [dict(name=row["name"], category=row["cat"], equip=1, acquired=1) for row in skills] + [
        dict(name=name, category="Dp", equip=1, acquired=1) for name in stigma
    ]
    return dict(
        skills=skills,
        sk0=sum(gdata.SKILL_COST[row["base0"]] for row in skills),
        stig_cur=stigma,
        st0=sum(gdata.STIG_COST[level] for level in stigma.values()),
        eq={"skill": {"skillList": skill_list}},
        C={"stig_slots": 6, "stig_plan": stigma.copy()},
    )


class CpAllocationTest(unittest.TestCase):
    def test_fighter_one_more_point_unlocks_all_six_level_tens(self):
        state = sample_state()
        state["C"]["declared"] = {"stig": 89}
        state["stig_cur"]["甲"] = 9
        state["st0"] = 88
        result = cpalloc.stigmas(state)
        self.assertEqual(sum(gdata.STIG_COST[lv] for lv in result.values()), 89)
        self.assertEqual(sum(map(stigma_cp, result.values())), 16900)
        self.assertEqual(cpalloc.stigmas(state, protect=True), state["stig_cur"])
        following = cpalloc.stigmas(state, extra=1)
        self.assertEqual(set(following.values()), {10})
        self.assertEqual(sum(map(stigma_cp, following.values())), 18000)

    def test_confirmed_total_spends_fighter_remainder_only_once(self):
        state = sample_state()
        state["C"]["declared"] = {"stig": 50}
        state["stig_cur"] = dict(zip(state["stig_cur"], (7, 10, 10, 5, 5, 0)))
        state["st0"] = 49
        result = cpalloc.stigmas(state)
        self.assertEqual(sorted(result.values()), [5, 5, 5, 5, 10, 10])
        self.assertEqual(sum(gdata.STIG_COST[n] for n in result.values()), 50)
        self.assertEqual(
            sum(map(stigma_cp, result.values())) - sum(map(stigma_cp, state["stig_cur"].values())), 600
        )
        state.update(stig_cur=result, st0=50)
        self.assertEqual(cpalloc.stigma_budget(state), 50)
        self.assertEqual(cpalloc.stigmas(state), result)
        state["st0"] = 52
        self.assertEqual(cpalloc.stigma_budget(state), 52)

    def test_three_points_left_after_optimal_ranger_levels(self):
        state = sample_state()
        state["C"]["declared"] = {"stig": 237}
        state["stig_cur"] = dict(zip(state["stig_cur"], (15, 20, 10, 10, 20, 11)))
        state["st0"] = 234
        result = cpalloc.stigmas(state)
        self.assertEqual(sorted(result.values()), [11, 15, 15, 15, 15, 20])
        self.assertEqual(sum(gdata.STIG_COST[n] for n in result.values()), 234)
        self.assertEqual(sum(map(stigma_cp, result.values())), 41900)
        self.assertEqual(sum(map(stigma_cp, cpalloc.stigmas(state, extra=1).values())), 42300)

    def test_skill_plan_is_exact_and_within_budget(self):
        state = sample_state()
        plan = cpalloc.skills(state)
        self.assertEqual(set(plan), {"主力", "補助", "常時"})
        self.assertLessEqual(sum(gdata.SKILL_COST[level] for level in plan.values()), state["sk0"])
        actual = sum(
            skill_cp(row["cat"], plan[row["name"]] + row["g"] + row["b0"]) for row in state["skills"]
        )
        brute = max(
            skill_cp("Active", a + 6) + skill_cp("Active", b) + skill_cp("Passive", c + 3)
            for a in range(1, 11)
            for b in range(1, 11)
            for c in range(1, 11)
            if gdata.SKILL_COST[a] + gdata.SKILL_COST[b] + gdata.SKILL_COST[c] <= state["sk0"]
        )
        self.assertEqual(actual, brute)

    def test_skill_protection_keeps_reached_active_and_passive_levels(self):
        state = sample_state()
        plan = cpalloc.skills(state, bonus={"主力": 4, "補助": 0, "常時": 2}, protect=True)
        self.assertGreaterEqual(plan["主力"] + 2 + 4, 16)
        self.assertGreaterEqual(plan["常時"] + 1 + 2, 12)

    def test_stigma_plan_hits_global_maximum_and_is_deterministic(self):
        state = sample_state()
        state["C"]["stig_slots"] = 3
        state["st0"] = 75
        plan = cpalloc.stigmas(state)
        self.assertEqual(plan, cpalloc.stigmas(state))
        self.assertEqual(len(plan), 3)
        self.assertLessEqual(sum(gdata.STIG_COST[level] for level in plan.values()), state["st0"])
        best = max(
            sum(stigma_cp(level) for level in levels)
            for levels in __import__("itertools").product(range(1, 21), repeat=3)
            if sum(gdata.STIG_COST[level] for level in levels) <= state["st0"]
        )
        self.assertEqual(sum(map(stigma_cp, plan.values())), best)

    def test_stigma_protection_keeps_milestones_and_templar_floor(self):
        state = sample_state()
        state["stig_cur"] = {"破滅のシールド": 15, "乙": 5, "丙": 5}
        state["C"]["stig_plan"] = {"破滅のシールド": 15, "乙": 5, "丙": 5}
        state["C"]["stig_slots"] = 3
        state["st0"] = sum(gdata.STIG_COST[x] for x in (15, 5, 5))
        state["eq"]["skill"]["skillList"].append(
            dict(name="破滅のシールド", category="Dp", equip=1, acquired=1)
        )
        plan = cpalloc.stigmas(state, protect=True)
        self.assertGreaterEqual(plan["破滅のシールド"], 15)
        self.assertGreaterEqual(plan["乙"], 5)
        self.assertGreaterEqual(plan["丙"], 5)

    def test_stigma_optimizer_never_loses_cp_against_current_levels(self):
        state = sample_state()
        state["stig_cur"] = {"甲": 20, "乙": 20, "丙": 15, "丁": 5}
        state["st0"] = sum(gdata.STIG_COST[level] for level in state["stig_cur"].values())
        plan = cpalloc.stigmas(state)
        self.assertGreaterEqual(
            sum(map(stigma_cp, plan.values())),
            sum(map(stigma_cp, state["stig_cur"].values())),
        )

    def test_stigma_plan_fills_temporarily_empty_slots(self):
        state = sample_state()
        state["stig_cur"] = {"甲": 20, "乙": 20}
        state["st0"] = sum(gdata.STIG_COST[level] for level in state["stig_cur"].values())
        plan = cpalloc.stigmas(state)
        self.assertEqual(len(plan), 6)
        self.assertTrue(all(level > 0 for level in plan.values()))

    def test_unlocked_sixth_slot_does_not_cost_a_milestone_or_break_the_build(self):
        for level in (5, 15):
            state = sample_state()
            worn = dict.fromkeys("甲乙丙丁戊", level)
            state["stig_cur"] = {**worn, "己": 0}
            state["st0"] = 5 * gdata.STIG_COST[level]
            for protect in (False, True):
                with self.subTest(level=level, protect=protect):
                    self.assertEqual(cpalloc.stigmas(state, protect=protect), worn)
                    self.assertEqual(len(cpalloc.stigmas(state, extra=1, protect=protect)), 6)

    def test_keep_the_current_shield_if_15_cannot_be_funded(self):
        state = sample_state()
        state["eq"]["skill"]["skillList"].append(
            dict(name="破滅のシールド", category="Dp", equip=1, acquired=1)
        )
        state["stig_cur"] = {"破滅のシールド": 10}
        state["st0"] = gdata.STIG_COST[10]
        self.assertEqual(cpalloc.stigmas(state), state["stig_cur"])

    def test_missing_required_shield_cannot_win_a_tie(self):
        state = sample_state()
        state["eq"]["skill"]["skillList"].append(
            dict(name="破滅のシールド", category="Dp", equip=0, acquired=1)
        )
        state["stig_cur"] = dict.fromkeys("甲乙丙丁戊己", 15)
        state["C"]["stig_plan"] = {"破滅のシールド": 15, **state["stig_cur"]}
        state["st0"] = 6 * gdata.STIG_COST[15]
        self.assertGreaterEqual(cpalloc.stigmas(state)["破滅のシールド"], 15)
        self.assertEqual(cpalloc.stigmas(state, protect=True), state["stig_cur"])

    def test_locked_skill_is_not_used_to_redistribute_points(self):
        state = sample_state()
        state["eq"]["skill"]["skillList"][0]["acquired"] = 0
        for protect in (False, True):
            self.assertEqual(cpalloc.skills(state, protect=protect)["主力"], 10)

    def test_duplicate_acquired_rows_do_not_create_a_phantom_slot(self):
        state = sample_state()
        state["C"]["stig_slots"] = 6
        state["eq"]["skill"]["skillList"].append(dict(name="甲", category="Dp", equip=1, acquired=1))
        plan = cpalloc.stigmas(state)
        self.assertEqual(len(plan), 6)
        self.assertEqual(len(plan), len(set(plan)))

    def test_negative_extra_is_rejected(self):
        with self.assertRaises(ValueError):
            cpalloc.skills(sample_state(), extra=-1)
        with self.assertRaises(ValueError):
            cpalloc.stigmas(sample_state(), extra=-1)


if __name__ == "__main__":
    unittest.main()
