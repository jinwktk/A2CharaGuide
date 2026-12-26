"""装備調律。装備詳細・計算・取得チェックの単位をキャラクターごとにそろえる。"""

import json
from html import escape
from pathlib import Path

import tuning_plan as plan


APP = Path(__file__).resolve().parent
JS = (APP / "tuning.js").read_text(encoding="utf-8")
MAIN_PLAN = json.loads((APP / "tuning_nimeiya.json").read_text(encoding="utf-8"))
CLASS_SOURCE = {
    "TEMPLAR": 324164, "CHANTER": 324179, "CLERIC": 324176,
    "SORCERER": 324174, "RANGER": 324172, "FIGHTER": 324181,
}
ADVICE = {
    "nyr": "盾役のガードと防御力を残します。指輪は審判に加え、連続乱打・懲罰のLv16が目安です。",
    "nime": "対ボスでは風の約束と攻撃準備を優先。百裂撃と岩撃砕のLv16を維持します。",
    "nimeya": "ソロ狩りでは腕の戦闘速度と脚の移動速度を重視。岩撃砕はLv16で再使用待ちをなくす⑤を選べます。",
    "azema": "回復用に治癒力強化と治癒スキルを残します。苦痛の連鎖はLv16で④⑤を併用できます。",
    "nimeiya": "炎のローブを優先し、炎の矢と冬の束縛のLv16を守ります。大地のローブのクリティカルはMP50%以上で有効です。",
    "nimeia": "集中の眼とハンターの決意を優先。標的の矢と正確を残し、精密中のクリティカル上限を確認します。",
    "azeyma": "腕に戦闘速度を狙い、威勢と暴走増幅を残します。固定装備は交換後の目標を部位別一覧で確認できます。",
}


def anchor(key):
    return "tuning" if key == "nimeiya" else f"tuning-{key}"


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _picker(key, characters):
    links = []
    for char in characters:
        k = char["k"]
        current = ' aria-current="page"' if k == key else ""
        links.append(
            f'<a href="#{anchor(k)}"{current}><span class="portrait" data-portrait="{k}" aria-hidden="true"></span>'
            f'<span><b>{escape(char["name"])}</b><small>{escape(char["clsj"])}</small></span></a>'
        )
    return '<nav class="tu-picker" aria-label="調律するキャラを選択">' + "".join(links) + "</nav>"


def _tips(char):
    job = char["cls"]
    main = char["k"] == "nimeiya"
    sources = [
        ("NCの部位別オプション", "https://lounge.plaync.com/feed/83024?country=JP&locale=ja-JP"),
        ("Global版の抽選率", "https://aion2maps.com/guides/stat-lines/"),
        ("1枠の調律と追加枠", "https://aion2maps.com/guides/soul-binding/"),
        ("ブレスレットの主神", "https://metabot.gg/ja_JP/aion-2/guides/bracelet-guide"),
        ("韓国版の職別例", f'https://m.inven.co.kr/webzine/wznews.php?idx={CLASS_SOURCE[job]}&iskin=aion2'),
    ]
    archive = ""
    if main:
        examples = "".join(
            f"<div><strong>{escape(gain)}</strong><b>{escape(name)}</b><small>{escape(note)}</small></div>"
            for name, gain, note in MAIN_PLAN["examples"]
        )
        archive = f"""<details><summary>にめいやの単体上昇例（2026年12月13日）</summary>
<p>当時の装備で1効果だけ加えた参考値です。現在の交換前後の差は「次に調律」に表示します。</p>
<div class="tu-examples">{examples}</div></details>"""
        sources.extend((n, u) for n, u in MAIN_PLAN["sources"] if not u.startswith("https://aion2maps.com/"))
    links = "　".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>'
        for label, url in sources if url.startswith("https://")
    )
    return f"""
<h3 class="pnh">{escape(char["clsj"])}で残したい効果</h3><div class="pnb">
<p>{ADVICE[char["k"]]}</p>
<div class="tu-focus"><div><b>防具・耳・首</b><p>{"・".join(plan.PASSIVES[job])}</p></div>
<div><b>指輪の主力技</b><p>{"・".join(plan.RINGS[job])}</p></div></div>
<h4>調律は1枠ずつ</h4>
<p>武器・ガーダー・腕・首は戦闘速度、胴はダメージ増幅、肩はクリティカルダメージ増幅が目安です。
主力スキルや特化、職ごとに残したい効果を守り、同じ優先度なら外したときの火力低下が小さい枠を選びます。
HPやガードなどが必要な場合は今の効果を残してください。同じ枠に候補が複数あれば、どれかが付いた時点で公式データを更新してください。</p>
<p>固定の装備は集計から外し、伝承など買い替えを優先する装備には次に狙う効果を示します。
ブレスレットは主神8種のうち破壊・幻想・知恵・死を目標にしています。魔石・神石・アルカナは対象外です。</p>
<h4>火力と抽選率の読み方</h4>
<p>現在の装備・盤面とPvE推奨スティグマで、1枠だけ交換した対ボス火力の差を計算します。
交換前のクリティカル率は約25%と仮定し、同部位・同アイテムLvの数値幅の下限かスキル＋1で比較します。
「1回あたり」はその効果を引いた場合の寄与です。ほかの結果の損得や回復・耐久・味方への効果は含みません。</p>
<p>通常は能力値80%・スキル20%と仮定し、今付いている効果を除いた残りの重みで計算します。
ブレスレットは主神だけで計算します。装備ごとの実際の候補と確率はゲーム内の表示を優先してください。</p>
<p>命中や強打は相手に合わせて実測条件を設定します。手動チェックで変わるのは取得状況だけです。
ほかの候補の火力差は更新時に計算し直します。</p>
{archive}
<h4>参考にした資料</h4>
<p>職別の目標は韓国版の例と日本語版のスキルを照合したPvE向けの提案です。職別の装着例と抽選確率は別々に扱います。</p>
<p class="tu-sources">{links}</p></div>"""


def view(st, model, characters) -> str:
    char = st["C"]
    key = char["k"]
    name = escape(char["name"])
    dates = _load(APP / "fetched.json")
    date = dates.get(key) if isinstance(dates, dict) else None
    stamp = escape(date) if isinstance(date, str) and date else "取得日時不明"
    items = {slot: _load(APP / "items" / f"{key}_{slot}.json") for slot in plan.SLOTS}
    groups = plan.build(st, items, model, MAIN_PLAN)
    data = json.dumps(groups, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    conditions = ("data-conditions" if key == "nimeiya"
                  else f'data-conditions="{key}" data-condition-name="{name}"')
    data_id = "tu-data" if key == "nimeiya" else f"tu-data-{key}"
    return f"""
<section class="view tu-view" id="{anchor(key)}" data-tu-character="{key}">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><a href="#{key}">{name}</a><i>›</i><b>装備調律</b></nav>
{_picker(key, characters)}
<div class="pn tu-hero"><div class="pnb">
<div class="tu-line"><h1>{name}の装備調律 <span class="tg pv">PvE</span></h1>
<a href="#{key}-grow" class="tu-back">ビルド・更新へ ›</a></div>
<p class="tu-role">{ADVICE[key]}</p>
<div class="tu-first"><span>次の候補</span><strong data-tu-next="{key}" aria-live="polite"></strong></div>
<div class="tu-line tu-progress"><strong data-tu-total aria-live="polite"></strong>
<progress aria-label="{name}の調律の達成率" max="1" value="0"></progress>
<button type="button" class="btn" data-tu-reset disabled>公式の状態に戻す</button></div>
<div class="tu-line tu-meta"><span>公式装備　{stamp}（日本時間）</span>
<span data-tu-message role="status"></span></div>
<details class="tu-conditions"><summary>命中・クリティカル・強打の条件を設定</summary><div {conditions}></div></details>
</div></div>
<nav class="tu-nav" aria-label="調律の表示">
<button type="button" class="btn" data-tu-show="next" aria-pressed="true">次に調律</button>
<button type="button" class="btn" data-tu-show="gear" aria-pressed="false">部位別一覧</button>
<button type="button" class="btn" data-tu-show="tips" aria-pressed="false">目安とコツ</button>
</nav>
<noscript>調律の集計にはJavaScriptを有効にしてください。</noscript>
<div class="pn" data-tu-pane="next">
<h3 class="pnh">次に調律する候補</h3><div class="pnb">
<p class="note">対ボス火力の伸び × 出る確率の順です。どちらも推定値です。同じ枠で狙う候補は、1つ取得したら更新してください。</p>
<div data-tu-caution></div><div data-tu-list></div></div></div>
<div class="tu-gear-pane" data-tu-pane="gear" hidden>
<p class="note">部位を開くと、現物の追加効果と残したい効果が分かります。当たり確率は保留を除く未取得目標の合計です。</p>
<div data-tu-gear></div></div>
<div class="pn" data-tu-pane="tips" hidden>{_tips(char)}</div>
<script type="application/json" id="{data_id}" data-tu-data>{data}</script>
</section>"""


CSS = """
.tu-view{--tu-soft:color-mix(in srgb,var(--op) 70%,transparent)}
.tu-view h1{margin:3px 0 0;font-size:clamp(1.35rem,2.4vw,1.65rem);letter-spacing:.01em}
.tu-view .note{color:var(--mut);font-size:.86rem;line-height:1.75}

.tu-view .tu-hero{background:linear-gradient(135deg,color-mix(in srgb,var(--acc) 8%,var(--card)),var(--card) 58%);border-color:color-mix(in srgb,var(--acc) 25%,var(--line))}

.tu-view .tu-first{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 14px;margin-top:14px;line-height:1.6}
.tu-first span{font-size:.81rem;font-weight:700;color:var(--acc)}
.tu-first strong{overflow-wrap:anywhere;text-wrap:pretty}
.tu-view .tu-line{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
.tu-view .tu-progress{margin-top:18px;color:var(--add);font-variant-numeric:tabular-nums}
.tu-progress progress{flex:1;max-width:460px;min-width:120px;accent-color:var(--add);height:10px;border-radius:999px;overflow:hidden}
.tu-view button:disabled{opacity:.55;cursor:default}
.tu-view .tu-nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:14px 0;padding:5px;border:1px solid var(--line);border-radius:14px;background:color-mix(in srgb,var(--bg) 90%,transparent)}
.tu-nav .btn{min-height:44px;padding:9px 6px;border:0;background:transparent;color:var(--mut)}
.tu-nav .btn:hover{color:var(--fg);background:var(--op)}
.tu-nav .btn[aria-pressed=true]{color:var(--fg);background:color-mix(in srgb,var(--acc) 17%,var(--op));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--acc) 52%,transparent)}
.tu-view .tu-row>label{display:flex;align-items:center;gap:11px;cursor:pointer;min-width:0}
.tu-view .tu-row>label input{flex-shrink:0;width:19px;height:19px;margin:0;accent-color:var(--add)}
.tu-view small{display:block;color:var(--mut);font-size:.79rem;line-height:1.55;overflow-wrap:anywhere}
.tu-view .tu-warn{color:var(--amb);border:1px solid color-mix(in srgb,var(--amb) 30%,var(--line));border-left:3px solid var(--amb);padding:9px 12px;background:color-mix(in srgb,var(--amb) 7%,var(--card));margin:10px 0;border-radius:8px;font-size:.85rem}
.tu-row{display:grid;grid-template-columns:minmax(205px,1fr) minmax(140px,.8fr) minmax(240px,1fr);gap:7px 18px;align-items:center;border-top:1px solid var(--line);padding:15px 0}
.tu-row:first-child{border:0}.tu-row .tu-gain,.tu-examples strong{color:var(--add);font-variant-numeric:tabular-nums}
.tu-view .tu-stats{display:flex;gap:12px;justify-content:space-between;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.tu-row>small{grid-column:1/-1;padding-left:30px}
.tu-view .tu-gear-pane>.note{margin:16px 2px 10px}
.tu-view details{padding:0 16px;border-radius:14px}
.tu-view summary{padding:15px 0;cursor:pointer;font-weight:800;color:var(--fg)}
.tu-view summary::marker{color:var(--acc)}
.tu-view summary small{padding:4px 0 0 18px}
.tu-view .tu-done{color:var(--add)}
.tu-view .tu-held{color:var(--amb)}
.tu-view h4{margin:20px 0 4px;color:var(--amb);font-size:.95rem}
.tu-view h4+p{margin:0;color:var(--mut);line-height:1.75}
.tu-examples{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:8px}
.tu-examples>div{background:var(--tu-soft);border:1px solid var(--line);border-radius:12px;padding:12px}
.tu-examples strong{float:right}


@media(max-width:735px){
  .tu-row{grid-template-columns:1fr;gap:7px}
  .tu-row>div,.tu-row>small{padding-left:30px}
  .tu-row>div{font-size:.85rem}
  .tu-view .tu-stats{text-align:left;justify-content:flex-start;gap:18px}
  .tu-nav .btn{font-size:.8rem}
}
@media(max-width:420px){
  .tu-view .tu-line>.btn{width:100%;text-align:center}
  .tu-view .tu-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}.tu-stats span{text-align:left}
  .tu-progress progress{width:100%;max-width:none;flex-basis:100%}
}
/* キャラ切替は端末の幅に収める。顔・職名は横幅があるときに添える。 */
.tu-picker{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:7px;margin:0 0 16px}
.tu-picker a{min-width:0;min-height:48px;display:flex;align-items:center;justify-content:center;gap:8px;padding:9px 4px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--mut);line-height:1.35;font-size:.9rem;white-space:nowrap}
.tu-picker a:hover{background:var(--hd);text-decoration:none;color:var(--fg)}
.tu-picker a[aria-current]{color:var(--fg);background:color-mix(in srgb,var(--acc) 14%,var(--card));border-color:var(--acc)}
.tu-view .tu-picker small{font-size:.71rem}
.tu-picker .portrait{width:32px;height:32px}
.tu-back,.tu-entry{font-size:.88rem;font-weight:700;white-space:nowrap}
.tu-entry{display:inline-flex;align-items:center;gap:4px;padding:5px 0;color:#ded9ff}
.tu-entry .ui{width:16px;height:16px}
.tu-role{font-size:.92rem;color:#cbd5e1;margin:6px 0}
.tu-view .tu-line.tu-meta{margin:9px 0 0;font-size:.79rem;color:var(--mut);gap:4px}
.tu-view .tu-conditions{padding:0;border-radius:0;border-top:1px solid var(--line);margin-top:14px}
.tu-view .tu-conditions summary{padding:12px 0 0;font-size:.9rem;color:var(--acc)}
.tu-view .tu-first{background:var(--tu-soft);border-radius:10px;padding:12px 14px}
.tu-first strong{font-size:1.16rem}
.tu-view .tu-progress .btn{font-size:.79rem;min-height:34px;padding:5px 12px}
.tu-focus{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tu-focus div,.tu-view .tu-current-options{padding:12px 14px;border-radius:10px;background:var(--hd);margin:0}
.tu-focus b,.tu-current-options b{color:var(--fg)}
.tu-focus p{margin:4px 0 0;color:var(--mut)}
.tu-view .tu-held-list{border:1px solid var(--line);background:var(--tu-soft);margin-top:14px}
.tu-view .tu-excluded .tu-held{display:block;font-size:.88rem;margin:8px 0}
.tu-excluded .note:last-child{margin-bottom:0}
.tu-sources a{display:inline-block;margin-top:5px}
@media(max-width:1040px){
  .tu-picker a{flex-direction:column;gap:4px}
}
@media(max-width:810px){
  .tu-picker{grid-template-columns:repeat(4,minmax(0,1fr));gap:5px}
  .tu-picker a{flex-direction:row;min-height:44px;padding:5px 1px;font-size:.85rem}
  .tu-picker .portrait{width:27px;height:27px}
  .tu-focus{grid-template-columns:1fr}
}
@media(max-width:570px){
  .tu-view .tu-picker small,.tu-picker .portrait{display:none}
  .tu-picker a,.tu-entry{font-size:.78rem}
  .tu-picker{margin-bottom:10px}
  .tu-view .tu-line{gap:5px}
  .tu-view .tu-role{font-size:.84rem;line-height:1.6}
  .tu-view .tu-progress progress{order:3;flex-basis:100%;max-width:none;margin-top:5px}
  .tu-view .tu-progress strong{font-size:.9rem}
  .tu-view .tu-progress .btn{width:auto;padding:4px 6px;font-size:.72rem}
  .tu-view .tu-first{display:grid;gap:0;padding:10px 12px}
  .tu-first strong{font-size:1rem}
  .tu-view .tu-current-options{padding:10px}
  .tu-view .tu-conditions summary{font-size:.8rem}
}
@media(max-width:365px){
  .tu-picker{grid-template-columns:repeat(3,minmax(0,1fr))}
  .tu-picker a:first-child{grid-column:span 2}
  .tu-view .tu-progress strong{font-size:.82rem}
  .tu-view .tu-nav .btn{font-size:.73rem;padding-inline:1px}
}
"""
