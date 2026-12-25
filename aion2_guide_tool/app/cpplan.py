"""現在の公式CPを基準に、同じ予算での振り直しと追加育成を分ける。"""

from __future__ import annotations

from copy import copy
from dataclasses import dataclass
from itertools import permutations, product
from math import isclose, isfinite

import bd
import boardstudy
import cpalloc
import cpboard
import cpgear
import cpsearch
import specialboard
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
        evasion = None
        for pos in target ^ before:
            node = state["B"][b][pos]
            if node["type"] != "Stat":
                continue
            for effect in node["effectList"]:
                value = stat_cp(effect["desc"], cp)
                if value is None:
                    if pos in before:
                        if b != 5 or effect["desc"] != "PvE回避 +5" or state["C"]["k"] == "nimeiya":
                            raise ValueError("CPが不明なマスは外せません")
                        if evasion is None:
                            evasion = cpboard.evasion_cells(state)
                        if pos not in evasion or len(target & evasion) < len(before & evasion):
                            raise ValueError("既得のPvE回避を減らせません")
                    continue
                gain += value if pos in target else -value
    # 係数の桁より細かい浮動小数点の誤差を除き、途中の表示と同じ丸め結果にする。
    return round(gain, 8)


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


def _power(state, model, raw, stigmas, boards, baseline):
    """丸める前の差で比較する。現在と同じ火力なら浮動小数点の除算誤差も0になる。"""
    trial = copy(model)
    trial.skbase = {s["name"]: raw[s["name"]] + s["g"] for s in state["skills"]}
    scores = synergy.scores(trial, boards, stigmas)
    return tuple(100 * (after - before) / before for after, before in zip(scores, baseline))


def allocation(state, model, raw, stigmas, boards):
    before_swap = levels(state, raw, state["S0"])
    shown = levels(state, raw, boards)
    skill_gain = score_skills(state, before_swap)
    board_gain = score_skills(state, shown) - skill_gain + stat_diff(state, boards)
    stigma_gain = score_stigmas(stigmas) - score_stigmas(state["stig_cur"])

    # 火力との両立を比較。装備だけを残して素Lvを入れ替え、共有モデルを汚さない。
    baseline = synergy.scores(model, state["S0"], state["stig_cur"])
    boss, mob = _power(state, model, raw, stigmas, boards, baseline)
    return Allocation(raw, stigmas, shown, skill_gain, stigma_gain, board_gain, boss, mob)


def _normal_plan(state, raw, extra):
    """1点の取りこぼしを先に戻せる場合、通常のCP案と同じ予算で比較する。"""
    base = cpboard.plan(state, raw, extra=extra)
    steps = (state.get("pnow") or {}).get("steps") or []
    profile = boardstudy.PROFILES.get(state["C"].get("k"), {})
    if not boardstudy.is_finish(profile, steps) or [s[2] for s in steps] != [1, -1]:
        return base
    moves = [(b, pos, -delta) for b, pos, delta, _ in steps]
    if any(b not in cpboard.NORMAL_BOARDS or state["B"][b][pos]["type"] != "Stat" for b, pos, _ in moves):
        return base
    target = {b: state["S1"][b] for b in cpboard.NORMAL_BOARDS}
    first = cpboard.route(state, raw, target, extra=0)
    if not first or first["swaps"] != moves or first["gain"] <= 0:
        return base
    corrected = {**state, "S0": {**state["S0"], **first["now"]}}
    rest = cpboard.plan(corrected, raw, extra=extra)
    gained = first["gain"] + rest["gain"]
    if gained <= base["gain"] + 1e-7:
        return base
    # 直した2マスを再び操作する経路は案内しない。
    touched = {(b, pos) for b, pos, _ in moves}
    if any((b, pos) in touched for b, pos, _ in rest["swaps"] + rest["growth"]):
        return base
    return {
        **rest,
        "swaps": moves + rest["swaps"],
        "stops": [(2, first["gain"])] + [(i + 2, gain + first["gain"]) for i, gain in rest["stops"]],
        "gain": gained,
        "one_point": first["gain"],
    }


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
        normal = _normal_plan(state, raw, extra=0)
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
        normal = _normal_plan(state, best, extra=EXTRA_CRYSTALS)
        shown = levels(state, best, normal["now"])
        bonus_by_name = {s["name"]: shown[s["name"]] - best[s["name"]] - s["g"] for s in state["skills"]}
        old_best = best
        consider(cpalloc.skills(state, bonus=bonus_by_name))
        if best is old_best:
            return best, normal


def meets_floor(boss, mob):
    return all(isfinite(value) and value >= 0 for value in (boss, mob))


def _candidates(state, plans, primary, kept) -> dict:
    normal, special = cpsearch.layouts(state, GROUPS, plans, primary.raw, kept)
    # Lvの順列はCPが同じ。盤との直積を全てメモリ上に展開せず、評価する時に開く。
    stigmas: dict[int, list[dict[str, int]]] = {}
    current = score_stigmas(state["stig_cur"])
    for trial in cpsearch.stigma_options(state, primary.stigmas, kept):
        stigmas.setdefault(score_stigmas(trial) - current, []).append(trial)
    # 特別盤にはスキルマスがないので、各区分の差を一度だけ算出できる。
    specials = []
    for sections in product(*special):
        cells = {b: positions for section in sections for b, positions in section.items()}
        specials.append((cells, stat_diff(state, cells)))
    by_gain: dict[int, list[tuple]] = {}
    for cells, raw in normal:
        skills = score_skills(state, levels(state, raw, cells))
        board = stat_diff(state, cells)
        for other, diff in specials:
            boards = {**cells, **other}
            gain = skills + round(board + diff)
            for points, trials in stigmas.items():
                total = gain + points
                if total >= 0:
                    by_gain.setdefault(total, []).append((raw, trials, boards))
    return by_gain


def _choose(candidates, power, *, skip=None):
    """推定CP順に両指数を計算。同じCPの候補を全て比べてから枝刈りする。"""
    best = rejected = None
    for gain in sorted(candidates, reverse=True):
        for raw, trials, boards in candidates[gain]:
            if skip is not None and skip(raw, boards):
                continue
            for stigmas in trials:
                pair = power(raw, stigmas, boards)
                if not all(map(isfinite, pair)):
                    continue
                score = gain, min(pair), sum(pair)
                if meets_floor(*pair):
                    if best is None or score > best[0]:
                        best = score, (raw, stigmas, boards)
                elif rejected is None or score > rejected[0]:
                    rejected = score, (raw, stigmas, boards)
        if best is not None:
            break
    return best[1] if best else None, rejected[1] if rejected else None


def _guarded(state, model, plans, primary, kept):
    baseline = synergy.scores(model, state["S0"], state["stig_cur"])

    def power(raw, stigmas, boards):
        return _power(state, model, raw, stigmas, boards, baseline)

    candidates = _candidates(state, plans, primary, kept)
    # 素Lvの再配分で交換順の評価が変わる。交換できない組み合わせだけを外して再選定する。
    blocked = []

    def skip(raw, boards):
        return any(
            raw == r and all(boards[b] == cells for b, cells in target.items()) for r, target in blocked
        )

    while True:
        pick, failed = _choose(candidates, power, skip=skip if blocked else None)
        fallback = pick is None
        if fallback:
            current = {n: lv for n, lv in state["stig_cur"].items() if lv}
            pick = ({s["name"]: s["base0"] for s in state["skills"]}, current, state["S0"])
        chosen = {}
        for name, group in GROUPS.items():
            target = {b: pick[2][b] for b in group}
            route = cpboard.route(state, pick[0], target, extra=EXTRA_CRYSTALS)
            if route is None:
                if fallback:
                    raise ValueError(f"{name}の現在の盤面を確認できません")
                blocked.append((pick[0], target))
                break
            chosen[name] = route
        else:
            break
    best = allocation(state, model, *pick)
    rejected = allocation(state, model, *failed) if failed else None
    if not meets_floor(best.boss, best.mob):
        raise ValueError("メインの火力指数を確認できません")
    excluded = rejected if rejected is not None and rejected.gain > best.gain else None
    return best, chosen, excluded


def _stages(state, model, main, plans):
    """火力を補う盤を先に動かす。各区分の完了時点を、既に変えた盤も含めて比較する。"""
    names = [name for name, plan in plans.items() if plan["swaps"]]
    cache = {}

    def stage(prefix):
        key = frozenset(prefix)
        if key not in cache:
            cells = dict(state["S0"])
            for name in prefix:
                cells.update(plans[name]["now"])
            cache[key] = allocation(state, model, main.raw, main.stigmas, cells)
        option = cache[key]
        return dict(
            name=prefix[-1] if prefix else "素Lv・スティグマ",
            gain=option.gain,
            boss=option.boss,
            mob=option.mob,
        )

    def rank(order):
        margins = [min(row["boss"], row["mob"]) for row in (stage(order[:i]) for i in range(1, len(order)))]
        return min(margins, default=0), sum(margins)

    order = max(permutations(names), key=rank)
    return list(order), [stage(order[:i]) for i in range(len(order) + 1)]


def _stop_power(state, model, main, plans, order):
    """画面で指定した順番まで反映済みとして、各区切りを公式の現在値と比較する。"""
    baseline = synergy.scores(model, state["S0"], state["stig_cur"])
    boards = dict(state["S0"])
    prior = 0.0
    for name in order or plans:
        route = plans[name]
        route["prior_gain"] = prior
        route["stop_power"] = {
            end: _power(state, model, main.raw, main.stigmas, {**boards, **cells}, baseline)
            for end, cells in cpsearch.checkpoints(state, route)
        }
        if order:
            boards.update(route["now"])
            prior += route["gain"]


def _special_stage(state, model, raw, stigmas, replacements):
    """公式のスキル・スティグマ・通常盤を固定した特別盤の累計値。"""
    boards = dict(state["S0"])
    boards.update(replacements)
    return allocation(state, model, raw, stigmas, boards)


def _stay_special_only(state, model, raw, stigmas, board, prior, *, locked=False):
    """付け替えを安全に案内できない特別盤を、累計値を保って維持する。"""
    current = set(state["S0"][board])
    single = _special_stage(state, model, raw, stigmas, {})
    cumulative = _special_stage(state, model, raw, stigmas, prior)
    return dict(
        now={board: current},
        future={board: set(current)},
        swaps=[],
        stops=[],
        growth=[],
        gain=0.0,
        future_gain=0.0,
        spent=cpboard._spent(state, {board: current}, (board,)),
        remaining=0,
        locked=locked,
        boss=single.boss,
        mob=single.mob,
        total_gain=cumulative.gain,
        total_boss=cumulative.boss,
        total_mob=cumulative.mob,
    )


def _asfel_special_only(state, model, raw, stigmas, prior):
    """PvP主要効果を変えず、MPとPvP回避の交換だけを厳密に照合する。"""
    board = 6
    moves = [
        (board, (1, 12), -3),
        (board, (2, 13), 1),
        (board, (3, 15), -2),
        (board, (9, 7), 1),
        (board, (9, 8), 1),
        (board, (7, 6), -1),
        (board, (1, 12), 3),
    ]
    nodes = state["B"].get(board)
    if not nodes or board not in set(state["C"].get("open_boards", state["B"])):
        return _stay_special_only(state, model, raw, stigmas, board, prior, locked=True)
    current = set(state["S0"][board])
    expected_effects = {
        (1, 12): ("Legend", "状態異常抵抗 +1%"),
        (2, 13): ("Common", "PvP防御力 +30"),
        (3, 15): ("Rare", "PvP攻撃力 +3;PvP防御力 +30"),
        (9, 7): ("Common", "PvP攻撃力 +3"),
        (9, 8): ("Common", "MP +50"),
        (7, 6): ("Common", "PvP回避 +3"),
    }
    board_id = nodes.get((8, 8), {}).get("boardId")
    if any(
        position not in nodes
        or nodes[position].get("type") != "Stat"
        or nodes[position].get("grade") != grade
        or nodes[position].get("boardId") != board_id
        or nodes[position].get("open") != int(position in current)
        or len(nodes[position].get("effectList") or ()) != len(effect.split(";"))
        or bd.eff(nodes[position]) != effect
        for position, (grade, effect) in expected_effects.items()
    ):
        return _stay_special_only(state, model, raw, stigmas, board, prior)
    before = {(1, 12), (3, 15), (7, 6)}
    state_at_nodes = current & expected_effects.keys()
    if state_at_nodes != before:
        return _stay_special_only(state, model, raw, stigmas, board, prior)
    target = set(current)
    balance = 0
    stops = []
    for index, (_, position, amount) in enumerate(moves, 1):
        node = nodes.get(position)
        if node is None or node["type"] == "Start" or bd.COST[node["grade"]] != abs(amount):
            return _stay_special_only(state, model, raw, stigmas, board, prior)
        if (position in target) != (amount < 0):
            return _stay_special_only(state, model, raw, stigmas, board, prior)
        if amount < 0:
            target.remove(position)
        else:
            target.add(position)
        balance -= amount
        if balance < 0 or not bd.connected(nodes, target):
            return _stay_special_only(state, model, raw, stigmas, board, prior)
        if balance == 0:
            stops.append((index, stat_diff(state, {board: target})))
    expected = {("MP", 50.0, False), ("PvP回避", -3.0, False)}
    if balance or set(specialboard.changes(nodes, current, target)) != expected:
        return _stay_special_only(state, model, raw, stigmas, board, prior)

    single = _special_stage(state, model, raw, stigmas, {board: target})
    cumulative = _special_stage(state, model, raw, stigmas, {**prior, board: target})
    if single.board_gain <= 0 or not meets_floor(cumulative.boss, cumulative.mob):
        return _stay_special_only(state, model, raw, stigmas, board, prior)
    return dict(
        now={board: target},
        future={board: set(target)},
        swaps=moves,
        stops=stops,
        growth=[],
        gain=single.board_gain,
        future_gain=0.0,
        spent=cpboard._spent(state, {board: target}, (board,)),
        remaining=0,
        locked=False,
        boss=single.boss,
        mob=single.mob,
        total_gain=cumulative.gain,
        total_boss=cumulative.boss,
        total_mob=cumulative.mob,
    )


def _special_only(state, model, plans):
    """今のスキルと通常盤のまま、7→5盤の各完了時に火力を保つCP最大案。"""
    raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
    stigmas = {name: level for name, level in state["stig_cur"].items() if level}
    options = cpsearch.special_layouts(state, GROUPS, plans, raw)
    ariel = []
    for section5 in options.get(5, ()):
        cells = section5[5]
        route = cpboard.route(state, raw, {5: cells}, extra=0)
        if route is not None:
            ariel.append((route, _special_stage(state, model, raw, stigmas, {5: cells})))
    candidates = []
    for section7 in options.get(7, ()):  # 火力を先に補う。
        marchutan = section7[7]
        route7 = cpboard.route(state, raw, {7: marchutan}, extra=0)
        if route7 is None:
            continue
        stage7 = _special_stage(state, model, raw, stigmas, {7: marchutan})
        if not meets_floor(stage7.boss, stage7.mob):
            continue
        for route5, single5 in ariel:
            final = _special_stage(state, model, raw, stigmas, {7: marchutan, 5: route5["now"][5]})
            if not meets_floor(final.boss, final.mob):
                continue
            score = (
                final.board_gain,
                min(final.boss, final.mob),
                final.boss + final.mob,
                -len(route7["swaps"]) - len(route5["swaps"]),
            )
            candidates.append((score, route7, stage7, route5, single5, final))
    if not candidates:
        return None
    _, route7, stage7, route5, single5, final = max(candidates, key=lambda item: item[0])
    result = {}
    for board, route, single, cumulative in (
        (7, route7, stage7, stage7),
        (5, route5, single5, final),
    ):
        result[board] = {
            **route,
            "boss": single.boss,
            "mob": single.mob,
            "total_gain": cumulative.gain,
            "total_boss": cumulative.boss,
            "total_mob": cumulative.mob,
        }
    route6 = _asfel_special_only(
        state,
        model,
        raw,
        stigmas,
        {7: route7["now"][7], 5: route5["now"][5]},
    )
    result[6] = route6
    return result


def _sub_special_only(state, model, plans):
    """サブの特別盤は全体案と同じ配置を使い、火力は現在の素Lv・装着で測り直す。"""
    raw = {skill["name"]: skill["base0"] for skill in state["skills"]}
    stigmas = {name: level for name, level in state["stig_cur"].items() if level}
    prior = {}
    result = {}
    for board in (5, 7, 6):
        route = plans[bd.BN[board]]
        single = _special_stage(state, model, raw, stigmas, route["now"])
        prior.update(route["now"])
        cumulative = _special_stage(state, model, raw, stigmas, prior)
        result[board] = {
            **route,
            "boss": single.boss,
            "mob": single.mob,
            "total_gain": cumulative.gain,
            "total_boss": cumulative.boss,
            "total_mob": cumulative.mob,
        }
    return result


def build(state, model):
    raw, normal = skill_and_board(state)
    current = state["S0"]
    guarded = state["C"]["k"] == "nimeiya"
    plans = {"通常4盤": normal}
    for name, group in GROUPS.items():
        if group != cpboard.NORMAL_BOARDS:
            plans[name] = (
                cpboard.plan(state, raw, group, EXTRA_CRYSTALS)
                if guarded
                else cpboard.sub_plan(state, raw, group[0], EXTRA_CRYSTALS)
            )
    boards = dict(current)
    for plan in plans.values():
        boards.update(plan["now"])
    selected = arrange_stigmas(state, model, boards, raw, cpalloc.stigmas(state))
    main = allocation(state, model, raw, selected, boards)
    kept = allocation(
        state, model, cpalloc.skills(state, protect=True), cpalloc.stigmas(state, protect=True), current
    )
    excluded = None
    order, stages = [], []
    if guarded:
        special_only = _special_only(state, model, plans)
        main, plans, excluded = _guarded(state, model, plans, main, kept)
        raw, selected = main.raw, main.stigmas
        boards = {b: cells for plan in plans.values() for b, cells in plan["now"].items()}
        order, stages = _stages(state, model, main, plans)
    else:
        special_only = _sub_special_only(state, model, plans)
    _stop_power(state, model, main, plans, order)
    if not isclose(sum(plan["gain"] for plan in plans.values()), main.board_gain, abs_tol=1e-5):
        raise ValueError("盤のステータスと表示Lvの合計が合いません")
    budget = cpalloc.stigma_budget(state)
    for option in (main, kept):
        if (
            sum(SKILL_COST[v] for v in option.raw.values()) > state["sk0"]
            or sum(STIG_COST[v] for v in option.stigmas.values()) > budget
        ):
            raise ValueError("確認済みの所持点を超える配分です")
    return dict(
        guarded=guarded,
        order=order,
        stages=stages,
        special_only=special_only,
        unconstrained=excluded,
        main=main,
        kept=kept,
        boards=plans,
        titles=titles(state["info"]),
        gear=cpgear.actions(state),
        next_stigma=next_stigma(selected, budget),
        stigma_only=allocation(
            state, model, {s["name"]: s["base0"] for s in state["skills"]}, selected, current
        ),
    )
