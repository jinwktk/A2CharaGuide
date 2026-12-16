"""にめいやのPvE調律。公式装備と調律表の目標を同じガイドで表示する。"""

import json
from html import escape
from pathlib import Path

from tuning_model import evaluate


APP = Path(__file__).resolve().parent
JS = (APP / "tuning.js").read_text(encoding="utf-8")
LINK = (
    '<a class="tu-link" href="#tuning"><b>装備調律（PvE） ›</b>'
    "<span data-tu-summary>次に調律する枠を見る</span></a>"
)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def view(winter_level=None) -> str:
    plan = _load(APP / "tuning_nimeiya.json")
    items = {}
    for gear in plan["gear"]:
        slot = gear["slot"]
        try:
            items[slot] = _load(APP / "items" / f"nimeiya_{slot}.json")
        except (OSError, ValueError):
            continue
    dates = APP / "fetched.json"
    date = _load(dates).get("nimeiya") if dates.exists() else None
    gear_json = json.dumps(
        evaluate(plan, items, winter_level=winter_level),
        ensure_ascii=False, separators=(",", ":")
    )
    data = gear_json.replace("<", "\\u003c")
    examples = "".join(
        f"<div><b>{escape(name)}</b><strong>{escape(gain)}</strong><small>{escape(note)}</small></div>"
        for name, gain, note in plan["examples"]
    )
    tips = "".join(
        f"<h4>{escape(title)}</h4><p>{escape(body)}</p>" for title, body in plan["tips"]
    )
    sources = "　".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(name)} ↗</a>'
        for name, url in plan["sources"]
        if url.startswith("https://")
    )
    return f"""
<section class="view" id="tuning">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><a href="#nimeiya">にめいや</a><i>›</i><b>装備調律</b></nav>
<div class="pn tu-hero"><div class="pnb">
<div class="tu-line"><div><span class="tu-kicker">GEAR TUNING</span><h1>にめいやの装備調律 <span class="tg pv">PvE</span></h1></div>
<a href="#nimeiya" class="btn">ビルド・更新へ</a></div>
<div class="tu-line tu-progress"><strong data-tu-total aria-live="polite"></strong>
<progress aria-label="調律の達成率" max="1" value="0"></progress></div>
<p class="note">公式装備　{escape(date or "取得日時不明")}（日本時間） <span class="tu-asof">上昇幅と確率は{escape(plan["asOf"])}時点の試算です。</span></p>
<div data-conditions></div>
<div class="tu-line"><span class="note" data-tu-message role="status"></span>
<button type="button" class="btn" data-tu-reset disabled>公式の状態に戻す</button></div>
</div></div>
<nav class="tu-nav" aria-label="調律の表示">
<button class="btn" data-tu-show="next" aria-pressed="true">次に調律</button>
<button class="btn" data-tu-show="gear" aria-pressed="false">部位別一覧</button>
<button class="btn" data-tu-show="tips" aria-pressed="false">目安とコツ</button>
</nav>
<noscript>調律の集計にはJavaScriptを有効にしてください。</noscript>
<div class="pn" data-tu-pane="next">
<h3 class="pnh">次に調律する候補</h3><div class="pnb"><p class="note">安全に交換できる未取得枠を「ダメージ上昇 × 出る確率」の高い順に表示します。条件が足りない候補は保留として分けます。</p>
<div data-tu-caution></div><div data-tu-list></div></div></div>
<div class="tu-gear-pane" data-tu-pane="gear" hidden>
<p class="note">部位を開くと、現在値と交換候補を確認できます。当たり確率は、今の条件で安全に交換できる未取得目標の合計です。</p>
<div data-tu-gear></div></div>
<div class="pn" data-tu-pane="tips" hidden>
<h3 class="pnh">オプション1枠のダメージ上昇例</h3><div class="pnb">
<p class="note">優先1は約2.5%以上、優先2は約1〜2.5%、優先3は1%未満が目安です。移動速度やダメージ耐性など、使い勝手や生存を重視する枠もあります。</p>
<div class="tu-examples">{examples}</div>
<h3>調律のコツ</h3>{tips}
<h3>試算の前提と出典</h3>
<p>調律表の作成時にゲーム内で確認したステータスと装備を使った参考値です。クリティカル率25%を仮定した上昇幅で、実戦の命中・クリティカル・強打の状態に応じて候補を保留します。装備の更新で取得状況と交換候補は変わりますが、上昇幅と確率は再計算しません。</p>
<p>{sources}</p></div></div>
<script type="application/json" id="tu-data">{data}</script>
</section>"""


CSS = """
#tuning{--tu-panel:color-mix(in srgb,var(--card) 88%,#252b41);--tu-soft:color-mix(in srgb,var(--op) 70%,transparent)}
#tuning h1{margin:3px 0 0;font-size:clamp(1.35rem,2.4vw,1.65rem);letter-spacing:.01em}
#tuning .note{color:var(--mut);font-size:.86rem;line-height:1.75}
.tu-asof{display:inline-block}
#tuning .tu-hero{background:linear-gradient(135deg,color-mix(in srgb,var(--acc) 8%,var(--card)),var(--card) 58%);border-color:color-mix(in srgb,var(--acc) 25%,var(--line))}
.tu-kicker{display:block;color:var(--acc);font-size:.68rem;font-weight:900;letter-spacing:.16em}
#tuning .tu-line,.tu-link{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
#tuning .tu-progress{margin-top:18px;color:var(--add);font-variant-numeric:tabular-nums}
.tu-progress progress{flex:1;max-width:460px;min-width:120px;accent-color:var(--add);height:10px;border-radius:999px;overflow:hidden}
#tuning button:disabled{opacity:.55;cursor:default}
#tuning .tu-nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:14px 0;padding:5px;border:1px solid var(--line);border-radius:14px;background:color-mix(in srgb,var(--bg) 90%,transparent)}
.tu-nav .btn{min-height:44px;padding:9px 6px;border:0;background:transparent;color:var(--mut)}
.tu-nav .btn:hover{color:var(--fg);background:var(--op)}
.tu-nav .btn[aria-pressed=true]{color:var(--fg);background:color-mix(in srgb,var(--acc) 17%,var(--op));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--acc) 52%,transparent)}
#tuning .tu-row>label{display:flex;align-items:center;gap:11px;cursor:pointer;min-width:0}
#tuning .tu-row>label input{flex-shrink:0;width:19px;height:19px;margin:0;accent-color:var(--add)}
#tuning small{display:block;color:var(--mut);font-size:.79rem;line-height:1.55;overflow-wrap:anywhere}
#tuning .tu-warn{color:var(--amb);border:1px solid color-mix(in srgb,var(--amb) 30%,var(--line));border-left:3px solid var(--amb);padding:9px 12px;background:color-mix(in srgb,var(--amb) 7%,var(--card));margin:10px 0;border-radius:8px;font-size:.85rem}
.tu-row{display:grid;grid-template-columns:minmax(205px,1fr) minmax(140px,.8fr) minmax(240px,1fr);gap:7px 18px;align-items:center;border-top:1px solid var(--line);padding:15px 0}
.tu-row:first-child{border:0}.tu-row .tu-gain,.tu-examples strong{color:var(--add);font-variant-numeric:tabular-nums}
#tuning .tu-stats{display:flex;gap:12px;justify-content:space-between;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.tu-row>small{grid-column:1/-1;padding-left:30px}
#tuning .tu-gear-pane>.note{margin:16px 2px 10px}
#tuning details{padding:0 16px;border-radius:14px}
#tuning summary{padding:15px 0;cursor:pointer;font-weight:800;color:var(--fg)}
#tuning summary::marker{color:var(--acc)}
#tuning summary small{padding:4px 0 0 18px}
#tuning .tu-done{color:var(--add)}
#tuning .tu-held{color:var(--amb)}
#tuning h4{margin:20px 0 4px;color:var(--amb);font-size:.95rem}
#tuning h4+p{margin:0;color:var(--mut);line-height:1.75}
.tu-examples{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:8px}
.tu-examples>div{background:var(--tu-soft);border:1px solid var(--line);border-radius:12px;padding:12px}
.tu-examples strong{float:right}
.tu-link{border:1px solid color-mix(in srgb,var(--acc) 28%,var(--line));border-radius:12px;padding:12px 14px;margin:12px 0;background:color-mix(in srgb,var(--acc) 7%,var(--card))}
.tu-link span{color:var(--fg);font-size:.85rem}
@media(max-width:735px){
  .tu-row{grid-template-columns:1fr;gap:7px}
  .tu-row>div,.tu-row>small{padding-left:30px}
  .tu-row>div{font-size:.85rem}
  #tuning .tu-stats{text-align:left;justify-content:flex-start;gap:18px}
  .tu-nav .btn{font-size:.8rem}
}
@media(max-width:420px){
  #tuning .tu-line>.btn{width:100%;text-align:center}
  #tuning .tu-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}.tu-stats span{text-align:left}
  .tu-progress progress{width:100%;max-width:none;flex-basis:100%}
}
"""
