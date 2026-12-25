# -*- coding: utf-8 -*-
"""表示戦闘力を優先したディーヴァニオンの小さな付け替えと育成経路。"""

from __future__ import annotations

import re
from itertools import combinations

import bd
import cpmodel
import cpsolver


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


def evasion_cells(state):
    """PvE回避 +5 以外に未評価の効果を含まないアリエルのマス。"""
    cp = state["info"]["profile"]["combatPower"]
    return {
        p
        for p, node in state["B"][5].items()
        if node["type"] == "Stat"
        and [
            e.get("desc", "")
            for e in node.get("effectList") or ()
            if cpmodel.stat_cp(e.get("desc", ""), cp) is None
        ]
        == ["PvE回避 +5"]
    }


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


def _best_swap(state, raw, sets, boards, protected, original, removed_before, min_gain):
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
        if gain <= 0 or gain < min_gain:
            continue
        key = (gain / cost, gain, -len(moves) - len(path))
        if best is None or key > best[0]:
            trial = _added(state, reduced, path)
            if trial is not None:
                operations = list(moves) + [(b, q, _node_cost(state["B"][b][q])) for b, q in path]
                best = (key, trial, operations, gain)
    return best


def _grow(state, raw, sets, boards, budget, forbidden=()):
    result = _copy_sets(sets)
    operations = []
    remaining = max(0, budget)
    baseline = _score(state, raw, _global_sets(state, result))
    while remaining:
        best = None
        levels = _levels(state, raw, _global_sets(state, result))
        for cost, path in _paths(state, result, boards, levels, remaining, forbidden):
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


def plan(state, raw, boards=NORMAL_BOARDS, extra=20, *, min_gain=MIN_SWAP_GAIN):
    """現在予算のCP優先交換と、追加結晶での次の経路を返す。

    通常4盤は共有会計、アリエルとマルクタンは各専用結晶で独立に探索する。
    アスフェルの対人効果を微小なCP差のために失わないよう、PvP用の盤を維持する。
    """
    boards = tuple(dict.fromkeys(boards))
    if type(extra) is not int or extra < 0:
        raise ValueError("追加結晶は0以上の整数です")
    if isinstance(min_gain, bool) or not isinstance(min_gain, (int, float)) or min_gain < 0:
        raise ValueError("交換の最小CPは0以上の数値です")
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
            best = _best_swap(
                state,
                raw,
                current,
                active_boards,
                protected,
                original,
                removed_before,
                min_gain,
            )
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


def _route_targets(state, targets, *, sub_special=False):
    """外部計算の目標を検証し、盤順を正規化する。"""
    if not isinstance(targets, dict) or not targets:
        return None
    keys = set(targets)
    if keys == set(NORMAL_BOARDS):
        boards = NORMAL_BOARDS
    elif keys in ({5}, {6}, {7}):
        boards = tuple(keys)
    else:
        return None
    opened = set(state["C"].get("open_boards", state["B"]))
    normalized = {}
    for board in boards:
        positions = targets[board]
        if not isinstance(positions, set):
            return None
        if (board not in opened or (board == 6 and not sub_special)) and positions != state["S0"][board]:
            return None
        if any(
            not isinstance(position, tuple)
            or len(position) != 2
            or any(type(value) is not int for value in position)
            or position not in state["B"][board]
            for position in positions
        ):
            return None
        starts = {position for position, node in state["B"][board].items() if node["type"] == "Start"}
        if not starts or not starts <= positions or not bd.connected(state["B"][board], positions):
            return None
        normalized[board] = set(positions)
    return boards, normalized


def _tactical_value(node):
    """同程度のCPなら、火力・特化に関わるセルを途中状態へ先に残す。"""
    if node["type"] == "SkillLevel":
        return 4
    text = " ".join(effect.get("desc", "") for effect in node.get("effectList") or ())
    weights = (
        ("ダメージ増幅", 3),
        ("攻撃力", 3),
        ("クリティカル", 2),
        ("命中", 1),
    )
    return max((weight for word, weight in weights if word in text), default=0)


def _temporary_leaf(state, board, current, target, touched):
    """迂回中に結晶を借りる末端。両方の盤がつながり、最後に取り直せる位置に限る。"""
    nodes = state["B"][board]
    return min(
        (
            p
            for p in current & target
            if (board, p) not in touched
            and nodes[p]["type"] == "Stat"
            and not _unknown_node(state, board, p)
            and sum(q in current for q in bd.nb(p, nodes)) == 1
            and bd.connected(nodes, target - {p})
        ),
        key=lambda p: (_tactical_value(nodes[p]), _node_cost(nodes[p]), p),
        default=None,
    )


def _route_sequence(state, raw, boards, initial, target, baseline, prefer_stops, evasion=frozenset()):
    """停止点優先で試し、必要なら橋を外せるまで残高を貯める。"""
    current = _copy_sets(initial)
    swaps = []
    stops = []
    balance = 0
    touched = set()
    reserve = None
    surplus = 0
    while current != target:
        levels = _levels(state, raw, _global_sets(state, current))
        removable = []
        addable = []
        for board in boards:
            nodes = state["B"][board]
            exclusive = current[board] - target[board]
            removable_now = set()
            for position in sorted(exclusive):
                if position in evasion and not surplus:
                    continue
                if (board, position) in touched:
                    return None
                reduced = current[board] - {position}
                if not bd.connected(nodes, reduced):
                    continue
                removable_now.add(position)
                cost = _node_cost(nodes[position])
                loss = -_operation_gain(
                    state,
                    raw,
                    current,
                    removals=[(board, position)],
                    levels=levels,
                )
                removable.append(
                    (loss / cost, _tactical_value(nodes[position]), loss, board, position, cost)
                )
            for position in sorted(target[board] - current[board]):
                if position == reserve and (exclusive or len(target[board] - current[board]) > 1):
                    continue
                if (board, position) in touched and position != reserve:
                    return None
                if not any(neighbor in current[board] for neighbor in bd.nb(position, nodes)):
                    continue
                cost = _node_cost(nodes[position])
                if cost > balance:
                    continue
                gain = _operation_gain(
                    state,
                    raw,
                    current,
                    additions=[(board, position)],
                    levels=levels,
                )
                exact = cost == balance
                neighbors = [q for q in bd.nb(position, nodes) if q in current[board]]
                unlocks = 0
                # 既得側との接点が1つだけなら葉が増えるだけで、橋の迂回路にはならない。
                if len(neighbors) >= 2:
                    trial = set(current[board])
                    trial.add(position)
                    unlocks = sum(
                        bd.connected(nodes, trial - {other})
                        for other in exclusive - removable_now
                        if nodes[other]["type"] != "Start"
                    )
                addable.append(
                    (
                        (exact, unlocks) if prefer_stops else (unlocks, exact),
                        gain / cost,
                        _tactical_value(nodes[position]),
                        gain,
                        board,
                        position,
                        cost,
                    )
                )

        if addable and (prefer_stops or not removable):
            _, _, _, _, board, position, cost = max(addable)
            current[board].add(position)
            balance -= cost
            delta = cost
        elif removable:
            _, _, _, board, position, cost = min(removable)
            current[board].remove(position)
            balance += cost
            delta = -cost
        elif evasion and reserve is None:
            # 次の回避マスを先に取るため、必要時だけ共通の末端から一時的に返却。
            board = boards[0]
            reserve = _temporary_leaf(state, board, current[board], target[board], touched)
            if reserve is None:
                return None
            position = reserve
            current[board].remove(position)
            delta = -_node_cost(state["B"][board][position])
            balance -= delta
        else:
            return None
        if position in evasion:
            surplus += 1 if delta > 0 else -1
        touched.add((board, position))
        swaps.append((board, position, delta))
        if balance < 0 or not bd.connected(state["B"][board], current[board]):
            return None
        if balance == 0:
            gain = _score(state, raw, _global_sets(state, current)) - baseline
            stops.append((len(swaps), float(gain)))

    if balance != 0 or any(current[board] != target[board] for board in boards):
        return None
    return current, swaps, stops, touched


def _bridge(nodes, current, target):
    """現盤と目標の共通部分が分断されているとき、目標マスを通る最短の迂回を探す。"""
    shared = current & target
    todo = set(shared)
    routes = []
    grid = {p: nodes[p] for p in target}
    while todo:
        pending = [min(todo)]
        component = set()
        while pending:
            pos = pending.pop()
            if pos in todo:
                component.add(pos)
                todo.remove(pos)
                pending.extend(bd.nb(pos, grid))
        if component == shared:
            return []
        distances, previous = bd.dist_from(grid, component)
        for end in shared - component:
            path = bd.path(previous, component, end)[:-1]
            if path and shared.isdisjoint(path):
                routes.append((distances[end] - _node_cost(nodes[end]), path))
    return min(routes)[1] if routes else []


def _reroute_special(state, raw, board, initial, target, baseline):
    """旧経路が切れない時だけ既得の端を一時解除。迂回後は元のマスも取り直す。"""
    nodes = state["B"][board]
    current = set(initial)
    moves = []
    stops = []
    balance = 0
    touched = set()

    def move(pos):
        nonlocal balance
        price = _node_cost(nodes[pos])
        if pos in current:
            current.remove(pos)
            price = -price
        else:
            current.add(pos)
        balance -= price
        if balance < 0 or not bd.connected(nodes, current):
            raise ValueError("経路変更に必要な結晶か中央への接続が不足しています")
        moves.append((board, pos, price))
        touched.add((board, pos))
        if balance == 0:
            cells = _global_sets(state, {board: current})
            stops.append((len(moves), _score(state, raw, cells) - baseline))

    while current - target:
        removable = [p for p in current - target if bd.connected(nodes, current - {p})]
        if removable:
            move(min(removable, key=lambda p: (_tactical_value(nodes[p]), p)))
            continue
        path = _bridge(nodes, current, target)
        if not path:
            return None
        if sum(_node_cost(nodes[p]) for p in path) > balance:
            leaf = _temporary_leaf(state, board, current, target, touched)
            if leaf is None:
                return None
            move(leaf)
            continue
        for pos in path:
            move(pos)

    # ここから残りは追加のみ。目標の連結と同一予算は呼び出し側で確認済み。
    while current != target:
        edge = [p for p in target - current if any(q in current for q in bd.nb(p, nodes))]
        if not edge:
            return None
        move(max(edge, key=lambda p: (_tactical_value(nodes[p]), p)))
    if balance:
        return None
    return {board: current}, moves, stops, touched


def _route_impl(state, raw, targets, extra, *, sub_special=False):
    checked = _route_targets(state, targets, sub_special=sub_special)
    if checked is None:
        return None
    boards, target = checked
    opened = set(state["C"].get("open_boards", state["B"]))
    active = tuple(b for b in boards if b in opened)
    if not active or (boards == (6,) and not sub_special):
        return plan(state, raw, boards, extra)
    initial = {board: set(state["S0"][board]) for board in boards}
    if any(not bd.connected(state["B"][board], initial[board]) for board in boards):
        return None
    spent = _spent(state, initial, boards)
    if _spent(state, target, boards) != spent:
        return None

    # 同じPvE回避を先に確保できるサブのアリエルだけ、回避マスの位置を交換できる。
    evasion = set()
    if sub_special and boards == (5,):
        evasion = evasion_cells(state)
        if len(target[5] & evasion) < len(initial[5] & evasion):
            return None
        if not (initial[5] - target[5]) & evasion:
            evasion.clear()
    for board in boards:
        for position in initial[board] - target[board]:
            if position not in evasion and _unknown_node(state, board, position):
                return None

    baseline = _score(state, raw, _global_sets(state, initial))
    scheduled = _route_sequence(state, raw, boards, initial, target, baseline, True, evasion)
    if scheduled is None:
        scheduled = _route_sequence(state, raw, boards, initial, target, baseline, False, evasion)
    # 同じ目標に一時解除なしで到達できる場合は、外して取り直す手を省く。
    if len(boards) == 1 and (
        scheduled is None or (evasion and len(scheduled[1]) > len(initial[5] ^ target[5]))
    ):
        b = boards[0]
        detour = _reroute_special(state, raw, b, initial[b], target[b], baseline)
        if detour and (scheduled is None or len(detour[1]) < len(scheduled[1])):
            if not evasion or _keeps_evasion(detour[1], evasion):
                scheduled = detour
    if scheduled is None:
        return None
    current, swaps, stops, touched = scheduled
    if evasion and not _keeps_evasion(swaps, evasion):
        return None
    gain = _score(state, raw, _global_sets(state, current)) - baseline
    if sub_special:
        # 大きな合計同士を引いた誤差によって、途中値と最終値の整数表示が逆転するのを防ぐ。
        gain = round(gain, 8)
        stops = [(step, round(value, 8)) for step, value in stops]
    future, growth, future_gain, remaining = _grow(state, raw, current, active, extra, forbidden=touched)
    if any((board, position) in touched for board, position, _ in growth):
        return None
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


def _keeps_evasion(swaps, evasion):
    surplus = 0
    for _, position, delta in swaps:
        if position in evasion:
            surplus += 1 if delta > 0 else -1
            if surplus < 0:
                return False
    return True


def route(state, raw, targets, extra=20, *, sub_special=False):
    """検証済みの目標盤面へ、安全に中断できる操作順を作る。

    座標や予算が現在データと合わない場合、盤を変更せず ``None`` を返す。
    """
    if type(extra) is not int or extra < 0:
        return None
    try:
        if sub_special and (state["C"].get("k") == "nimeiya" or set(targets) not in ({5}, {6}, {7})):
            return None
        return _route_impl(state, raw, targets, extra, sub_special=sub_special)
    except (AssertionError, KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def sub_plan(state, raw, board, extra=20):
    """サブの特別盤を、既得の不明効果を保てる同予算の配置から選ぶ。"""
    if board not in (5, 6, 7) or state["C"].get("k") == "nimeiya":
        raise ValueError("サブキャラの特別盤を指定してください")
    group = (board,)
    result = plan(state, raw, group, extra, min_gain=0)
    nodes = state["B"][board]
    current = state["S0"][board]
    if result["locked"]:
        # 将来の最初の一手だけ。解放前の予算・CP・実行できる手順には足さない。
        if len(current) == 1 and nodes[next(iter(current))]["type"] == "Start":
            result["after_unlock"] = _grow(state, raw, {board: current}, group, 1)[1]
        return result
    if any(node["type"] not in ("Start", "Stat") for node in nodes.values()):
        return result

    cp = state["info"]["profile"]["combatPower"]

    def candidate(seed, pinned=frozenset()):
        cells = cpsolver.best(nodes, current, cp, board, seed=seed, pinned=pinned)
        if cells is None or not pinned <= cells:
            return None
        return route(state, raw, {board: cells}, extra, sub_special=True)

    # 解放済み0点や同じ目標でも経路を組み直し、外したマスは次の育成案から除外。
    seed = result["now"][board]
    trial = candidate(seed) if result["spent"] else None
    if not trial or trial["gain"] + 1e-7 < result["gain"]:
        trial = route(state, raw, {board: seed}, extra, sub_special=True)
    if trial and (trial["gain"] > 1e-7 or not trial["swaps"]):
        result = trial
    if board == 6 and result["swaps"]:
        pvp = frozenset(
            p for p in current if bd.eff(nodes[p]).startswith(("PvPダメージ増幅 ", "PvPダメージ耐性 "))
        )
        if not pvp <= result["now"][board]:
            alternative = candidate(current, pvp)
            if alternative and alternative["gain"] > 1e-7:
                result["pvp_keep"] = alternative
    return result
