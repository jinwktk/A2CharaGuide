"""にめいやのPvE。公式の表示Lvで現在の手順を選び、切り替え先も並べる。"""
from __future__ import annotations

from html import escape

import gdata


PATCH = "https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2b7f80792f576aeb65659f"
GUIDE = "https://aion2maps.com/guides/sorcerer/"
OPENING = "元素強化 → 冬の束縛 → 冬の幻影 → 遅延爆発 → 地獄の火炎（3段溜め）"
PAIR = "炎の槍 → 集中の祈願 → 地獄の火炎（2発目）"
ICE = "氷鎖はキャンセルで挟み、烈火・炎爆発・地獄の火炎の2発目が遅れる時は省きます。"
LIMITS = (
    "火力指数は主力の再使用待ちを炎の矢系と氷鎖系に等分した概算です。"
    "キャンセルで増える手数、烈火による炎爆発の初期化、祈願の回転、火気の増加分は含みません。"
    "Lv16への切り替え効果は指数だけでは比較できません。"
)
CORE = ("炎爆発", "集中の祈願", "炎の槍", "地獄の火炎", "冬の束縛", "氷鎖")


def _symbols(name: str, level: int, picks) -> str:
    chosen = sorted(picks(gdata.P["SORCERER"][name][0], level))
    return "".join("①②③④⑤"[i - 1] for i in chosen) or "特化なし"


def summary(skills: list[dict], picks) -> str:
    arrow = next((s.get("d0") for s in skills if s["name"] == "炎の矢"), None)
    if arrow is None:
        return "炎の矢の表示Lvを確認して、Lv16を境に特化と回しを切り替えます。"
    text = ("炎爆発の再使用が明けたら、火の印が付いた敵に撃ちます。" if arrow < 16 else
            "火の印がある間に炎爆発を使い、烈火が当たったらすぐにもう一度撃ちます。")
    return (f'炎の矢 Lv{arrow} {_symbols("炎の矢", arrow, picks)}。{text}'
            "集中の祈願は地獄の火炎の1発目の後。火気の7秒以内に2発目を狙います。")


def rotation(skills: list[dict], picks, ico, equipped=()) -> str:
    rows = {s["name"]: s for s in skills if s.get("d0") is not None}
    arrow = rows.get("炎の矢", {})
    level = arrow.get("d0")
    current = None if level is None else "after" if level >= 16 else "before"
    if level is None:
        tip = "炎の矢の表示Lvを確認して、該当する段階を選んでください。"
    else:
        tip = f'<strong>炎の矢 Lv{level} {_symbols("炎の矢", level, picks)}</strong>'
        if level < 16:
            need = 16 - level
            if arrow.get("base0") == 10 and "b0" in arrow and arrow["b0"] == arrow.get("bmax") and "g" in arrow:
                tip += (f'素Lv10＋盤面{arrow["b0"]}＋装備{arrow["g"]}。'
                        f'Lv16まで装備・アルカナであと+{need}。')
            else:
                tip += f"Lv16まであと{need}。"
        elif level < 20:
            tip += "④を残し、③を⑤に替えます。"
        else:
            tip += "3枠目に③を戻します。"

    def phase(key: str, heading: str, specs: str, sequence: str, advice: str) -> str:
        active = ' aria-current="step"' if current == key else ""
        badge = "<span>現在</span>" if active else ""
        return (f'<section data-phase="{key}"{active}><h4>{heading}{badge}</h4>'
                f'<p class="fire-spec">{specs}</p><p class="fire-route">{sequence}</p>'
                f'<p>{advice}</p></section>')

    def arrow_specs(lv: int) -> str:
        return _symbols("炎の矢", lv, picks)

    before = phase(
        "before", "Lv15以下", f"Lv8〜11は{arrow_specs(8)} ／ Lv12〜15は{arrow_specs(12)}",
        "炎の矢 → 炸裂 → 烈火",
        "④で烈火発動時に火属性増幅が10秒間+5%。この段階では烈火で炎爆発は戻りません。"
        "火の印が付いた敵に、炎爆発を再使用できるたびに撃ちます。",
    )
    after = phase(
        "after", "Lv16以上", f"Lv16〜19は{arrow_specs(16)} ／ Lv20から{arrow_specs(20)}",
        "炎爆発 → 炎の矢 → 炸裂 → 烈火 → 炎爆発",
        "Lv16で③を⑤に替えると、烈火の命中で炎爆発が戻ります。"
        "火の印が付いていて炎爆発を撃てるなら、烈火の前に使い、命中直後にもう一度撃ちます。",
    )
    stages = after + before if current == "after" else before + after
    choices = "".join(
        f'<div>{ico("SORCERER", name)}<span>{name}<small>Lv{rows[name]["d0"]} '
        f'{_symbols(name, rows[name]["d0"], picks)}</small></span></div>'
        for name in CORE if name in rows
    )
    explosion = rows.get("炎爆発", {}).get("d0")
    blast = "炎爆発⑤の解放条件は、炎爆発自身のLv16です。"
    if explosion is not None:
        blast += ("⑤を選ぶと命中ごとに集中の祈願の残り時間を3秒短縮します。" if explosion >= 16 else
                  "今は命中しても集中の祈願の残り時間は縮まりません。")
    chain = ("地獄の火炎⑤で再使用を30秒にし、炎の槍④で槍1本ごとに2秒、集中の祈願⑤でさらに10秒縮めます。"
             "地獄の火炎がまだ戻らなければ、炎の槍をもう一度。")
    for name, spec in (("地獄の火炎", 5), ("炎の槍", 4), ("集中の祈願", 5)):
        if spec not in picks(gdata.P["SORCERER"][name][0], rows.get(name, {}).get("d0", 0)):
            chain = "地獄の火炎⑤・炎の槍④・集中の祈願⑤がそろうまでは、再使用が間に合う時だけ2発目を狙います。"
            break
    macro = ""
    if {"鋼鉄のバリア", "火の障壁"}.issubset(equipped):
        macro = """
        <details class="reason"><summary>左右押しの配置を使う場合　3 → 6 → 9、各10ms</summary>
        <p>左は炎の矢。右のゲーム内マクロは3（炎の槍）→ 6（鋼鉄のバリア）→ 9（火の障壁）。
        2（遅延爆発・地獄の火炎）と5（元素強化・集中の祈願）は手動。氷鎖はTで待機。下の12枠配置は別案です。</p>
        <p><b>大技に備える場合</b>　鋼鉄のバリアだけを空きキー（例 1）へ移し、6は冬の束縛・極寒の風・炎爆発の順に下から詰めます。
        右は3 → 6 → 9のまま。バリアの自動使用が必要なら元の配置を残します。</p>
        <p><b>地獄の火炎を3枠選べる時に木人で試す順</b>　まず地獄の火炎だけを①③⑤から①④⑤へ。足を止められないボスでは移動できる③を残します。
        極寒の風も移動を優先する時は①②。冬の束縛は③④で冬の欠片を火気に合わせ、④⑤は冬の幻影を撃てる回数が増える長期戦で比べます。
        氷鎖を使わない間は③④のままで構いません。</p>
        <p>比較する時は、石と氷鎖を使わず同じ木人だけを60秒。特化を一つずつ変え、各3回の中央値と火気中に当たった2発目の回数を見ます。
        各10msは比較の出発点です。</p>
        </details>"""
    return f"""
    <p class="fire-now">{ico("SORCERER", "炎の矢")}<span>{tip}</span></p>
    <div class="fire-stages">{stages}</div>
    <h4>両段階に共通する回しと、現在のLvで選ぶ特化</h4>
    <div class="fire-skills" aria-label="現在の表示Lvで選ぶ特化">{choices}</div>
    <p>{blast}</p>
    <ol>
      <li><b>開幕の1発目</b>　{OPENING}。遅延爆発の4秒に合わせ、集中の祈願は残します。</li>
      <li><b>火気の7秒</b>　{PAIR}。{chain}3段まで溜めた2発目を<strong>火気中に当てるとダメージ+150%</strong>。2発目で火気は消えます。</li>
      <li><b>次の2発に向けて</b>　炎の通常攻撃と炎爆発に戻ります。{ICE}氷結・氷結爆発はボスの回しから外します。</li>
    </ol>{macro}
    <details class="reason"><summary>試算の範囲と参照資料</summary>
      <p>{escape(LIMITS)}</p>
      <a href="{PATCH}" target="_blank" rel="noopener noreferrer">12月23日の公式調整 ↗</a>　
      <a href="{GUIDE}" target="_blank" rel="noopener noreferrer">特化と回しの参考資料 ↗</a>
    </details>"""
