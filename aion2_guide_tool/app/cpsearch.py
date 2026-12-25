"""にめいやの火力を維持するために、現盤・交換途中・調査済みの配置を候補にする。

cpstudy.json は2026-12-25の盤面調査で得たマスの集合。外側のキーは結晶を
共有するグループの先頭盤、内側のキーは盤番号と行、値は列の一覧。
通常4盤は素Lvと接続を含む整数計画で変更可能な範囲を替えながら探索し、
特殊盤は開けたマスの連結状態と使用点を持つ動的計画でCPと火力の比重を変えた。
公式データの更新ごとに素Lv・経路・CP・両火力を組み直す。過去の推定値は使わない。
"""

from __future__ import annotations

import json
from itertools import permutations
from pathlib import Path

import cpalloc
import cpboard
from gdata import STIG_COST


def checkpoints(state, plan):
    """各交換の収支が0になった時点の盤。次の区切りに進んでも前の集合は変えない。"""
    now = {b: set(state["S0"][b]) for b in plan["now"]}
    start = 0
    for end, _ in plan["stops"]:
        for b, pos, cost in plan["swaps"][start:end]:
            if cost < 0:
                now[b].remove(pos)
            else:
                now[b].add(pos)
        yield end, {b: set(cells) for b, cells in now.items()}
        start = end


def _key(boards):
    return tuple((b, frozenset(boards[b])) for b in sorted(boards))


def layout_options(state, groups, plans, raw):
    """公式の現盤から、現在の素Lvで実際に付け替えられる盤面だけを返す。"""
    study = json.loads(Path(__file__).with_name("cpstudy.json").read_text(encoding="utf-8"))
    options = {}
    for name, group in groups.items():
        current = {b: state["S0"][b] for b in group}
        found = {_key(current): current}
        if not plans[name]["locked"] and group != (6,):
            fine = cpboard.plan(state, raw, group, extra=0, min_gain=0)
            for source in (plans[name], fine):
                for _, cells in checkpoints(state, source):
                    found[_key(cells)] = cells
            # 座標は公式の行・列。費用、解放状況、撤去不可マス、中央との接続を再確認。
            for row in study.get(str(group[0]), []):
                target = {
                    int(b): {(int(r), c) for r, cols in rows.items() for c in cols}
                    for b, rows in row.items()
                }
                if set(target) != set(group) or cpboard.route(state, raw, target, extra=0) is None:
                    continue
                found[_key(target)] = target
        options[name] = tuple(found.values())
    return options


def special_layouts(state, groups, plans, raw):
    """アリエルとマルクタンの、各専用結晶内で到達可能な候補。"""
    selected = {name: group for name, group in groups.items() if group in ((5,), (7,))}
    options = layout_options(state, selected, {name: plans[name] for name in selected}, raw)
    return {group[0]: options[name] for name, group in selected.items()}


def layouts(state, groups, plans, raw, kept):
    """過去のCPや火力を採用しない。今の盤から動かせる候補だけを残して、素Lvも振り直す。"""
    options = layout_options(state, groups, plans, raw)

    # スキルマスの配置が同じなら、現在の装備での最適配分も同じ。
    base = {s["name"]: s["base0"] for s in state["skills"]}
    cache = {}
    normal = []
    for cells in options["通常4盤"]:
        shown = cpboard._levels(state, base, cells)
        bonus = {s["name"]: shown[s["name"]] - s["base0"] - s["g"] for s in state["skills"]}
        signature = tuple(bonus.values())
        if signature not in cache:
            cache[signature] = cpalloc.skills(state, bonus=bonus)
        raws = [base, kept.raw, raw, cache[signature]]
        unique = {tuple(sorted(r.items())): r for r in raws}
        normal.extend((cells, r) for r in unique.values())
    return normal, [options[name] for name in groups if name != "通常4盤"]


def stigma_options(state, selected, kept):
    """現装着・PvEの技を対象に同じ点数・同じCPのLv配分も比較する。"""
    current = {name: lv for name, lv in state["stig_cur"].items() if lv}
    learned = {
        s["name"] for s in state["eq"]["skill"]["skillList"] if s["category"] == "Dp" and s.get("acquired")
    }
    pve = {n: lv for n, lv in state["C"].get("stig_plan", {}).items() if lv}
    slots = min(6, state["C"].get("stig_slots", 6))
    trials = [current, selected, kept.stigmas, pve]
    names = {tuple(sorted(pool)) for pool in (current, selected, pve) if len(pool) == len(selected)}
    for layout in sorted(set(permutations(selected.values()))):
        trials.extend(dict(zip(pool, layout)) for pool in sorted(names))
    unique = {}
    for trial in trials:
        if (
            len(trial) <= slots
            and trial.keys() <= learned
            and all(lv in STIG_COST for lv in trial.values())
            and sum(STIG_COST[lv] for lv in trial.values()) <= cpalloc.stigma_budget(state)
        ):
            unique.setdefault(tuple(sorted(trial.items())), trial)
    return list(unique.values())
