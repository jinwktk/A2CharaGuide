"""公式装備の追加オプションだけを調律の目標と照合する。"""

import re


def _key(value):
    # 公式では「クリティカル ダメージ増幅」のように語間に空白が入る。
    return "".join(str(value or "").split())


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
        name = re.sub(r"\s+(?:Lv)?[+-]?\d+(?:\.\d+)?%?$", "", hint)
        candidate = options.pop(_key(name), None)
        if candidate:
            target["replace"] = candidate[1]
        else:
            unresolved.append(target)
    if len(unresolved) == 1 and len(options) == 1:
        unresolved[0]["replace"] = next(iter(options.values()))[1]
    return result


def evaluate(plan, items, *, winter_level=None):
    result = [_match(gear, items.get(gear["slot"])) for gear in plan["gear"]]
    for group in result:
        for target in group["targets"]:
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
