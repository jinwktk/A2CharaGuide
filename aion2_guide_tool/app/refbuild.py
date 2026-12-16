# -*- coding: utf-8 -*-
"""他プレイヤーのビルド（参考ビルド）に合わせたスティグマの装着とLv。

出典の「装着する5つ」と「上げる順」を steps に写し、所持点の範囲で上から順に取る。
取得していないスティグマの段は飛ばす。先頭の Lv1 の段は5枠を必ず埋めるためのもの。Lvは特化が開く 5・10・15・20 を目標にし、
点が足りない段は届くLvまで上げて、残りを次の段へ回す。
"""
from __future__ import annotations

Step = tuple[str, int]

REF: dict[str, dict] = {
    'CHANTER': dict(
        src='ユスティエル上位チャンター6人の公式データ（2026-12-12取得: 不敗20が6/6、マルクタン20と疾風20が5/6、疾走は3/6、守護の祝福6/6）／inven「스킬 특화 · 스티그마 우선 순위 (모든 클래스)」（2026-12-11更新）／inven 하구「호법성 PVE 종합 가이드」',
        rule='不敗のマントラ20 → 疾風の権能15 → マルクタンの怒り10 → 疾走のマントラ10 → 疾風の権能20 → マルクタンの怒り20。5枠目はキャラごとに選び、残りの点数を振る',
        steps=[('マルクタンの怒り', 1), ('疾走のマントラ', 1), ('滅火', 1),
               ('不敗のマントラ', 20), ('疾風の権能', 15), ('マルクタンの怒り', 5), ('疾走のマントラ', 5),
               ('マルクタンの怒り', 10), ('疾走のマントラ', 10), ('疾風の権能', 20), ('マルクタンの怒り', 20),
               ('疾走のマントラ', 20), ('滅火', 20)]),
    'TEMPLAR': dict(
        src='ユスティエル上位テンプラー5人の公式データ（2026-12-12取得: 破滅のシールド20が4/5。PvE寄りの1人は 神の懲罰・挑発・破滅のシールド・戦場の旗が20）／inven「스킬 특화 · 스티그마 우선 순위 (모든 클래스)」（2026-12-11更新）／inven 조각난개념「수호성 스킬 정리(PVE)」',
        rule='破滅のシールド・神の懲罰・高潔の甲冑・戦場の旗を15にして挑発も維持。高潔の甲冑で激昂と侮辱の咆哮を強化する。確定ガードを優先する戦闘では高潔の甲冑を保護のシールドと同じLvで交換。次は破滅のシールド20を目指す',
        steps=[('挑発', 1), ('破滅のシールド', 15), ('神の懲罰', 15), ('高潔の甲冑', 15), ('戦場の旗', 15),
               ('挑発', 5), ('破滅のシールド', 20), ('挑発', 10), ('挑発', 15), ('神の懲罰', 20),
               ('高潔の甲冑', 20), ('戦場の旗', 20), ('挑発', 20)]),
    'CLERIC': dict(
        src='ユスティエル上位クレリック6人の公式データ（2026-12-12取得: 大地の懲罰20が6/6、増幅の祈り20が5/6、保護の光は3/6）／inven 소티메리「치유성 PVE 종합 가이드」（2026-04: 保護の光は15で足りる、大地の懲罰は20で効果時間2倍）',
        rule='保護の光15 → 大地の懲罰20 → 増幅の祈り15。保護の光は15で止め、その分を大地の懲罰20へ。残りは高潔な気とユスティエルの権能',
        steps=[('増幅の祈り', 5), ('高潔な気', 5), ('ユスティエルの権能', 1),
               ('保護の光', 15), ('大地の懲罰', 15), ('大地の懲罰', 20), ('増幅の祈り', 10), ('増幅の祈り', 15),
               ('ユスティエルの権能', 5), ('高潔な気', 10), ('増幅の祈り', 20), ('ユスティエルの権能', 20),
               ('保護の光', 20), ('高潔な気', 20)]),
    'SORCERER': dict(
        src='ユスティエル上位ソーサラー7人の公式データ（2026-12-12取得: 元素強化20が7/7、冷気暴風・火の障壁・遅延爆発20が6/7、5枠目は鋼鉄のバリア4/7・氷河強打3/7。7人中5人が343点）／mobalytics「Aion 2 Sorcerer Hellfire PvE Build」',
        rule='元素強化20 → 遅延爆発20 → 火の障壁20 → 冷気暴風20 → 5枠目（PvEは氷河強打、守り重視なら鋼鉄のバリア）を16。上位とほぼ同じ形',
        steps=[('元素強化', 20), ('遅延爆発', 20), ('火の障壁', 20), ('冷気暴風', 20), ('氷河強打', 16), ('氷河強打', 20)]),
}

# 上位プレイヤーが共通で取っていて、こちらに無い通常盤のマス（2026-12-12 の比較）。将来案で、火力計算より先にこの順で開ける。
# 効果文の先頭で照合（「ダメージ耐性 +」は「クリティカル ダメージ耐性」と区別する）。
TOP_NODES: dict[str, list[str]] = {
    'TEMPLAR': ['ダメージ耐性 +', '鉄壁防御 +', 'HP強化 +'],
    'CHANTER': ['ダメージ耐性 +', '生命の祝福 +'],
    'CLERIC': ['弱化の烙印 +', '苦痛の連鎖 +'],
    'SORCERER': ['冷気のローブ +', 'ダメージ耐性 +', 'クリティカル ダメージ耐性 +'],
}


def allocate(steps: list[Step], budget: int, allowed: set[str], cost: dict[int, int], slots: int = 5) -> dict[str, int]:
    """steps を上から順に、所持点 budget の範囲で取った {スティグマ: Lv} を返す。"""
    # 高い段を先に取って後続の枠が欠けないよう、取得済みの5枠を先に確保する。
    names = dict.fromkeys(name for name, _ in steps if name in allowed)
    lv = {name: 1 for name in list(names)[:min(slots, max(0, budget) // cost[1])]}
    spent = len(lv) * cost[1]
    for name, target in steps:
        if name not in allowed or (name not in lv and len(lv) >= slots):
            continue
        cur = lv.get(name, 0)
        for t in range(target, cur, -1):
            if spent - cost[cur] + cost[t] <= budget:
                spent += cost[t] - cost[cur]
                lv[name] = t
                break
    return lv


def steps_for(cls: str, allowed: list[str], *, key: str = '') -> list[Step]:
    """PvE の5枠と育成順。にめだけは、取得済みの集中防御でガードを確保する。"""
    steps = REF[cls]['steps']
    if cls == 'CHANTER' and key == 'nime' and '集中防御' in allowed:
        return [('集中防御' if name == '滅火' else name, target) for name, target in steps]
    return steps


def plan(cls: str, budget: int, allowed: list[str], cost: dict[int, int], *, key: str = '') -> dict[str, int]:
    return allocate(steps_for(cls, allowed, key=key), budget, set(allowed), cost)
