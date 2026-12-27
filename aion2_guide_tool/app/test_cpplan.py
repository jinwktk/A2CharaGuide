"""戦闘力案を公式スナップショットと小さなタイトルfixtureで統合検証する。"""

from __future__ import annotations

import unittest
from copy import deepcopy
from functools import lru_cache

import cpmodel
import cpplan
import cpview
import gen
import research_patch as rp
import stigsel
from gdata import SKILL_COST, STIG_COST


@lru_cache(maxsize=1)
def plans():
    """全テストで共通の読み取り専用スナップショットを使う。"""
    return tuple((key, state, cpplan.build(state, rp._opt(key)[2])) for key, state in gen.STATE.items())


def applied_boards(state, result, stop_group=None, stop_at=None):
    """公式盤を始点に、採用された交換を指定の停止点まで再生する。"""
    boards = {board: set(positions) for board, positions in state["S0"].items()}
    order = result["order"]
    prior = order[: order.index(stop_group)] if stop_group in order else []
    for group, board_plan in result["boards"].items():
        moves = board_plan["swaps"]
        if group == stop_group:
            moves = moves[:stop_at]
        elif stop_group is not None and group not in prior:
            moves = ()
        for board, position, delta in moves:
            if delta < 0:
                boards[board].remove(position)
            else:
                boards[board].add(position)
    return boards


def unconstrained_allocation(state, model):
    """火力ガード導入前と同じ、CPだけを目的にした配分を独立に組み立てる。"""
    raw, normal = cpplan.skill_and_board(state)
    board_plans = {"通常4盤": normal}
    for name, group in cpplan.GROUPS.items():
        if group != cpplan.cpboard.NORMAL_BOARDS:
            board = group[0]
            board_plans[name] = (
                cpplan.cpboard.plan(state, raw, group, cpplan.EXTRA_CRYSTALS)
                if state["C"]["k"] == "nimeiya"
                else cpplan.cpboard.sub_plan(state, raw, board, cpplan.EXTRA_CRYSTALS)
            )
    boards = {board: set(positions) for board, positions in state["S0"].items()}
    for board_plan in board_plans.values():
        boards.update(board_plan["now"])
    stigmas = cpplan.arrange_stigmas(state, model, boards, raw, cpplan.cpalloc.stigmas(state))
    return cpplan.allocation(state, model, raw, stigmas, boards)


class CpPlanIntegrationTest(unittest.TestCase):
    def test_ranger_repair_is_a_payable_stop_before_other_cp_swaps(self):
        state = deepcopy(gen.STATE["nimeia"])
        # 再取得後も同じ1点差を再現し、盤面タブとCPの最初の2手を比べる。
        source, target = (11, 12), (8, 4)
        state["S0"][2].add(source)
        state["S0"][2].discard(target)
        state["S1"] = deepcopy(state["S0"])
        state["S1"][2].remove(source)
        state["S1"][2].add(target)
        state["pnow"] = {"steps": [(2, source, 1, 1), (2, target, -1, 0)]}
        original = deepcopy(state["S0"])
        raw = cpplan.cpalloc.skills(state)
        plan = cpplan._normal_plan(state, raw, 20)
        self.assertEqual(plan["swaps"][:2], [(2, source, -1), (2, target, 1)])
        self.assertEqual(plan["stops"][0], (2, plan["one_point"]))
        self.assertGreater(plan["one_point"], 0)
        self.assertEqual(original, state["S0"])
        self.assertNotIn(source, plan["now"][2])
        self.assertIn(target, plan["now"][2])
        self.assertIn((7, 4), plan["now"][2])
        self.assertEqual(plan["stops"][-1], (len(plan["swaps"]), plan["gain"]))
        state["S0"] = state["S1"]
        state["pnow"] = None
        self.assertNotIn("one_point", cpplan._normal_plan(state, raw, 20))

    def test_only_main_sorcerer_needs_the_firepower_guard(self):
        guarded = {key for key, _state, result in plans() if result["guarded"]}
        self.assertEqual(guarded, {"nimeiya"})

    def test_main_sorcerer_plan_never_reduces_either_firepower_index(self):
        result = dict((key, value) for key, _state, value in plans())["nimeiya"]
        self.assertGreaterEqual(result["main"].boss, 0)
        self.assertGreaterEqual(result["main"].mob, 0)
        final = result["stages"][-1]
        self.assertEqual(final["gain"], result["main"].gain)
        self.assertAlmostEqual(final["boss"], result["main"].boss)
        self.assertAlmostEqual(final["mob"], result["main"].mob)

    def test_main_route_preserves_its_budget_and_connection_at_every_step(self):
        _, state, result = next(row for row in plans() if row[0] == "nimeiya")
        for name, plan in result["boards"].items():
            current = {b: set(state["S0"][b]) for b in plan["now"]}
            balance = 0
            for b, pos, delta in plan["swaps"]:
                self.assertIn(b, cpplan.GROUPS[name])
                node = state["B"][b][pos]
                self.assertEqual(abs(delta), cpplan.bd.COST[node["grade"]])
                balance -= delta
                self.assertGreaterEqual(balance, 0)
                if delta < 0:
                    self.assertFalse(cpplan.cpboard._unknown_node(state, b, pos))
                    current[b].remove(pos)
                else:
                    self.assertNotIn(pos, current[b])
                    current[b].add(pos)
                self.assertTrue(cpplan.bd.connected(state["B"][b], current[b]))
            self.assertEqual(balance, 0)
            self.assertEqual(current, plan["now"])

    def test_selected_main_display_matches_recalculation(self):
        for key, state, result in plans():
            model = rp._opt(key)[2]
            recalculated = cpplan.allocation(
                state,
                model,
                result["main"].raw,
                result["main"].stigmas,
                applied_boards(state, result),
            )
            with self.subTest(character=key):
                self.assertEqual(result["main"].shown, recalculated.shown)
                self.assertAlmostEqual(result["main"].boss, recalculated.boss)
                self.assertAlmostEqual(result["main"].mob, recalculated.mob)

    def test_safe_unconstrained_plan_is_not_replaced_by_lower_cp_plan(self):
        key, state, result = next(row for row in plans() if row[0] == "nimeiya")
        old = unconstrained_allocation(state, rp._opt(key)[2])
        self.assertGreaterEqual(result["main"].gain, old.gain if min(old.boss, old.mob) >= 0 else 0)
        rejected = result["unconstrained"]
        if rejected:
            self.assertGreater(rejected.gain, result["main"].gain)
            self.assertLess(min(rejected.boss, rejected.mob), 0)

    def test_subcharacters_keep_the_unconstrained_cp_allocation(self):
        for key, state, result in plans():
            if key == "nimeiya":
                continue
            expected = unconstrained_allocation(state, rp._opt(key)[2])
            actual = result["main"]
            with self.subTest(character=key):
                self.assertEqual(actual.raw, expected.raw)
                self.assertEqual(actual.stigmas, expected.stigmas)
                self.assertEqual(actual.shown, expected.shown)
                self.assertEqual(actual.gain, expected.gain)

    def test_stop_power_matches_each_replayed_exchange_prefix(self):
        for key, state, result in plans():
            model = rp._opt(key)[2]
            main = result["main"]
            for group, board_plan in result["boards"].items():
                if not board_plan["swaps"]:
                    continue
                expected_stops = {count for count, _gain in board_plan["stops"]}
                with self.subTest(character=key, group=group, contract="keys"):
                    self.assertEqual(set(board_plan["stop_power"]), expected_stops)
                for count, reported in board_plan["stop_power"].items():
                    recalculated = cpplan.allocation(
                        state,
                        model,
                        main.raw,
                        main.stigmas,
                        applied_boards(state, result, group, count),
                    )
                    with self.subTest(character=key, group=group, stop=count):
                        self.assertAlmostEqual(reported[0], recalculated.boss)
                        self.assertAlmostEqual(reported[1], recalculated.mob)
                        stage_gain = dict(board_plan["stops"])[count] + board_plan["prior_gain"]
                        self.assertEqual(round(stage_gain), round(recalculated.board_gain))

    def test_build_does_not_mutate_shared_combat_model(self):
        for key, state in gen.STATE.items():
            model = rp._opt(key)[2]
            before = deepcopy(
                {name: value for name, value in vars(model).items() if not name.startswith("_")}
            )
            cpplan.build(state, model)
            with self.subTest(character=key):
                after = {name: value for name, value in vars(model).items() if not name.startswith("_")}
                self.assertEqual(after, before)

    def test_all_allocations_stay_within_confirmed_points(self):
        for key, state, result in plans():
            for label in ("main", "kept"):
                with self.subTest(character=key, allocation=label):
                    allocation = result[label]
                    skill_used = sum(SKILL_COST[level] for level in allocation.raw.values())
                    stigma_used = sum(STIG_COST[level] for level in allocation.stigmas.values())
                    self.assertLessEqual(skill_used, state["sk0"])
                    self.assertLessEqual(stigma_used, max(state["st0"], state["C"]["declared"]["stig"]))

    def test_all_allocations_use_only_learned_skills_and_valid_levels(self):
        for key, state, result in plans():
            learned = {row["name"] for row in state["eq"]["skill"]["skillList"] if row.get("acquired")}
            for label in ("main", "kept"):
                allocation = result[label]
                with self.subTest(character=key, allocation=label):
                    self.assertTrue(set(allocation.stigmas).issubset(learned))
                    self.assertTrue(all(1 <= level <= 10 for level in allocation.raw.values()))
                    self.assertTrue(all(1 <= level <= 20 for level in allocation.stigmas.values()))

    def test_templar_plan_keeps_required_destruction_shield_level(self):
        for key, _state, result in plans():
            for label in ("main", "kept"):
                allocation = result[label]
                if "破滅のシールド" in allocation.stigmas:
                    with self.subTest(character=key, allocation=label):
                        self.assertGreaterEqual(allocation.stigmas["破滅のシールド"], 15)

    def test_total_gain_equals_the_three_reported_categories(self):
        for key, _state, result in plans():
            for label in ("main", "kept"):
                allocation = result[label]
                with self.subTest(character=key, allocation=label):
                    expected = allocation.skill_gain + allocation.stigma_gain + round(allocation.board_gain)
                    self.assertEqual(allocation.gain, expected)

    def test_board_skill_levels_are_counted_once(self):
        for key, state, result in plans():
            main = result["main"]
            boards = dict(state["S0"])
            for board_plan in result["boards"].values():
                boards.update(board_plan["now"])
            independent = {skill["name"]: main.raw[skill["name"]] + skill["g"] for skill in state["skills"]}
            for board in (1, 2, 3, 4):
                for position in boards[board]:
                    node = state["B"][board][position]
                    if node["type"] != "SkillLevel":
                        continue
                    for effect in node["effectList"]:
                        name, _, amount = effect["desc"].rpartition(" +")
                        if name in independent:
                            independent[name] += int(amount)
            with self.subTest(character=key):
                self.assertEqual(main.shown, independent)

    def test_protected_plan_keeps_existing_skill_milestones(self):
        thresholds = (8, 12, 16, 20)
        for key, state, result in plans():
            kept = result["kept"]
            for skill in state["skills"]:
                old = skill["d0"]
                new = kept.shown[skill["name"]]
                floor = (
                    old
                    if skill["cat"] == "Passive"
                    else max((level for level in thresholds if old >= level), default=1)
                )
                with self.subTest(character=key, skill=skill["name"]):
                    self.assertGreaterEqual(new, floor)

    def test_protected_plan_keeps_existing_stigma_milestones(self):
        for key, state, result in plans():
            kept = result["kept"]
            for name in state["stig_equip"]:
                old = state["stig_cur"][name]
                floor = max((level for level in (5, 10, 15, 20) if old >= level), default=1)
                with self.subTest(character=key, stigma=name):
                    self.assertGreaterEqual(kept.stigmas.get(name, 0), floor)

    def test_invested_unequipped_stigma_stays_in_points_but_not_equipment(self):
        for key, state in gen.STATE.items():
            positive = {n: level for n, level in state["stig_cur"].items() if level > 0}
            with self.subTest(character=key):
                self.assertLessEqual(len(state["stig_equip"]), state["C"]["stig_slots"])
                self.assertTrue(set(state["stig_equip"]).issubset(positive))
                self.assertEqual(
                    sum(STIG_COST[level] for level in positive.values()),
                    state["st0"],
                )
                self.assertGreaterEqual(cpplan.cpalloc.stigma_budget(state), state["st0"])
                self.assertEqual(list(state["stig_equip"]), rp._opt(key)[2].stig_equip)
                if len(positive) > state["C"]["stig_slots"]:
                    equipped_rows = {
                        stigsel.stigma_name(row)
                        for row in state["eq"]["skill"]["skillList"]
                        if row["category"] == "Dp"
                        and row.get("skillLevel", 0) > 0
                        and row.get("equip") == 1
                    }
                    if len(equipped_rows) <= state["C"]["stig_slots"]:
                        self.assertTrue(equipped_rows.issubset(state["stig_equip"]))
                    self.assertTrue(set(positive) - set(state["stig_equip"]))
                    for purpose in ("boss", "mob"):
                        table = gen.change_table(key, purpose)
                        for name in set(positive) - set(state["stig_equip"]):
                            self.assertNotIn("外す: " + name, table)


class TitleComparisonTest(unittest.TestCase):
    @staticmethod
    def info(title_list=None):
        return {
            "profile": {"combatPower": 200_000},
            "title": {"titleList": title_list or []},
        }

    def test_title_score_uses_equipped_effects_only(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "現在の防御",
            "equipStatList": [{"desc": "HP +1000"}],
            "possessStatList": [{"desc": "追加防御力 +99999"}],
        }
        defense = cpplan.titles(self.info([equipped]))["Defense"]
        self.assertAlmostEqual(defense["known"], cpmodel.stat_cp("HP +1000", 200_000))

    def test_missing_equipped_title_has_no_claimed_delta(self):
        result = cpplan.titles(self.info())
        for slot in result.values():
            with self.subTest(options=slot["options"]):
                self.assertTrue(all(option[-1] is None for option in slot["options"]))

    def test_empty_slots_and_partial_effects_do_not_break_the_guide(self):
        info = self.info(
            [
                None,
                {},
                {"name": "空枠"},
                {"equipCategory": "Defense", "equipStatList": [None, {}, {"desc": "HP +1000"}]},
            ]
        )
        result = cpplan.titles(info)
        self.assertEqual(result["Defense"]["unknown"], ["効果不明", "効果不明"])
        self.assertIn("装着不明", cpview._titles(result))
        info["title"] = None
        self.assertEqual(cpplan.titles(info)["Attack"]["effects"], [])

    def test_unknown_current_effect_is_reported_separately(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "未知を含む防御",
            "equipStatList": [
                {"desc": "HP +1000"},
                {"desc": "未知能力 +7%"},
            ],
        }
        defense = cpplan.titles(self.info([equipped]))["Defense"]
        self.assertEqual(defense["unknown"], ["未知能力 +7%"])

    def test_unknown_current_effect_is_not_rendered_as_definitive_gain(self):
        equipped = {
            "equipCategory": "Defense",
            "id": 999,
            "name": "未知を含む防御",
            "equipStatList": [
                {"desc": "HP +1000"},
                {"desc": "未知能力 +7%"},
            ],
        }
        html = cpview._titles(cpplan.titles(self.info([equipped])))
        self.assertIn("係数が不明", html)
        self.assertIn("既知分", html)
        self.assertIn("装着前後の表示で判断", html)
        self.assertNotIn('推定差 <span class="cp-up"', html)

    def test_title_candidates_link_to_their_database_entry(self):
        html = cpview._titles(cpplan.titles(self.info()))
        for candidates in cpplan.TITLES.values():
            for title_id, name, *_rest in candidates:
                with self.subTest(title=name):
                    self.assertIn(f"achievement-{title_id}", html)
                    self.assertIn(name, html)


if __name__ == "__main__":
    unittest.main()
