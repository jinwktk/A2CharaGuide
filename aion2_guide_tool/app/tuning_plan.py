"""公式の装備一覧と詳細を突き合わせ、職と実際の枠数からPvE調律の目標を作る。"""

from __future__ import annotations

import json
from pathlib import Path

from tuning_model import (
    NON_DAMAGE, PERCENT_STATS, STAT_KEYS, _key, _options, evaluate, weights, without_option,
)


# 代表装備のIDと数値幅。装備の強化後Lvではなく、同部位の元のアイテムLvで照合。
RANGES = json.loads(Path(__file__).with_name("tuning_ranges.json").read_text(encoding="utf-8"))
SLOTS = {
    "MainHand": "武器", "SubHand": "ガーダー", "Helmet": "頭", "Shoulder": "肩",
    "Torso": "胴", "Pants": "腰", "Gloves": "腕", "Cape": "マント", "Boots": "脚",
    "Earring1": "イヤリングA", "Earring2": "イヤリングB", "Necklace": "ネックレス",
    "Ring1": "指輪A", "Ring2": "指輪B", "Bracelet1": "ブレスレットA", "Bracelet2": "ブレスレットB",
}
# 防具・耳・首はパッシブ、指輪はアクティブ。採用率と抽選率を混ぜない。
PASSIVES = {
    "TEMPLAR": ("激昂", "侮辱の咆哮", "鉄壁防御"),
    "CHANTER": ("風の約束", "攻撃準備", "衝撃的中", "鼓舞の呪文"),
    "CLERIC": ("煌めく加護", "大地の恩恵", "神の恩恵", "治癒力強化"),
    "SORCERER": ("炎のローブ", "大地のローブ", "強化の恩恵"),
    "RANGER": ("集中の眼", "ハンターの決意", "ハンターの魂"),
    "FIGHTER": ("威勢", "暴走増幅", "衝撃的中", "巨大な怒り"),
}
RINGS = {
    "TEMPLAR": ("審判", "連続乱打", "懲罰", "猛烈な一撃"),
    "CHANTER": ("岩撃砕", "百裂撃", "回転撃", "撃破砕"),
    "CLERIC": ("断罪", "神聖な気", "霹靂", "苦痛の連鎖"),
    "SORCERER": ("地獄の火炎", "集中の祈願", "炎爆発", "炎の槍"),
    "RANGER": ("必中の矢", "狂風の矢", "鋭穿の矢", "速射"),
    "FIGHTER": ("暴走", "昇天打", "連環拳", "爆裂拳"),
}
PROTECT = {
    "TEMPLAR": {"ガード", "防御力", "受ける治癒量", "HP強化", "HP", "HP（基本能力）"},
    "CLERIC": {"治癒の光", "快癒の光輝", "再生の光", "暖かな加護", "神の加護"},
    "CHANTER": {"打撃砕", "快癒の呪文"},
    "RANGER": {"標的の矢", "狙撃", "破裂の矢", "正確", "クリティカル"},
    "FIGHTER": {"地面強打"},
    "SORCERER": {"炎の矢"},
}
# 既存の火力効果や便利枠を無理に外す提案はしない。
KEEP = {"戦闘速度", "武器ダメージ増幅", "ダメージ増幅", "クリティカルダメージ増幅",
        "強打", "攻撃力増加", "移動速度", "ダメージ耐性", "威力"}
BRACELET_GOALS = ("破壊[ジケル]", "幻想[カイジネル]", "知恵[ルミエル]", "死[トリニエル]")


def _goals(job, family):
    first, second = PASSIVES[job][:2]
    if family in ("MainHand", "SubHand"):
        return ("戦闘速度", "武器ダメージ増幅", "ダメージ増幅", "威力", "多段ヒット的中", "正確", "クリティカル")
    if family == "Bracelet":
        return BRACELET_GOALS
    if family == "Ring":
        return (*RINGS[job], "クリティカル", "威力", "攻撃力")
    head = "受ける治癒量" if job == "TEMPLAR" else "クリティカル"
    goals = {
        "Helmet": ("攻撃力増加", first, "強打", head),
        "Shoulder": ("クリティカルダメージ増幅", first, "クリティカル", "強打"),
        "Torso": ("ダメージ増幅", "クリティカル", first, "攻撃力", "完璧"),
        "Pants": ("ダメージ耐性", "攻撃力増加", "クリティカル", first, "攻撃力", "完璧"),
        "Gloves": ("戦闘速度", first, second, "クリティカル"),
        "Cape": ("攻撃力増加", first, "強打", "クリティカル"),
        "Boots": ("移動速度", first, "クリティカル", "攻撃力"),
        "Earring": ("移動速度", first, "クリティカル", second),
        "Necklace": ("戦闘速度", first, "クリティカル", "威力"),
    }
    extra = ("威力", "正確") if family in ("Necklace", "Earring") else ()
    return tuple(dict.fromkeys((*goals[family], *PASSIVES[job], *extra, "攻撃力", "クリティカル")))


def _source(options, targets, job, levels, active, model=None, board=None):
    """複数の当たりを同じ不要枠で待つ。保護したい効果は火力順の候補に戻さない。"""
    excluded = KEEP | PROTECT[job] | set(PASSIVES[job]) | set(RINGS[job])
    choices = {}
    reason = "現在の主力・役割用の効果を維持。ほかの部位を先に調律"
    for name, (value, display) in options.items():
        if name in targets:
            continue
        if name in active and value.startswith("Lv"):
            current = levels.get(name)
            if not current:
                continue
            after = current - int(value[2:])
            if any(after < threshold <= current for threshold in (8, 12, 16, 20)):
                reason = f"{name}がLv{current}→{after}になり、特化を失うため維持"
                continue
        if name in excluded:
            continue
        if name in ("命中", "正確"):
            tier = 5
        elif name in ("MP", "MP自然回復", "飛行力", "知識", "HP自然回復", "抵抗の恩恵"):
            tier = 0
        elif name in ("HP", "HP（基本能力）", "防御力"):
            tier = 2
        elif name in NON_DAMAGE:
            tier = 1
        elif name in STAT_KEYS or name in PERCENT_STATS:
            tier = 3
        elif value.startswith("Lv") and name in levels:
            tier = 4
        else:
            # 条件付きの前方・後方攻撃力や未知の効果を、損失ゼロと扱わない。
            continue
        choices.setdefault(tier, []).append(name)
    if not choices:
        return "", reason
    candidates = choices[min(choices)]
    if len(candidates) == 1 or model is None:
        return candidates[0], reason
    # 同じ優先度の候補は、取り外し後に残る火力が最大のものを選ぶ。
    scores = {}
    for name in candidates:
        trial = without_option(model, options[name][1])
        if trial is not None:
            scores[name] = trial.ev(board)
    return (max(scores, key=scores.__getitem__) if scores else ""), reason


def _cost_note(name, options, levels):
    if not name:
        return ""
    value = options[name][0]
    if value.startswith("Lv") and name in levels:
        level = levels[name]
        note = f"{name}はLv{level}→{level - int(value[2:])}。"
        if name == "抵抗の恩恵":
            note += "精神系・衝撃系の抵抗が下がります。"
        return note
    if name in ("HP", "HP（基本能力）", "ガード", "回避", "防御力"):
        return "被ダメージが厳しい相手では今の効果を残してください。"
    if name in ("命中", "正確"):
        return "交換後にもミスとパリィを確認してください。"
    if name == "状態異常抵抗":
        return "状態異常を防ぎたい相手では今の効果を残してください。"
    return ""


def _group(slot, equipped, item, char, levels, active, original, model=None, board=None):
    family = slot.rstrip("12")
    job = char["cls"]
    goals = _goals(job, family)
    future = "交換先で狙う効果は" + "・".join(goals[:3]) + "。"
    base = dict(slot=slot, label=SLOTS[slot], item="", currentItem="", currentOptions=[],
                status="missing", targets=[], hint="公式の装備情報を更新してください。")
    if equipped is None:
        return dict(base, status="unequipped", hint=future)
    if not isinstance(equipped, dict) or not isinstance(equipped.get("name"), str) or not equipped["name"].strip():
        return base
    base["currentItem"] = equipped["name"]
    if not isinstance(item, dict) or not item.get("id") or not isinstance(item.get("name"), str):
        return base
    if item["id"] != equipped.get("id") or _key(item["name"]) != _key(equipped["name"]):
        return dict(base, status="changed")
    base.update(itemId=item["id"], item=item["name"], grade=item.get("gradeName", ""), level=item.get("level"))
    options = _options(item)
    base["currentOptions"] = [display for _, display in options.values()]
    count = item.get("subStatCount")
    if (type(count) is int and count == 0) or item.get("subStatRandom") is False:
        return dict(base, status="fixed", hint=future)
    if type(count) is not int or count < 1 or not options or item.get("subStatRandom") is not True:
        return base
    rows = [*(item.get("subStats") or []), *(item.get("subSkills") or [])]
    added = sum(row.get("added") is True for row in rows)
    maximum = item.get("subSkillCountMax")
    if maximum is not None and (type(maximum) is not int or len(item.get("subSkills", [])) > maximum):
        return base
    if len(options) != count + added or added > 1:
        return base
    if item.get("grade") not in ("Unique", "Epic") or char.get("locked"):
        return dict(base, status="later", hint=future)
    table = RANGES[family].get(str(base["level"]), {})
    base["reference"] = table.get("reference")
    # にめいやの既存の目標順は引き継ぐ。新しい装備に以前の交換元・数値幅を流用しない。
    if original:
        goals = tuple(dict.fromkeys((*[t["name"] for t in original["targets"]], *goals)))
    limit = len(options)
    if limit > len(goals):
        return base
    targets = []
    for priority, name in enumerate(goals[:limit], 1):
        target = dict(name=name, priority=min(priority, 3))
        if name in table:
            target["range"] = table[name]
        if name in levels:
            level = levels[name]
            target["note"] = f"表示Lv{level}→{level + 1}。" if level < 26 else "表示Lvの上限を確認。"
            if name in active and level + 1 in (8, 12, 16, 20):
                target["note"] += "特化の選択肢が増えます。"
        elif name not in weights(slot):
            target["hold"] = "この職のスキル情報を確認できないため保留"
        targets.append(target)

    base.pop("status")
    base["targets"] = targets
    base["source"], base["reason"] = _source(options, set(goals[:limit]), job, levels, active, model, board)
    base["costNote"] = _cost_note(base["source"], options, levels)
    hints = []
    if added:
        hints.append(f"追加の1枠を含めて{limit}枠。")
    if not table:
        hints.append("この装備Lvの数値幅は未確認。能力値はゲーム内の候補を確認してください。")
    keep = [n for n in options if n != base["source"]]
    if keep:
        hints.append("今回残す効果は" + "・".join(keep) + "。")
    if base["source"] and sum(n not in options for n in goals[:limit]) > 1:
        hints.append("どれか1つが付いたら公式データを更新。")
    base["hint"] = "".join(hints)
    return base


def build(st, items, model, main_plan=None):
    char = st["C"]
    eq = st["eq"]
    equipped = {row["slotPosName"]: row for row in eq.get("equipment", {}).get("equipmentList", [])
                if isinstance(row, dict) and row.get("slotPosName") in SLOTS}
    skills = [s for s in eq.get("skill", {}).get("skillList", []) if isinstance(s, dict) and s.get("name")]
    levels = {s["name"]: s["skillLevel"] for s in skills
              if s.get("category") in ("Active", "Passive") and type(s.get("skillLevel")) is int}
    active = {s["name"] for s in skills if s.get("category") == "Active"}
    old = {g["slot"]: g for g in main_plan["gear"]} if main_plan and char["k"] == "nimeiya" else {}
    groups = [_group(slot, equipped.get(slot), items.get(slot), char, levels, active, old.get(slot), model, st["S0"])
              for slot in SLOTS]
    return evaluate({"gear": groups}, items, winter_level=levels.get("冬の束縛"), model=model, board=st["S0"])
