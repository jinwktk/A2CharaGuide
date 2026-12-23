"""特別盤の職別比較、付け替え、次の投資先を同じ提案から表示する。"""

from html import escape

import bd
import boardstudy
import boardview
import specialboard as sp

USE = {5: "PvE・ボス", 6: "PvP", 7: "武器・基礎能力"}
LABEL = {"empty": "未配分", "locked": "未解放", "ready": "付け替え", "keep": "現状維持", "hold": "再確認"}
SOURCE = "https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2245005afb139813518255"


def _fmt(v):
    return "—" if v is None else f"{v:g}"


def _diff(nodes, old, new, focus):
    changes = sp.changes(nodes, old, new)
    order = {name: i for i, name in enumerate(focus)}
    changes.sort(key=lambda item: (order.get(item[0], 100), item[0]))
    rows = []
    for up, label in [(True, "伸びる"), (False, "下がる")]:
        items = "".join(
            f'<span class="bs-item">{escape(name)} {value:+g}{"pt" if percent else ""}</span>'
            for name, value, percent in changes if (value > 0) == up
        )
        if items:
            rows.append(f'<div class="bs-diff {"up" if up else "down"}"><b>{label}</b><span>{items}</span></div>')
    return "".join(rows)


def _comparison(st, board, plan):
    sample = plan["sample"]
    region, local = sample["asia"], sample["yus"]
    n = region["users"]
    nodes = st["B"][board]
    examples = plan["profile"]["examples"]
    future = plan["now"].union(plan["future"])
    counts = [sp.counts(nodes, cells) for cells in (plan["current"], plan["now"], future)]
    labels = sample["labels"]
    headers = "".join(f'<th>AS {e["rank"]}位<br><small>{e["points"]}点</small></th>' for e in examples)
    rows = []
    for i, name in enumerate(labels):
        record = region["effects"][name]
        local_record = local["effects"][name]
        a, b, c = (counter[name] for counter in counts)
        change = ' class="bs-change"' if a != b or b != c else ""
        local_count = str(local_record["full"]) if local["users"] else "—"
        cells = "".join(f'<td>{e["counts"][i]}</td>' for e in examples)
        rows.append(
            f'<tr{change}><th scope="row">{escape(name)} <small>最大{record["max"]}</small></th>'
            f'<td>{a} → <b>{b}</b> → {c}</td><td>{_fmt(record["med"])}</td>'
            f'<td>{record["full"]} / {record["zero"]}</td><td>{local_count}</td>{cells}</tr>'
        )
    counts_str = ",".join(map(str, sample["hits"]))
    source = boardstudy.RANKS[st["C"]["cls"]]["source"]
    rank_link = boardstudy.RANK_URL + source
    peer = '同職の使用者で最上位の人と、その人を除き調査時の使用点に最も近い人' if not plan["profile"].get("reference") else '同職の使用者で最上位の人と、参考にした人（同一なら別の近い例）'
    if local["n"]:
        local_info = f'ユスティエルは対象{local["n"]}人中{local["users"]}人が使用。'
    else:
        local_info = 'ユスティエルの上位100人には同職の該当者がいません。'
    local_head = f'全取得 {local["users"]}人中' if local["users"] else '使用者なし'
    return (
        '<details class="bs-data sp-data">'
        f'<summary>上位者の取り方と比べる　<span>取得率マップ・効果別の比較</span></summary>'
        f'<p>アジア同職上位{region["n"]}人のうち、使用あり{n}人、解放済み0点{region["unlocked"]-n}人、'
        f'未解放{region["n"]-region["unlocked"]}人。{local_info}</p>'
        '<p>集計対象はこの盤で1点以上使用した人です。本人と右端の個人例はマス数、全／0は全取得／未取得の人数です。'
        '複合マスはそれぞれの効果に数えています。</p>'
        '<div class="sp-compare">'
        f'<div class="sp-heat" data-users="{n}" data-hits="{counts_str}">'
        f'<b>{bd.BN[board]}　同職の取得率（%）</b>'
        '<div class="sp-scale"><span>0%</span><i></i><span>100%</span></div>'
        '<small>数字は取得した人の割合です。マスを選ぶと効果と人数を表示します。</small></div>'
        '<div class="sp-stats"><div class="tw" tabindex="0" role="region" aria-label="効果ごとの取得数">'
        '<table><thead><tr><th>効果</th><th>本人のマス数<br>現在 → 案 → 将来</th>'
        f'<th>AS<br>中央値</th><th>AS {n}人<br>全 / 0</th><th>ユスティエル<br>{local_head}</th>'
        f'{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        f'<p>個人例は{peer}です。同点の場合は戦闘力順位が高い人を選びました。</p>'
        f'<a href="{rank_link}" target="_blank" rel="noopener">職別ランキング ↗</a>　'
        '<a href="#special-rank">特別盤の調査方法</a></div></div></details>'
    )


def _quick(st, board, plan):
    nodes, sample = st["B"][board], plan["sample"]
    n = sample["asia"]["users"]

    current = sp.counts(nodes, plan["current"])
    final = sp.counts(nodes, plan["now"].union(plan["future"]))
    # 変化のある項目を先頭にする。同じなら職別に選んだ順のまま。
    focus = sorted(sample["labels"], key=lambda name: (final[name] == current[name], not final[name]))
    cards = []
    for name in focus[:3]:
        row = sample["asia"]["effects"][name]
        goal = final[name]
        if goal:
            number = row["atleast"][goal - 1]
            label = f"{goal}マス以上" if goal < row["max"] else "全取得"
        else:
            number, label = row["zero"], "未取得"
        cards.append(
            f'<div><b>{escape(name)}</b><strong>{current[name]} → {goal}'
            f' <small>/ {row["max"]}マス</small></strong><small>同職 {number}/{n}人が{label}</small></div>'
        )
    return ('<h5>現在 → 将来の取得マス数</h5><div class="sp-quick">'
            + "".join(cards) + "</div>")


def _same_budget(plan, board):
    """同点の使用者だけを別に集計。公開後に本人の使用点が変わっても調査結果は固定。"""
    cohort = plan["profile"].get("cohort")
    if not cohort:
        return ""
    n, points = cohort["n"], cohort["points"]
    if not n:
        return (f'<p class="sp-source">調査時の{points}点と同じ使用点の人は、同職の上位にいませんでした。'
                '比較表には使用点の近い例を載せています。</p>')
    if board == 7:
        text = (f'武器ダメージ増幅を2マス以上取った人は{cohort["two"]}人、'
                f'耐性を1マス以上取った人は{cohort["defensive"]}人。両方を満たす人は{cohort["both"]}人です。')
    elif board == 6 and points == 36:
        text = (f'PvPダメージ増幅を2マス以上取った人は{cohort["attack"]}人、'
                f'PvPダメージ耐性を2マス以上取った人は{cohort["defense"]}人です。')
    elif board == 6:
        text = (f'PvPの増幅・耐性を各4マス取った人は{cohort["both"]}人。'
                f'状態異常的中の全取得は{cohort["statusHit"]}人、抵抗の全取得は{cohort["statusResist"]}人です。')
    else:
        text = (f'PvEとボスの増幅を両方取り切った人は{cohort["both"]}人。'
                f'攻撃力のマス数の中央値はPvEが{_fmt(cohort["pve"])}、ボスが{_fmt(cohort["boss"])}です。')
    closest = cohort.get("closest")
    if closest and closest["changes"] <= 6:
        rank, changes = closest["rank"], closest["changes"]
        if changes == 0:
            text += f' 調査時の本人の取得マスは、同職{rank}位とすべて一致しました。'
        else:
            text += f' 調査時の本人と同職{rank}位の違いは{changes}マス。'
            delta = closest["delta"]
            if delta:
                diff = "、".join(f'{name} {v:+g}{"pt" if percent else ""}' for name, v, percent in delta)
                text += f'同じ配置にすると{diff}です。'
            else:
                text += '配置による合計効果の差はありません。'
    return (f'<div class="sp-cohort"><b>アジア同職上位で{points}点を使った{n}人</b>'
            f'<p>{escape(text)}</p></div>')


def _route(nodes, plan):
    tags = []
    for step, extra, pos in plan["stops"]:
        desc = escape(bd.eff(nodes[pos]).replace(";", "・"))
        tags.append(
            f'<li><b>＋{extra}点</b><span>{desc}</span>'
            f'<small>{step}手目　{pos[0]}行{pos[1]}列</small></li>'
        )
    return '<ol class="sp-route">' + "".join(tags) + "</ol>"


def _body(key, st, board, svg):
    nodes, plan = st["B"][board], st["special"][board]
    slug, title = sp.GROUP[board], bd.BN[board]
    profile, sample = plan["profile"], plan["sample"]
    status, used = plan["status"], plan["used"]
    parts = [
        f'<div class="sp-panel" id="{key}-{slug}" data-board-panel="{slug}">',
        '<div class="bs-panel sp-summary"><div class="bs-meta">'
        f'{title}　{USE[board]}　専用結晶 {used}点使用　'
        f'同職の使用者 {sample["asia"]["users"]}人・中央値 {_fmt(sample["asia"]["med"])}点</div>',
    ]
    if status == "hold":
        parts.append('<h4>現在の盤面を確認してください</h4>'
                     '<p>調査時と効果・取得状況が変わったため、手順を保留しています。現在の盤を維持してください。</p></div></div>')
        return "".join(parts)
    parts.append(f'<h4>{escape(profile["title"])}</h4>')
    if "summary_count" in plan:
        parts.append(f'<p class="sp-warning">公式一覧は{plan["summary_count"]}マス、盤面詳細は'
                     f'{len(plan["current"])-1}マス。取得位置と効果の合計が一致する詳細を使いました。</p>')
    if status == "locked":
        parts.append('<p class="sp-warning">この盤は未解放です。以下は解放後に専用結晶を集めてからの参考手順です。</p>')
    elif status == "empty":
        parts.append('<p>解放済みで使用は0点です。手持ちの専用結晶はゲーム内で確認してください。</p>')
    elif status == "keep":
        parts.append(f'<p>今の{used}点はそのまま残します。付け替えは不要です。</p>')
    else:
        parts.append(f'<p>専用結晶の追加なしで、{len(plan["steps"])}手で付け替えます。</p>')
    if profile["moves"] and status == "keep":
        parts.append('<p>調査で提案した取得マスはすべて開いています。</p>')
    else:
        parts.append(f'<p>{escape(profile["note"])}</p>')
    ref = profile.get("reference")
    if ref:
        parts.append(f'<p class="sp-source">参考は同職のアジア{ref["rank"]}位（{ref["points"]}点）。'
                     '公開された取得マスを使い、開ける順番はこちらで組みました。</p>')
    if plan["steps"]:
        parts.append(_diff(nodes, plan["current"], plan["now"], sample["labels"]))
        parts.append('<small>現予算での変化です。ptはパーセントポイントを示します。</small>')
    if plan["future"]:
        _, extra, pos = plan["stops"][0]
        stage = {"locked": "解放後の目標", "ready": "付け替え後の目標"}.get(status, "次の目標")
        if used + extra > sample["asia"]["high"]:
            stage = "追加点が得られた場合の目標"
        parts.append(f'<p class="bs-pause">{stage}　'
                     f'＋{extra}点で{escape(bd.eff(nodes[pos]).replace(";", "・"))}（{pos[0]}行{pos[1]}列）</p>')
        retained = []
        points = 0
        for q in plan["future"]:
            if q not in plan["current"]:
                break
            retained.append(q)
            points += sp.cost(nodes, q)
        if retained:
            labels = "・".join(f"{r}行{c}列" for r, c in retained)
            parts.append(f'<p>{labels}は一度外すマスです。専用結晶が余っていれば、'
                         f'その分を使って残せます（計{points}点）。</p>')
    parts.append(_quick(st, board, plan))
    parts.append(_same_budget(plan, board))
    parts.append(_comparison(st, board, plan))
    parts.append(f'<a class="sp-edit" data-show-board="{board}" href="#{key}-edit">{title}を調整で試す →</a></div>')
    if plan["steps"]:
        parts.append(boardview.special(key, st, svg, board, plan, "now"))
    if plan["future"]:
        parts.append(f'<h5>追加の目標　{used} → {used+plan["extra"]}点</h5>')
        parts.append('<p class="note">＋はこの盤だけに必要な追加点の累計です。通常結晶や他の盤の結晶は含みません。</p>')
        if used + plan["extra"] > sample["asia"]["high"]:
            parts.append(f'<p class="sp-warning">調査で確認できた同職の最高使用点は{sample["asia"]["high"]}点です。'
                         'それを超える分は、今後の結晶入手を想定した試算です。</p>')
        parts.append(_route(nodes, plan))
        parts.append('<details class="reason sp-extra"><summary>追加分のステータス合計</summary>')
        parts.append(_diff(nodes, plan["now"], plan["now"].union(plan["future"]), sample["labels"]))
        parts.append('<small>現予算案からの変化です。ptはパーセントポイントを示します。</small></details>')
        parts.append(boardview.special(key, st, svg, board, plan, "future"))
    else:
        parts.append('<p>掲載した目標はすべて取得済みです。</p>')
        parts.append('<div class="boards"><figure>' + svg(key, board, plan["now"], title=title + " 取得済み") + '</figure></div>')
    parts.append("</div>")
    return "".join(parts)


def board_group(key, st, normal, svg):
    nav = [
        f'<a data-sp-link="normal" aria-current="location" href="#{key}-board">'
        f'通常4盤<small>{st["n0"]}点</small></a>'
    ]
    for b, slug in sp.GROUP.items():
        plan = st["special"][b]
        status = f'{plan["used"]}点' if plan["unlocked"] else '未解放'
        nav.append(f'<a data-sp-link="{slug}" href="#{key}-{slug}">{bd.BN[b]}<small>{status}</small></a>')
    normal_header = ""
    if st["C"].get("board_rule"):
        normal_header = ('<details class="reason"><summary>通常盤の選び方と計算条件</summary>'
                         f'<p class="rnote">{escape(st["C"]["board_rule"])}</p></details>')
    return (
        '<nav class="sp-nav" aria-label="ディーヴァニオンの盤を選択">' + "".join(nav) + '</nav>'
        '<div class="sp-panel" data-board-panel="normal">' + normal_header + normal + '</div>'
        + "".join(_body(key, st, b, svg) for b in sp.GROUP)
    )


def overview(states):
    start, end = sp.DATA["time"]
    n = sp.DATA["unique"]
    lines = []
    for k, st in states.items():
        cells = []
        for b, slug in sp.GROUP.items():
            plan = st["special"][b]
            text = LABEL[plan["status"]]
            if plan["status"] == "ready":
                text = f'変更{len(plan["steps"])}手'
            cells.append(f'<td><a href="#{k}-{slug}"><span>{plan["used"]}点</span> <span>{text}</span></a></td>')
        lines.append(f'<tr><th scope="row">{escape(st["C"]["name"])}</th>{"".join(cells)}</tr>')
    samples = []
    for job, entry in sp.DATA["classes"].items():
        cells = []
        for b in sp.GROUP:
            a = entry[str(b)]["asia"]
            cells.append(f'<td><span>{a["users"]}人</span> <span>{_fmt(a["med"])}点</span></td>')
        name = next(st["C"]["clsj"] for st in states.values() if st["C"]["cls"] == job)
        samples.append(f'<tr><th scope="row">{escape(name)}<span>（{entry["5"]["asia"]["n"]}人）</span></th>{"".join(cells)}</tr>')
    heads = "".join(f'<th>{bd.BN[b]}</th>' for b in sp.GROUP)
    return (
        '<div id="special-rank" class="sp-overview"><h4>特別盤の上位調査</h4>'
        f'<p><b>{start[:10]} {start[11:16]}〜{end[11:16]}（日本時間）</b>　'
        f'通常盤と同じ戦闘力上位の{n}人について、3盤すべて（{n*3:,}枚）を公式情報室で照合しました。'
        'キャラの使用点を選ぶと、その盤の提案・同職の取得率マップ・取得手順が開きます。</p>'
        f'<div class="tw"><table><thead><tr><th>使用点</th>{heads}</tr></thead>'
        f'<tbody>{"".join(lines)}</tbody></table></div>'
        '<h5>アジア職別上位での使用人数と使用点の中央値</h5>'
        f'<div class="tw"><table><thead><tr><th>職と人数</th>{heads}</tr></thead>'
        f'<tbody>{"".join(samples)}</tbody></table></div>'
        '<p>各盤を1点以上使った人だけで中央値・取得率を計算しました。未解放と解放済み0点は別に記載しています。'
        'ユスティエルの人数は各キャラの比較表に併記し、アジアの集計には足していません。重複を除いた人数は、アジア職別519人とユスティエル59人から両方に載る26人を引いた552人です。'
        '実際に開けた順番や所持中の余り、戦闘での効果量は公開情報から分かりません。</p>'
        '<p>提案は各盤の結晶を分け、職と役割に合わせて目標を選びました。上位例を使う場合はその人の取得マスを、'
        'ほかは既存の盤からの必要点が少ない経路を使い、同じ費用なら同職での取得人数の合計が多い道を優先します。'
        '付け替えは結晶が戻る前提です。解除費用と返還はゲーム内の確認表示を優先してください。</p>'
        f'<p>マルクタンは<a href="{SOURCE}" target="_blank" rel="noopener">12月16日の公式アップデート</a>'
        'で追加されました。遠征「無の揺りかご」で得た欠片を専用結晶に変換して進めます。</p></div>'
    )
