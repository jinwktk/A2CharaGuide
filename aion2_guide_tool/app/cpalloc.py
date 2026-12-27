# -*- coding: utf-8 -*-
"""表示戦闘力を最大にするスキル・スティグマの厳密な配分。"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

import gdata
from cpmodel import skill_cp, stigma_cp


def _best_levels(
    rows: Iterable[tuple[str, int, Iterable[int], Callable[[int], int], Callable[[int], int], int]],
    budget: int,
) -> dict[str, int]:
    """各技から1レベルを選び、消費点ごとにCP、変更量、優先度の順で最良案を残す。"""
    items = list(rows)
    # spent -> (cp, -distance, preferred-level sum, selected levels)
    states: dict[int, tuple[int, int, int, tuple[int, ...]]] = {0: (0, 0, 0, ())}
    for _, current, choices, cost_of, value, priority in items:
        next_states: dict[int, tuple[int, int, int, tuple[int, ...]]] = {}
        options = [(level, cost_of(level), value(level)) for level in choices]
        for spent, score in states.items():
            for level, cost, cp in options:
                new_spent = spent + cost
                if new_spent > budget:
                    continue
                candidate = (
                    score[0] + cp,
                    score[1] - abs(level - current),
                    score[2] + priority * level,
                    score[3] + (level,),
                )
                if candidate > next_states.get(new_spent, (-1, -(10**9), -1, ())):
                    next_states[new_spent] = candidate
        states = next_states
        if not states:
            raise ValueError("保護条件を満たす配分が予算内にありません")
    best = max(states.values())
    return {item[0]: level for item, level in zip(items, best[3])}


def _skill_floor(row: dict[str, Any], board_bonus: int, protect: bool) -> int:
    if not protect:
        return 1
    if row["cat"] == "Passive":
        target = row["d0"]
    else:
        target = max((level for level in (8, 12, 16, 20) if row["d0"] >= level), default=1)
    return max(1, target - row["g"] - board_bonus)


def skills(
    state: dict[str, Any],
    bonus: dict[str, int] | None = None,
    extra: int = 0,
    protect: bool = False,
) -> dict[str, int]:
    """現予算で通常スキルのCPが最大になる素Lvを全技について返す。"""
    if extra < 0:
        raise ValueError("追加スキル結晶は0以上を指定してください")
    learned = {
        s["name"]: s
        for s in state["eq"]["skill"]["skillList"]
        if s.get("category") != "Dp" and s.get("acquired")
    }
    rows = []
    for row in state["skills"]:
        board_bonus = row["b0"] if bonus is None else int(bonus.get(row["name"], 0))
        floor = _skill_floor(row, board_bonus, protect)
        rows.append(
            (
                row["name"],
                row["base0"],
                range(floor, 11) if row["name"] in learned else (row["base0"],),
                gdata.SKILL_COST.__getitem__,
                lambda level, row=row, board_bonus=board_bonus: skill_cp(
                    row["cat"], level + row["g"] + board_bonus
                ),
                1 if learned.get(row["name"], {}).get("equip") else 0,
            )
        )
    return _best_levels(rows, max(0, int(state["sk0"]) + int(extra)))


def _stigma_names(state: dict[str, Any], target: int, protect: bool) -> list[str]:
    current = list(state.get("stig_equip", ()))
    if not current:
        current = [name for name, level in state["stig_cur"].items() if level > 0]
    planned = [name for name, level in state["C"].get("stig_plan", {}).items() if level > 0]
    acquired = [
        row["name"]
        for row in state["eq"]["skill"]["skillList"]
        if row.get("category") == "Dp" and row.get("acquired")
    ]
    fixed = ["破滅のシールド"] if "破滅のシールド" in current + planned else []
    order = fixed + ((current + planned + acquired) if protect else (planned + current + acquired))
    return list(dict.fromkeys(name for name in order if name in acquired))[:target]


def stigma_budget(state: dict[str, Any]) -> int:
    """確認済みの所持総数と公式の使用点の大きい方。振り直し後も余りを二重に足さない。"""
    used = int(state["st0"])
    return max(used, int(state["C"].get("declared", {}).get("stig", used)))


def stigmas(state: dict[str, Any], extra: int = 0, protect: bool = False) -> dict[str, int]:
    """現予算でスティグマCPが最大になる、装着技とLvを返す。"""
    if extra < 0:
        raise ValueError("追加スティグマポイントは0以上を指定してください")
    budget = max(0, stigma_budget(state) + int(extra))
    slots = max(0, min(6, int(state["C"].get("stig_slots", 6))))
    acquired = {
        row["name"]
        for row in state["eq"]["skill"]["skillList"]
        if row.get("category") == "Dp" and row.get("acquired")
    }
    acquired_count = len(acquired)
    target = min(slots, acquired_count, budget // gdata.STIG_COST[1])
    names = _stigma_names(state, target, protect)
    current = state["stig_cur"]
    plan = state["C"].get("stig_plan", {})
    rows = []
    current_positive = {
        name: current[name]
        for name in state.get("stig_equip", current)
        if current.get(name, 0) > 0
    }
    current_valid = (
        len(current_positive) <= target
        and set(current_positive).issubset(acquired)
        and sum(gdata.STIG_COST[level] for level in current_positive.values()) <= budget
    )
    minimum = 0
    for index, name in enumerate(names):
        floor = 1
        if name == "破滅のシールド":
            floor = 15
        if protect and current.get(name, 0) > 0:
            floor = max(floor, max((x for x in (5, 10, 15, 20) if current[name] >= x), default=1))
        minimum += gdata.STIG_COST[floor]
        rows.append(
            (
                name,
                current.get(name, plan.get(name, 1)),
                range(floor, 21),
                gdata.STIG_COST.__getitem__,
                stigma_cp,
                len(names) - index,
            )
        )
    # 解放直後などは、既存の節目を守ると空き枠を埋める1点も残らない。
    if minimum > budget:
        return current_positive if current_valid else {}
    if protect and current_valid and not set(current_positive).issubset(names):
        return current_positive
    result = _best_levels(rows, budget) if rows else {}

    # 名前によるCP差がなく、現在の配分そのものが最適なら振り直しを勧めない。
    shield_ok = "破滅のシールド" not in names or current_positive.get("破滅のシールド", 0) >= 15
    if current_valid and shield_ok:
        old_cp = sum(map(stigma_cp, current_positive.values()))
        new_cp = sum(map(stigma_cp, result.values()))
        if old_cp > new_cp or (old_cp == new_cp and len(current_positive) == target):
            return current_positive
    return result
