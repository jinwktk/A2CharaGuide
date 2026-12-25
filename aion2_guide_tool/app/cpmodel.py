"""表示戦闘力の増減。公式の総戦闘力や戦闘中のDPSを再現する式ではない。

りずありす「CP計算式を解説！」2026-12-23、0:53 / 3:23 / 3:52 / 9:08
https://youtu.be/WSTg9c9X_rk
小数値とCP帯による補間は動画の参考資料 Loseii（Global版）で照合。
https://www.loseii.com/aion2-planner/#method
"""

import re
from functools import lru_cache
from typing import Optional

from gdata import STIG_COST


def skill_cp(category: str, level: int) -> int:
    """表示Lvで比較。装備や盤からの加算分は呼び出し側で一度だけ足す。"""
    if level < 0:
        raise ValueError("表示Lvが負です")
    if category == "Active":
        milestones = 400 * (level >= 12) + 800 * (level >= 16) + 800 * (level >= 20)
        return 100 * (level + max(level - 16, 0)) + milestones
    if category == "Passive":
        return 100 * (level + max(level - 14, 0) + max(level - 20, 0))
    raise ValueError(f"未知のスキル種別 {category}")


def stigma_cp(level: int) -> int:
    """ポイント分に、到達済みの全段階のボーナスを加える。"""
    if level not in STIG_COST:
        raise ValueError("スティグマはLv0〜20です")
    steps = level // 5
    return 100 * STIG_COST[level] + 250 * steps * (steps + 1)


@lru_cache(maxsize=32)
def _weights(cp: int) -> dict[str, float]:
    """本人の公式CPに固定した、常時有効な能力値1または1%あたりの推定差。"""
    k = cp / 1000
    speed = 20 + 1.57 * k
    attack_pct = max(20, 3.15 * k - 59)
    defense_pct = max(15, 0.6 * k - 19.5)
    resist = min(190, 51 + 0.495 * k)
    crit_pct = 28 + 0.17 * k
    precision = 6.8 + 0.0177 * k
    accuracy = 5.86 + 0.0041 * k
    attack = 8.1 + 0.074 * k
    defense = 0.19 + 0.00335 * k
    return {
        "攻撃力": attack,
        "追加攻撃力": attack,
        "最大攻撃力": 3.9 + 0.037 * k,
        "PvE攻撃力": 9.4 + 0.036 * k,
        "ボス攻撃力": 4.4 + 0.017 * k,
        "クリティカル": 7 + 0.004 * k,
        "命中": accuracy,
        "追加命中": accuracy,
        "PvE命中": accuracy,
        "貫通": 2,
        "防御力貫通": 2,
        "攻撃力増加%": attack_pct,
        "クリティカル増加%": crit_pct,
        "再使用時間減少%": 300,
        "移動速度%": 300,
        "戦闘速度%": speed,
        "強打%": speed,
        "PvEダメージ増幅%": speed * 0.66,
        "ダメージ増幅%": speed * 0.645,
        "武器ダメージ増幅%": speed * 0.6,
        "ボスダメージ増幅%": speed * 0.31,
        "クリティカルダメージ増幅%": speed * 0.3,
        "前方ダメージ増幅%": speed * 0.3,
        "後方ダメージ増幅%": speed * 0.3,
        "多段ヒット的中%": speed * 0.26,
        "完璧%": speed * 0.2,
        "防御力": defense,
        "追加防御力": defense,
        "防御力増加%": defense_pct,
        "PvE防御力": 0.2,
        "ボス防御力": 0.1,
        "クリティカル防御力": 0.107,
        "ダメージ耐性%": resist,
        "武器ダメージ耐性%": resist,
        "PvEダメージ耐性%": resist,
        "クリティカルダメージ耐性%": resist / 2,
        "ボスダメージ耐性%": resist * 0.67,
        "HP": 0.164 + 0.00016 * k,
        "MP": 0.256,
        "HP増加%": 19.4 + 0.049 * k,
        "HP自然回復": 0.13,
        "MP自然回復": 0.5,
        "ガード": 0.85,
        "回避": 0.8,
        "追加回避": 0.8,
        "クリティカル抵抗": 1.05,
        "強打抵抗%": 88,
        "完璧抵抗%": 19.7,
        "鉄壁%": 13.3 + 0.12 * k,
        "鉄壁貫通%": 14.8,
        "再生%": 6.3 + 0.062 * k,
        "威力": attack_pct / 10,
        "正確": precision,
        "敏捷": 0.7,
        "前方攻撃力": 5,
        "後方攻撃力": 5,
        "クリティカル攻撃力": 5.1 + 0.0014 * k,
        "前方防御力": 0.107,
        "後方防御力": 0.107,
        "破壊": attack_pct / 10 + 2,
        "知恵": speed / 10 + 15,
        "時間": speed / 10 + 8.8,
        "幻想": 31.5,
        "空間": 30.5,
        "正義": defense_pct / 10 + speed * 0.02,
        "死": crit_pct / 10 + 2,
        "生命": 1.94 + 0.0049 * k + (6.3 + 0.062 * k) / 10,
        "運命": 0.7 + (13.3 + 0.12 * k) / 10,
        "自由": precision - crit_pct / 10 + 0.1,
    }


@lru_cache(maxsize=8192)
def stat_cp(desc: str, cp: int) -> Optional[float]:
    """公式の効果文を1行ずつ採点する。未知の効果を価値ゼロと扱わない。"""
    if not isinstance(desc, str) or type(cp) is not int or cp <= 0:
        return None
    match = re.fullmatch(r"(.+?)\s*\+([0-9]+(?:\.[0-9]+)?)(%?)", desc.strip())
    if not match:
        return None
    stat, amount, unit = match.groups()
    name = re.sub(r"\[[^\[\]]+\]$", "", "".join(stat.split())) + unit
    if name.startswith("PvP") or name in {
        "状態異常的中%",
        "状態異常抵抗%",
        "多段ヒット抵抗%",
        "飛行力",
        "意志",
        "知識",
    }:
        return 0.0
    weight = _weights(cp).get(name)
    if weight is None:
        return None
    return weight * float(amount)
