"""公式の現在値、同じ使用点での差、これから集める物を分けて表示する。"""

from collections import defaultdict
from decimal import Decimal
from html import escape as e
from pathlib import Path

import bd
import boardview
import cpgear
import cpmodel
import cpplan
from gdata import P, SKILL_COST, SPEC, STIG, STIG_COST

CSS = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
VIDEO = "https://www.youtube.com/watch?v=WSTg9c9X_rk"
CATEGORIES = {"Attack": "攻撃", "Defense": "防御", "Etc": "その他"}


def _signed(number):
    value = round(number)
    if not value:
        return "0"
    color = "up" if value > 0 else "down"
    return f'<span class="cp-{color}">{value:+,}</span>'


def _link(url, label):
    return f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(label)} ↗</a>'


def _method():
    chapters = (
        ("スキル", 203),
        ("スティグマ", 232),
        ("盤面", 269),
        ("タイトル", 360),
        ("万神殿", 406),
        ("係数表", 548),
    )
    links = "　".join(_link(f"{VIDEO}&t={t}s", label) for label, t in chapters)
    return f"""<details class="cp-fold" id="cp-method">
<summary>計算方法と出典</summary><div class="cp-body">
<p>ゲームに表示された公式の戦闘力に、変更する項目の差だけを足しています。
りずありすの{_link(VIDEO, "CP計算式の解説動画")}の図表と、{_link("https://www.loseii.com/aion2-planner/", "Loseii CP Planner")}の推定式を参考にしました。公式の計算式は未確認です。</p>
<p class="cp-sources">{links}</p>
<ul><li>アクティブは表示Lv11→12で+500、15→16で+900、19→20で+1,000。通常の1Lv分は16まで+100、17以降+200で、上の数字にはその分も含みます。</li>
<li>パッシブはLv14まで1Lvあたり+100、15〜20が+200、21以降は+300と仮定。Lv15の扱いには異説があります。</li>
<li>スティグマは使用点×100に、Lv5・10・15・20到達ごとに+500・+1,000・+1,500・+2,000を加算。75点ならLv20を1つで12,500、Lv10を5つで15,000です。</li>
<li>装備を固定し、素Lvと盤の組み合わせを比較します。現在盤での配分に加え、別の盤で節目に届く場合も試し、実際につながる経路だけを採点します。通常4盤は結晶を共有し、特別盤は各盤の専用結晶で計算。スキルマスの表示Lv上昇は盤の差分だけに含めます。</li>
<li>盤は複数の盤をまたぐスキルの節目も含め、1回あたり20結晶以内で推定100CP以上増える交換を探します。小差の入れ替えは省き、全組み合わせの最大値は保証できません。係数不明のマスは外さず、経由して取る不明効果は加点しません。PvP専用効果のCPは0と仮定しています。</li>
<li>各キャラの現在CPを基準に係数を固定します。攻撃力やクリティカルなどには動画の実測でもずれがあります。未装着タイトルの所持状況、振り直し費用、未使用ポイントは公式プロフィールから確定できません。</li></ul>
<h4>公式の過去データとの照合</h4>
<p>2026年12月24日22時03分から25日14時41分までの差を比較しました。にめいやの装備・スキル・主神の既知分は推定+703、公式は+642。
Nyrneiaはスティグマとアリエル盤の既知分が推定+1,413に対し、公式は−1,478でした。PvE回避など係数不明の効果があり、複数の変更が重なっています。差の原因は特定できていません。</p>
<p><b>ゲーム内での検算</b>　同じ装備で、素Lv → スティグマ → 盤 → タイトルの順に1項目ずつ比べます。各キャラの「実測と比べる」に前後の表示CPを入れると、推定との差が分かります。</p>
</div></details>"""


def home(states, keys, plan_for):
    rows = []
    for k in keys:
        st = states[k]
        cp = st["info"]["profile"]["combatPower"]
        a = plan_for(k)["main"]
        rows.append(f"""<a class="cp-row" href="#{e(k)}-cp">
<strong>{e(st["C"]["name"])}</strong>
<span><small>現在 </small>{cp:,}</span>
<span><small>スキル </small>{_signed(a.skill_gain)}</span>
<span><small>スティグマ </small>{_signed(a.stigma_gain)}</span>
<span><small>盤 </small>{_signed(a.board_gain)}</span>
<b><small>合計 </small>{_signed(a.gain)}</b>
<strong><small>推定 </small>{cp + a.gain:,} <i aria-hidden="true">›</i></strong></a>""")
    return f"""<section class="cp-overview" id="cp-overview"><h2>戦闘力の伸びしろ</h2>
<p class="note">現在の使用点で振り直した場合の推定です。キャラ名を押すと、変更するLvと盤面の手順を確認できます。</p>
<div class="cp-list"><div class="cp-row cp-head" aria-hidden="true"><span>キャラクター</span><span>公式CP</span>
<span>スキル</span><span>スティグマ</span><span>盤面</span><span>増減</span><span>変更後の推定CP</span></div>
{"".join(rows)}</div>
<p class="note">タイトルや装備の交換、追加の結晶は含めていません。実戦火力や回復量、耐久力が下がる場合があります。</p>
<p class="note">{_link("https://jinwktk.github.io/A2CharaGuide/cp-20261225.html", "2026年12月25日の振り直し早見表")}　14時41分時点の配分と、不敗のマントラをLv20に残す場合の比較を掲載しています。</p>
{_method()}</section>"""


def _fold(label, value, body, anchor=""):
    attr = f' id="{e(anchor)}"' if anchor else ""
    return (
        f'<details class="cp-fold"{attr}><summary>{e(label)}<b>{value}</b></summary>'
        f'<div class="cp-body">{body}</div></details>'
    )


def _table(headers, rows, kind=""):
    heads = "".join(f'<th scope="col">{e(h)}</th>' for h in headers)
    return (
        f'<table class="cp-table {kind}"><thead><tr>{heads}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _change(start, end):
    return f"{start}→{end}" if start != end else str(start)


def _point_cost(cost):
    if not cost:
        return "—"
    return f"戻{abs(cost)}" if cost < 0 else f"使{cost}"


def _skills(st, a):
    rows = []
    for s in st["skills"]:
        name, initial, old = s["name"], s["base0"], s["d0"]
        raw = a.raw[name]
        if initial == raw:
            continue
        new = raw + s["b0"] + s["g"]
        points = SKILL_COST[raw] - SKILL_COST[initial]
        gain = cpmodel.skill_cp(s["cat"], new) - cpmodel.skill_cp(s["cat"], old)
        kind = "パッシブ" if s["cat"] == "Passive" else "アクティブ"
        rows.append(
            (
                points,
                f"""<tr><th scope="row">{e(name)}<small>{kind}</small></th>
<td>{_change(initial, raw)}</td><td>{_change(old, new)}</td>
<td>{_point_cost(points)}</td><td>{_signed(gain)}</td></tr>""",
            )
        )
    if not rows:
        return "<p>素Lvは今のままです。</p>"
    used = sum(SKILL_COST[lv] for lv in a.raw.values())
    table = _table(
        ("スキル", "素Lv", "表示Lv", "結晶", "推定CP"),
        [row for _, row in sorted(rows, key=lambda pair: pair[0])],
        "cp-sk",
    )
    return (
        f"<p>結晶 <b>{used} / {st['sk0']}</b>　残り {st['sk0'] - used}点。"
        "先に「戻」の技を下げてから、「使」の技を上げます。表の表示Lvは盤を動かす前です。</p>" + table
    )


def _specializations(st, a, picks):
    """表示Lvが変わる技について、従来の用途別優先順で最終案の特化を引く。"""
    cls = st["C"]["cls"]
    lines = []
    for s in st["skills"]:
        name = s["name"]
        lv = a.shown[name]
        if s["cat"] != "Active" or lv == s["d0"]:
            continue
        prefs = P[cls][name]
        boss, mob = (picks(pref, lv) for pref in prefs[:2])

        def choices(ids):
            return "、".join("①②③④⑤"[i - 1] + e(SPEC[cls][name][i - 1]) for i in ids) or "特化なし"

        text = choices(boss) if mob == boss else f"ボス {choices(boss)}<br>雑魚 {choices(mob)}"
        lines.append(f"<li><b>{e(name)} Lv{lv}</b>　{text}</li>")
    if not lines:
        return ""
    return (
        '<h4>盤面まで反映した後の特化</h4><p class="note">表示Lvが変わるアクティブをPvEで使う場合の候補です。'
        "特化の選択自体にはCPを加えません。ボスと雑魚で共通の候補はまとめています。</p>"
        f"<ul>{''.join(lines)}</ul>"
    )


def _stigmas(st, a):
    current = st["stig_cur"]
    rows, stages = [], []
    for name in dict.fromkeys([*a.stigmas, *current]):
        old, new = current.get(name, 0), a.stigmas.get(name, 0)
        if not old and not new:
            continue
        cost = STIG_COST[new] - STIG_COST[old]
        gain = cpmodel.stigma_cp(new) - cpmodel.stigma_cp(old)
        tag = "外す" if not new else ("新規" if not old else ("維持" if old == new else "変更"))
        for lv, desc in zip((5, 10, 15, 20), STIG[st["C"]["cls"]].get(name, [])):
            if min(old, new) < lv <= max(old, new):
                verb = '<b class="cp-up">追加</b>' if old < new else '<b class="cp-down">失う</b>'
                stages.append(f"<li>{verb}　{e(name)} Lv{lv}　{e(desc)}</li>")
        rows.append(
            (
                cost,
                f"""<tr><th scope="row">{e(name)}<small>{tag}</small></th>
<td>{_change(old, new)}</td><td>{_point_cost(cost)}</td><td>{_signed(gain)}</td></tr>""",
            )
        )
    used = sum(STIG_COST[lv] for lv in a.stigmas.values())
    table = _table(
        ("スティグマ", "Lv", "点数", "推定CP"),
        [row for _, row in sorted(rows, key=lambda pair: pair[0])],
        "cp-st",
    )
    note = (
        "今の装着とLvを維持します。"
        if all(cost == 0 for cost, _ in rows)
        else "先に下げる技からポイントを戻します。"
        if a.stigma_gain
        else "CPは同じです。空き枠を埋める場合の案です。"
    )
    effects = "<h4>変わる自動効果</h4><ul>" + "".join(stages) + "</ul>" if stages else ""
    return (
        f"<p>{len(a.stigmas)}枠　<b>{used} / {st['st0']}点</b>　残り {st['st0'] - used}点。"
        f"{note}</p>" + table + effects
    )


def _extra_stigma(st, plan):
    a = plan["main"]
    if plan["with_extra"]:
        target = plan["with_extra"]
        cost = plan["additional"]
        reason = f"設定の所持点と公式の使用点に{cost}点の差があります。実際に{cost}点余っていれば"
    elif plan.get("next_stigma"):
        cost, target = plan["next_stigma"]
        reason = f"あと{cost}点集めれば"
    else:
        return ""
    changes = "、".join(
        f"{e(n)} {_change(a.stigmas.get(n, 0), target.get(n, 0))}"
        for n in dict.fromkeys([*target, *a.stigmas])
        if a.stigmas.get(n) != target.get(n)
    )
    gain = cpplan.score_stigmas(target) - cpplan.score_stigmas(a.stigmas)
    if gain <= 0:
        return ""
    return (
        f'<p class="cp-callout">{reason}、上の案からさらに {changes}。'
        f"計{st['st0'] + cost}点の配分で追加 {_signed(gain)} CPです。</p>"
    )


def _growth(st, plan):
    """現在案からの追加結晶は、同じ会計の中で必要な累計を示す。"""
    rows = []
    total = 0
    for i, (b, (r, c), cost) in enumerate(plan["growth"], 1):
        total += cost
        effect = bd.eff(st["B"][b][r, c]).replace(";", "・")
        rows.append(f"""<tr><th scope="row">{i}</th>
<td>{e(bd.BN[b])}<small>{r}行{c}列</small></td>
<td>{e(effect)}</td><td>{cost}</td><td>{total}</td></tr>""")
    return _table(("手", "場所", "効果", "費用", "累計"), rows, "cp-route")


def _stat_changes(st, moves):
    totals = defaultdict(Decimal)
    for b, pos, cost in moves:
        node = st["B"][b][pos]
        if node["type"] != "Stat":
            continue
        for effect in node["effectList"]:
            name, sep, value = effect["desc"].rpartition(" +")
            unit = "%" if value.endswith("%") else ""
            if sep and value.rstrip("%").replace(".", "", 1).isdigit():
                totals[name, unit] += Decimal(value.rstrip("%")) * (1 if cost > 0 else -1)
    return totals


def _lost_stats(totals):
    return "、".join(
        f"{e(name)} {amount:f}{unit}" for (name, unit), amount in sorted(totals.items()) if amount < 0
    )


def _checkpoints(st, a, p):
    """同じ素Lv・スティグマから、この区分の盤だけを途中まで動かした差を表示。"""
    base = st["info"]["profile"]["combatPower"] + a.skill_gain + a.stigma_gain
    now = {b: set(cells) for b, cells in st["S0"].items()}
    before = cpplan.levels(st, a.raw, now)
    start = 0
    rows = []
    preserved = None
    for end, gain in p["stops"]:
        for b, pos, cost in p["swaps"][start:end]:
            if cost < 0:
                now[b].remove(pos)
            else:
                now[b].add(pos)
        start = end
        shown = cpplan.levels(st, a.raw, now)
        stats = _stat_changes(st, p["swaps"][:end])
        estimate = base + round(gain)
        if all(stats.get((key, ""), 0) >= 0 for key in ("HP", "MP")):
            preserved = (end, estimate)
        losses = [_lost_stats(stats)] + [
            f"{e(n)} {before[n]}→{lv}" for n, lv in shown.items() if lv < before[n]
        ]
        text = "、".join(filter(None, losses)) or "なし"
        rows.append(
            f"<tr><td>{end}</td><td>{estimate:,}<small>盤 {_signed(gain)}</small></td><td>{text}</td></tr>"
        )
    note = ""
    if preserved and preserved[0] < len(p["swaps"]):
        step, estimate = preserved
        note = (
            f'<p class="cp-callout">盤でHP・MPを減らさずに進めるなら、<b>{step}手目</b>で一区切り。'
            f"素Lv・スティグマと合わせて推定 <b>{estimate:,} CP</b>です。</p>"
        )
    explanation = (
        "<p>上の素Lv・スティグマと、この区分の盤だけを変更した場合です。"
        "減る能力と表示Lvは素Lvの変更後から比較しています。</p>"
    )
    table = _table(("手数", "推定CP", "盤で減るもの"), rows, "cp-stages")
    return note + _fold("途中で止めた場合", "CPと損失を比較", explanation + table)


def _boards(k, st, plan, svg_board):
    a = plan["main"]
    body = ["<p>通常4盤は結晶を共有します。アリエル・アスフェル・マルクタンは別会計です。</p>"]
    before = cpplan.levels(st, a.raw, st["S0"])
    changes = [f"{e(n)} {before[n]}→{lv}" for n, lv in a.shown.items() if lv != before[n]]
    if changes:
        body.append(
            '<p class="cp-callout">盤面による表示Lvの変化（盤のCPに算入済み）　'
            + "、".join(changes)
            + "</p>"
        )
    growth = []
    for name, p in plan["boards"].items():
        if p["swaps"]:
            if len(p["stops"]) > 1:
                steps = "　".join(f"<span>{i}手目 {_signed(value)}</span>" for i, value in p["stops"])
                body.append(
                    f"<p>{e(name)}で結晶の収支が0に戻る区切りと、そこまでの推定増分です。"
                    f'途中で止めるときはこの手数を目安にしてください。</p><div class="cp-stops">{steps}</div>'
                )
                body.append(_checkpoints(st, a, p))
            body.append(boardview.cp_exchange(k, st, svg_board, name, p))
        else:
            action = "未解放" if p["locked"] else "現在のまま"
            if not p["locked"] and name == bd.BN[6]:
                action = "対人用のため維持"
            body.append(f'<p class="cp-stay"><b>{e(name)}</b>　{p["spent"]}点　{action}</p>')
        if p["growth"]:
            extra = cpplan.EXTRA_CRYSTALS - p["remaining"]
            growth.append(
                _fold(f"{name}　追加{extra}点", f"{_signed(p['future_gain'])} CP", _growth(st, p))
            )
    if growth:
        body.append(
            f"<h4>追加の結晶を集めたら</h4><p>上の案を反映したあと、各区分で最大{cpplan.EXTRA_CRYSTALS}点を追加する例です。"
            "途中で止める場合は、手持ちが累計に届く行まで進めます。今の合計には含みません。</p>"
        )
        body.extend(growth)
    return "".join(body)


def _titles(titles):
    parts = [
        "<p>比較は装着効果だけです。所持効果は外しても残るので引きません。"
        "候補は図鑑で所持を確認してから、同じ枠だけを入れ替えてください。</p>"
    ]
    for slot in ("Attack", "Etc", "Defense"):
        row = titles[slot]
        current = e(row["current"] or "装着不明")
        suffix = "を維持" if not row["options"] else ""
        parts.append(f"<h4>{CATEGORIES[slot]}　{current}{suffix}</h4>")
        parts.append(f'<p class="note">{e(" ／ ".join(row["effects"]) or "装着効果を確認できません")}</p>')
        if row["unknown"]:
            effects = e("・".join(row["unknown"]))
            parts.append(
                f'<p class="cp-caution">今の「{effects}」の係数が不明です。'
                "下の差からこの効果を失う分を引くため、増えるかどうかは装着前後の表示で判断してください。</p>"
            )
        for id_, name, requirement, effects, _, delta in row["options"]:
            url = f"https://aion2armory.com/ja-jp/titles/achievement-{id_}"
            estimate = (
                "差は不明"
                if delta is None
                else (("既知分 " if row["unknown"] else "推定差 ") + _signed(delta) + " CP")
            )
            parts.append(f"""<div class="cp-title"><div><b>{_link(url, name)}</b><span>{estimate}</span></div>
<p>{e(requirement)}　<span class="note">{e(" ／ ".join(effects))}</span></p></div>""")
    return "".join(parts)


def _arcana(st, a):
    cards = {
        row["slotPosName"]: row
        for row in (st.get("eq", {}).get("equipment") or {}).get("equipmentList") or []
        if isinstance(row, dict) and str(row.get("slotPosName", "")).startswith("Arcana")
    }
    profile = st["info"]["profile"]
    cp = profile["combatPower"]
    parts = []
    if cards and "Arcana6" not in cards:
        threshold = 180000
        url = "https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2245005afb139813518255"
        margin = cp - threshold
        if margin >= 0:
            hint = f"今のCPは条件を{margin:,}上回っています。"
        elif margin + a.gain >= 0:
            hint = "この案でCP条件に届く見込みです。実際の表示で確認してください。"
        else:
            hint = f"振り直し後も目安まで約{-margin - a.gain:,}CP。先に手元の5部位を育てます。"
        parts.append(
            f"<p>{_link(url, '超越「沈んだ生命の神殿」')}の1段階は18万CPが目安です。"
            f"{hint} ほかの入場条件と報酬はゲーム内で確認してください。</p>"
        )
    bell = cards.get("Arcana4", {})
    if bell.get("id") == 810430005 and bell.get("enchantLevel") == 4:
        gain = cpmodel.stat_cp("破壊 +2", cp)
        url = "https://metabot.gg/ja_JP/aion-2/items/bell-of-punishment"
        parts.append(
            f"<p>{_link(url, '懲罰の鐘の強化表')}では+4→+5で破壊+2。"
            f"その分は推定 {_signed(gain)} CPです。ランダムなスキル上昇は含みません。</p>"
        )
    mirror = cpgear.mirror_case(st, a.shown)
    if mirror:
        url = "https://metabot.gg/ja_JP/aion-2/items/mirror-of-punishment"
        low, high = mirror["wisdom"] + mirror["min"], mirror["wisdom"] + mirror["max"]
        existing = f"生気蒸発+{mirror['evaporation']}を含む" if mirror["evaporation"] else ""
        parts.append(f"""<div class="cp-callout"><b>次の入れ替え候補　守護の鏡 → {_link(url, "懲罰の鏡")}</b>
<p>唯一の+5同士なら、不屈2枚を保ったまま懲罰が3枚から4枚へ。幻想30を知恵30に替える差は推定 {_signed(mirror["wisdom"])} CPです。</p>
<p>現在の鏡の{existing}4技をいったん引き、新しい鏡がパッシブ4技・計+9なら、
主神とスキルを合わせて {_signed(low)} 〜 {_signed(high)} CPが目安です。上の振り直し後のLvを基準とし、各技+1〜4の組み合わせで試算しました。</p>
<p>さらに懲罰4枚のPvE攻撃力+100が表示CPに反映されれば約 {_signed(mirror["attack"])} CP。
HP70%以上で発動するボスダメージ増幅5%は加算していません。候補の4技と交換前後の実測を確認するまで、今の鏡を残してください。</p></div>""")
    return "".join(parts)


def _gear(st, plan):
    a = plan["main"]
    cp = st["info"]["profile"]["combatPower"]
    body = []
    for label, desc in plan["gear"]:
        body.append(f"<h4>{e(label)}</h4><p>{e(desc)}</p>")
        if label == "アルカナ":
            body.append(_arcana(st, a))
            near = [
                f"{e(s['name'])} {lv}→{lv + 1}（{_signed(cpmodel.skill_cp('Active', lv + 1) - cpmodel.skill_cp('Active', lv))}）"
                for s in st["skills"]
                if s["cat"] == "Active" and (lv := a.shown[s["name"]]) in (11, 15, 19)
            ]
            if near:
                body.append(
                    '<p class="cp-callout">上の振り直し後、装備やアルカナでさらに+1を狙うなら '
                    + "、".join(near)
                    + "。交換で外れる効果の分はここから引きます。</p>"
                )
    values = [cpmodel.stat_cp(f"{name} +45", cp) for name in ("正義", "知恵")]
    gap = ""
    if values[0] is not None and values[1] is not None:
        gap = (
            f"時間・破壊が同じなら、正義45を知恵45へ替える差は推定 "
            f"{_signed(values[1] - values[0])} CPです。"
        )
    body.append(f"""<h4>万神殿</h4><p>巨像1・石像4・名画12の空きを確認。巨像は「ジケルの思念体」と
「カイジネルの幻影」を比較します。{gap} 所持・設置状況は未確認です。</p>
<h4>外形・ペット・消耗品</h4><p>クローゼットの部位ごとの次の100点と、威力が増える知性ペットのLv3を確認。
スクロールは動画の検証では表示CPに加算されませんでした。神石も「レダの蜘蛛糸」で表示が変わらなかった一例のみです。</p>""")
    return "".join(body)


def _losses(st, a):
    reduced, milestones = [], []
    for s in st["skills"]:
        n = s["name"]
        old, new = s["d0"], a.shown[n]
        if new >= old:
            continue
        if s["cat"] == "Passive":
            reduced.append(f"{e(n)} {old}→{new}")
        elif any(new < level <= old for level in (8, 12, 16, 20)):
            milestones.append(f"{e(n)} {old}→{new}")
    for n, old in st["stig_cur"].items():
        new = a.stigmas.get(n, 0)
        if old // 5 > new // 5:
            milestones.append(f"{e(n)} {old}→{new}")
    result = ""
    if milestones:
        result += (
            '<p class="cp-caution"><b>特化・自動効果の段階が下がる技</b>　' + "、".join(milestones) + "</p>"
        )
    if reduced:
        result += '<p class="note">下がるパッシブ　' + "、".join(reduced) + "</p>"
    return result


def _impact(a):
    def change(value):
        return f"{value:+.2f}%" if abs(value) >= 0.005 else "±0.00%"

    return (
        f'<p class="cp-impact">火力指数の試算<span>対ボス <b>{change(a.boss)}</b></span>'
        f"<span>雑魚狩り <b>{change(a.mob)}</b></span></p>"
    )


def _priority(st, a):
    changes = []
    for s in st["skills"]:
        n = s["name"]
        old = s["d0"]
        mid = a.raw[n] + s["g"] + s["b0"]
        new = a.shown[n]
        if s["cat"] == "Active" and any(old < t <= new for t in (12, 16, 20)):
            route = f"{old}→{mid}→{new}" if mid not in (old, new) else f"{old}→{new}"
            changes.append((new, f"{e(n)} {route}"))
    if not changes:
        return ""
    focus = "、".join(f"<span>{t}</span>" for _, t in sorted(changes, reverse=True))
    note = "3つの数字は現在→素Lv変更後→盤変更後です。" if any(t.count("→") == 2 for _, t in changes) else ""
    return (
        f'<p class="cp-callout cp-focus"><b>盤面まで反映した表示Lv</b>　{focus}。'
        f"{note}回しに加えなくてもLv分を計算します。</p>"
    )


def _measure(st, plan):
    a = plan["main"]
    options = [
        ("スキルだけ", a.skill_gain),
        ("スティグマだけ", a.stigma_gain),
        ("盤面だけ（素Lv変更後）", round(a.board_gain)),
        ("振り直し全体", a.gain),
        ("特化を保つ別案全体", plan["kept"].gain),
    ]
    for row in plan["titles"].values():
        for _, name, _, _, _, delta in row["options"]:
            options.append((f"タイトルを「{name}」に変更", None if row["unknown"] else delta))
    choices = "".join(
        f'<option value="{round(delta) if delta is not None else ""}">{e(label)}</option>'
        for label, delta in options
    )
    cp = st["info"]["profile"]["combatPower"]
    body = f'''<div class="cp-measure">
<label>比較する変更<select>{choices}<option value="">その他の変更</option></select></label>
<label>変更前のCP<input type="text" inputmode="numeric" maxlength="16" data-before value="{cp}"></label>
<label>変更後のCP<input type="text" inputmode="numeric" maxlength="16" data-after placeholder="ゲームの表示値"></label>
<output aria-live="polite">ゲーム内の変更前と変更後の値を入力してください。</output>
</div><p class="note">同じ装備・状態で1項目ずつ比べます。盤面だけを比べるときは、変更前のCPを素Lv変更後の実測値に書き換えてください。入力値は保存も送信もしません。</p>'''
    return _fold("実測と比べる", "CP差を計算", body)


def character(k, st, plan, svg_board, picks):
    a, kept = plan["main"], plan["kept"]
    cp = st["info"]["profile"]["combatPower"]
    moves = (move for p in plan["boards"].values() for move in p["swaps"])
    lost = _lost_stats(_stat_changes(st, moves))
    cost = f'<p class="cp-caution"><b>盤の交換で減る能力</b>　{lost}</p>' if lost else ""
    if k == "nyr":
        cost += (
            '<p class="cp-caution">12月24〜25日の公式データでは推定と逆向きにCPが変化しました。'
            "まず1項目だけ試し、下の「実測と比べる」で前後の差を確認してください。</p>"
        )
    blurb = f"""<div class="cp-totals"><div><small>現在の公式CP</small><strong>{cp:,}</strong></div>
<div><small>振り直しで</small><strong>{_signed(a.gain)}</strong></div>
<div><small>推定CP</small><strong>{cp + a.gain:,}</strong></div></div>
<p class="note">公式の使用点で試算。タイトル・装備・追加結晶は別枠です。数値は非公式の推定です。</p>
{_priority(st, a)}{_losses(st, a)}{cost}{_impact(a)}
<p class="note">火力指数は従来の回しで比較した参考値です。実測DPS、支援・回復・耐久の変化は含みません。</p>"""
    parts = [blurb]
    for slug, label, gain, body in [
        ("skill", "スキルの振り直し", a.skill_gain, _skills(st, a) + _specializations(st, a, picks)),
        ("stigma", "スティグマの配分", a.stigma_gain, _stigmas(st, a) + _extra_stigma(st, plan)),
        ("board", "ディーヴァニオン", a.board_gain, _boards(k, st, plan, svg_board)),
    ]:
        parts.append(_fold(label, f"{_signed(gain)} CP", body, f"{k}-cp-{slug}"))
    alt = (
        "<p>こちらは上の案と併用せず、公式の現在値から選びます。盤は動かさず、パッシブLvと"
        "アクティブの特化段階、スティグマの自動効果の段階を保ちます。</p>"
        + _impact(kept)
        + "<h4>スキル</h4>"
        + _skills(st, kept)
        + "<h4>スティグマ</h4>"
        + _stigmas(st, kept)
    )
    parts.append(_fold("特化を保つ別案", f"{_signed(kept.gain)} CP", alt, f"{k}-cp-keep"))
    parts.append("<h4>所持品・素材を確認してから</h4>")
    parts.append(_fold("タイトル", "装着差を比較", _titles(plan["titles"]), f"{k}-cp-title"))
    parts.append(_fold("装備とコレクション", "次の強化先", _gear(st, plan), f"{k}-cp-gear"))
    parts.append(_measure(st, plan))
    parts.append(
        '<p class="cp-bottom"><a href="#cp-overview">全キャラの比較へ</a>'
        '<a href="#cp-method">計算方法と動画へ</a></p>'
        '<p class="note">この下の育成プラン・未反映の変更・盤面・プリセットは、従来の実戦向けです。'
        "CP案とは別にご覧ください。</p>"
    )
    return "".join(parts)
