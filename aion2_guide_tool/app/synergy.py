"""公式装備と同じ火力計算で、キャラ別の組み合わせと代替案を比較する。"""
from __future__ import annotations

import json
from copy import copy
from html import escape
from itertools import product
from pathlib import Path

import gdata
from guide_art import icon

APP = Path(__file__).resolve().parent
JS = (APP / "synergy.js").read_text(encoding="utf-8")
CSS = (APP / "synergy.css").read_text(encoding="utf-8")

# 2026-12-14 公式プロフィール再集計。列順はテンプラー5・チャンター6・クレリック6。
# この17人は用途の異なる比較例。出現確率、全プレイヤーの採用率とは区別する。
SAMPLES = {"TEMPLAR": (0, 5), "CHANTER": (1, 6), "CLERIC": (2, 6)}
GEAR = (
    ("MainHand", "武器", "戦闘速度", (5, 6, 6)),
    ("SubHand", "補助武器", "戦闘速度", (5, 6, 6)),
    ("Gloves", "腕", "戦闘速度", (5, 6, 6)),
    ("Ring1", "指輪A", ("懲罰", "岩撃砕", "断罪"), (3, 6, 3)),
    ("Ring2", "指輪B", ("連続乱打", "岩撃砕", "神聖な気"), (4, 6, 3)),
    ("Torso", "上半身", "ダメージ増幅", (5, 6, 5)),
    ("Necklace", "首", "戦闘速度", (5, 5, 5)),
    ("Shoulder", "肩", "クリティカル ダメージ増幅", (5, 6, 5)),
    ("Pants", "下半身", "ダメージ耐性", (4, 3, 5)),
    ("Earring1", "耳飾りA", ("激昂", "風の約束", "大地の恩恵"), (2, 5, 3)),
    ("Earring2", "耳飾りB", ("激昂", "攻撃準備", "大地の恩恵"), (5, 4, 3)),
    ("Helmet", "頭", ("受ける治癒量", "攻撃準備", "神の恩恵"), (4, 3, 3)),
    ("Cape", "マント", "攻撃力増加", (3, 4, 3)),
    ("Boots", "足", "移動速度", (5, 5, 6)),
)
# 同職の指輪で確認した攻撃技。値は指輪A・Bそれぞれの装着人数。
RINGS = {
    "TEMPLAR": {"懲罰": (3, 5), "連続乱打": (4, 4), "審判": (4, 3),
                "猛烈な一撃": (3, 3), "殲滅": (0, 1), "庇護の一撃": (1, 1)},
    "CHANTER": {"百裂撃": (2, 2), "回転撃": (6, 6), "岩撃砕": (6, 6),
                "撃破砕": (4, 6), "突進撃破": (2, 1)},
    "CLERIC": {"断罪": (3, 5), "神聖な気": (4, 3), "霹靂": (3, 4),
               "苦痛の連鎖": (1, 0), "弱化の烙印": (0, 1), "審判の雷": (3, 3),
               "大地の裁き": (2, 2), "稲妻乱射": (0, 1)},
}
KEEP = {
    "TEMPLAR": ("ガード", "激昂", "侮辱の咆哮", "鉄壁防御"),
    "CHANTER": ("攻撃準備", "風の約束", "岩撃砕"),
    "CLERIC": ("神の恩恵", "大地の恩恵", "治癒力強化"),
}
GUIDES = {"SORCERER": "sorcerer", "TEMPLAR": "templar", "CHANTER": "chanter", "CLERIC": "cleric"}
REASONS = {
    "TEMPLAR": "戦場の旗のLv15特化と挑発を両立。確定ガードが必要な相手には保護のシールドを使う。",
    "CHANTER": "スティグマは4つを共通にし、5つ目を手動の左2に配置。にめは集中防御、にめーやは滅火を使う。マクロを含む残り11枠は同じ配置。",
    "CLERIC": "大地の懲罰の持続延長と保護の光の支援を確保。ソロ火力だけを伸ばす配分は下の比較に掲載。",
    "SORCERER": "今の5枠を維持して炎系を優先。氷結連携のために盤面を付け替える必要はない。詠唱中に倒れる場合は、氷河強打を同じ点数の鋼鉄のバリアに替える。",
}


def options(item: dict | None, expected_id: int | None) -> set[str] | None:
    """装備一覧と詳細が一致するときだけ付与済みの効果を使う。"""
    if not expected_id or not isinstance(item, dict) or item.get("id") != expected_id:
        return None
    found = {
        entry["name"]
        for field in ("subStats", "subSkills")
        for entry in (item.get(field) or [])
        if isinstance(entry, dict) and isinstance(entry.get("name"), str)
    }
    return found or None


def ring_room(skill: str, rings: list[set[str] | None]) -> int:
    return sum(names is not None and skill not in names for names in rings)


def ring_choices(rings, skills, gain):
    """各指輪につき+1を1つまで追加。片側への重複や詳細不明の指輪を使わない。"""
    choices = [[None] + [n for n in skills if names is not None and n not in names] for names in rings]
    best = {}
    for pair in product(*choices):
        added = tuple(n for n in pair if n)
        if not added:
            continue
        value = gain(added)
        if value > best.get(len(added), (0,))[0]:
            best[len(added)] = (value, pair)
    return best


def ring_advice(st: dict, model, rings: list[set[str] | None], picks) -> tuple[str, str, tuple]:
    job = st["C"]["cls"]
    levels = {s["name"]: s["d1"] for s in st["skills"]}
    base = scores(model, st["S1"], model.stg)
    total = 2 * SAMPLES[job][1]
    skills = [n for n in RINGS[job] if levels.get(n) and n in model.skbase]
    cache = {}

    def improvement(added):
        key = tuple(sorted(added))
        if key not in cache:
            trial = copy(model)
            trial.skbase = model.skbase.copy()
            for n in key:
                trial.skbase[n] += 1
            cache[key] = sum(ratio(scores(trial, st["S1"], model.stg), base)) / 2 - 100
        return cache[key]

    choices = ring_choices(rings, skills, improvement)
    if 2 in choices and 1 in choices and round(choices[2][0], 2) <= round(choices[1][0], 2):
        del choices[2]
    tips = []
    for n, (value, pair) in sorted(choices.items()):
        names = "・".join(f"{s}Lv{levels[s] + pair.count(s)}" for s in dict.fromkeys(pair) if s)
        tips.append(f'{n}枠なら{names}（{value:+.2f}%）')
    tip = '<p>指輪の個人火力　' + '。'.join(tips) + '。交換で失う効果は別途確認。</p>' if tips else ''
    rows = []
    for name in skills:
        count = sum(RINGS[job][name])
        lv = levels[name]
        changes = []
        for n in range(1, ring_room(name, rings) + 1):
            gain = improvement((name,) * n)
            symbols = "".join("①②③④⑤"[i - 1] for i in picks(gdata.P[job][name][0], lv + n))
            changes.append(f"Lv{lv + n} {symbols}（{gain:+.2f}%）")
        status = " ／ ".join(changes) or "付与済み・未確認の指輪は除外"
        rows.append(f"<li><b>{name} Lv{lv}</b>　{count}/{total}個<br>{status}</li>")
    detail = (
        '<h4>指輪で特化を開ける場合</h4><ul>' + "".join(rows) + '</ul>'
        '<p>同職の指輪で確認できた攻撃技から、推奨ビルドのボス・雑魚の平均上昇率を比較。'
        '1枠はどちらかに+1、2枠はAとBに各+1。2枠の数字は1枠からの累計です。'
        'その指輪にすでにある技を重ねず、他の有効な効果は残す前提です。'
        '外す効果の損失、回復や操作性は含みません。回しにない技の寄与は0です。</p>'
    )
    return tip, detail, choices.get(2, choices.get(1, (0, (None, None))))[1]


def equipment(st: dict, model, picks) -> str:
    char = st["C"]
    job = char["cls"]
    index, count = SAMPLES[job]
    ids = {i["slotPosName"]: i["id"] for i in st["eq"]["equipment"]["equipmentList"]}
    rows = []
    equipped = {}
    for slot, *_ in GEAR:
        try:
            path = APP / "items" / f'{char["k"]}_{slot}.json'
            equipped[slot] = options(json.loads(path.read_text(encoding="utf-8")), ids.get(slot))
        except (OSError, ValueError):
            equipped[slot] = None
    rings = [equipped["Ring1"], equipped["Ring2"]]
    tip, details, ring_goals = ring_advice(st, model, rings, picks)
    next_step = None
    missing = False
    keep = ("命中", "武器ダメージ増幅", "ダメージ増幅", "威力", *KEEP[job], *RINGS[job])
    for slot, label, goals, seen in GEAR:
        goal = goals if isinstance(goals, str) else goals[index]
        hits = seen[index]
        names = equipped[slot]
        if slot in ("Ring1", "Ring2"):
            pos = 0 if slot == "Ring1" else 1
            goal = ring_goals[pos] or goal
            hits = RINGS[job][goal][pos]
        if names is None:
            status, retained = "未確認", "詳細を再取得"
            missing = True
        else:
            status = "維持" if goal in names else "候補"
            if goal not in names and not next_step:
                next_step = f"{label}に{goal}"
            retained = "・".join(name for name in dict.fromkeys(keep) if name in names and name != goal) or "—"
        rows.append(
            f'<tr><th scope="row">{label}</th><td>{goal} <small>{hits}/{count}人</small></td>'
            f'<td>{status}</td><td>{retained}</td></tr>'
        )
    summary = next_step or ("未確認の部位を更新" if missing else "14部位の重点効果を維持")
    return (
        f'<strong>{summary}</strong>{tip}<details><summary>14部位の候補と指輪の試算</summary>'
        '<div class="mix-table"><table><thead><tr><th>部位</th><th>重点効果・装着人数</th>'
        '<th>現在</th><th>残す候補</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
        f'<p>同職{count}人の公式装備（12月14日）。武器・補助武器・腕の戦闘速度は3職計17人全員が装着。'
        '現物の調律候補と残り枠を確認し、すぐ更新する装備への投資は控える。'
        '「—」の部位も、特化に必要なスキルLvや良い数値は維持。</p>'
        + details + '</details>'
    )


def scores(model, board, levels: dict, extra: dict | None = None) -> tuple[float, float]:
    """試算の装着・追加効果を最適化済みの共有モデルへ書き戻さない。"""
    test = copy(model)
    test.equip = [name for name, level in levels.items() if level > 0]
    test.base = dict(model.base)
    for key, points in (extra or {}).items():
        test.base[key] = test.base.get(key, 0) + points
    return (test.ev(board, "boss", levels), test.ev(board, "pve", levels))


def defensive(levels: dict, learned: set[str]) -> dict | None:
    for old, new in (("高潔の甲冑", "保護のシールド"), ("氷河強打", "鋼鉄のバリア")):
        if levels.get(old) and new in learned and not levels.get(new):
            swapped = levels.copy()
            swapped[new] = swapped.pop(old)
            return swapped
    return None


def party_swap(levels: dict, learned: set[str]) -> str:
    """保護の光と不敗のマントラが競合する固定PTで、同じ点数の1枠交換だけを提案。"""
    lv = levels.get("保護の光", 0)
    if not 0 < lv <= 20:
        return ""
    options = [
        f"{name}Lv{lv}（{role}）"
        for name, role in (("免罪", "解除・回復"), ("破滅の声", "攻撃"))
        if name in learned and not levels.get(name)
    ]
    if not options:
        return ""
    return (f'<p><b>固定パーティーでの入れ替え</b>　不敗のマントラLv{lv}以上が常に届くなら、'
            f'保護の光Lv{lv}の{gdata.STIG_COST[lv]}点を' + 'か'.join(options)
            + 'の1枠に回せます。ソロや別行動が多い戦闘では保護の光に戻します。</p>')


def order(levels: dict) -> list[str]:
    return sorted((name for name, lv in levels.items() if lv), key=lambda n: -levels[n])


def summary(levels: dict) -> str:
    return "・".join(f"{escape(n)}{levels[n]}" for n in order(levels))


def ratio(pair, base) -> tuple[float, float]:
    return (100 * pair[0] / base[0], 100 * pair[1] / base[1])


def row(title: str, pair, detail: str = "") -> str:
    note = f"<small>{detail}</small>" if detail else ""
    return f'<tr><th scope="row">{title}{note}</th><td>{pair[0]:.2f}</td><td>{pair[1]:.2f}</td></tr>'


def compare(st: dict, model, selection: dict) -> str:
    current = model.stig_cur
    chosen = selection["stg"]
    baseline = scores(model, st["S0"], current)
    proposed = scores(model, st["S1"], chosen)
    index = ratio(proposed, baseline)
    learned = {s["name"] for s in st["eq"]["skill"]["skillList"] if s.get("acquired")}
    guard = defensive(chosen, learned)
    build_rows = [
        row("現在", (100, 100), summary(current)),
        row("推奨", index, summary(chosen)),
    ]
    if guard:
        build_rows.append(row("防御重視", ratio(scores(model, st["S1"], guard), baseline), summary(guard)))
    alt = selection["opt"]["stg"]
    if alt != chosen:
        build_rows.append(row("個人火力を優先", ratio(scores(model, st["S1"], alt), baseline), summary(alt)))
    # 同一の推奨・装備に1枠だけ足した感度。既存ペットの値が公開されないため差引はしない。
    examples = [
        ("通常4種の④", "PvEダメージ増幅 +4%", {"pveAmp": 4}),
        ("特殊④", "ダメージ増幅 +3%", {"amp": 3}),
        ("特殊④", "強打 +3%（抵抗なし）", {"hard": 3}),
        ("野生④", "武器ダメージ増幅 +3%", {"wAmp": 3}),
    ]
    impacts = [ratio(scores(model, st["S1"], chosen, delta), proposed) for _, _, delta in examples]
    pet_rows = "".join(row(title, gain, label) for (title, label, _), gain in zip(examples, impacts))
    header = '<thead><tr><th>構成</th><th>ボス</th><th>雑魚</th></tr></thead>'
    return f"""
    <details class="mix-compare"><summary>同じ装備で比較　対ボス {index[0]:.2f} ／ 雑魚 {index[1]:.2f}</summary>
    <p>現在の盤面とスティグマを100とした火力指数。推奨と代替案は同じ推奨盤面・同じ所持点で試算。</p>
    <div class="mix-table"><table>{header}<tbody>{''.join(build_rows)}</tbody></table></div>
    <p>次は推奨を100に置き直し、理解度Lv10・英雄上限の効果を1枠だけ加えた場合。別の種族や枠の数値は足し合わせない。</p>
    <div class="mix-table"><table>{header}<tbody>{pet_rows}</tbody></table></div>
    <p>単体への期待値。初期クリ率25%付近・対象耐性はボス65%、雑魚10%の仮定。推奨特化で比較し、
    命中不足・ペットの現在値・支援・被ダメージ・実戦の操作ロスは含まない。
    一時強化は効果時間で平均し、パッシブ強化はステータス分のみ反映。実測条件を切り替えても比較の前提は固定。</p>
    </details>"""


def tactics(st: dict, picks) -> tuple[str, str]:
    job = st["C"]["cls"]
    levels = {s["name"]: s["d1"] for s in st["skills"]}

    def skill(name: str) -> str:
        lv = levels.get(name, 0)
        chosen = picks(gdata.P[job][name][0], lv)
        symbols = "".join("①②③④⑤"[i - 1] for i in chosen)
        return f"{name} Lv{lv} {symbols}"

    if job == "SORCERER":
        return (
            f'{skill("炎の槍")} ／ {skill("冬の束縛")}。元素強化・集中の祈願を先に使い、'
            '冬の束縛 → 遅延爆発 → 地獄の火炎。冬の5秒と遅延の4秒を重ね、炎の槍で再使用を短縮。'
            '雑魚は火の障壁でまとめて削る。氷鎖・氷結・氷結爆発は通常のPvE回しに入れない。',
            f'炎のローブ Lv{levels["炎のローブ"]} と強化の恩恵 Lv{levels["強化の恩恵"]} は元素強化中に強まる。'
            '大地のローブのクリティカルにはMP50%以上、強化の恩恵の増幅にはMP25%以上が必要。'
            '炎の槍⑤の加算量は命中した槍の本数に依存するため、火力指数には未算入。',
        )
    if job == "TEMPLAR":
        return (
            f'高潔の甲冑で激昂 Lv{levels["激昂"]} と侮辱の咆哮 Lv{levels["侮辱の咆哮"]} を強化。'
            'ボスは正面で挑発を維持し、旗の範囲で破滅のシールドと神の懲罰。雑魚は集めてから範囲攻撃。',
            '指輪は懲罰・連続乱打を各Lv16へ。火力は20秒以内にガード、5秒以内に前方攻撃を重ねて激昂と侮辱の咆哮を維持できる前提。',
        )
    if job == "CHANTER":
        step = ("Lv16で⑤が選べるようになり、④⑤の連打構成へ。"
                if levels["岩撃砕"] < 16 else "⑤を外すと再使用待ちが戻るため、Lv16を割る調律を避ける。")
        ring_goal = ("連打を優先するなら岩撃砕Lv16。個人火力の試算とは別に操作感で判断。" if levels["岩撃砕"] < 16 else
                     "指輪で百裂撃を先にLv16へ。" if levels["百裂撃"] < 16 else "百裂撃・岩撃砕のLv16以上を保つ。")
        left2 = st["C"]["lay"]["boss"]["slots"][1][2]
        guard = ""
        if "集中防御" in left2:
            guard = "大技に合わせて左2の集中防御でガード。"
        elif "滅火" in left2:
            guard = "左2の滅火はLv1なら装着のみ。Lv2以上は手動で使う。"
        return (
            f'{skill("岩撃砕")}。打撃砕・回転撃の後は2秒、マルクタンの怒りの後は3秒以内に岩撃砕。'
            'ボスは疾風の権能を味方の攻めに合わせ、狩りは密集したところで回転撃。' + guard + step,
            ring_goal + '攻撃準備・風の約束を残す。不敗のマントラは保護の光と重複しない。'
            'あーぜまと組むときは高いLvが有効で、同Lvでは不敗を優先。',
        )
    return (
        f'{skill("弱化の烙印")} ／ {skill("苦痛の連鎖")}。弱化で防御力、苦痛で耐性を下げ、大地の懲罰の効果中に断罪。'
        '雑魚は継続ダメージを先に入れ、回復を差し込む。苦痛はLv16で④⑤を両立。',
        '腕の戦闘速度を維持。神の恩恵・大地の恩恵は増幅の祈りで強まる。'
        '不敗のマントラと保護の光は重複しないため、チャンター同伴時の増幅を二重に見積もらない。',
    )


def panel(st: dict, model, selection: dict, picks, skill_icon=None) -> str:
    char = st["C"]
    key, job = char["k"], char["cls"]
    levels = selection["stg"]
    reason = REASONS[job]
    if job == "CHANTER" and not {"集中防御", "滅火"}.intersection(char["lay"]["boss"]["slots"][1][2]):
        reason = "2人で同じ5枠と配置を使う。滅火はLv1の間は装着のみ。"
    chips = "".join(
        f'<div>{skill_icon(job, n, "s") if skill_icon else ""}<span>{escape(n)} <b>{levels[n]}</b></span></div>'
        for n in order(levels)
    )
    use, link = tactics(st, picks)
    party = party_swap(levels, {s["name"] for s in st["eq"]["skill"]["skillList"] if s.get("acquired")})
    main = key == "nimeiya"
    if main:
        gear = '<a href="#tuning"><strong data-tu-next>調律の交換候補を見る</strong> ›</a>'
        pets = ('<a href="#pets-pve"><strong data-pet-next="pve">PvE目標を見る</strong> ›</a>'
                '<p>通常4種の④はPvEダメージ増幅。特殊④は強打が通れば強打を狙い、未確認の間は良い増幅を残す。</p>'
                '<a href="#pets-both">兼用</a> ／ <a href="#pets-pvp">通常PvP　<span data-pet-next="pvp">目標を見る</span> ›</a>')
    else:
        gear = equipment(st, model, picks)
        pets = ('<strong>④ PvEダメージ増幅 ／ 特殊④ ダメージ増幅</strong>'
                '<p>ボス優先。⑦はPvEダメージ耐性、特殊⑦はダメージ耐性。③⑥⑨はミスが出たらPvE命中、'
                '命中が十分なら上限までクリティカル。①⑤は最大攻撃力、②⑧はHP増加。</p>'
                '<small>同じサーバーの他キャラとも共有。にめいや用の強打が良品なら残し、別プリセットで比較。</small>')
    pvp = "・".join(map(escape, char["equip"]["pvp"]))
    return f"""
    <section class="pn mix" id="{key}-combo">
    <div class="pnb">
    <div class="mix-heading"><h3>{escape(char["name"])}の組み合わせ</h3>
    <span>PvE兼用　{selection["used"]} / {selection["budget"]} 点</span></div>
    <div class="mix-stig" aria-label="装着スティグマ">{chips}</div>
    <p>{reason}</p>
{party}
{'<div data-conditions></div>' if main else ''}
    <div class="mix-grid">
    <div><h4><a href="#{key}-boss">スキルと回し ›</a></h4><p>{use}</p></div>
    <div><h4>装備調律</h4>{gear}<p>{link}</p></div>
    <div><h4>ペット理解度</h4>{pets}</div>
    </div>
    <p class="mix-pvp"><a href="#{key}-pvp">表層PvP ›</a>　{pvp}<br>
    <small>表層は能力が統一されるため装備調律・理解度の厳選は不要。通常PvPで使う目標とは別に扱う。</small></p>
{compare(st, model, selection)}
    <div class="mix-links"><a href="#{key}-board">盤面</a><a href="#{key}-edit">条件を変えて試算</a>
    <a href="#pet-fourth">特殊④を比較</a>
    <a href="https://aion2maps.com/guides/{GUIDES[job]}/" target="_blank" rel="noopener noreferrer">職別資料 ↗</a>
    <a href="https://aion2data.com/guides/pets" target="_blank" rel="noopener noreferrer">理解度の効果表 ↗</a>
    <a href="https://aion2maps.com/guides/abyss/" target="_blank" rel="noopener noreferrer">表層の仕様 ↗</a></div>
    </div></section>"""


def home(states: dict) -> str:
    rows = "".join(
        f'<tr data-fourth-k="{k}"><th scope="row"><a href="#{k}-combo">{escape(states[k]["C"]["name"])}</a></th>'
        '<td>—</td><td>—</td><td>—</td></tr>'
        for k in sorted(states, key=lambda name: name != "nimeiya")
    )
    return f"""
    <section class="mix-home" aria-labelledby="tool-title">
    <h2 id="tool-title">育成ツール</h2>
    <div class="tools">
    <a class="tool" href="#tuning"><span class="tool-symbol">{icon("gem")}</span>
    <span>装備調律<small data-tu-next>にめいやの交換候補を見る</small></span>{icon("next")}</a>
    <a class="tool" href="#pets-pve"><span class="tool-symbol">{icon("paw")}</span>
    <span>ペット理解度<small data-pet-next="pve">にめいやのPvE目標を見る</small></span>{icon("next")}</a>
    <details id="pet-fourth" class="mix-compare">
    <summary class="tool"><span class="tool-symbol">{icon("chart")}</span>
    <span>火力比較<small>特殊④の増幅と強打を5人で比較</small></span>{icon("down")}</summary>
    <div class="lab-body">
    <p>現装備と推奨ビルドに、通常4種の④と特殊④を同時に加えます。初期値は英雄上限の例です。手元の数値に替えて比較できます。</p>
    <div class="mix-lab">
    <label>戦闘の目的<select data-fourth-mode><option value="boss">対ボス</option><option value="pve">雑魚狩り</option></select></label>
    <label>4種のPvE増幅 合計%<input data-fourth="normal" type="number" min="0" max="16" step="0.01" value="16"></label>
    <label>特殊④ ダメージ増幅%<input data-fourth="amp" type="number" min="0" max="3" step="0.01" value="3"></label>
    <label>特殊④ 強打%<input data-fourth="hard" type="number" min="0" max="3" step="0.01" value="3"></label>
    </div>
    <div class="mix-table"><table><thead><tr><th>キャラ</th><th>増幅</th><th>強打</th><th>推奨</th></tr></thead>
    <tbody>{rows}</tbody>
    <tfoot><tr data-fourth-avg><th scope="row">5人平均</th><td>—</td><td>—</td><td>—</td></tr></tfoot>
    </table></div>
    <p data-fourth-note role="status"></p>
    <button type="button" class="btn" data-fourth-reset>上限の例に戻す</button>
    <a href="#pets-pve">にめいやの種族別目標へ ›</a>
    </div></details>
    </div></section>"""
