"""公式装備の追加オプションだけを調律の目標と照合する。"""

import re
from copy import copy


# Global版の1枠の重み（%）。能力値80%・スキル20%を別々に抽選すると仮定。
# https://aion2maps.com/guides/stat-lines/  実際の調律確率はゲーム内の表示を優先。
ARMOR = {
    "攻撃力": 3.2, "クリティカル": 4, "命中": 4, "後方防御力": 4, "防御力": 4,
    "受ける治癒量": 2.4, "クリティカルダメージ増幅": 2.4, "ダメージ増幅": 2.4,
    "ダメージ耐性": 2.4, "戦闘速度": 2.4, "移動速度": 2.4, "状態異常抵抗": 2.4,
    "強打": .96, "攻撃力増加": .96, "完璧": .96,
}
ACCESSORY = {
    "威力": 1.6, "正確": 1.6, "知識": 1.6, "移動速度": 1.6, "戦闘速度": 1.6,
    "攻撃力": 4.8, "クリティカル": 4.8, "命中": 4.8, "防御力": 4.8,
    "回避": 4.8, "飛行力": 4.8, "クリティカル抵抗": 7.2, "ガード": 7.2,
    "HP": 7.2, "MP": 7.2, "HP自然回復": 8, "MP自然回復": 8,
}
STAT_KEYS = {"クリティカル": "crit", "攻撃力": "baseAtk", "攻撃力増加": "atkPct",
             "完璧": "perfect", "強打": "hard", "戦闘速度": "speed",
             "ダメージ増幅": "amp", "クリティカルダメージ増幅": "critAmp"}
NON_DAMAGE = {"命中", "後方防御力", "防御力", "状態異常抵抗", "受ける治癒量",
              "HP自然回復", "MP自然回復", "HP", "MP", "回避", "ガード",
              "クリティカル抵抗", "飛行力", "ダメージ耐性", "移動速度"}


def _key(value):
    # 公式では「クリティカル ダメージ増幅」のように語間に空白が入る。
    return "".join(str(value or "").split())


def _effect_name(display):
    return _key(re.sub(r"\s+(?:Lv)?[+-]?\d+(?:\.\d+)?%?$", "", display))


def _options(item):
    options = {}
    for field, prop in (("subStats", "value"), ("subSkills", "level")):
        rows = item.get(field, [])
        if not isinstance(rows, list):
            return {}
        for row in rows:
            if not isinstance(row, dict) or not _key(row.get("name")):
                return {}
            name = row["name"]
            key = _key(name)
            value = row.get(prop)
            if value in (None, "") or key in options:
                return {}
            display = f"Lv{value}" if prop == "level" else str(value)
            options[key] = (display, f"{name} {display}")
    return options


def _match(gear, item):
    item = item if isinstance(item, dict) else {}
    current = str(item.get("name") or "")
    targets = [dict(t, value="", replace="") for t in gear["targets"]]
    result = dict(gear, currentItem=current, targets=targets, status="missing")
    if not current:
        return result
    if _key(current) != _key(gear["item"]):
        result["status"] = "changed"
        return result

    options = _options(item)
    if not options or len(options) < len(targets):
        return result
    result["status"] = "ok"
    missing = []
    for target, original in zip(targets, gear["targets"]):
        option = options.pop(_key(target["name"]), None)
        if option:
            target["value"] = option[0]
        else:
            missing.append((target, original.get("replace", "")))

    # 目標に含まれるオプションをすべて除いてから、交換元を名前で照合する。
    unresolved = []
    for target, hint in missing:
        candidate = options.pop(_effect_name(hint), None)
        if candidate:
            target["replace"] = candidate[1]
        else:
            unresolved.append(target)
    if len(unresolved) == 1 and len(options) == 1:
        unresolved[0]["replace"] = next(iter(options.values()))[1]

    # 片方を取得するまでは、攻撃力を残して同じ枠で両方を狙う。
    # 外れを引いた後も火力に影響しない効果を優先し、命中は個別に判定する。
    if gear["slot"] == "Earring1" and {t["name"] for t, _ in missing} == {"クリティカル", "炎のローブ"}:
        sources = {_effect_name(t["replace"]): t for t, _ in missing}
        attack = sources.get("攻撃力")
        spare = next((t for n, t in sources.items()
                      if n == "抵抗の恩恵" or (n in NON_DAMAGE and n != "命中")), None)
        if attack and spare:
            result["keep"] = attack["replace"]
            attack["replace"] = spare["replace"]
    return result


def _roll_chance(slot, item, name, skill):
    # 外す1枠も含め、現物に付いている効果を抽選候補から除く。魔石は対象外。
    if skill:
        pool = 12 if slot.startswith("Ring") else 10
        remaining = pool - len(item.get("subSkills", []))
        return .2 / remaining if remaining > 0 else None
    weights = ACCESSORY if slot.startswith(("Earring", "Necklace")) else ARMOR
    stats = [_key(s["name"]) for s in item.get("subStats", [])]
    if name not in weights or any(s not in weights for s in stats):
        return None
    remaining = 80 - sum(weights[s] for s in stats)
    return .8 * weights[name] / remaining if remaining >= weights[name] else None


def _swap_gain(model, board, baseline, target):
    """同じボス・盤面・装着で1枠だけ変更する。公式の現在値と基準クリ率は固定。"""
    trial = copy(model)
    trial.base = model.base.copy()
    trial.skbase = model.skbase.copy()
    match = re.fullmatch(r"(.+?)\s+(Lv)?\+?(\d+(?:\.\d+)?)%?", target["replace"])
    if not match or baseline <= 0:
        return None
    old, level, value = match.groups()
    if level:
        if old not in trial.skbase or not value.isdigit() or int(value) > trial.skbase[old]:
            return None
        trial.skbase[old] -= int(value)
    elif _key(old) in STAT_KEYS:
        key = STAT_KEYS[_key(old)]
        trial.base[key] = trial.base.get(key, 0) - float(value)
    elif _key(old) not in NON_DAMAGE:
        return None

    name = target["name"]
    if name in trial.skbase:
        trial.skbase[name] += 1
    elif "range" in target and name in STAT_KEYS:
        key = STAT_KEYS[name]
        trial.base[key] = trial.base.get(key, 0) + target["range"][0]
    else:
        return None
    return round(100 * (trial.ev(board) / baseline - 1), 2)


def _reprice(group, item, target, model, board, baseline):
    name = target["name"]
    chance = _roll_chance(group["slot"], item, name, name in model.skbase)
    gain = _swap_gain(model, board, baseline, target)
    target.update(chance=chance, gain=gain)
    if gain is None or chance is None:
        target["hold"] = "現装備での火力差か抽選率を試算できないため保留"
    elif gain <= 0:
        target["hold"] = "交換しても対ボス火力が上がらないため保留"
    else:
        target["priority"] = 1 if gain >= 2.5 else 2 if gain >= 1 else 3
    if "range" in target:
        low, high = target["range"]
        unit = "" if name in ("クリティカル", "攻撃力") else "%"
        target["note"] = f"{name} {low}〜{high}{unit}の下限で試算。" + target.get("note", "")


def evaluate(plan, items, *, winter_level=None, model=None, board=None):
    result = [_match(gear, items.get(gear["slot"])) for gear in plan["gear"]]
    baseline = model.ev(board) if model is not None else None
    for group in result:
        for target in group["targets"]:
            if not target["replace"]:
                continue
            if model is not None:
                _reprice(group, items[group["slot"]], target, model, board, baseline)
            match = re.fullmatch(r"冬の束縛 Lv(\d+)", target["replace"])
            if not match:
                continue
            if type(winter_level) is not int or winter_level < 1:
                target["hold"] = "冬の束縛の表示Lvが未確認。公式データを更新"
            elif winter_level - int(match[1]) < 16:
                target["hold"] = (
                    f"交換で冬の束縛がLv{winter_level}→{winter_level - int(match[1])}。"
                    "他の装備や盤面でLv16を維持できるまで保留"
                )
    return result
