"""現在の公式CPを基準に、同じ予算での振り直しと追加育成を分ける。"""

from __future__ import annotations

from copy import copy
from dataclasses import dataclass
from itertools import permutations
from math import isclose

import bd
import cpalloc
import cpboard
import cpgear
import synergy
from cpmodel import skill_cp, stat_cp, stigma_cp
from gdata import SKILL_COST, STIG_COST

# 公式プロフィールには装着中のタイトルだけがある。天族の装着効果は
# https://aion2armory.com/ja-jp/titles/achievement-{ID} と情報室で確認。
# 所持中に常時有効な効果を装着の差分へ重ねない。
TITLES = {
    "Attack": (
        (
            13010021,
            "種族のしがらみから逃れた",
            "全種族の理解度Lv10",
            ("PvEダメージ増幅 +4.5%", "追加攻撃力 +34", "クリティカル +68"),
        ),
    ),
    "Defense": (
        (
            13050011,
            "空間を支配する者",
            "翼を25個収集",
            ("追加防御力 +340", "HP +1000", "PvEダメージ耐性 +4.5%"),
        ),
        (13051009, "英雄の歩み", "英雄級の遠征名画6種", ("PvE防御力 +570", "ダメージ耐性 +4%", "HP +1000")),
        (
            12030003,
            "ベルテロンの聖者",
            "ベルテロンのモノリスLv30",
            ("追加防御力 +300", "ダメージ耐性 +3%", "ガード +100"),
        ),
    ),
    "Etc": (
        (
            13050009,
            "ああ、着る服がない",
            "外形を700個収集",
            ("戦闘速度 +3.5%", "HP自然回復 +42", "再使用時間減少 +3.5%"),
        ),
    ),
}
EXTRA_CRYSTALS = 20
GROUPS = {"通常4盤": (1, 2, 3, 4), **{bd.BN[b]: (b,) for b in (5, 6, 7)}}


def titles(info):
    cp = info["profile"]["combatPower"]
    title_data = info.get("title")
    rows = title_data.get("titleList") if isinstance(title_data, dict) else None
    worn = {
        row["equipCategory"]: row
        for row in rows or []
        if isinstance(row, dict) and row.get("equipCategory") in TITLES
    }
    result = {}
    for slot, items in TITLES.items():
        row = worn.get(slot, {})
        effects = [
            entry["desc"] if isinstance(entry, dict) and isinstance(entry.get("desc"), str) else "効果不明"
            for entry in row.get("equipStatList") or []
        ]
        values = [stat_cp(effect, cp) for effect in effects]
        unknown = [effect for effect, value in zip(effects, values) if value is None]
        known = sum(value for value in values if value is not None)
        candidates = []
        for id_, name, requirement, stats in items:
            if row.get("id") == id_ or row.get("name") == name:
                continue
            weights = [stat_cp(effect, cp) for effect in stats]
            if None in weights:
                raise ValueError(f"{name}の係数が不足しています")
            total = sum(w for w in weights if w is not None)
            # 現装着に未知効果があれば、この差は数値化できた部分だけの比較。
            delta = total - known if effects else None
            candidates.append((id_, name, requirement, stats, total, delta))
        result[slot] = dict(
            current=row.get("name") if isinstance(row.get("name"), str) else None,
            effects=effects,
            known=known,
            unknown=unknown,
            options=sorted(candidates, key=lambda item: -item[4]),
        )
    return result


def levels(state, raw, boards):
    """全通常スキルの表示Lvを、装備・盤・素の3つから求める。"""
    result = {s["name"]: raw[s["name"]] + s["g"] for s in state["skills"]}
    for board in GROUPS["通常4盤"]:
        for pos in boards[board]:
            node = state["B"][board][pos]
            if node["type"] == "SkillLevel":
                for effect in node["effectList"]:
                    name, _, amount = effect["desc"].rpartition(" +")
                    if name in result:
                        result[name] += int(amount)
    return result


def score_skills(state, shown):
    return sum(skill_cp(s["cat"], shown[s["name"]]) - skill_cp(s["cat"], s["d0"]) for s in state["skills"])


def score_stigmas(stigmas):
    return sum(stigma_cp(level) for level in stigmas.values())


def next_stigma(stigmas, budget):
    """1技を次の節目へ。別の1技の端数を回しても既得の自動効果は失わない。"""
    candidates = []
    for name, lv in stigmas.items():
        if lv >= 20:
            continue
        for other, old in stigmas.items():
            trial = dict(stigmas)
            if other != name:
                trial[other] = max(1, old // 5 * 5)
            trial[name] = (lv // 5 + 1) * 5
            used = sum(STIG_COST[v] for v in trial.values())
            if budget < used <= 390:
                candidates.append((used - budget, trial))
    return min(candidates, key=lambda item: (item[0], -score_stigmas(item[1])), default=None)


def arrange_stigmas(state, model, boards, raw, levels_by_name):
    """同じLv構成なら変更量の少ない割り振りを優先し、同点でPvE指数を比較する。"""
    current = {name: lv for name, lv in state["stig_cur"].items() if lv}
    if levels_by_name == current or not levels_by_name:
        return levels_by_name
    learned = {
        s["name"] for s in state["eq"]["skill"]["skillList"] if s["category"] == "Dp" and s["acquired"]
    }
    pools = [tuple(levels_by_name)]
    if (
        len(current) == len(levels_by_name)
        and current.keys() <= learned
        and current.keys() != levels_by_name.keys()
    ):
        pools.append(tuple(current))
    # 6枠なので同じ6技の並べ替えは最大720通り。CP・点数は変えない。
    layouts = sorted(set(permutations(levels_by_name.values())))
    candidates = []
    for names in pools:
        for order in layouts:
            trial = dict(zip(names, order))
            if "破滅のシールド" in levels_by_name and trial.get("破滅のシールド", 0) < 15:
                continue
            distance = sum(abs(trial.get(n, 0) - current.get(n, 0)) for n in trial.keys() | current.keys())
            candidates.append((distance, trial))
    minimum = min(distance for distance, _ in candidates)
    test = copy(model)
    test.skbase = {s["name"]: raw[s["name"]] + s["g"] for s in state["skills"]}
    base = synergy.scores(model, state["S0"], current)
    return max(
        (trial for distance, trial in candidates if distance == minimum),
        key=lambda trial: sum(synergy.ratio(synergy.scores(test, boards, trial), base)),
    )


def stat_diff(state, boards):
    """差分に現れるマスだけを合算。無関係な未知の既得効果は両辺で相殺される。"""
    cp = state["info"]["profile"]["combatPower"]
    gain = 0.0
    for b, target in boards.items():
        before = state["S0"][b]
        for pos in target ^ before:
            node = state["B"][b][pos]
            if node["type"] != "Stat":
                continue
            for effect in node["effectList"]:
                value = stat_cp(effect["desc"], cp)
                if value is None:
                    if pos in before:
                        raise ValueError("CPが不明なマスは外せません")
                    continue
                gain += value if pos in target else -value
    return gain


@dataclass
class Allocation:
    raw: dict[str, int]
    stigmas: dict[str, int]
    shown: dict[str, int]
    skill_gain: int
    stigma_gain: int
    board_gain: float
    boss: float
    mob: float

    @property
    def gain(self):
        return self.skill_gain + self.stigma_gain + round(self.board_gain)


def allocation(state, model, raw, stigmas, boards):
    before_swap = levels(state, raw, state["S0"])
    shown = levels(state, raw, boards)
    skill_gain = score_skills(state, before_swap)
    board_gain = score_skills(state, shown) - skill_gain + stat_diff(state, boards)
    stigma_gain = score_stigmas(stigmas) - score_stigmas(state["stig_cur"])

    # 火力との両立を比較。装備だけを残して素Lvを入れ替え、共有モデルを汚さない。
    baseline = synergy.scores(model, state["S0"], state["stig_cur"])
    trial = copy(model)
    trial.skbase = {s["name"]: raw[s["name"]] + s["g"] for s in state["skills"]}
    boss, mob = synergy.ratio(synergy.scores(trial, boards, stigmas), baseline)
    return Allocation(raw, stigmas, shown, skill_gain, stigma_gain, board_gain, boss - 100, mob - 100)


def skill_and_board(state):
    """表示Lvの節目に必要な素Lvと盤の組を候補化し、実際に払える経路だけ再採点する。"""
    initial = cpalloc.skills(state)
    base = {s["name"]: s["b0"] for s in state["skills"]}
    seen = set()
    best_score = None
    best = initial

    def consider(raw):
        nonlocal best_score, best
        signature = tuple(raw.items())
        if signature in seen:
            return
        seen.add(signature)
        # 仮定したスキルマスをここに渡さない。毎回、公式の現盤から探索し直す。
        normal = cpboard.plan(state, raw, extra=0)
        skill_gain = score_skills(state, levels(state, raw, state["S0"]))
        score = (round(skill_gain + normal["gain"], 6), skill_gain, -len(normal["swaps"]))
        if best_score is None or score > best_score:
            best_score, best = score, raw

    consider(initial)
    for s in state["skills"]:
        if s["cat"] != "Active":
            continue
        name = s["name"]
        start = initial[name] + s["g"] + s["b0"]
        for bonus in range(s["b0"] + 1, s["bmax"] + 1):
            if any(start < target <= 10 + s["g"] + bonus for target in (12, 16, 20)):
                consider(cpalloc.skills(state, bonus={**base, name: bonus}))

    # 例：盤でLv16を超えると、他の技の素Lv1段を回すだけでさらに100CP伸びる。
    while True:
        normal = cpboard.plan(state, best, extra=EXTRA_CRYSTALS)
        shown = levels(state, best, normal["now"])
        bonus_by_name = {s["name"]: shown[s["name"]] - best[s["name"]] - s["g"] for s in state["skills"]}
        old_best = best
        consider(cpalloc.skills(state, bonus=bonus_by_name))
        if best is old_best:
            return best, normal


def build(state, model):
    raw, normal = skill_and_board(state)
    current = state["S0"]
    plans = {"通常4盤": normal}
    for name, group in GROUPS.items():
        if group != cpboard.NORMAL_BOARDS:
            plans[name] = cpboard.plan(state, raw, group, EXTRA_CRYSTALS)
    boards = dict(current)
    for plan in plans.values():
        boards.update(plan["now"])
    selected = arrange_stigmas(state, model, boards, raw, cpalloc.stigmas(state))
    main = allocation(state, model, raw, selected, boards)
    kept = allocation(
        state, model, cpalloc.skills(state, protect=True), cpalloc.stigmas(state, protect=True), current
    )
    if not isclose(sum(plan["gain"] for plan in plans.values()), main.board_gain, abs_tol=1e-5):
        raise ValueError("盤のステータスと表示Lvの合計が合いません")
    for option in (main, kept):
        if (
            sum(SKILL_COST[v] for v in option.raw.values()) > state["sk0"]
            or sum(STIG_COST[v] for v in option.stigmas.values()) > state["st0"]
        ):
            raise ValueError("公式の使用点を超える配分です")
    additional = max(0, state["C"]["declared"]["stig"] - state["st0"])
    return dict(
        main=main,
        kept=kept,
        boards=plans,
        titles=titles(state["info"]),
        gear=cpgear.actions(state),
        additional=additional,
        next_stigma=next_stigma(selected, state["st0"]),
        with_extra=arrange_stigmas(state, model, boards, raw, cpalloc.stigmas(state, additional))
        if additional
        else {},
    )
