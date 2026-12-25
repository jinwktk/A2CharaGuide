"""特別盤を同じ予算のまま最大化する。

各列（アスフェルは行）を走査し、先のマスに隣接する取得済みマスの連結成分、
使用点、必要な場合はPvE回避の数が同じ状態のうち、最良のものを残す。
制限内に解けない場合は None を返し、呼び出し側で実行可能な交換案を使用する。
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import bd
import cpmodel

PRECISION = 1_000_000_000
PRIMARY_SPAN = 1_000_000_000
MOVEMENT_SPAN = 1_000_000
MAX_BUDGET = 400
MAX_NODES = 200
MAX_STATES = 450_000
NEGATIVE = -(10**30)
PVE_EVASION = "PvE回避 +5"
CAPPED = object()


def _cost(node):
    return bd.COST[node["grade"]]


def _score(node, cp):
    values = [cpmodel.stat_cp(effect["desc"], cp) for effect in node["effectList"]]
    return sum(value for value in values if value is not None)


def _unknown(node, cp):
    return tuple(
        effect["desc"] for effect in node["effectList"] if cpmodel.stat_cp(effect["desc"], cp) is None
    )


def _order(nodes, board):
    """15x15の実盤で状態数が少ない、幅8の走査順。"""
    return sorted(nodes, key=(lambda cell: cell) if board == 6 else (lambda cell: cell[::-1]))


def _steps(order, nodes):
    indices = {position: index for index, position in enumerate(order)}
    active = []
    last = {
        position: max((indices[neighbor] for neighbor in bd.nb(position, nodes)), default=-1)
        for position in order
    }
    for index, position in enumerate(order):
        neighbors = tuple(i for i, cell in enumerate(active) if cell in bd.nb(position, nodes))
        after = active + [position]
        keep = tuple(i for i, cell in enumerate(after) if last[cell] > index)
        yield position, neighbors, keep
        active = [after[i] for i in keep]


def _transition(partition, selected, neighbors, keep, root):
    """0は未取得、1は中央と接続。孤立した成分が境界から消える選択を捨てる。"""
    labels = list(partition)
    if selected:
        joined = {partition[index] for index in neighbors if partition[index]}
        if root:
            joined.add(1)
        label = min(joined) if joined else max((*partition, 1)) + 1
        if len(joined) > 1:
            labels = [label if value in joined else value for value in labels]
        labels.append(label)
    else:
        labels.append(0)
    remaining = tuple(labels[index] for index in keep)
    if set(labels) - {0, 1} - set(remaining):
        return None
    normalized = {0: 0, 1: 1}
    return tuple(normalized.setdefault(value, len(normalized)) for value in remaining)


def _objective(position, node, current, cp):
    primary = round(_score(node, cp) * PRECISION)
    movement = 2 * int(position in current) - 1
    text = ";".join(effect["desc"] for effect in node["effectList"])
    tactical = 1000 * int(position in current and "PvPダメージ" in text)
    tactical += 10 * int("ダメージ増幅" in text)
    tactical += 3 * int("攻撃力" in text) + int("クリティカル +" in text)
    # 最大200マスでは、上位1単位が下位の全合計より必ず大きい。
    return primary * PRIMARY_SPAN + movement * MOVEMENT_SPAN + tactical


def _valid_seed(seed, nodes, budget, required, forbidden, evasion, quota):
    if seed is None:
        return False
    cells = set(seed)
    return (
        cells <= nodes.keys()
        and required <= cells
        and not (forbidden & cells)
        and sum(_cost(nodes[cell]) for cell in cells) == budget
        and sum(evasion[cell] for cell in cells) >= quota
        and bd.connected(nodes, cells)
    )


def _suffix_scores(order, costs, values, budget, required, forbidden):
    suffix = [[NEGATIVE] * (budget + 1) for _ in range(len(order) + 1)]
    suffix[-1][0] = 0
    for index in range(len(order) - 1, -1, -1):
        cost = costs[order[index]]
        value = values[order[index]]
        following = suffix[index + 1]
        row = suffix[index]
        for spent in range(budget + 1):
            row[spent] = NEGATIVE if order[index] in required else following[spent]
            if order[index] not in forbidden and spent >= cost and following[spent - cost] != NEGATIVE:
                row[spent] = max(row[spent], value + following[spent - cost])
    return suffix


def _solve(nodes, current, cp, board, seed, pinned, force_positive, quota):
    roots = {position for position, node in nodes.items() if node["type"] == "Start"}
    root = next(iter(roots))
    budget = sum(_cost(nodes[position]) for position in current)
    unknown = {position: _unknown(node, cp) for position, node in nodes.items()}
    evasion = {
        position: sum(description == PVE_EVASION for description in descriptions)
        for position, descriptions in unknown.items()
    }
    fixed_unknown = {
        position
        for position, descriptions in unknown.items()
        if descriptions and (board != 5 or any(description != PVE_EVASION for description in descriptions))
    }
    fixed_other = {position for position, node in nodes.items() if node["type"] not in {"Start", "Stat"}}
    fixed = fixed_unknown | fixed_other
    required = roots | pinned | (fixed & current)
    forbidden = fixed - current
    scores = {position: _score(node, cp) for position, node in nodes.items()}
    if force_positive:
        required |= {position for position, score in scores.items() if score > 0}
    if sum(_cost(nodes[position]) for position in required) > budget:
        return None

    order = _order(nodes, board)
    costs = {position: _cost(nodes[position]) for position in nodes}
    values = {position: _objective(position, nodes[position], current, cp) for position in nodes}
    if _valid_seed(seed, nodes, budget, required, forbidden, evasion, quota):
        fallback = seed
    elif _valid_seed(current, nodes, budget, required, forbidden, evasion, quota):
        fallback = current
    else:
        fallback = None
    lower = sum(values[position] for position in fallback) if fallback is not None else NEGATIVE
    suffix = _suffix_scores(order, costs, values, budget, required, forbidden)

    states = {(): ({0: (0, 0)} if not quota else {(0, 0): (0, 0)})}
    for index, (position, neighbors, keep) in enumerate(_steps(order, nodes)):
        next_states = {}
        choices = (True,) if position in required else (False,) if position in forbidden else (False, True)
        bit = 1 << index
        for partition, entries in states.items():
            for selected in choices:
                next_partition = _transition(partition, selected, neighbors, keep, position == root)
                if next_partition is None:
                    continue
                destination = next_states.setdefault(next_partition, {})
                if not quota:
                    for spent, (objective, mask) in entries.items():
                        new_spent = spent + (costs[position] if selected else 0)
                        if new_spent > budget:
                            continue
                        new_objective = objective + values[position] if selected else objective
                        possible = suffix[index + 1][budget - new_spent]
                        if possible == NEGATIVE or new_objective + possible < lower:
                            continue
                        previous = destination.get(new_spent)
                        if previous is None or new_objective > previous[0]:
                            destination[new_spent] = (
                                new_objective,
                                mask | bit if selected else mask,
                            )
                else:
                    for (spent, count), (objective, mask) in entries.items():
                        new_spent = spent + (costs[position] if selected else 0)
                        if new_spent > budget:
                            continue
                        new_count = min(quota, count + (evasion[position] if selected else 0))
                        new_objective = objective + values[position] if selected else objective
                        possible = suffix[index + 1][budget - new_spent]
                        if possible == NEGATIVE or new_objective + possible < lower:
                            continue
                        key = new_spent, new_count
                        previous = destination.get(key)
                        if previous is None or new_objective > previous[0]:
                            destination[key] = (
                                new_objective,
                                mask | bit if selected else mask,
                            )
        states = {partition: entries for partition, entries in next_states.items() if entries}
        if sum(map(len, states.values())) > MAX_STATES:
            return CAPPED

    result = states.get((), {}).get((budget, quota) if quota else budget)
    if result is None:
        return None
    _, mask = result
    selected = frozenset(position for index, position in enumerate(order) if mask & (1 << index))
    return selected if bd.connected(nodes, selected) else None


@lru_cache(maxsize=1)
def _studied():
    """検証済み配置だけを同梱。ファイルが無い・壊れている場合も動的に計算する。"""
    try:
        data = json.loads(Path(__file__).with_name("cpsolutions.json").read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _study_key(nodes, current, cp, board, pinned):
    # 現在位置、固定マス、全マスの形・費用・効果・採点を含む。キャラ名と取得時刻には依存しない。
    layout = [
        (p, n["type"], _cost(n), bd.eff(n), _unknown(n, cp), _objective(p, n, current, cp))
        for p, n in sorted(nodes.items())
    ]
    inputs = [board, cp, sorted(current), sorted(pinned), layout]
    return hashlib.sha256(json.dumps(inputs, separators=(",", ":")).encode()).hexdigest()


@lru_cache(maxsize=128)
def _best_cached(fingerprint, current, cp, board, seed, pinned):
    nodes = {
        (row, col): {
            "type": kind,
            "grade": grade,
            "effectList": [{"desc": desc} for desc in effects],
        }
        for row, col, kind, grade, effects in fingerprint
    }
    current = frozenset(current)
    seed = frozenset(seed) if seed else None
    pinned = frozenset(pinned)
    saved = _studied().get(_study_key(nodes, current, cp, board, pinned))
    if isinstance(saved, list):
        try:
            target = frozenset((r, c) for r, c in saved)
            if (
                pinned <= target <= nodes.keys()
                and bd.connected(nodes, target)
                and sum(_cost(nodes[p]) for p in target) == sum(_cost(nodes[p]) for p in current)
            ):
                return target
        except (ValueError, TypeError):
            pass
    required_evasion = 0
    if board == 5:
        required_evasion = sum(
            effect["desc"] == PVE_EVASION
            for position in current
            for effect in nodes[position]["effectList"]
        )

    def solve(force_positive):
        result = _solve(nodes, current, cp, board, seed, pinned, force_positive, 0)
        if result is CAPPED or result is None or not required_evasion:
            return result
        count = sum(
            effect["desc"] == PVE_EVASION for position in result for effect in nodes[position]["effectList"]
        )
        if count >= required_evasion:
            return result
        return _solve(nodes, current, cp, board, seed, pinned, force_positive, required_evasion)

    forced = solve(board == 6)
    if forced is CAPPED:
        return None
    if forced is not None or board != 6:
        return forced
    fallback = solve(False)
    return None if fallback is CAPPED else fallback


def best(nodes, current, cp, board, seed=None, *, pinned=frozenset()):
    """同じ予算・中央接続・既得の不明効果を守るCP最大盤面を返す。"""
    if (
        not isinstance(nodes, dict)
        or not nodes
        or not isinstance(current, (set, frozenset))
        or not isinstance(pinned, (set, frozenset))
        or not current <= nodes.keys()
        or not pinned <= current
        or type(cp) is not int
        or cp <= 0
        or board not in (5, 6, 7)
        or len(nodes) > MAX_NODES
        or any(
            not isinstance(position, tuple)
            or len(position) != 2
            or any(type(value) is not int for value in position)
            for position in nodes
        )
        or any(
            not isinstance(node, dict)
            or node.get("type") not in {"Start", "Stat"}
            or node.get("grade") not in bd.COST
            or not isinstance(node.get("effectList"), (list, tuple))
            or any(
                not isinstance(effect, dict) or not isinstance(effect.get("desc"), str)
                for effect in node.get("effectList", ())
            )
            for node in nodes.values()
        )
    ):
        return None
    roots = {
        position
        for position, node in nodes.items()
        if isinstance(node, dict) and node.get("type") == "Start"
    }
    if len(roots) != 1 or not roots <= current or not bd.connected(nodes, current):
        return None
    try:
        fingerprint = tuple(
            sorted(
                (
                    row,
                    col,
                    node["type"],
                    node["grade"],
                    tuple(effect["desc"] for effect in node["effectList"]),
                )
                for (row, col), node in nodes.items()
            )
        )
        budget = sum(_cost(nodes[position]) for position in current)
    except (KeyError, TypeError, ValueError):
        return None
    if budget < 0 or budget > MAX_BUDGET:
        return None
    seed_key = tuple(sorted(seed)) if isinstance(seed, (set, frozenset)) and seed <= nodes.keys() else ()
    result = _best_cached(fingerprint, tuple(sorted(current)), cp, board, seed_key, tuple(sorted(pinned)))
    return set(result) if result is not None else None
