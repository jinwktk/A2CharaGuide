"""現在の公式値から、少ない手数で済む確認済みの振り直しだけを再評価する。"""

from __future__ import annotations

from copy import deepcopy

import bd
import cpplan
from gdata import SKILL_COST, STIG_COST


# (盤, 行, 列, 変更後に開いているか, 保存データと照合する効果)
_BOARD = {
    "nimeiya": (
        (1, 8, 13, False, "火炎乱射 +1"),
        (1, 12, 11, True, "氷結 +1"),
    ),
    "nime": (
        (5, 12, 10, False, "ボス防御力 +30"),
        (5, 6, 10, False, "ボス攻撃力 +3"),
        (5, 6, 9, False, "PvE攻撃力 +3;PvE防御力 +30"),
        (5, 15, 8, True, "PvEダメージ増幅 +1.5%"),
    ),
    "nimeya": (
        (5, 2, 6, False, "クリティカル抵抗 +10"),
        (5, 6, 6, True, "クリティカル +10"),
    ),
    "nimeia": (
        (7, 6, 11, False, "クリティカル抵抗 +5"),
        (7, 9, 8, True, "追加防御力 +30"),
        (7, 7, 11, False, "HP +100"),
        (7, 9, 7, True, "追加命中 +5"),
        (7, 7, 10, False, "追加防御力 +30;追加命中 +5"),
        (7, 9, 6, True, "追加防御力 +30;クリティカル +5"),
        (7, 7, 9, False, "ガード +5"),
        (7, 8, 6, True, "クリティカル +5"),
    ),
}

# name: (現在の素Lv, 変更後の素Lv)
_SKILL = {
    "nimeiya": {"火の印": (10, 9), "火炎乱射": (10, 9), "極寒の風": (8, 10)},
}

# name: (現在Lv, 変更後Lv)
_STIGMA = {
    "azema": {"保護の光": (20, 15), "高潔な気": (15, 20)},
    "azeyma": {"分身": (15, 10), "全力": (10, 15)},
}


def _levels(state):
    return {skill["name"]: skill["base0"] for skill in state["skills"]}


def evaluate(key, state, model):
    """成立する短い案を ``(Allocation, 手順)`` で返す。前提が変われば表示しない。"""
    if key not in _SKILL and key not in _STIGMA and key not in _BOARD:
        return None

    raw = _levels(state)
    stigmas = dict(state["stig_cur"])
    boards = deepcopy(state["S0"])
    steps = []
    acquired = {
        row.get("name")
        for row in state.get("eq", {}).get("skill", {}).get("skillList", ())
        if row.get("acquired") == 1
    }
    if _STIGMA.get(key) and sum(level > 0 for level in stigmas.values()) > len(state.get("stig_equip", ())):
        # 配分済み技が枠数を超える時は、変更後の装着6技を公式値だけでは決められない。
        return None

    for name, (before, after) in _SKILL.get(key, {}).items():
        if name not in acquired or raw.get(name) != before:
            return None
        delta = SKILL_COST[before] - SKILL_COST[after]
        raw[name] = after
        steps.append(("素Lv", name, f"{before}→{after}", delta))
    if sum(SKILL_COST[level] for level in raw.values()) > state["sk0"]:
        return None

    for name, (before, after) in _STIGMA.get(key, {}).items():
        if name not in acquired or name not in state.get("stig_equip", ()) or stigmas.get(name) != before:
            return None
        delta = STIG_COST[before] - STIG_COST[after]
        stigmas[name] = after
        steps.append(("スティグマ", name, f"{before}→{after}", delta))
    if sum(STIG_COST[level] for level in stigmas.values()) > state["st0"]:
        return None

    balances = {}
    for board, row, col, final_open, effect in _BOARD.get(key, ()):
        pos = (row, col)
        if board not in state["C"]["open_boards"] or pos not in state["B"].get(board, {}):
            return None
        node = state["B"][board][pos]
        if bd.eff(node) != effect:
            return None
        current_open = pos in boards[board]
        if current_open == final_open:
            return None
        cost = bd.COST[node["grade"]]
        group = 1 if board <= 4 else board
        balance = balances.get(group, 0)
        if current_open:
            boards[board].remove(pos)
            balance += cost
            kind, delta = "外す", cost
        else:
            if not any(neighbor in boards[board] for neighbor in bd.nb(pos, state["B"][board])):
                return None
            boards[board].add(pos)
            balance -= cost
            kind, delta = "開ける", -cost
        if balance < 0 or not bd.connected(state["B"][board], boards[board]):
            return None
        balances[group] = balance
        steps.append((kind, f"{bd.BN[board]} {row}行{col}列", effect, delta))
    if any(balances.values()):
        return None

    result = cpplan.allocation(state, model, raw, stigmas, boards)
    if result.gain < 0 or result.boss < 0 or result.mob < 0:
        return None
    if result.gain == 0 and result.boss <= 0 and result.mob <= 0:
        return None
    return result, steps
