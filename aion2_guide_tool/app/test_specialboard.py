"""特別盤の職別集計、本人の予算と更新後の残り手順を検証する。"""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import unittest

import bd
import builds
import specialboard as sp
import specialview


def source(key):
    info = json.loads(Path(f"{key}_info.json").read_bytes())
    char = next(c for c in builds.CHARS if c["k"] == key)
    grids = {b: bd.load(key, b) for b in sp.GROUP}
    return dict(C=char, info=info, B=grids, S0={b: bd.opened(n) for b, n in grids.items()})


def refresh(state, board, current, unlocked=True):
    """公式情報室の使用点・開放数が変わった時を再現する。"""
    char = state["C"]
    nodes = state["B"][board]
    meta = dict(open=int(unlocked), openNodeCount=len(current) - 1, totalNodeCount=len(nodes) - 1)
    return sp.make_plan(char["k"], board, nodes, current, meta, char["cls"])


class RankSamples(unittest.TestCase):
    def test_counts_match_aggregate_coordinates(self):
        classes = sp.DATA["classes"]
        self.assertEqual(552, sp.DATA["unique"])
        self.assertEqual(519, sum(entry["5"]["asia"]["n"] for entry in classes.values()))
        self.assertEqual(59, sum(entry["5"]["yus"]["n"] for entry in classes.values()))
        for job, entry in classes.items():
            key = next(c["k"] for c in builds.CHARS if c["cls"] == job)
            for b in sp.GROUP:
                with self.subTest(job=job, board=b):
                    nodes = bd.load(key, b)
                    study = entry[str(b)]
                    positions = sorted(set(nodes) - {sp.CENTER})
                    self.assertEqual(sp.layout(nodes), study["layout"])
                    self.assertEqual(len(positions), len(study["hits"]))
                    self.assertEqual(232, sp.spent(nodes, positions))
                    total = Counter()
                    for p, n in zip(positions, study["hits"]):
                        self.assertTrue(0 <= n <= study["asia"]["users"])
                        for name, _, _ in sp.effects(nodes[p]):
                            total[name] += n
                    caps = sp.counts(nodes, positions)
                    for area in ("asia", "yus"):
                        sample = study[area]
                        self.assertTrue(0 <= sample["users"] <= sample["unlocked"] <= sample["n"])
                        self.assertEqual(sample["n"], entry["5"][area]["n"])
                        self.assertEqual(bool(sample["users"]), sample["med"] is not None)
                        for name in study["labels"]:
                            row = sample["effects"][name]
                            dist = row["atleast"]
                            self.assertEqual(caps[name], len(dist))
                            self.assertEqual(row["max"], len(dist))
                            self.assertEqual(sorted(dist, reverse=True), dist)
                            self.assertEqual(row["full"], dist[-1])
                            self.assertEqual(sample["users"] - row["zero"], dist[0])
                            if area == "asia":
                                self.assertEqual(total[name], sum(dist))

    def test_equal_point_cohorts_and_closest_boards(self):
        for k, plans in sp.DATA["plans"].items():
            char = next(c for c in builds.CHARS if c["k"] == k)
            for b, profile in plans.items():
                cohort = profile.get("cohort")
                if not cohort:
                    self.assertEqual(("azeyma", "5"), (k, b))
                    continue
                group = sp.DATA["classes"][char["cls"]][b]["asia"]
                self.assertLessEqual(cohort["n"], group["users"])
                if cohort["n"]:
                    self.assertLessEqual(cohort["points"], group["high"])
                    self.assertLessEqual(cohort["both"], cohort["n"])
                    if b == "7":
                        self.assertLessEqual(cohort["both"], min(cohort["two"], cohort["defensive"]))
                self.assertIn(str(cohort["points"]) + "点", specialview._same_budget({"profile": profile}, int(b)))
        sorc = sp.DATA["plans"]["nimeiya"]["7"]["cohort"]
        self.assertEqual((45, 70, 70, 10), tuple(sorc[key] for key in ("points", "n", "two", "both")))
        self.assertEqual((68, 0), (sorc["closest"]["rank"], sorc["closest"]["changes"]))
        self.assertEqual([], sp.DATA["plans"]["nimeia"]["6"]["cohort"]["closest"]["delta"])

    def test_sources_and_class_specific_asfel(self):
        # 解放済みでも0点なら取得率の対象から外す。該当者のいないサーバーは別表示。
        fighter = sp.DATA["classes"]["FIGHTER"]["7"]
        self.assertEqual(19, fighter["asia"]["unlocked"])
        self.assertEqual(7, fighter["asia"]["users"])
        self.assertEqual(0, fighter["yus"]["n"])
        attack = (8, 15)
        self.assertEqual("PvPダメージ増幅 +2.5%", bd.eff(bd.load("azeyma", 6)[attack]))
        self.assertEqual("PvPダメージ増幅 +1.5%", bd.eff(bd.load("nyr", 6)[attack]))


class DailyPlan(unittest.TestCase):
    def test_overview_links_all_three_boards_with_their_own_budget_and_action(self):
        states = {k: source(k) for k in sp.DATA["plans"]}
        for k, state in states.items():
            state["special"] = sp.plans(k, state)
        summary = specialview.overview(states)
        self.assertEqual(len(states) * len(sp.GROUP), summary.count('<a href="#'))
        for k, state in states.items():
            for board, slug in sp.GROUP.items():
                with self.subTest(k=k, board=board):
                    plan = state["special"][board]
                    _, anchor, rest = summary.partition(f'<a href="#{k}-{slug}">')
                    self.assertTrue(anchor)
                    link = rest.partition("</a>")[0]
                    self.assertIn(f'<span>{plan["used"]}点</span>', link)
                    label = specialview.LABEL[plan["status"]]
                    if plan["status"] == "ready":
                        label = f'変更{len(plan["steps"])}手'
                    self.assertIn(f"<span>{label}</span>", link)

    def test_all_personal_budgets_and_every_future_prefix(self):
        self.assertEqual({c["k"] for c in builds.CHARS}, set(sp.DATA["plans"]))
        for k in sp.DATA["plans"]:
            state = source(k)
            plans = sp.plans(k, state)
            self.assertEqual(set(sp.GROUP), set(plans))
            for b, plan in plans.items():
                with self.subTest(key=k, board=b):
                    nodes = state["B"][b]
                    self.assertEqual(state["S0"][b], plan["current"])
                    sp.verify(k, b, nodes, plan, self.assertTrue)
                    self.assertEqual(sp.spent(nodes, plan["current"]), sp.spent(nodes, plan["now"]))
                    self.assertLessEqual(plan["used"] + plan["extra"], sp.spent(nodes, nodes))
                    for i in range(len(plan["future"]) + 1):
                        current = plan["now"].union(plan["future"][:i])
                        resumed = refresh(state, b, current)
                        self.assertEqual(current, resumed["now"])
                        self.assertEqual([], resumed["steps"])
                        self.assertEqual(plan["future"][i:], resumed["future"])
                        self.assertEqual(plan["used"] + plan["extra"], resumed["used"] + resumed["extra"])

    def test_real_examples_from_an_empty_board_match_rank_counts(self):
        for k, entries in sp.DATA["plans"].items():
            state = source(k)
            for b, row in entries.items():
                if not row.get("reference"):
                    continue
                with self.subTest(key=k, board=b):
                    ref = row["reference"]
                    plan = refresh(state, int(b), {sp.CENTER})
                    nodes = state["B"][int(b)]
                    final = sp.counts(nodes, plan["future"])
                    example = next(x for x in row["examples"] if x["rank"] == ref["rank"])
                    self.assertEqual("empty", plan["status"])
                    self.assertEqual(ref["points"], plan["extra"])
                    self.assertEqual(ref["points"], example["points"])
                    self.assertEqual(example["counts"], [final[n] for n in plan["sample"]["labels"]])
                    self.assertEqual(list(map(tuple, row["goals"])), plan["future"])

    def test_locked_and_empty_do_not_claim_swaps_are_completed(self):
        for k in ("nimeiya", "nimeia"):
            state = source(k)
            for unlocked in (False, True):
                plan = refresh(state, 5, {sp.CENTER}, unlocked)
                self.assertEqual("empty" if unlocked else "locked", plan["status"])
                self.assertEqual(0, plan["used"])
                self.assertEqual([], plan["profile"]["moves"])
                self.assertEqual((1, 8), plan["stops"][0][2])
                state["special"] = {5: plan}
                html = specialview._body(k, state, 5, lambda *args, **kwargs: "<svg/>")
                self.assertNotIn("反映済み", html)
                self.assertIn("解放済み" if unlocked else "未解放", html)
                for i in range(1, len(plan["future"]) + 1):
                    after = refresh(state, 5, {sp.CENTER, *plan["future"][:i]})
                    self.assertEqual("keep", after["status"], i)
                    self.assertEqual(plan["future"][i:], after["future"])

    def test_daily_exchange_does_not_ask_to_refund_a_repurchased_node(self):
        for k, num in (("nimeiya", 28), ("nimeia", 10)):
            state = source(k)
            moves = sp.DATA["plans"][k]["5"]["moves"]
            initial = set(state["S0"][5])
            for r, c, delta in moves:
                (initial.add if delta > 0 else initial.discard)((r, c))
            plan = refresh(state, 5, initial)
            self.assertEqual(num, len(plan["steps"]))
            simulated = set(initial)
            for i, (_, pos, delta, left) in enumerate(plan["steps"], 1):
                simulated ^= {pos}
                after = refresh(state, 5, simulated)
                if left:
                    self.assertEqual("hold", after["status"])
                else:
                    self.assertEqual(plan["steps"][i:], after["steps"])
            self.assertEqual("keep", after["status"])
            self.assertTrue(initial.intersection(plan["future"]))
            for i, pos in enumerate(plan["future"], 1):
                simulated.add(pos)
                after = refresh(state, 5, simulated)
                self.assertEqual("keep", after["status"])
                self.assertEqual(plan["future"][i:], after["future"])
            if k == "nimeiya":
                changes = {n: d for n, d, _ in sp.changes(state["B"][5], initial, plan["now"])}
                self.assertEqual(18, changes["PvE攻撃力"])
                self.assertEqual(9, changes["ボス攻撃力"])
                self.assertEqual(200, changes["HP"])
                self.assertNotIn("PvE命中", changes)
                self.assertEqual(-30, changes["PvE回避"])

    def test_missing_metadata_or_changed_layout_never_produces_a_route(self):
        state = source("nyr")
        state["info"] = {}
        for plan in sp.plans("nyr", state).values():
            self.assertEqual("hold", plan["status"])
            self.assertEqual([], plan["steps"] + plan["future"])
        self.assertEqual("hold", refresh(state, 5, {sp.CENTER, (1, 8)})["status"])
        self.assertEqual("hold", refresh(state, 5, {sp.CENTER, (7, 8)}, False)["status"])
        wrong = deepcopy(state)
        wrong["B"][5][1, 8]["effectList"] = [{"desc": "別の効果 +1"}]
        self.assertEqual("hold", refresh(wrong, 5, {sp.CENTER})["status"])

    def test_unsafe_exchanges_reject_debt_and_disconnection(self):
        nodes = {(8, c): dict(type="Start" if c == 8 else "Stat",
                              grade="None" if c == 8 else "Common") for c in range(7, 11)}
        current = {sp.CENTER, (8, 9), (8, 10)}
        for moves in ([(8, 9, 1), (8, 7, -1)], [(8, 7, -1), (8, 10, 1)],
                      [(8, 10, 2), (8, 7, -1)], [(8, 8, 1), (8, 7, -1)]):
            self.assertIsNone(sp.exchange(5, nodes, current, moves))


if __name__ == "__main__":
    unittest.main()
