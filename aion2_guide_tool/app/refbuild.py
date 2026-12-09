# -*- coding: utf-8 -*-
"""他プレイヤーのビルド（参考ビルド）に合わせたスティグマの装着とLv。

出典の「装着する5つ」と「上げる順」を steps に写し、所持点の範囲で上から順に取る。
取得していないスティグマの段は飛ばす。Lvは特化が開く 5・10・15・20 を目標にし、
点が足りない段は届くLvまで上げて、残りを次の段へ回す。
"""
from __future__ import annotations

Step = tuple[str, int]

REF: dict[str, dict] = {
    'CHANTER': dict(
        src='inven「호법성 PVE 종합 가이드」（하구・935k、2026-08更新）／리엔TV「호법성 부캐 세팅 복붙」（2026-09）',
        rule='不敗のマントラを最優先で20 → 疾走のマントラ10（行動力回復）→ 疾風の権能。マルクタンの怒りは5まで。滅火は出典では使わないので枠埋め',
        steps=[('不敗のマントラ', 5), ('疾風の権能', 5), ('疾走のマントラ', 5), ('マルクタンの怒り', 5), ('滅火', 1),
               ('不敗のマントラ', 20), ('疾走のマントラ', 10), ('疾風の権能', 20), ('マルクタンの怒り', 20), ('滅火', 5)]),
    'TEMPLAR': dict(
        src='inven「수호성 스킬 정리(PVE)」（조각난개념、2026-04-09更新）／inven「pve 수호성 스킬 특화 및 스티그마 세팅」（HiZeN、2026-04）',
        rule='挑発と保護のシールドが必須。残り3枠は出典の筆者と同じ 神の懲罰・破滅のシールド・戦場の旗。破滅のシールドは持ち主の判断でLv15を保つ（出典では審判を出すための突進なので低Lv）。挑発15・神の懲罰15を取り、残りを保護のシールドと戦場の旗へ',
        steps=[('挑発', 5), ('保護のシールド', 5), ('神の懲罰', 5), ('破滅のシールド', 5), ('戦場の旗', 1),
               ('破滅のシールド', 15), ('挑発', 15), ('神の懲罰', 15), ('戦場の旗', 5), ('戦場の旗', 10),
               ('保護のシールド', 10), ('保護のシールド', 20), ('戦場の旗', 15), ('挑発', 20), ('神の懲罰', 20)]),
    'CLERIC': dict(
        src='inven「PVE 치유스티그마 정리」（투구없다、2026-05）のハイブリッド構成／inven「치유성 PVE 종합 가이드」（소티메리、2026-04）',
        rule='保護の光15を最優先 → 大地の懲罰 → 増幅の祈り。残りは高潔な気とユスティエルの権能（ハイブリッド構成）。破滅の声は外す',
        steps=[('保護の光', 5), ('大地の懲罰', 5), ('増幅の祈り', 5), ('高潔な気', 5), ('ユスティエルの権能', 1),
               ('保護の光', 15), ('大地の懲罰', 15), ('増幅の祈り', 10), ('高潔な気', 10), ('増幅の祈り', 15),
               ('大地の懲罰', 20), ('保護の光', 20), ('ユスティエルの権能', 20)]),
}


def allocate(steps: list[Step], budget: int, allowed: set[str], cost: dict[int, int], slots: int = 5) -> dict[str, int]:
    """steps を上から順に、所持点 budget の範囲で取った {スティグマ: Lv} を返す。"""
    lv: dict[str, int] = {}
    spent = 0
    for name, target in steps:
        if name not in allowed or (name not in lv and len(lv) >= slots):
            continue
        cur = lv.get(name, 0)
        for t in range(target, cur, -1):
            if spent - cost[cur] + cost[t] <= budget:
                spent += cost[t] - cost[cur]
                lv = {**lv, name: t}
                break
    return lv


def plan(cls: str, budget: int, allowed: list[str], cost: dict[int, int]) -> dict[str, int]:
    return allocate(REF[cls]['steps'], budget, set(allowed), cost)
