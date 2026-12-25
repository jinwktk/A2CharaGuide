# -*- coding: utf-8 -*-
"""表示戦闘力を優先したディーヴァニオンの小さな付け替えと育成経路。"""

from __future__ import annotations

import re
from itertools import combinations

import bd
import cpmodel


NORMAL_BOARDS = (1, 2, 3, 4)
MIN_SWAP_GAIN = 100.0
SKILL_NODE = re.compile(r"^(.+) \+(\d+)$")
SPECIALIZATION_LEVELS = (8, 12, 16, 20)


def _node_cost(node):
    return bd.COST[node["grade"]]


def _spent(state, sets, boards):
    return sum(
        _node_cost(state["B"][board][position])
        for board in boards
        for position in sets[board]
        if state["B"][board][position]["type"] != "Start"
    )


def _skill_node(node):
    if node["type"] != "SkillLevel":
        return None
    effects = node.get("effectList") or ()
    if len(effects) != 1:
        return None
    match = SKILL_NODE.fullmatch(effects[0].get("desc", ""))
    return (match.group(1), int(match.group(2))) if match else None


def _catalog(state):
    return {skill["name"]: skill for skill in state["skills"]}


def _levels(state, raw, sets):
    catalog = _catalog(state)
    bonus = {name: 0 for name in catalog}
    for board, positions in sets.items():
        for position in positions:
            parsed = _skill_node(state["B"][board][position])
            if parsed and parsed[0] in bonus:
                bonus[parsed[0]] += parsed[1]
    return {
        name: raw.get(name, skill["base0"]) + skill.get("g", 0) + bonus[name]
        for name, skill in catalog.items()
    }


def _score(state, raw, sets):
    """比較に必要な盤の能力値と、盤込みスキルLvのCPを同じ条件で合算する。"""
    combat_power = state["info"]["profile"]["combatPower"]
    score = 0.0
    for board, positions in sets.items():
        for position in positions:
            node = state["B"][board][position]
            if node["type"] != "Stat":
                continue
            for effect in node.get("effectList") or ():
                value = cpmodel.stat_cp(effect.get("desc", ""), combat_power)
                if value is not None:
                    score += value
    catalog = _catalog(state)
    for name, level in _levels(state, raw, sets).items():
        score += cpmodel.skill_cp(catalog[name]["cat"], level)
    return score


def _unknown_node(state, board, position):
    """係数を説明できない取得済みマスを交換元から外す。"""
    node = state["B"][board][position]
    if node["type"] == "Start":
        return False
    if node["type"] == "SkillLevel":
        parsed = _skill_node(node)
        return parsed is None or parsed[0] not in _catalog(state)
    if node["type"] != "Stat":
        return True
    combat_power = state["info"]["profile"]["combatPower"]
    effects = node.get("effectList") or ()
    return not effects or any(
        cpmodel.stat_cp(effect.get("desc", ""), combat_power) is None for effect in effects
    )


def _protected_levels(state, raw, starting_sets):
    levels = _levels(state, raw, starting_sets)
    protected = {}
    for name, skill in _catalog(state).items():
        if skill["cat"] != "Active":
            continue
        reached = [threshold for threshold in SPECIALIZATION_LEVELS if levels[name] >= threshold]
        if reached:
            protected[name] = reached[-1]
    return protected


def _keeps_specializations(state, raw, sets, protected):
    levels = _levels(state, raw, sets)
    return all(levels.get(name, 0) >= threshold for name, threshold in protected.items())


def _copy_sets(sets):
    return {board: set(positions) for board, positions in sets.items()}


def _global_sets(state, replacements=None):
    result = {board: set(positions) for board, positions in state["S0"].items()}
    if replacements:
        result.update(_copy_sets(replacements))
    return result


def _skill_changes(state, removals=(), additions=()):
    catalog = _catalog(state)
    changes = {}
    for sign, positions in ((-1, removals), (1, additions)):
        for board, position in positions:
            parsed = _skill_node(state["B"][board][position])
            if parsed and parsed[0] in catalog:
                changes[parsed[0]] = changes.get(parsed[0], 0) + sign * parsed[1]
    return changes


def _operation_gain(state, raw, sets, removals=(), additions=(), levels=None):
    """操作で実際に変わる能力値とスキルだけを差分計算する。"""
    combat_power = state["info"]["profile"]["combatPower"]
    levels = levels or _levels(state, raw, _global_sets(state, sets))
    catalog = _catalog(state)
    skill_delta = _skill_changes(state, removals, additions)
    gain = 0.0
    for sign, changes in ((-1, removals), (1, additions)):
        for board, position in changes:
            node = state["B"][board][position]
            parsed = _skill_node(node)
            if parsed and parsed[0] in catalog:
                continue
            if node["type"] != "Stat":
                continue
            for effect in node.get("effectList") or ():
                value = cpmodel.stat_cp(effect.get("desc", ""), combat_power)
                if value is not None:
                    gain += sign * value
    for name, delta in skill_delta.items():
        before = levels[name]
        gain += cpmodel.skill_cp(catalog[name]["cat"], before + delta)
        gain -= cpmodel.skill_cp(catalog[name]["cat"], before)
    return gain


def _refunds(state, sets, boards, original, protected, levels, raw, limit):
    """各費用で損失の小さい撤去列を残す。外すたびに中央との接続を確認する。"""
    available = []
    for b in boards:
        for pos in sorted(sets[b] & original[b]):
            node = state["B"][b][pos]
            if node["type"] == "Start" or _unknown_node(state, b, pos):
                continue
            loss = -_operation_gain(state, raw, sets, removals=[(b, pos)], levels=levels)
            available.append((loss, b, pos, _node_cost(node)))

    # 1対1の交換では到達できない「通常マス3つを外してスキル1つ」を含める。
    # 同じ費用の全組み合わせは列挙しない。これまでの最安候補から1マス伸ばす。
    choices = {0: (0.0, (), sets)}
    disconnected = set()
    for cost in range(1, limit + 1):
        candidates = []
        for loss, b, pos, price in available:
            if cost - price not in choices:
                continue
            previous, seq, current = choices[cost - price]
            if pos in current[b]:
                candidates.append((previous + loss, len(seq), b, pos, price))
        for _, _, b, pos, price in sorted(candidates):
            _, seq, current = choices[cost - price]
            reduced = current[b] - {pos}
            # ほかの盤で結晶を戻しただけなら、同じ島が切れるかの再探索は不要。
            key = (b, frozenset(reduced))
            if key in disconnected:
                continue
            if not bd.connected(state["B"][b], reduced):
                disconnected.add(key)
                continue
            moves = seq + ((b, pos, -price),)
            removed = [(i, q) for i, q, _ in moves]
            changes = _skill_changes(state, removals=removed)
            if any(levels[name] + change < protected.get(name, 0) for name, change in changes.items()):
                continue
            loss = -_operation_gain(state, raw, sets, removals=removed, levels=levels)
            choices[cost] = (loss, moves, {**current, b: reduced})
            break
    return choices


def _paths(state, sets, boards, levels, limit, removed=()):
    """通常の経路に加え、複数盤をまたいで同じ技を次のCPボーナスまで上げる。"""
    catalog = _catalog(state)
    by_skill = {}
    for b in boards:
        nodes = state["B"][b]
        distances, previous = bd.dist_from(nodes, sets[b])
        for pos, cost in distances.items():
            if not 0 < cost <= limit:
                continue
            path = [(b, q) for q in bd.path(previous, sets[b], pos)]
            if any(step in removed for step in path):
                continue
            yield cost, path
            parsed = _skill_node(nodes[pos])
            if parsed and parsed[1] == 1 and catalog.get(parsed[0], {}).get("cat") == "Active":
                by_skill.setdefault(parsed[0], []).append((cost, path))
    for name, routes in by_skill.items():
        needed = next((t - levels[name] for t in (12, 16, 20) if levels[name] < t), 0)
        if not 2 <= needed <= len(routes):
            continue
        for group in combinations(routes, needed):
            # 同じスキルが各盤に1つずつある。各経路の途中も取得順に含める。
            if len({path[-1][0] for _, path in group}) != needed:
                continue
            total = sum(cost for cost, _ in group)
            if total <= limit:
                yield total, [step for _, path in group for step in path]


def _added(state, sets, path):
    result = _copy_sets(sets)
    for b, q in path:
        if q in result[b] or not any(p in result[b] for p in bd.nb(q, state["B"][b])):
            return None
        result[b].add(q)
    return result


def _best_swap(state, raw, sets, boards, protected, original, removed_before):
    levels = _levels(state, raw, _global_sets(state, sets))
    paths = list(_paths(state, sets, boards, levels, 20, removed_before))
    if not paths:
        return None
    limit = max(cost for cost, _ in paths)
    refunds = _refunds(state, sets, boards, original, protected, levels, raw, limit)
    best = None
    for cost, path in paths:
        if cost not in refunds:
            continue
        _, moves, reduced = refunds[cost]
        gain = _operation_gain(
            state, raw, sets, removals=[(b, q) for b, q, _ in moves], additions=path, levels=levels
        )
        if gain < MIN_SWAP_GAIN:
            continue
        key = (gain / cost, gain, -len(moves) - len(path))
        if best is None or key > best[0]:
            trial = _added(state, reduced, path)
            if trial is not None:
                operations = list(moves) + [(b, q, _node_cost(state["B"][b][q])) for b, q in path]
                best = (key, trial, operations, gain)
    return best


def _grow(state, raw, sets, boards, budget):
    result = _copy_sets(sets)
    operations = []
    remaining = max(0, budget)
    baseline = _score(state, raw, _global_sets(state, result))
    while remaining:
        best = None
        levels = _levels(state, raw, _global_sets(state, result))
        for cost, path in _paths(state, result, boards, levels, remaining):
            gain = _operation_gain(state, raw, result, additions=path, levels=levels)
            if gain <= 0:
                continue
            key = (gain / cost, gain, -len(path))
            if best is None or key > best[0]:
                best = (key, path, cost)
        if best is None:
            break
        _, path, cost = best
        for b, q in path:
            result[b].add(q)
            operations.append((b, q, _node_cost(state["B"][b][q])))
        remaining -= cost
    return result, operations, _score(state, raw, _global_sets(state, result)) - baseline, remaining


def plan(state, raw, boards=NORMAL_BOARDS, extra=20):
    """現在予算のCP優先交換と、追加結晶での次の経路を返す。

    通常4盤は共有会計、アリエルとマルクタンは各専用結晶で独立に探索する。
    アスフェルの対人効果を微小なCP差のために失わないよう、PvP用の盤を維持する。
    """
    boards = tuple(dict.fromkeys(boards))
    if type(extra) is not int or extra < 0:
        raise ValueError("追加結晶は0以上の整数です")
    if not boards or any(board not in state["B"] for board in boards):
        raise ValueError("対象盤は1〜7から1つ以上指定してください")
    if any(board <= 4 for board in boards) and any(board > 4 for board in boards):
        raise ValueError("通常盤と専用結晶の盤は同じ計画に混ぜられません")
    if boards != NORMAL_BOARDS and len(boards) > 1:
        raise ValueError("特殊盤は専用結晶ごとに1盤ずつ計画してください")

    opened_boards = set(state["C"].get("open_boards", state["B"]))
    active_boards = tuple(board for board in boards if board in opened_boards)
    current = {board: set(state["S0"][board]) for board in boards}
    original = _copy_sets(current)
    spent = _spent(state, current, boards)
    if not active_boards or boards == (6,):
        return {
            "now": current,
            "future": _copy_sets(current),
            "swaps": [],
            "stops": [],
            "growth": [],
            "gain": 0.0,
            "future_gain": 0.0,
            "spent": spent,
            "remaining": max(0, extra),
            "locked": not active_boards,
        }

    swaps, stops = [], []
    gain = 0.0
    if spent:
        protected = _protected_levels(state, raw, _global_sets(state, current))
        removed_before = set()
        # 1回で取得済みのマスを少なくとも1つ外し、戻さないので有限。
        while True:
            best = _best_swap(state, raw, current, active_boards, protected, original, removed_before)
            if best is None:
                break
            _, current, operations, improvement = best
            swaps.extend(operations)
            gain += improvement
            stops.append((len(swaps), gain))
            removed_before.update((board, position) for board, position, delta in operations if delta < 0)

    future, growth, future_gain, remaining = _grow(state, raw, current, active_boards, max(0, extra))
    for board in boards:
        assert bd.connected(state["B"][board], current[board])
        assert bd.connected(state["B"][board], future[board])
    assert _spent(state, current, boards) == spent
    assert _spent(state, future, boards) <= spent + max(0, extra)
    return {
        "now": current,
        "future": future,
        "swaps": swaps,
        "stops": stops,
        "growth": growth,
        "gain": float(gain),
        "future_gain": float(future_gain),
        "spent": spent,
        "remaining": remaining,
        "locked": False,
    }
