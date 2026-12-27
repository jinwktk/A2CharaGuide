"""公式の現在値、手持ちでの差、これから集める物を分けて表示する。"""

from collections import defaultdict
from decimal import Decimal
from html import escape as e
from pathlib import Path

import bd
import boardview
import cpalloc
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


def _rate(value):
    """判定は未丸め値で行い、表示だけを小数第2位に丸める。"""
    label = f"{value:+.2f}%" if abs(value) >= 0.005 else "±0.00%"
    color = "up" if value >= 0 else "down"
    return f'<span class="cp-{color}">{label}</span>'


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
<li>サブの通常4盤は1回20結晶以内で100CP以上伸びる交換を優先します。サブの特別3盤は100CP未満も採用し、係数不明効果の既得量を維持します。同じ不明効果を先に取れる場合だけ位置の交換を許可します。メインは100CP未満の交換や、通常4盤・アリエル・マルクタンの調査で見つけた大きな組み替えも比較。毎回、中央との接続と途中の結晶残高を確認します。全組み合わせの最大値は保証できません。</li>
<li>メインは推定CPが同じなら、対ボスと雑魚のうち上昇率が低い方を比べ、高い案を選びます。そこも同じなら上昇率の合計で決めます。係数不明のマスは外さず、経由して取る不明効果は加点しません。PvP専用効果のCPは0と仮定しています。</li>
<li>各キャラの現在CPを基準に係数を固定します。攻撃力やクリティカルなどには動画の実測でもずれがあります。未装着タイトルの所持状況、振り直し費用、未使用ポイントは公式プロフィールから確定できません。</li></ul>
<h4>公式の過去データとの照合</h4>
<p>2026年12月24日22時03分から25日14時41分までの差を比較しました。にめいやの装備・スキル・主神の既知分は推定+703、公式は+642。
Nyrneiaはスティグマとアリエル盤の既知分が推定+1,413に対し、公式は−1,478でした。PvE回避など係数不明の効果があり、複数の変更が重なっています。差の原因は特定できていません。</p>
<p><b>ゲーム内での検算</b>　同じ装備で、素Lv → スティグマ → 盤 → タイトルの順に1項目ずつ比べます。各キャラの「実測と比べる」に前後の表示CPを入れると、推定との差が分かります。</p>
</div></details>"""


def home(states, keys, plan_for):
    rows = []
    special = []
    for k in keys:
        st = states[k]
        cp = st["info"]["profile"]["combatPower"]
        plan = plan_for(k)
        a = plan["main"]
        routes = plan.get("special_only")
        if routes:
            changed = any(route.get("swaps") for route in routes.values())
            growth = any(route.get("growth") for route in routes.values())
            locked = all(route.get("locked") for route in routes.values())
            total = _special_total(routes)
            if k == "nimeiya":
                label = (
                    f"<span>{e(st['C']['name'])}の特別盤だけを振り直す ›</span><b>{_signed(total)} CP</b>"
                )
            else:
                if changed:
                    status = f"{_signed(total)} CP"
                elif growth:
                    status = "現在は交換なし・育成順あり"
                elif locked:
                    status = "未解放"
                else:
                    status = "現在のまま"
                label = f"<span>{e(st['C']['name'])}の特別盤</span><b>{status} ›</b>"
            special.append(f'<a class="cp-link" href="#{e(k)}-cp-special">{label}</a>')
        policy = "メイン・火力を下げない" if plan.get("guarded") else "サブ・戦闘力優先"
        rows.append(f"""<a class="cp-row" href="#{e(k)}-cp">
<strong>{e(st["C"]["name"])}<small class="cp-policy">{policy}</small>
<small class="cp-row-impact"><span>ボス {_rate(a.boss)}</span><span>雑魚 {_rate(a.mob)}</span></small></strong>
<span><small>現在 </small>{cp:,}</span>
<span><small>スキル </small>{_signed(a.skill_gain)}</span>
<span><small>スティグマ </small>{_signed(a.stigma_gain)}</span>
<span><small>盤 </small>{_signed(a.board_gain)}</span>
<b><small>合計 </small>{_signed(a.gain)}</b>
<strong><small>推定 </small>{cp + a.gain:,} <i aria-hidden="true">›</i></strong></a>""")
    special_links = f'<div class="cp-special-links">{"".join(special)}</div>' if special else ""
    return f"""<section class="cp-overview" id="cp-overview"><h2>戦闘力の伸びしろ</h2>
<p class="note">現在の使用点と確認済みのスティグマの余りで振り直した場合の推定です。メインのにめいやは対ボス・雑魚の火力指数をどちらも下げない範囲、サブ6人は戦闘力優先で選んでいます。キャラ名を押すと変更手順を確認できます。</p>
<div class="cp-list"><div class="cp-row cp-head" aria-hidden="true"><span>キャラクター</span><span>公式CP</span>
<span>スキル</span><span>スティグマ</span><span>盤面</span><span>増減</span><span>変更後の推定CP</span></div>
{"".join(rows)}</div>
{special_links}
<p class="note">タイトルや装備の交換、追加の結晶は含めていません。サブは戦闘力を優先するため、火力・回復量・耐久力が下がる場合があります。</p>
<p class="note">{_link("https://jinwktk.github.io/A2CharaGuide/cp-20261225.html", "2026年12月25日の振り直し早見表（当時の記録）")}　14時41分時点の旧配分です。現在はこのページの方針を優先してください。</p>
{_method()}</section>"""


def _fold(label, value, body, anchor=""):
    attr = f' id="{e(anchor)}"' if anchor else ""
    return (
        f'<details class="cp-fold"{attr}><summary>{e(label)}<b>{value}</b></summary>'
        f'<div class="cp-body">{body}</div></details>'
    )


def allocation_check(k, st, plan):
    """公式の現在値とCP全体案の最終状態を、実行対象だけに絞って照合する。"""
    main = plan["main"]
    current_raw = {skill["name"]: skill["base0"] for skill in st["skills"]}
    current_stigmas = {name: level for name, level in st["stig_cur"].items() if level}
    rows = []
    actionable = 0

    def add(category, label, detail, anchor, *, pending=False):
        nonlocal actionable
        actionable += int(pending)
        explanation = f"<span>{e(detail)}</span>" if detail else ""
        rows.append(
            f'<li><span class="pdk">{e(category)}</span>'
            f'<b><a href="#{e(k)}-{e(anchor)}">{e(label)}</a></b>{explanation}</li>'
        )

    skill_names = {name for name in current_raw | main.raw if current_raw.get(name) != main.raw.get(name)}
    add(
        "スキル",
        f"{len(skill_names)}技差" if skill_names else "一致",
        "素Lvを確認" if skill_names else "",
        "cp-skill",
        pending=bool(skill_names),
    )

    stigma_names = {
        name
        for name in current_stigmas | main.stigmas
        if current_stigmas.get(name, 0) != main.stigmas.get(name, 0)
    }
    budget = cpalloc.stigma_budget(st)
    wait = bool(stigma_names and budget > st["st0"] and _next_without_reset(st, budget, main.stigma_gain))
    add(
        "スティグマLv",
        (
            f"今は維持可（{len(stigma_names)}技差）"
            if wait
            else (f"{len(stigma_names)}技差" if stigma_names else "一致")
        ),
        (
            "あと1点待つ案があります。今すぐの振り直しは任意です。"
            if wait
            else "公式表示の技とLvを確認"
            if stigma_names
            else ""
        ),
        "cp-stigma",
        pending=bool(stigma_names and not wait),
    )

    def board_difference(target):
        removed = sum(len(st["S0"][board] - cells) for board, cells in target.items())
        opened = sum(len(cells - st["S0"][board]) for board, cells in target.items())
        return removed, opened

    for name in cpplan.GROUPS:
        route = plan["boards"][name]
        if route.get("locked"):
            add(name, "未解放", "解放後の育成順は漏れ判定に含めません。", "cp-board")
            continue
        removed, opened = board_difference(route["now"])
        if removed or opened:
            add(
                name,
                f"{removed + opened}マス差",
                f"外す{removed}・開ける{opened}",
                "cp-board",
                pending=True,
            )
        elif name != "通常4盤" and route.get("spent", 0) == 0:
            add(name, "現在0点", "交換なし。追加結晶の育成順は別", "cp-board")
        else:
            add(name, "一致", "", "cp-board")

    add(
        "タイトル",
        "装着中を確認",
        "所持不明の候補は漏れ判定外",
        "cp-title",
    )
    status = (
        f"<p><b>CP案との差が{actionable}項目あります。</b>　下の行から手順を確認できます。</p>"
        if actionable
        else '<p class="pdok">今すぐ直す必要がある差はありません。</p>'
    )
    return status + '<ul class="pdl">' + "".join(rows) + "</ul>"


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


def _stigmas(st, a, guarded=False):
    current = st["stig_cur"]
    rows, stages = [], []
    for name in dict.fromkeys([*a.stigmas, *current]):
        old, new = current.get(name, 0), a.stigmas.get(name, 0)
        if not old and not new:
            continue
        cost = STIG_COST[new] - STIG_COST[old]
        gain = cpmodel.stigma_cp(new) - cpmodel.stigma_cp(old)
        if not new:
            tag = "外す" if name in st.get("stig_equip", current) else "ポイントを戻す"
        else:
            tag = "新規" if not old else ("維持" if old == new else "変更")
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
    budget = cpalloc.stigma_budget(st)
    spare = budget - st["st0"]
    current_points = (
        f'<p class="cp-callout">現在の使用 {st["st0"]}点 ＋ 未使用 {spare}点 ＝ <b>所持 {budget}点</b></p>'
        if spare
        else ""
    )
    table = _table(
        ("スティグマ", "Lv", "点数", "推定CP"),
        [row for _, row in sorted(rows, key=lambda pair: pair[0])],
        "cp-st",
    )
    unchanged = all(current.get(name, 0) == a.stigmas.get(name, 0) for name in {*current, *a.stigmas})
    if unchanged:
        note = "今の装着とLvを維持します。"
    elif a.stigma_gain and any(cost < 0 for cost, _ in rows):
        note = "先に下げる技からポイントを戻します。"
    elif a.stigma_gain:
        note = "未使用ポイントだけで上げられます。"
    elif guarded:
        note = (
            "CPは同点です。メインの同点比較により、対ボス・雑魚の低い方の火力上昇を優先して振り替えます。"
            "下げるスティグマの防御・支援などの自動効果は失うため、下の効果名も確認してください。"
        )
    else:
        note = "CPは同じですが、装着またはLvを振り替える案です。"
    effects = "<h4>変わる自動効果</h4><ul>" + "".join(stages) + "</ul>" if stages else ""
    return (
        f"{current_points}<p>{len(a.stigmas)}枠　<b>{used} / {budget}点</b>　配分後の残り {budget - used}点。"
        f"{note}</p>" + table + effects
    )


def _next_without_reset(st, budget, proposed_gain):
    """あと1点で現配分のまま最適な節目に届く場合、振り直しなしの操作を示す。"""
    current = {name: lv for name, lv in st["stig_cur"].items() if lv}
    target = cpalloc.stigmas(st, extra=1)
    if target.keys() != current.keys():
        return ""
    changed = [n for n in current if target[n] != current[n]]
    if len(changed) != 1:
        return ""
    name = changed[0]
    old, new = current[name], target[name]
    gain = cpplan.score_stigmas(target) - cpplan.score_stigmas(current)
    if new != old + 1 or new % 5 or gain <= proposed_gain:
        return ""
    return (
        '<p class="cp-callout"><b>振り直さずにあと1点待つ場合</b>　'
        f"今の配分のまま計{budget + 1}点になったら、{e(name)} Lv{old}→{new}だけ上げます。"
        f"現在比で推定 <b>{_signed(gain)} CP</b>。下の表の増加分とは重ねて加算しません。</p>"
    )


def _stigma_plan(st, plan):
    a = plan["main"]
    budget = cpalloc.stigma_budget(st)
    remaining = budget - sum(STIG_COST[lv] for lv in a.stigmas.values())
    info = _stigmas(st, a, guarded=plan.get("guarded", False))
    if budget > st["st0"] and plan.get("stigma_only"):
        only = plan["stigma_only"]
        info += f"<p>スティグマだけを変更した場合の火力指数　対ボス {_rate(only.boss)} ／ 雑魚 {_rate(only.mob)}</p>"
        direct = _next_without_reset(st, budget, a.stigma_gain)
        if direct:
            return direct + f"<h4>今すぐ振り直す場合　推定 {_signed(a.stigma_gain)} CP</h4>" + info
    if remaining > 0:
        options = [
            (STIG_COST[lv + 1] - STIG_COST[lv], name, lv) for name, lv in a.stigmas.items() if 0 < lv < 20
        ]
        if options and min(options)[0] > remaining:
            price, name, lv = min(options)
            gain = cpmodel.stigma_cp(lv + 1) - cpmodel.stigma_cp(lv)
            info += (
                f'<p class="cp-callout"><b>残り{remaining}点は温存</b>　あと{price - remaining}点で'
                f"{e(name)} Lv{lv}→{lv + 1}（{price}点）。この配分からさらに {_signed(gain)} CPです。</p>"
            )
    if not plan.get("next_stigma"):
        return info
    cost, target = plan["next_stigma"]
    changes = "、".join(
        f"{e(n)} {_change(a.stigmas.get(n, 0), target.get(n, 0))}"
        for n in dict.fromkeys([*target, *a.stigmas])
        if a.stigmas.get(n) != target.get(n)
    )
    gain = cpplan.score_stigmas(target) - cpplan.score_stigmas(a.stigmas)
    if gain <= 0:
        return info
    if cost == 1:
        # 次の節目が現在のLvなら、一度下げてすぐ上げ直す手間を省ける。
        raised = [n for n in target if target[n] != a.stigmas.get(n, 0)]
        if len(raised) == 1 and target.keys() == a.stigmas.keys():
            name = raised[0]
            if st["stig_cur"].get(name) == target[name] > a.stigmas[name]:
                total = cpplan.score_stigmas(target) - cpplan.score_stigmas(st["stig_cur"])
                return (
                    '<p class="cp-callout"><b>あと1点待って振り直す場合</b>　'
                    f"計{budget + 1}点になったら、{e(name)}はLv{target[name]}のまま、ほかの技を下の表に合わせます。"
                    f"現在比で推定 <b>{_signed(total)} CP</b>。下の表の増加分とは重ねて加算しません。</p>"
                    f"<h4>今すぐ振り直す場合　推定 {_signed(a.stigma_gain)} CP</h4>" + info
                )
    return info + (
        f'<p class="cp-callout">次の自動効果まであと{cost}点。表の配分から {changes}。'
        f"計{budget + cost}点で、表の配分から {_signed(gain)} CPです。</p>"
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
    """指定の順番での火力・累計CPと、この区分だけで減る能力を表示。"""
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
        estimate = base + round(p.get("prior_gain", 0) + gain)
        power = p.get("stop_power", {}).get(end)
        safe_power = power is not None and cpplan.meets_floor(*power)
        if gain >= 0 and safe_power and all(stats.get((key, ""), 0) >= 0 for key in ("HP", "MP")):
            preserved = (end, estimate)
        losses = [_lost_stats(stats)] + [
            f"{e(n)} {before[n]}→{lv}" for n, lv in shown.items() if lv < before[n]
        ]
        text = "、".join(filter(None, losses)) or "なし"
        fire = f"ボス {_rate(power[0])}<br>雑魚 {_rate(power[1])}" if power is not None else "—"
        rows.append(
            f"<tr><td>{end}</td><td>{estimate:,}<small>盤 {_signed(gain)}</small></td>"
            f"<td>{fire}</td><td>{text}</td></tr>"
        )
    note = ""
    if preserved and preserved[0] < len(p["swaps"]):
        step, estimate = preserved
        note = (
            f'<p class="cp-callout"><b>{step}手目</b>で一区切り。ここではこの区分のHP・MPが減らず、'
            f"火力指数も公式の現在値以上です。推定 <b>{estimate:,} CP</b>です。</p>"
        )
    explanation = (
        "<p>推定CPと火力指数は素Lv・スティグマを含む累計です。減る能力と表示Lvはこの区分だけの差です。"
        "火力の判定には丸める前の値を使います。</p>"
    )
    table = _table(("手数", "推定CP", "火力指数", "この区分で減るもの"), rows, "cp-stages")
    return note + _fold("途中で止めた場合", "CPと損失を比較", explanation + table)


def _sequence(plan):
    if not plan.get("guarded") or not plan.get("stages"):
        return ""
    rows = []
    for i, stage in enumerate(plan["stages"], 1):
        rows.append(
            f'<tr><td>{i}</td><th scope="row">{e(stage["name"])}</th>'
            f"<td>{_signed(stage['gain'])}</td><td>{_rate(stage['boss'])}</td>"
            f"<td>{_rate(stage['mob'])}</td></tr>"
        )
    table = _table(("順", "反映する区分", "累計CP差", "対ボス", "雑魚"), rows, "cp-sequence")
    return (
        '<h4>この順で反映</h4><p class="cp-caution">火力を先に補う順です。区分を単独で動かした値や、'
        "順番を変えた途中状態では火力が下がる場合があります。メインの火力条件は、下の全区分を反映した最終状態で判定しています。</p>"
        + table
    )


def _earlier_stop(st, plan):
    """同じ交換経路で、最終案より両方の火力に余裕がある最も高いCPの区切り。"""
    if not plan.get("guarded"):
        return ""
    main = plan["main"]
    current = st["info"]["profile"]["combatPower"]
    best = None
    for name in plan["order"]:
        route = plan["boards"][name]
        for step, gain in route["stops"]:
            boss, mob = route["stop_power"][step]
            if round(boss, 2) <= round(main.boss, 2) or round(mob, 2) <= round(main.mob, 2):
                continue
            total = main.skill_gain + main.stigma_gain + round(route["prior_gain"] + gain)
            if 0 < total < main.gain and (best is None or total > best[0]):
                best = (total, name, step, boss, mob)
    if best is None:
        return ""
    gain, name, step, boss, mob = best
    return (
        f'<p class="cp-callout"><b>火力に余裕を残す場合</b>　上の順で進め、{e(name)}の{step}手目で止めると'
        f"推定 <b>{current + gain:,} CP</b>。最終案より{main.gain - gain:,} CP低く、"
        f"現在比で対ボス {_rate(boss)}・雑魚 {_rate(mob)} です。</p>"
    )


def _boards(k, st, plan, svg_board):
    a = plan["main"]
    body = [
        "<p>通常4盤は結晶を共有します。アリエル・アスフェル・マルクタンは別会計です。</p>",
        _sequence(plan),
        _earlier_stop(st, plan),
    ]
    before = cpplan.levels(st, a.raw, st["S0"])
    changes = [f"{e(n)} {before[n]}→{lv}" for n, lv in a.shown.items() if lv != before[n]]
    if changes:
        body.append(
            '<p class="cp-callout">盤面による表示Lvの変化（盤のCPに算入済み）　'
            + "、".join(changes)
            + "</p>"
        )
    growth = []
    boards = list(plan["boards"].items())
    if plan.get("guarded") and plan.get("order"):
        order = {name: i for i, name in enumerate(plan["order"])}
        boards.sort(key=lambda item: (not item[1]["swaps"], order.get(item[0], len(order))))
    for name, p in boards:
        if p["swaps"]:
            if p.get("one_point"):
                (board, (r1, c1), _), (_, (r2, c2), _) = p["swaps"][:2]
                body.append(
                    f'<p class="cp-callout"><b>{e(bd.BN[board])}の1点だけ直す場合</b>　'
                    f"{r1}行{c1}列を外し、戻った1点で{r2}行{c2}列を開けます。"
                    f"2手目で止めても推定 {_signed(p['one_point'])} CPです。"
                    f'<a href="#{e(k)}-board">盤面タブの2手</a>と同じなので、実行は一度だけです。</p>'
                )
            if len(p["stops"]) > 1 or p.get("stop_power"):
                steps = []
                for i, value in p["stops"]:
                    power = p.get("stop_power", {}).get(i)
                    fire = (
                        f"<small>ボス {_rate(power[0])} ／ 雑魚 {_rate(power[1])}</small>"
                        if power is not None
                        else ""
                    )
                    steps.append(f"<span>{i}手目 {_signed(value)}{fire}</span>")
                context = (
                    "上の順番で、ここより前の区分まで反映した場合の火力です。"
                    if plan.get("order")
                    else "素Lv・スティグマとこの区分だけを変更した場合の火力です。"
                )
                body.append(
                    f"<p>{e(name)}で結晶の収支が0に戻る手数と、この区分の推定CP差です。{context}</p>"
                    f'<div class="cp-stops">{"".join(steps)}</div>'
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


def _special_total(routes):
    """順番どおりの最終累計。維持・未解放の区分も前段の累計を引き継ぐ。"""
    total = 0
    for route in routes.values():
        total = route.get("total_gain", total + route.get("gain", 0))
    return total


def _main_special_only(k, st, routes, svg_board):
    """通常盤とスキルを触らない案。単独の差と、上から順に反映した累計を分ける。"""
    if not routes:
        return ""
    current = st["info"]["profile"]["combatPower"]
    rows, maps, cautions = [], [], []
    applied = []
    total = 0
    for board, route in routes.items():
        name = e(bd.BN[board])
        moves = route["swaps"]
        if not moves:
            action = "未解放" if route["locked"] else "維持"
            rows.append(
                f'<tr><th scope="row">{name}<small>{route["spent"]}点</small></th>'
                f'<td colspan="3">{action}</td></tr>'
            )
            continue
        if board == 6:
            cautions.append(
                f"PvP回避を残すなら、<b>{current + total:,} CP</b>で止めます。"
                "アスフェルは任意です。MPが50増え、PvP回避が3下がります。"
            )
        total = route["total_gain"]
        rows.append(
            f'<tr><th scope="row"><a href="#{e(k)}-cp-special-{board}">{name}</a>'
            f"<small>{route['spent']}点・{len(moves)}手</small></th>"
            f"<td><b>{current + total:,}</b><small>この盤 {_signed(route['gain'])}</small></td>"
            f"<td>{_rate(route['total_boss'])}</td><td>{_rate(route['total_mob'])}</td></tr>"
        )
        if not cpplan.meets_floor(route["boss"], route["mob"]):
            cautions.append(
                f"{'、'.join(applied)}を終えてから{name}へ進んでください。"
                f"この盤だけだと対ボス {_rate(route['boss'])}、雑魚 {_rate(route['mob'])} です。"
            )
        applied.append(name)
        stats = _stat_changes(st, moves)
        gained = "、".join(
            f"{e(label)} +{amount:f}{unit}" for (label, unit), amount in sorted(stats.items()) if amount > 0
        )
        lost = _lost_stats(stats)
        maps.append(
            f'<div class="cp-isolated"><h4>{len(applied)}．{name}{"（任意）" if board == 6 else ""}</h4>'
            f"<p><b>増える能力</b>　{gained or 'なし'}</p>"
            f'<p class="cp-caution"><b>減る能力</b>　{lost or "なし"}</p>'
            + boardview.cp_exchange(k, st, svg_board, bd.BN[board], route, special_only=True)
            + f'<p><a href="#{e(k)}-cp-special">特別盤の比較に戻る ↑</a></p></div>'
        )
    body = f"<p>基準は現在の <b>{current:,} CP</b> です。スキル・スティグマ・通常4盤は変えません。上の全体案とは併用しません。</p>"
    if maps:
        body += "<p>盤名を押すと手順を開けます。推定CPと火力指数は、上から順に各盤を最後まで反映したときの累計です。</p>"
    body += _table(("変更順", "推定CP", "対ボス", "雑魚"), rows, "cp-special")
    body += "".join(f'<p class="cp-special-note">{text}</p>' for text in cautions)
    if maps:
        body += (
            '<p class="note">専用結晶は盤ごとに使います。途中で止めると火力が下がることがあります。'
            "解除費用はゲーム内で確認してください。"
            "PvP専用効果は0 CPと仮定し、PvE回避・再生貫通など係数不明の効果は加点していません。</p>"
        )
    return _fold("特別盤だけの振り直し", f"{_signed(total)} CP", body + "".join(maps), f"{k}-cp-special")


def _pvp_keep(st, board, route, current, prior):
    """アスフェル主案でPvP増幅・耐性を失う場合の停止値と独立代替案。"""
    primary = _stat_changes(st, route.get("swaps") or ())
    protected = {"PvPダメージ耐性", "PvPダメージ増幅"}
    losses = [name for (name, _unit), amount in primary.items() if name in protected and amount < 0]
    if not losses:
        return ""
    keep = "PvPダメージ" + "・".join(
        name.removeprefix("PvPダメージ") for name in sorted(losses, reverse=True)
    )
    stop = current + round(prior)
    intro = (
        f'<div class="cp-pvp-keep"><h5>PvPダメージ耐性・増幅を残す場合</h5>'
        f"<p>この盤を変えなければ、特別盤だけの累計は推定 <b>{stop:,} CP</b> です。</p>"
    )
    alternative = route.get("pvp_keep") or {}
    moves = alternative.get("swaps") or []
    if not moves:
        return intro + '<p class="note">増幅・耐性を残すなら、アスフェルは現在のままにします。</p></div>'

    balance = 0
    rows = []
    for index, (actual, (row, col), cost) in enumerate(moves, 1):
        balance -= cost
        node = st["B"][actual][row, col]
        action = "外す" if cost < 0 else "開ける"
        effect = bd.eff(node).replace(";", "・")
        rows.append(
            f'<tr><th scope="row">{index}</th><td>{action}</td>'
            f"<td>{row}行{col}列</td><td>{e(effect)}</td><td>{balance}</td></tr>"
        )
    change = _stat_changes(st, moves)
    gained = "、".join(
        f"{e(name)} +{amount:f}{unit}" for (name, unit), amount in sorted(change.items()) if amount > 0
    )
    lost = _lost_stats(change)
    gain = alternative.get("gain", 0)
    estimate = current + round(prior + gain)
    body = (
        "<p><b>主案とは併用しません。</b>　アリエル・マルクタンの変更後、アスフェルは主案の代わりに下の手順を使います。"
        f"この盤 {_signed(gain)} CP、累計推定 <b>{estimate:,} CP</b>です。</p>"
        f"<p><b>増える能力</b>　{gained or 'なし'}</p>"
        f'<p class="cp-caution"><b>減る能力</b>　{lost or "なし"}</p>'
        + _table(("手", "操作", "場所", "効果", "残り"), rows, "cp-route cp-pvp-route")
    )
    return intro + _fold(f"{keep}を残す代替{len(moves)}手", f"{_signed(gain)} CP", body) + "</div>"


def _sub_special_only(k, st, routes, svg_board):
    """サブの現在配分を固定し、特別盤だけを戦闘力優先で比較する。"""
    current = st["info"]["profile"]["combatPower"]
    rows, maps, growth, after_unlock, pvp_risks = [], [], [], [], []
    total = 0
    prior_gain = 0.0
    changed_count = 0
    for board, route in routes.items():
        name = e(bd.BN[board])
        moves = route.get("swaps") or []
        total = route.get("total_gain", total + route.get("gain", 0))
        future = route.get("growth") or []
        if moves:
            rows.append(
                f'<tr><th scope="row"><a href="#{e(k)}-cp-special-{board}">{name}</a>'
                f"<small>{route['spent']}点・{len(moves)}手</small></th>"
                f"<td><b>{current + total:,}</b><small>この盤 {_signed(route['gain'])}</small></td>"
                f"<td>{_rate(route['total_boss'])}</td><td>{_rate(route['total_mob'])}</td></tr>"
            )
            changed_count += 1
            stats = _stat_changes(st, moves)
            gained = "、".join(
                f"{e(label)} +{amount:f}{unit}"
                for (label, unit), amount in sorted(stats.items())
                if amount > 0
            )
            lost = _lost_stats(stats)
            protected = {"PvPダメージ耐性", "PvPダメージ増幅"}
            pvp_loss = "、".join(
                f"{e(label)} {amount:f}{unit}"
                for (label, unit), amount in sorted(stats.items())
                if label in protected and amount < 0
            )
            if pvp_loss:
                guidance = (
                    "下の代替案で減る能力も確認してください"
                    if route.get("pvp_keep")
                    else "この盤を維持してください"
                )
                pvp_risks.append(
                    f'<p class="cp-caution cp-pvp-alert"><b>アスフェル主案で {pvp_loss}</b>。'
                    f"PvPも重視する場合は、{guidance}。</p>"
                )
            maps.append(
                f'<div class="cp-isolated"><h4>{changed_count}．{name}</h4>'
                f"<p><b>増える能力</b>　{gained or 'なし'}</p>"
                f'<p class="cp-caution"><b>減る能力</b>　{lost or "なし"}</p>'
                f'<p class="note">この盤だけの火力　対ボス {_rate(route["boss"])} ／ '
                f"雑魚 {_rate(route['mob'])}。戦闘力を優先した結果です。</p>"
                + boardview.cp_exchange(k, st, svg_board, bd.BN[board], route, special_only=True)
                + _pvp_keep(st, board, route, current, prior_gain)
                + f'<p><a href="#{e(k)}-cp-special">特別盤の比較に戻る ↑</a></p></div>'
            )
        else:
            unlock_steps = route.get("after_unlock") or []
            if route.get("locked"):
                action = "未解放・解放後の取得先あり" if unlock_steps else "未解放"
            elif future and not route.get("spent"):
                action = "現在0点・追加結晶で育成"
            elif future:
                action = "現在のまま・追加結晶で育成"
            else:
                action = "現在のまま"
            rows.append(
                f'<tr><th scope="row">{name}<small>{route.get("spent", 0)}点</small></th>'
                f'<td colspan="3">{action}</td></tr>'
            )
            if route.get("locked") and unlock_steps:
                unlock_board, (row, col), cost = unlock_steps[0]
                effect = bd.eff(st["B"][unlock_board][row, col]).replace(";", "・")
                after_unlock.append(
                    f"<li><b>{name}</b>　{row}行{col}列「{e(effect)}」を{cost}点で開けます。</li>"
                )
        if future:
            extra = cpplan.EXTRA_CRYSTALS - route.get("remaining", cpplan.EXTRA_CRYSTALS)
            growth.append(
                _fold(
                    f"{name}　追加{extra}点",
                    f"{_signed(route.get('future_gain', 0))} CP",
                    _growth(st, route),
                )
            )
        prior_gain += route.get("gain", 0)

    body = (
        f"<p>基準は現在の <b>{current:,} CP</b> です。スキル・スティグマ・通常4盤は変えず、"
        "特別盤だけを戦闘力優先で比べます。</p>"
        '<p class="cp-special-note"><b>上の全体案と同じ特別盤です。</b>　ここに出すCP差は、特別盤だけを現在から変えた値です。'
        "上の合計へ重ねて加算しません。対ボス・雑魚火力が下がる案も含みます。</p>"
    )
    if maps:
        body += "<p>盤名を押すと手順を開けます。推定CPと火力指数は、上から順に反映した累計です。各手順内に、この盤単独の火力差も表示します。</p>"
    body += _table(("変更順", "累計推定CP", "累計ボス", "累計雑魚"), rows, "cp-special")
    body += "".join(pvp_risks)
    if growth:
        body += (
            f"<h4>追加の専用結晶を集めたら</h4><p>各盤で最大{cpplan.EXTRA_CRYSTALS}点を追加する例です。"
            "現在の推定CPには含めません。現在0点の盤も、最初に開けるマスから確認できます。</p>"
            + "".join(growth)
        )
    if after_unlock:
        body += (
            "<h4>未解放盤を開けたら</h4>"
            '<p class="note">現在の公式CPから差を計算できないため、推定CPには含めません。最初の取得先だけを参考表示します。</p>'
            f'<ul class="cp-unlock">{"".join(after_unlock)}</ul>'
        )
    if maps:
        body += (
            '<p class="note">専用結晶は盤ごとに使います。途中で止めると能力や火力が下がることがあります。'
            "解除費用はゲーム内で確認してください。PvP専用効果は0 CPと仮定し、"
            "PvE回避・再生貫通など係数不明の効果は加点していません。</p>"
        )
    return _fold("特別盤だけの戦闘力案", f"{_signed(total)} CP", body + "".join(maps), f"{k}-cp-special")


def _special_only(k, st, routes, svg_board):
    """メインの火力維持案と、サブの戦闘力優先案を分けて表示する。"""
    if not routes:
        return ""
    if k == "nimeiya":
        return _main_special_only(k, st, routes, svg_board)
    return _sub_special_only(k, st, routes, svg_board)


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
    return (
        f'<p class="cp-impact">火力指数の試算<span>対ボス <b>{_rate(a.boss)}</b></span>'
        f"<span>雑魚狩り <b>{_rate(a.mob)}</b></span></p>"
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
    for board, route in (plan.get("special_only") or {}).items():
        if route["swaps"]:
            options.append((f"特別盤のみ・{bd.BN[board]}までの累計", route["total_gain"]))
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
    guarded = bool(plan.get("guarded"))
    if guarded:
        policy = (
            '<p class="cp-policy-note"><b>メインの選定条件</b>　対ボス・雑魚の火力指数が丸める前の値で両方とも現在以上になる案に絞りました。'
            f"スキル {st['sk0']}点・スティグマ {cpalloc.stigma_budget(st)}点と今の結晶で、探索した候補の中で戦闘力が最大です。"
            "</p>"
        )
        if 0 <= min(a.boss, a.mob) < 0.05 and a.gain > 0:
            policy += (
                '<p class="note">火力の上積みはわずかです。'
                f"対ボス {a.boss:+.3f}%・雑魚 {a.mob:+.3f}%の試算なので、"
                "変更前後に同じ敵・同じ回しで実測してください。</p>"
            )
        unconstrained = plan.get("unconstrained")
        if unconstrained is not None and unconstrained.gain > a.gain:
            policy += (
                f'<p class="cp-caution"><b>さらに{unconstrained.gain - a.gain:,} CP上がる案は除外</b>　'
                f"現在比で対ボス {_rate(unconstrained.boss)}・雑魚 {_rate(unconstrained.mob)} と試算されるためです。</p>"
            )
    else:
        policy = (
            '<p class="cp-policy-note"><b>サブの選定条件</b>　公式の使用点と確認済みのスティグマの余りを使い、戦闘力を優先しています。'
            "対ボス・雑魚の火力指数が下がる候補も含みます。</p>"
        )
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
{_impact(a)}{policy}
{_priority(st, a)}{_losses(st, a)}{cost}
<p class="note">現在の装備・タイトルと従来の回しで、全手順を終えたときの推定です。火力指数は小数第2位まで表示し、支援・回復・耐久は含みません。実測DPSを保証しません。</p>"""
    parts = [blurb]
    for slug, label, gain, body in [
        ("skill", "スキルの振り直し", a.skill_gain, _skills(st, a) + _specializations(st, a, picks)),
        (
            "stigma",
            "スティグマの配分",
            a.stigma_gain,
            _stigma_plan(st, plan),
        ),
        ("board", "ディーヴァニオン", a.board_gain, _boards(k, st, plan, svg_board)),
    ]:
        parts.append(_fold(label, f"{_signed(gain)} CP", body, f"{k}-cp-{slug}"))
    parts.append(_special_only(k, st, plan.get("special_only"), svg_board))
    alt = (
        ("<p><b>メインの火力条件で選んだ案ではありません。</b>　" if guarded else "<p>")
        + "こちらは上の案と併用せず、公式の現在値から選びます。盤は動かさず、パッシブLvと"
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
        f'<p class="note"><a href="#{e(k)}-pending">振り直しの確認</a>で、戦闘力案と実戦用PvE案を別々に確認できます。'
        "この下の育成プラン・盤面・プリセットは実戦向けです。</p>"
    )
    return "".join(parts)
