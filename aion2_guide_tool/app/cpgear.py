"""公式プロフィールから、表示戦闘力を上げる装備側の次手を作る。"""

from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path
from typing import Any

from cpmodel import skill_cp, stat_cp
from stats import stone_value


ROOT = Path(__file__).resolve().parent
ACCESSORIES = {
    "Necklace",
    "Earring1",
    "Earring2",
    "Ring1",
    "Ring2",
    "Bracelet1",
    "Bracelet2",
}
ARMOR_STONE_SLOTS = {
    "MainHand",
    "SubHand",
    "Torso",
    "Pants",
    "Helmet",
    "Shoulder",
    "Gloves",
    "Boots",
    "Cape",
}
GEAR_SLOTS = ARMOR_STONE_SLOTS | ACCESSORIES
SLOT_NAMES = {
    "MainHand": "武器",
    "SubHand": "ガーダー",
    "Torso": "上衣",
    "Pants": "ゲートル",
    "Helmet": "ヘルム",
    "Shoulder": "ショルダー",
    "Gloves": "グローブ",
    "Boots": "ブーツ",
    "Cape": "マント",
    "Necklace": "ネックレス",
    "Earring1": "イヤリングA",
    "Earring2": "イヤリングB",
    "Ring1": "リングA",
    "Ring2": "リングB",
    "Bracelet1": "ブレスレットA",
    "Bracelet2": "ブレスレットB",
    "Arcana1": "アルカナ1",
    "Arcana2": "アルカナ2",
    "Arcana3": "アルカナ3",
    "Arcana4": "アルカナ4",
    "Arcana5": "アルカナ5",
    "Arcana6": "アルカナ6",
}
MAGIC_PERCENT = {
    "戦闘速度",
    "再使用時間減少",
    "ダメージ増幅",
    "武器ダメージ増幅",
    "PvEダメージ増幅",
    "ボス ダメージ増幅",
    "クリティカル ダメージ増幅",
    "前方ダメージ増幅",
    "後方ダメージ増幅",
    "強打",
    "完璧",
    "多段ヒット的中",
    "ダメージ耐性",
    "武器ダメージ耐性",
    "PvEダメージ耐性",
}


def _item(key: str, slot: str) -> dict[str, Any]:
    path = ROOT / "items" / f"{key}_{slot}.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _number(value: Any) -> float | None:
    try:
        number = float(str(value).strip().rstrip("%"))
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _detail(key: str, row: dict[str, Any]) -> dict[str, Any]:
    """装備一覧と同じIDの詳細だけを使い、古い保存データを混ぜない。"""
    slot = row.get("slotPosName")
    if not isinstance(slot, str):
        return {}
    detail = _item(key, slot)
    return detail if row.get("id") and detail.get("id") == row["id"] else {}


def _desc(entry: dict[str, Any], magic: bool = False) -> str | None:
    name, value = entry.get("name"), str(entry.get("value", "")).strip()
    if not name or not value:
        return None
    if magic and name in MAGIC_PERCENT:
        number = _number(value)
        if number is None:
            return None
        # 情報室の生データは100で1%。すでに%が付く値は二重に変換しない。
        value = f"+{stone_value('AmplifyDamage', value):g}%"
    return f"{name} {value}" if value.startswith(("+", "-")) else f"{name} +{value}"


def _gear_limit(key: str, row: dict[str, Any]) -> tuple[int | None, int | None]:
    detail = _detail(key, row)
    maximum = _number(detail.get("maxEnchantLevel"))
    exceed = _number(detail.get("maxExceedEnchantLevel"))
    return (
        int(maximum) if maximum is not None else None,
        int(exceed) if exceed is not None else None,
    )


def _gear_action(key: str, equipment: list[dict[str, Any]]) -> tuple[str, str]:
    by_slot = {row.get("slotPosName"): row for row in equipment if isinstance(row, dict)}
    missing = [SLOT_NAMES[slot] for slot in ("MainHand", "SubHand") if slot not in by_slot]
    front: list[dict[str, Any]] = []
    for slot in ("MainHand", "SubHand"):
        row = by_slot.get(slot)
        if isinstance(row, dict):
            front.append(row)
    if missing:
        return (
            "装備強化",
            f"{'・'.join(missing)}を装着または公式データを更新してください。揃ったら武器・ガーダーの強化を最優先に比較します。",
        )

    def level(row):
        return _number(row.get("enchantLevel")) or 0

    def exceed_level(row):
        value = _number(row.get("exceedLevel"))
        return int(value) if value is not None else None

    limits = {row["slotPosName"]: _gear_limit(key, row) for row in front}
    front_texts = []
    for row in front:
        slot = row["slotPosName"]
        _, exceed_max = limits[slot]
        text = f"{SLOT_NAMES[slot]}+{int(level(row))}"
        if exceed_max:
            current = exceed_level(row)
            text += f"・突破{current}/{exceed_max}" if current is not None else f"・突破不明/{exceed_max}"
        front_texts.append(text)
    front_text = "、".join(front_texts)

    accessories = [row for row in equipment if row.get("slotPosName") in ACCESSORIES]
    low_acc = min(accessories, key=level) if accessories else None
    open_front = [
        row
        for row in front
        if limits[row["slotPosName"]][0] is not None and level(row) < limits[row["slotPosName"]][0]
    ]
    if open_front:
        target = min(open_front, key=level)
        maximum, _ = limits[target["slotPosName"]]
        next_text = f"{SLOT_NAMES[target['slotPosName']]}を通常強化上限+{maximum}まで優先"
    else:
        open_exceed = [
            row
            for row in front
            if limits[row["slotPosName"]][0] is not None
            and level(row) >= limits[row["slotPosName"]][0]
            and limits[row["slotPosName"]][1]
            and exceed_level(row) is not None
            and exceed_level(row) < limits[row["slotPosName"]][1]
        ]
        unknown_exceed = [
            row
            for row in front
            if limits[row["slotPosName"]][0] is not None
            and level(row) >= limits[row["slotPosName"]][0]
            and limits[row["slotPosName"]][1]
            and exceed_level(row) is None
        ]
        unknown_limit = [row for row in front if limits[row["slotPosName"]][0] is None]
        if open_exceed:
            target = min(open_exceed, key=lambda row: exceed_level(row) or 0)
            _, maximum = limits[target["slotPosName"]]
            current = exceed_level(target)
            next_text = (
                f"{SLOT_NAMES[target['slotPosName']]}の突破{(current or 0) + 1}段階目を次候補にし、"
                f"必要素材・費用を確認（現在{current}/{maximum}）"
            )
        elif unknown_exceed:
            names = "・".join(SLOT_NAMES[row["slotPosName"]] for row in unknown_exceed)
            next_text = f"{names}の突破段階が取得できないため、ゲーム内で完了状況を確認"
        elif unknown_limit:
            names = "・".join(SLOT_NAMES[row["slotPosName"]] for row in unknown_limit)
            next_text = f"{names}の強化上限が取得できないため、ゲーム内で次段階を確認"
        elif low_acc:
            acc_max, _ = _gear_limit(key, low_acc)
            next_text = (
                f"武器・ガーダーは通常強化・突破完了。次は{SLOT_NAMES[low_acc['slotPosName']]}"
                f"+{int(level(low_acc))}{f'／上限+{acc_max}' if acc_max is not None else ''}を比較"
            )
        else:
            next_text = "武器・ガーダーは通常強化・突破完了。次は装飾品を比較"
    return (
        "装備強化",
        f"現在は{front_text}。{next_text}してください。防具は同じ費用なら後回しです。",
    )


def _bind_action(key: str, equipment: list[dict[str, Any]], cp: int) -> tuple[str, str]:
    candidates = []
    incomplete = []
    for row in equipment:
        slot = row.get("slotPosName")
        if slot not in GEAR_SLOTS:
            continue
        detail = _detail(key, row)
        rate = _number(detail.get("soulBindRate"))
        if rate is not None and rate < 100:
            incomplete.append((rate, slot))
        for value in detail.get("subStats") or []:
            desc = _desc(value)
            score = stat_cp(desc, cp) if desc else None
            if score is not None:
                candidates.append((score, slot, desc))
    if not candidates:
        return (
            "魂刻印",
            "魂刻印の内訳を採点できません。ゲーム内の交換前後を見て、戦闘速度・威力・武器ダメージ増幅などを優先してください。",
        )
    score, slot, desc = min(candidates)
    rate_text = ""
    if incomplete:
        rate, rate_slot = min(incomplete)
        rate_text = (
            f"魂刻印完成度は{SLOT_NAMES.get(rate_slot, rate_slot)}の{rate:g}%が最低です。"
            "100%までの必要素材・費用をゲーム内で確認し、費用に見合う段階まで上げる候補です。"
        )
    return "魂刻印", (
        f"{rate_text}{SLOT_NAMES.get(slot, slot)}の「{desc}」は表示CPの弱い候補です。"
        "消す前にゲーム内表示で比較し、その部位の候補内で高CPの効果へ替えてください。"
        "全身では戦闘速度・威力・武器ダメージ増幅などが有力です。"
    )


def _arcana_action(key: str, equipment: list[dict[str, Any]]) -> tuple[str, str]:
    arcana = sorted(
        (row for row in equipment if str(row.get("slotPosName", "")).startswith("Arcana")),
        key=lambda row: row.get("slotPosName", ""),
    )
    if not arcana:
        return (
            "アルカナ",
            "装着を確認できません。ゲーム内で解放済みの枠と所持札を確認し、使える枠から埋めてください。"
            "各札の強化上限、セット効果、主神ステータスの節目を比較します。",
        )
    low = [row for row in arcana if (_number(row.get("enchantLevel")) or 0) < 5]
    if len(arcana) < 6:
        prefix = f"現在{len(arcana)}枠。6枠目までの空きを確認してください。"
        if not any(row["slotPosName"] == "Arcana6" for row in arcana):
            prefix += "天秤は新セットの懲罰・守護・不屈が対象です。"
    else:
        prefix = "6枠装着済み。"
    if low:
        levels = []
        for row in low:
            current = int(_number(row.get("enchantLevel")) or 0)
            maximum, _ = _gear_limit(key, row)
            if maximum is None:
                target = "上限はゲーム内確認"
            elif current < maximum:
                target = f"この札の上限Lv{maximum}へ"
            elif maximum < 5:
                target = f"この札は上限Lv{maximum}。上位等級でLv5を目標"
            else:
                target = "Lv5へ"
            levels.append(
                f"{SLOT_NAMES.get(row['slotPosName'], 'アルカナ')} {row.get('name', '不明')}Lv{current}（{target}）"
            )
        return (
            "アルカナ",
            f"{prefix}{'、'.join(levels)}。セットと主神ステータスを崩さない範囲で進めてください。",
        )
    return (
        "アルカナ",
        (
            f"{prefix}装着中の{len(arcana)}枚はすべてLv5到達済みです。"
            "次はセットと主神ステータスの上位段階を比較してください。"
        ),
    )


def mirror_case(state: dict[str, Any], shown: dict[str, int]) -> dict[str, int] | None:
    """実際に懲罰3・不屈2・守護の鏡+5の時だけ、唯一の懲罰の鏡+5と比較する。"""
    # Global ASのソーサラー用の鏡はこの5種から4技。調べた組み合わせ以外には広げない。
    pool = ("大地のローブ", "炎のローブ", "精気吸収", "強化の恩恵", "生気蒸発")
    if not all(name in shown for name in pool):
        return None
    rows = (state.get("eq", {}).get("equipment") or {}).get("equipmentList") or []
    cards = {
        r["slotPosName"]: r
        for r in rows
        if isinstance(r, dict)
        and str(r.get("slotPosName", "")).startswith("Arcana")
        and isinstance(r.get("name"), str)
    }
    row = cards.get("Arcana5", {})
    if (
        row.get("id") != 810530006
        or row.get("enchantLevel") != 5
        or sum(c.get("name", "").startswith("懲罰の") for c in cards.values()) != 3
        or sum(c.get("name", "").startswith("不屈の") for c in cards.values()) != 2
    ):
        return None
    detail = _detail(state["C"]["k"], row)
    old: dict[str, int] = {}
    for skill in detail.get("subSkills") or []:
        if not isinstance(skill, dict):
            return None
        name, level = skill.get("name"), skill.get("level")
        if name not in pool or name in old or type(level) is not int or not 1 <= level <= 4:
            return None
        old[name] = level
    if len(old) != 4:
        return None
    cp = state["info"]["profile"]["combatPower"]
    attack = stat_cp("PvE攻撃力 +100", cp)
    wisdom = stat_cp("知恵 +30", cp)
    fantasy = stat_cp("幻想 +30", cp)
    if attack is None or wisdom is None or fantasy is None:
        return None
    # 無条件な主神の差と、4セットが表示CPにも反映されたときの差を分離。
    base = [shown[n] - old.get(n, 0) for n in pool]
    if min(base) < 1:
        return None
    original = sum(skill_cp("Passive", shown[n]) for n in pool)
    differences = []
    for roll in product(range(5), repeat=5):
        if roll.count(0) == 1 and sum(roll) == 9:
            value = sum(skill_cp("Passive", v + extra) for v, extra in zip(base, roll))
            differences.append(value - original)
    return {
        "wisdom": round(wisdom - fantasy),
        "attack": round(attack),
        "min": min(differences),
        "max": max(differences),
        "evaporation": old.get("生気蒸発", 0),
    }


def _stone_candidate(
    key: str, equipment: list[dict[str, Any]], cp: int, slots: set[str]
) -> tuple[list[tuple[int, str]], list[tuple[float, str, str]]]:
    empty: list[tuple[int, str]] = []
    weak: list[tuple[float, str, str]] = []
    for row in equipment:
        slot = row.get("slotPosName")
        if slot not in slots:
            continue
        detail = _detail(key, row)
        stones = detail.get("magicStoneStat") or []
        capacity = _number(detail.get("magicStoneSlotCount"))
        if capacity is not None and len(stones) < capacity:
            empty.append((int(capacity) - len(stones), slot))
        for stone in stones:
            desc = _desc(stone, magic=True)
            score = stat_cp(desc, cp) if desc else None
            if score is not None and isinstance(slot, str) and desc is not None:
                weak.append((score, slot, desc))
    return empty, weak


def _stone_text(empty: list[tuple[int, str]], weak: list[tuple[float, str, str]], noun: str) -> str:
    if empty:
        _, slot = max(empty)
        return f"{noun}は{SLOT_NAMES.get(slot, slot)}に空きがあります。"
    if weak:
        _, slot, desc = min(weak)
        return f"{noun}は{SLOT_NAMES.get(slot, slot)}の「{desc}」が交換候補です。"
    return f"{noun}の内訳を採点できません。"


def _magic_action(key: str, equipment: list[dict[str, Any]], cp: int) -> tuple[str, str]:
    magic_empty, magic_weak = _stone_candidate(key, equipment, cp, ARMOR_STONE_SLOTS)
    spirit_empty, spirit_weak = _stone_candidate(key, equipment, cp, ACCESSORIES)
    magic_text = _stone_text(magic_empty, magic_weak, "武器・防具の魔石")
    spirit_text = _stone_text(spirit_empty, spirit_weak, "装飾品の霊石")
    attack = stat_cp("追加攻撃力 +10", cp)
    amp = stat_cp("ダメージ増幅 +1%", cp)
    example = ""
    if attack is not None and amp is not None and (magic_empty or magic_weak):
        loss = 0.0 if magic_empty else min(magic_weak)[0]
        example = (
            f"この枠に攻撃力+10を入れると差は約{attack - loss:+.0f}CP、"
            f"ダメージ増幅1%なら約{amp - loss:+.0f}CPです。"
        )
    return "魔石", (
        f"{magic_text}{example}{spirit_text}"
        "霊石は装飾品専用です。交換費用と実際に選べる効果をゲーム内で確認してください。"
    )


def _collection_action(eq: dict[str, Any]) -> tuple[str, str]:
    petwing = eq.get("petwing") or {}
    pet = petwing.get("pet") or {}
    wing = petwing.get("wing") or {}
    pet_text = f"{pet.get('name', '装着ペット')}Lv{pet.get('level', '?')}" if pet else "装着ペット不明"
    wing_name = wing.get("name") or "装着翼不明"
    wing_text = (
        "深淵の波の翼は装着済み"
        if wing_name == "深淵の波の翼"
        else f"現在は{wing_name}。深淵の波の翼を所持していれば比較"
    )
    return "翼・ペット理解度", (
        f"{wing_text}。装着ペットは{pet_text}。種族理解度は"
        "④PvE増幅・特殊④強打・⑦PvE耐性・①⑤貫通・③⑥⑨PvE命中を優先します。"
    )


def actions(state: dict[str, Any]) -> list[tuple[str, str]]:
    """7人共通の公式スナップショットから、短い読み取り専用の次手を返す。"""
    if not isinstance(state, dict):
        raise TypeError("stateは辞書です")
    char = state.get("C") or {}
    eq = state.get("eq") or {}
    info = state.get("info") or {}
    key = char.get("k")
    cp = (info.get("profile") or {}).get("combatPower")
    if not isinstance(key, str) or type(cp) is not int or cp <= 0:
        raise ValueError("キャラキーまたは公式戦闘力がありません")
    equipment = (eq.get("equipment") or {}).get("equipmentList") or []
    if not isinstance(equipment, list):
        equipment = []
    equipment = [row for row in equipment if isinstance(row, dict)]
    return [
        _gear_action(key, equipment),
        _bind_action(key, equipment, cp),
        _arcana_action(key, equipment),
        _magic_action(key, equipment, cp),
        _collection_action(eq),
    ]
