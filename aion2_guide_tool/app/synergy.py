"""公式装備と同じ火力計算で、キャラ別の組み合わせと代替案を比較する。"""
from __future__ import annotations

import json
from copy import copy
from html import escape
from itertools import product
from pathlib import Path

import boardopt
import gdata
from guide_art import icon

APP = Path(__file__).resolve().parent
JS = (APP / "synergy.js").read_text(encoding="utf-8")
CSS = (APP / "synergy.css").read_text(encoding="utf-8")

# 2026-12-14 公式プロフィール再集計。列順はテンプラー5・チャンター6・クレリック6。
# この17人は用途の異なる比較例。出現確率、全プレイヤーの採用率とは区別する。
# レンジャーは同職の装備の集計が無いので人数を出さず、mobalytics の部位別おすすめを使う。
# ファイターも集計はなく、育成装備の間は重点効果自体を提案しない。
# 装備の比較資料がない職は、人数0の列を共有する。equipment() では職ごとの
# 状態に応じた案内を出し、他職の重点効果を流用しない。
SAMPLES = {"TEMPLAR": (0, 5), "CHANTER": (1, 6), "CLERIC": (2, 6), "RANGER": (3, 0), "FIGHTER": (3, 0)}
GEAR = (
    ("MainHand", "武器", "戦闘速度", (5, 6, 6, 0)),
    ("SubHand", "補助武器", "戦闘速度", (5, 6, 6, 0)),
    ("Gloves", "腕", "戦闘速度", (5, 6, 6, 0)),
    ("Ring1", "指輪A", ("懲罰", "岩撃砕", "断罪", "必中の矢"), (3, 6, 3, 0)),
    ("Ring2", "指輪B", ("連続乱打", "岩撃砕", "神聖な気", "鋭穿の矢"), (4, 6, 3, 0)),
    ("Torso", "上半身", "ダメージ増幅", (5, 6, 5, 0)),
    ("Necklace", "首", "戦闘速度", (5, 5, 5, 0)),
    ("Shoulder", "肩", "クリティカル ダメージ増幅", (5, 6, 5, 0)),
    ("Pants", "下半身", "ダメージ耐性", (4, 3, 5, 0)),
    ("Earring1", "耳飾りA", ("激昂", "風の約束", "大地の恩恵", "移動速度"), (2, 5, 3, 0)),
    ("Earring2", "耳飾りB", ("激昂", "攻撃準備", "大地の恩恵", "移動速度"), (5, 4, 3, 0)),
    ("Helmet", "頭", ("受ける治癒量", "攻撃準備", "神の恩恵", "攻撃力増加"), (4, 3, 3, 0)),
    ("Cape", "マント", "攻撃力増加", (3, 4, 3, 0)),
    ("Boots", "足", "移動速度", (5, 5, 6, 0)),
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
    # mobalytics の指輪おすすめ（必中の矢・狂風の矢・鋭穿の矢・速射）。人数の集計は無い。
    "RANGER": {"必中の矢": (0, 0), "鋭穿の矢": (0, 0), "狂風の矢": (0, 0), "速射": (0, 0)},
    "FIGHTER": {},
}
KEEP = {
    "TEMPLAR": ("ガード", "激昂", "侮辱の咆哮", "鉄壁防御"),
    "CHANTER": ("攻撃準備", "風の約束", "岩撃砕"),
    "CLERIC": ("神の恩恵", "大地の恩恵", "治癒力強化"),
    "RANGER": ("集中の眼", "ハンターの決意", "ハンターの魂", "クリティカル", "正確"),
    "FIGHTER": (),
}
GUIDES = {
    job: f"https://aion2maps.com/guides/{slug}/"
    for job, slug in {"RANGER": "ranger", "SORCERER": "sorcerer", "TEMPLAR": "templar", "CHANTER": "chanter", "CLERIC": "cleric"}.items()
}
GUIDES["FIGHTER"] = "https://metabot.gg/ja_JP/aion-2/guides/brawler-guide"
PATCH_URL = "https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2245005afb139813518255"
REASONS = {
    "TEMPLAR": "審判のPvE威力が約30%上昇。懲罰は即時発動に変わった。破滅のシールド15を保ち、挑発15で再使用を5秒短縮。次は戦場の旗15で攻撃力への換算を強化する。",
    "CHANTER": "岩撃砕・貫通砕・回転撃のPvE威力が約20%上昇。2人でスティグマ5枠とクイックスロット12枠、マクロを共通化。左2の集中防御はLv5で連続発動が1回増える。右4の滅火は敵をまとめた時に手動で使う。",
    "CLERIC": "神聖な気はPvEで約60%、大地の裁きと断罪は約50%強化。大地の懲罰20で持続ダメージの間隔を半減し、持続を10秒延長。ユスティエルの権能5でHP10%のバリアを取る。",
    "RANGER": "シーズン2でレンジャーに威力の変更はありません。上位16人と同じ5枠（バイゼルの権能・祝福のボウ・グリフォンの矢・爆発の矢・支援射撃）を使い、バイゼルの権能20を最優先。次にグリフォンの矢15で紅炎を強化する。",
    "FIGHTER": "PvEの候補は激怒・全力・破砕・分身・集中ガード。火力指数は暴走や闘気による上乗せを除いた通常時の目安です。",
    "SORCERER": "炎の槍・炎爆発のPvE威力が約20%上昇。スティグマ5枠と炎系主力を維持し、冬の束縛後や主力の再使用待ちに氷鎖を手動で使う。氷鎖は長期戦②④、短期戦②③。約250%強化された冬の束縛と冬の幻影は④⑤で30秒ごとに使う。詠唱中に倒れる時は氷河強打を鋼鉄のバリアに替える。",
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
        seen = f"　{count}/{total}個" if total else ""
        rows.append(f"<li><b>{name} Lv{lv}</b>{seen}<br>{status}</li>")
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
    if job == "FIGHTER":
        profile = st.get("info", {}).get("profile", {})
        level = profile.get("characterLevel")
        equipped = st.get("eq", {}).get("equipment", {}).get("equipmentList", [])
        level_text = f"Lv{level}・" if isinstance(level, int) and level > 0 else ""
        heading = "育成装備のため調律は保留" if level and level < 45 else "ファイターの調律候補は未集計"
        return (
            f'<strong>{heading}</strong>'
            f'<p>{level_text}装備{len(equipped)}部位。同職の上位装備との比較や、指輪のスキルLvの試算はまだありません。</p>'
        )
    index, count = SAMPLES[job]
    ids = {i["slotPosName"]: i["id"] for i in st["eq"]["equipment"]["equipmentList"]}
    rows = []
    equipped = {}
    fixed = {}
    for slot, *_ in GEAR:
        try:
            path = APP / "items" / f'{char["k"]}_{slot}.json'
            item = json.loads(path.read_text(encoding="utf-8"))
            equipped[slot] = options(item, ids.get(slot))
            # 調律の枠が無い装備（固定オプションだけ）は候補に出さない
            fixed[slot] = isinstance(item, dict) and item.get("id") == ids.get(slot) and item.get("subStatCount") == 0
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
        if fixed.get(slot):
            status, retained = "調律枠なし", "—"
        elif names is None:
            status, retained = "未確認", "詳細を再取得"
            missing = True
        else:
            status = "維持" if goal in names else "候補"
            if goal not in names and not next_step:
                next_step = f"{label}に{goal}"
            retained = "・".join(name for name in dict.fromkeys(keep) if name in names and name != goal) or "—"
        people = f' <small>{hits}/{count}人</small>' if count else ''
        rows.append(
            f'<tr><th scope="row">{label}</th><td>{goal}{people}</td>'
            f'<td>{status}</td><td>{retained}</td></tr>'
        )
    summary = next_step or ("未確認の部位を更新" if missing else "14部位の重点効果を維持")
    return (
        f'<strong>{summary}</strong>{tip}<details><summary>14部位の候補と指輪の試算</summary>'
        '<div class="mix-table"><table><thead><tr><th>部位</th><th>重点効果・装着人数</th>'
        '<th>現在</th><th>残す候補</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
        + (f'<p>同職{count}人の公式装備（12月14日）。武器・補助武器・腕の戦闘速度は3職計17人全員が装着。' if count else
           '<p>重点効果は mobalytics「Aion 2 Ranger PvE Build」（2026-11-07更新）の部位別おすすめ。同職の装着人数は集計していません。') +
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
    for old, new in (("神の懲罰", "保護のシールド"), ("氷河強打", "鋼鉄のバリア")):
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
        note = summary(guard)
        if guard.get("保護のシールド", 0) >= 15:
            note += "。中2から神の懲罰を外し、右2に保護のシールド。ガード成功時の審判の再発動は試算外。"
        build_rows.append(row("防御重視", ratio(scores(model, st["S1"], guard), baseline), note))
    if chosen.get("滅火") and "暴風の呪文" in learned and not chosen.get("暴風の呪文"):
        burst = chosen.copy()
        burst["暴風の呪文"] = burst.pop("滅火")
        duration = 10 + burst["暴風の呪文"] * 0.5
        note = (f'右4の滅火を暴風の呪文Lv{burst["暴風の呪文"]}に替え、攻撃前に手動で使用。'
                f'効果中の{duration:g}秒間は自身の治癒増幅が0%。再使用45秒の仮定で毎回使った場合。')
        build_rows.append(row("暴風で攻める", ratio(scores(model, st["S1"], burst), baseline), note))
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
    <p>現在の盤面とスティグマを100とした火力指数。全案ともシーズン2の推奨特化を使用。装備と所持点は同じで、特化や回しの変更だけによる上昇は表に出ません。</p>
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

    if job == "FIGHTER":
        rotation = [f'{skill("連撃").strip()}で怒りをためる。']
        if "連環拳" in levels:
            rotation.append("クリティカル後に連環拳。")
        if "暴走" in levels:
            setup = [n for n in ("全力", "激怒") if n in st["C"].get("equip", {}).get("boss", [])]
            rotation.append("怒りがたまったら" + " → ".join(setup + ["暴走"]) + "。")
        burst = [n for n in ("爆裂拳", "昇天打") if n in levels]
        if burst and "地面強打" in levels:
            rotation.append("地面強打で闘気を得て、効果中に" + "・".join(burst) + "を当てる。")
        if "台風連打" in levels:
            rotation.append("グロッキー時は台風連打。")
        return "".join(rotation), "交換予定の装備は調律を控え、主力技のLvが上がる装備は残しておく。"

    if job == "SORCERER":
        return (
            f'{skill("炎の槍")} ／ {skill("冬の束縛")} ／ {skill("氷鎖")}。元素強化・集中の祈願を先に使い、'
            '冬の束縛 → 冬の幻影 → 遅延爆発 → 地獄の火炎。炎の槍で再使用を短縮し、火気の7秒以内にもう一度撃てる時だけ狙う。'
            '氷鎖は冬の束縛の後や主力の再使用待ちに手動で使う。長期戦は②④、短期戦だけ②③。氷結・氷結爆発は任意の足止め用。',
            f'炎のローブ Lv{levels["炎のローブ"]} と強化の恩恵 Lv{levels["強化の恩恵"]} は元素強化中に強まる。'
            '大地のローブのクリティカルにはMP50%以上、強化の恩恵の増幅にはMP25%以上が必要。'
            '火力指数はCD主力後の空き時間を炎の矢系と氷鎖系で等分する前提。炎の槍⑤の加算量は命中した槍の本数に依存するため、火力指数には未算入。',
        )
    if job == "RANGER":
        return (
            f'{skill("必中の矢")} ／ {skill("標的の矢")}。標的の矢で精密（クリティカル+300）を付け、切らさずに必中の矢を3段まで溜めて放つ。'
            '破裂の矢は精密中だけ使え、その後5秒（感応）に爆発の矢を重ねると威力が50%上がる。'
            '狂風の矢は再使用ごとに使い、空きは狙撃 → 連射 → 螺旋の矢で埋める。',
            f'集中の眼 Lv{levels["集中の眼"]} とハンターの決意 Lv{levels["ハンターの決意"]} はバイゼルの権能10・15で効果中1.5倍。'
            '調律で出たらこの2つを優先して残す。祝福のボウ②（クリティカルに比例した攻撃力）と'
            '狂風の矢④（対象が少ないほど強化）は増える量が公開されていないため、火力指数には未算入。',
        )
    if job == "TEMPLAR":
        return (
            f'{skill("審判")}。シールド強打か破滅のシールドから5秒以内に開始。3秒以内の3連打で権能を得て、10秒間は正面から攻める。'
            'ガードできる相手なら神の懲罰を保護のシールド15に替えると、ガード成功からも審判を起動できる。',
            f'高潔の甲冑で激昂 Lv{levels["激昂"]} と侮辱の咆哮 Lv{levels["侮辱の咆哮"]} を強化。指輪で連続乱打・懲罰のLv16を狙う。',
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
        elif "暴風の呪文" in left2:
            guard = "左2の暴風の呪文は回復に余裕がある時だけ使う。"
        return (
            f'{skill("岩撃砕")}。打撃砕・回転撃の後は2秒、マルクタンの怒りの後は3秒以内に岩撃砕。'
            '疾風の権能は味方の攻めに合わせる。味方の戦闘速度上昇は10%。' + guard + step,
            ring_goal + '攻撃準備・風の約束を残す。不敗のマントラは保護の光と重複しない。'
            'あーぜまと組むときは高いLvが有効で、同Lvでは不敗を優先。',
        )
    return (
        f'{skill("断罪")}。弱化の烙印から2秒以内、または苦痛の連鎖から3秒以内に使う。'
        '再使用を待って起動技を使い分ける。緊急時は治癒の光か快癒の光輝で攻撃を中断できる。',
        '断罪は連打できるならLv16で④⑤へ。単発なら④②で単体ダメージを優先。腕の戦闘速度を維持。'
        '不敗のマントラと保護の光は重複しないため、チャンター同伴時の増幅を二重に見積もらない。',
    )


def marchutan_hint(st: dict, model) -> str:
    """マルクタンの次の候補は盤面欄と同じ取得順を使う。"""
    key = st["C"]["k"]
    if 7 not in st["C"].get("open_boards", (7,)):
        return ""
    plan = st.get("special", {}).get(7)
    if plan:
        if not plan["unlocked"] or not plan["stops"]:
            return ""
        _, cost, pos = plan["stops"][0]
        effect = escape(boardopt.eff(st["B"][7][pos]).replace(";", "・"))
        return (f'<p class="mix-board"><a href="#{key}-marchutan">マルクタン盤 ›</a>　'
                f'使用中 {plan["used"]}点。追加{cost}点の目標は<b>{pos[0]}行{pos[1]}列　{effect}</b>。</p>')
    pick = boardopt.best_add(model, model.B, st["S1"], float("inf"), boards=(7,))
    if not pick:
        return ""
    _, board, path, cost, gain = pick
    row, col = path[-1]
    effect = escape(boardopt.eff(model.B[board][path[-1]]).replace(";", "・"))
    route = ""
    if len(path) > 1:
        steps = " → ".join(f"{r}行{c}列" for r, c in path)
        route = f"<br><small>開ける順　{steps}</small>"
    return (
        f'<p class="mix-board"><a href="#{key}-edit" data-show-board="7">マルクタン盤 ›</a>　'
        f'使用中 {st["marchutan"]}個。次は追加{cost}個で<b>{row}行{col}列　{effect}</b>。'
        f'推奨構成のPvE火力指数 +{gain * 100:.2f}%。{route}</p>'
    )


def panel(st: dict, model, selection: dict, picks, skill_icon=None) -> str:
    char = st["C"]
    key, job = char["k"], char["cls"]
    levels = selection["stg"]
    reason = REASONS[job]
    if job == "FIGHTER" and not levels:
        if not char.get("stig_slots", 5):
            reason = "スティグマの装着枠は未解放です。Lv22を目安に、まずは通常技で進めます。" + reason
        elif any(s["category"] == "Dp" and s.get("acquired") for s in st["eq"]["skill"]["skillList"]):
            reason = "取得済みのスティグマは未配分です。育成プランで余りポイントを入力してください。" + reason
        else:
            reason = "スティグマは未取得です。取得後にデータを更新してください。" + reason
    if job == "CHANTER" and "集中防御" not in levels:
        reason = "集中防御を取得するまでは左2に暴風の呪文。効果中は自身の治癒増幅が0%になるため、回復の必要がない時に使う。"
    spare = selection["budget"] - selection["used"]
    if spare:
        reason += f" 残り{spare}点は次のLvに届くまで温存。"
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
        if job == "FIGHTER" and char.get("locked"):
            pets = ('<strong>育成中は取得済み効果を維持</strong>'
                    '<p>種族理解度は同じサーバーのキャラで共有されます。装備と回しが固まってから、'
                    '特殊④のダメージ増幅と強打を同じ条件で比較します。</p>')
        else:
            pets = ('<strong>④ PvEダメージ増幅 ／ 特殊④ ダメージ増幅</strong>'
                    '<p>ボス優先。⑦はPvEダメージ耐性、特殊⑦はダメージ耐性。③⑥⑨はミスが出たらPvE命中、'
                    '命中が十分なら上限までクリティカル。①⑤は最大攻撃力、②⑧はHP増加。</p>'
                    '<small>同じサーバーの他キャラとも共有。にめいや用の強打が良品なら残し、別プリセットで比較。</small>')
    pvp = "・".join(map(escape, char["equip"]["pvp"])) or "現在は通常技だけの配置案です。"
    equipped = f'    <div class="mix-stig" aria-label="装着スティグマ">{chips}</div>' if chips else ""
    points = f'{selection["used"]} / {selection["budget"]} 点' if char.get("stig_slots", 5) else "通常技"
    return f"""
    <section class="pn mix" id="{key}-combo">
    <div class="pnb">
    <div class="mix-heading"><h3>{escape(char["name"])}の組み合わせ</h3>
    <span>PvE兼用　{points}</span></div>
{equipped}
    <p class="season-note"><a href="{PATCH_URL}" target="_blank" rel="noopener noreferrer">シーズン2 ↗</a>　{reason}</p>
{marchutan_hint(st, model)}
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
    <a href="{GUIDES[job]}" target="_blank" rel="noopener noreferrer">職別資料 ↗</a>
    <a href="https://aion2data.com/guides/pets" target="_blank" rel="noopener noreferrer">理解度の効果表 ↗</a>
    <a href="https://aion2maps.com/guides/abyss/" target="_blank" rel="noopener noreferrer">表層の仕様 ↗</a></div>
    </div></section>"""


def home(states: dict) -> str:
    count = len(states)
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
    <span>火力比較<small>特殊④の増幅と強打を{count}人で比較</small></span>{icon("down")}</summary>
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
    <tfoot><tr data-fourth-avg><th scope="row">{count}人平均</th><td>—</td><td>—</td><td>—</td></tr></tfoot>
    </table></div>
    <p data-fourth-note role="status"></p>
    <button type="button" class="btn" data-fourth-reset>上限の例に戻す</button>
    <a href="#pets-pve">にめいやの種族別目標へ ›</a>
    </div></details>
    </div></section>"""
