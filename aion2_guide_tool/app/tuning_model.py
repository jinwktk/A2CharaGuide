"""公式装備の追加オプションだけを調律の目標と照合する。"""

import re
from copy import copy


# Global版の能力値グループ内の重み。通常は能力値80%・職スキル20%と仮定。
# https://aion2maps.com/guides/stat-lines/ と各装備の aion2.gaming.tools の表を照合。
WEAPON = {
    "戦闘速度": 4, "武器ダメージ増幅": 4, "ダメージ増幅": 2, "状態異常的中": 4,
    "多段ヒット的中": 6, "威力": 6, "正確": 7, "攻撃力": 7, "クリティカル": 7,
    "ガード": 7, "前方攻撃力": 7, "後方攻撃力": 7, "クリティカル攻撃力": 8,
    "命中": 8, "HP": 8, "MP": 8,
}
ARMOR = {
    "状態異常抵抗": 3, "敏捷": 4, "HP（基本能力）": 4, "意志": 4, "攻撃力": 4,
    "クリティカル": 5, "命中": 5, "防御力": 5, "回避": 5, "後方防御力": 5,
    "前方防御力": 5, "クリティカル防御力": 6, "クリティカル抵抗": 6,
    "ガード": 6, "HP": 6, "MP": 6, "HP自然回復": 6, "MP自然回復": 6,
}
# 部位ごとに先頭は3%、ほかの5種類は各1.2%。
SPECIAL = {
    "Helmet": ("受ける治癒量", "強打", "攻撃力増加", "鉄壁", "完璧抵抗", "武器ダメージ耐性"),
    "Shoulder": ("クリティカルダメージ増幅", "強打", "再生", "防御力増加", "鉄壁貫通", "完璧抵抗"),
    "Torso": ("ダメージ増幅", "完璧", "再生", "防御力増加", "強打抵抗", "武器ダメージ耐性"),
    "Pants": ("ダメージ耐性", "完璧", "攻撃力増加", "鉄壁", "強打抵抗", "多段ヒット抵抗"),
    "Gloves": ("戦闘速度", "完璧", "再生", "防御力増加", "鉄壁貫通", "多段ヒット抵抗"),
    "Cape": ("クリティカルダメージ耐性", "強打", "攻撃力増加", "鉄壁", "武器ダメージ耐性", "鉄壁貫通"),
    "Boots": ("移動速度", "完璧", "再生", "防御力増加", "完璧抵抗", "鉄壁貫通"),
}
ACCESSORY = {
    "威力": 2, "正確": 2, "知識": 2, "攻撃力": 6, "クリティカル": 6, "命中": 6,
    "防御力": 6, "回避": 6, "飛行力": 6, "クリティカル抵抗": 9, "ガード": 9,
    "HP": 9, "MP": 9, "HP自然回復": 10, "MP自然回復": 10,
}
BRACELET = {
    "正義[ネザカン]", "自由[バイゼル]", "幻想[カイジネル]", "生命[ユスティエル]",
    "破壊[ジケル]", "死[トリニエル]", "知恵[ルミエル]", "運命[マルクタン]",
}
STAT_KEYS = {
    "クリティカル": "crit", "攻撃力": "baseAtk", "攻撃力増加": "atkPct", "完璧": "perfect",
    "強打": "hard", "戦闘速度": "speed", "ダメージ増幅": "amp", "クリティカルダメージ増幅": "critAmp",
    "武器ダメージ増幅": "wAmp", "多段ヒット的中": "multi", "クリティカル攻撃力": "critAtk",
    "防御力": "defense",  # テンプラーの戦場の旗で攻撃力にも関係する
}
# この分は stats.collect がプロフィールの statSecondList から加算済み。変化分だけ動かす。
PERCENT_STATS = {
    "威力": "atkPct", "正確": "critPct", "破壊[ジケル]": "atkPct", "死[トリニエル]": "critPct",
    "幻想[カイジネル]": "cdr", "知恵[ルミエル]": "hard", "正義[ネザカン]": "perfect",
}
NON_DAMAGE = {
    "命中", "後方防御力", "前方防御力", "状態異常抵抗", "受ける治癒量", "HP自然回復",
    "MP自然回復", "HP", "HP（基本能力）", "MP", "回避", "ガード", "クリティカル抵抗",
    "飛行力", "ダメージ耐性", "移動速度", "クリティカル防御力", "クリティカルダメージ耐性",
    "強打抵抗", "武器ダメージ耐性", "多段ヒット抵抗", "完璧抵抗", "再生", "意志", "敏捷",
    "知識", "状態異常的中", "生命[ユスティエル]", "運命[マルクタン]",
}


def weights(slot):
    if slot in ("MainHand", "SubHand"):
        return WEAPON
    if slot.startswith("Bracelet"):
        return dict.fromkeys(BRACELET, 12.5)
    if slot.startswith("Ring"):
        return {**ACCESSORY, **dict.fromkeys(("クリティカル抵抗", "ガード", "HP", "MP"), 9.5)}
    if slot.startswith("Earring"):
        return {**ACCESSORY, "移動速度": 2}
    if slot == "Necklace":
        return {**ACCESSORY, "戦闘速度": 2}
    if slot in SPECIAL:
        first, *extra = SPECIAL[slot]
        return {**ARMOR, first: 3, **dict.fromkeys(extra, 1.2)}
    return {}


def _key(value):
    # 公式では「クリティカル ダメージ増幅」のように語間に空白が入る。
    return "".join(str(value or "").split())


def _effect_name(display):
    return _key(re.sub(r"\s+(?:Lv)?[+-]?\d+(?:\.\d+)?%?$", "", display))


def _stat_name(row):
    # 基本能力のCONと固定値のHPMaxが、同じ「HP」で併存する装備がある。
    return "HP（基本能力）" if row.get("id") == "CON" else _key(row.get("name"))


def _options(item):
    options = {}
    for field, prop in (("subStats", "value"), ("subSkills", "level")):
        rows = item.get(field, [])
        if not isinstance(rows, list):
            return {}
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                    or not _key(row["name"])):
                return {}
            name = "HP（基本能力）" if row.get("id") == "CON" else row["name"]
            key = _stat_name(row)
            value = row.get(prop)
            if key in options or not re.fullmatch(r"\+?\d+(?:\.\d+)?%?", str(value)):
                return {}
            if prop == "level" and (type(value) is not int or not 1 <= value <= 26):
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

    # 現物から選んだ1枠で未取得のどれかを狙う。手動で1つ取ったら、同じ枠は次の更新を待つ。
    if "source" in gear:
        source = options.get(gear["source"])
        for target, _ in missing:
            if source:
                target["replace"] = source[1]
            else:
                target["hold"] = gear["reason"]
        return result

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
                      if n in ("抵抗の恩恵", "防御力") or (n in NON_DAMAGE and n != "命中")), None)
        if attack and spare:
            result["keep"] = attack["replace"]
            attack["replace"] = spare["replace"]
    return result


def _roll_chance(slot, item, name, skill, replace=""):
    # 現物の全効果（選択中の1枠も含む）が重複しない前提。魔石は含めない。
    bracelet = slot.startswith("Bracelet")
    if skill:
        if bracelet:
            return None
        pool = 12 if slot.startswith("Ring") or slot in ("MainHand", "SubHand") else 10
        skills = item.get("subSkills") or []
        if any(_key(s["name"]) == name for s in skills):
            return None
        count = len(skills)
        maximum = item.get("subSkillCountMax")
        replacing_skill = any(_key(s["name"]) == _effect_name(replace) for s in skills)
        if type(maximum) is int and count + 1 - int(replacing_skill) > maximum:
            return None
        remaining = pool - count
        return .2 / remaining if remaining > 0 else None
    table = weights(slot)
    stats = [_stat_name(s) for s in item.get("subStats") or []]
    if name not in table or name in stats or any(s not in table for s in stats):
        return None
    remaining = 100 - sum(table[s] for s in stats)
    share = 1 if bracelet else .8
    return share * table[name] / remaining if remaining >= table[name] else None


def _change_stat(base, name, delta):
    if name in PERCENT_STATS:
        key = PERCENT_STATS[name]
        delta /= 10
    elif name in STAT_KEYS:
        key = STAT_KEYS[name]
    else:
        return False
    base[key] = base.get(key, 0) + delta
    return True


def without_option(model, display):
    """公式値に触れず、交換元1枠だけを外したモデルを作る。"""
    trial = copy(model)
    trial.base = model.base.copy()
    trial.skbase = model.skbase.copy()
    match = re.fullmatch(r"(.+?)\s+(Lv)?\+?(\d+(?:\.\d+)?)%?", display)
    if not match:
        return None
    old, level, value = match.groups()
    if level:
        if old not in trial.skbase or not value.isdigit() or int(value) > trial.skbase[old]:
            return None
        trial.skbase[old] -= int(value)
    elif not _change_stat(trial.base, _key(old), -float(value)) and _key(old) not in NON_DAMAGE:
        return None

    return trial


def _swap_gain(model, board, baseline, target):
    """同じボス・盤面・装着で1枠だけ変更する。公式の現在値と基準クリ率は固定。"""
    trial = without_option(model, target["replace"])
    if trial is None or baseline <= 0:
        return None
    name = target["name"]
    if name in trial.skbase:
        trial.skbase[name] += 1
    elif "range" not in target or not _change_stat(trial.base, name, target["range"][0]):
        return None
    return round(100 * (trial.ev(board) / baseline - 1), 2)


def _reprice(group, item, target, model, board, baseline):
    name = target["name"]
    chance = _roll_chance(group["slot"], item, name, name in model.skbase, target["replace"])
    gain = _swap_gain(model, board, baseline, target)
    target.update(chance=chance, gain=gain)
    if name in NON_DAMAGE:
        target["hold"] = "耐久・移動用の候補。必要な場面で選び、火力順には含めません"
    elif name in STAT_KEYS and "range" not in target:
        target["hold"] = "この部位・装備Lvの数値幅を確認できないため保留"
    elif gain is None or chance is None:
        target["hold"] = "現装備での火力差か抽選率を試算できないため保留"
    elif gain <= 0:
        target["hold"] = "試算で対ボス火力の上昇を確認できないため保留"
    else:
        target["priority"] = 1 if gain >= 2.5 else 2 if gain >= 1 else 3
    if "range" in target:
        low, high = target["range"]
        unit = "" if name in ("クリティカル", "攻撃力", "威力", "正確") or name in BRACELET else "%"
        target["note"] = f"{name} {low}〜{high}{unit}の下限で試算。" + target.get("note", "")


def evaluate(plan, items, *, winter_level=None, model=None, board=None):
    result = [gear if "status" in gear else _match(gear, items.get(gear["slot"])) for gear in plan["gear"]]
    baseline = model.ev(board) if model is not None else None
    for group in result:
        for target in group["targets"]:
            if not target["replace"] or target.get("hold"):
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
