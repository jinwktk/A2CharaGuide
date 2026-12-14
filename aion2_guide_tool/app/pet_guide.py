"""グローバル版のペット理解度。装着中の個体と、サーバー共通の種族別目標を分ける。"""

import json
from html import escape
from pathlib import Path

JS = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")

# 先頭の枠をグループのキーにする。同じ効果を狙える枠も進捗は個別に記録する。
SLOTS = {4: (4,), 7: (7,), 1: (1, 5), 3: (3, 6, 9), 2: (2, 8)}
MODES = {
    "both": (
        "PvEvP兼用",
        "狩りと対人で使い回せる効果を優先。まず火力と耐性をそろえます。",
        (4, 7, 1, 3, 2),
    ),
    "pve": (
        "PvE",
        "ボスと雑魚狩り向け。増幅と攻撃力を先に確保し、命中が足りたらクリティカルを狙います。",
        (4, 1, 3, 2, 7),
    ),
    "pvp": (
        "PvP",
        "表層での対人向け。耐性を先に確保し、攻撃が外れるときは追加命中を優先します。",
        (7, 4, 3, 1, 2),
    ),
}
GENERA = {
    "special": "特殊",
    "cogni": "知性",
    "fera": "野性",
    "natura": "自然",
    "varian": "変形",
}

# 各種族で抽選候補が異なるのは4枠と7枠。兼用案にはPvE限定の効果を含めない。
SHARED = {
    "special": ("強打", "ダメージ耐性"),
    "cogni": ("ダメージ増幅", "ダメージ耐性"),
    "fera": ("武器ダメージ増幅", "武器ダメージ耐性"),
    "natura": ("完璧", "鉄壁"),
    "varian": ("前方・後方ダメージ増幅", "鉄壁"),
}
FOCUS = {
    "both": SHARED,
    "pve": {
        key: pair if key == "special" else ("PvEダメージ増幅", "PvEダメージ耐性")
        for key, pair in SHARED.items()
    },
    "pvp": {
        **SHARED,
        "special": ("ダメージ増幅", "ダメージ耐性"),
        "natura": ("状態異常的中", "鉄壁"),
    },
}
HINTS = {
    "強打": "強打が出るのは特殊の4枠目だけ。ダメージ増幅でもいったん止められます。",
    "ダメージ増幅": "敵の種類や攻撃方向を問わず使えます。",
    "武器ダメージ増幅": "ダメージ増幅も候補です。",
    "完璧": "最大攻撃力を生かす選択です。多段ヒット的中も候補です。",
    "前方・後方ダメージ増幅": "正面から攻撃するなら前方、背後を取れるなら後方を選びます。",
    "PvEダメージ増幅": "種族名が付く増幅は、対象のモンスターが限られます。",
    "状態異常的中": "妨害を重視する場合の候補。火力を取るなら完璧を選びます。",
    "ダメージ耐性": "広く被ダメージを抑えます。鉄壁も候補です。",
    "武器ダメージ耐性": "ダメージ耐性も候補です。",
    "鉄壁": "自然と変形には汎用のダメージ耐性がないため、鉄壁を狙います。",
    "PvEダメージ耐性": "被ダメージが気になる場合は優先度を上げます。",
}


def targets(mode: str, genus: str) -> dict[int, tuple[str, str]]:
    attack, defense = FOCUS[mode][genus]
    return {
        4: (attack, HINTS[attack]),
        7: (defense, HINTS[defense]),
        1: (
            "最大攻撃力・追加攻撃力",
            "ボス攻撃力やPvE攻撃力も候補です。"
            if mode == "pve"
            else "どちらか数値の高い方を残します。",
        ),
        3: (
            "追加命中" if mode == "pvp" else "追加命中・クリティカル",
            "回避の高い相手に備えます。"
            if mode == "pvp"
            else "攻撃が安定して当たるならクリティカルを選びます。",
        ),
        2: ("HP増加", "テンプラーは追加防御力も候補です。"),
    }


def equipped(state: dict) -> str:
    """同じペット・Lvをまとめる。公式データの欠損を未装着やLv0と扱わない。"""
    groups: dict[str, list[str]] = {}
    for st in state.values():
        wing = st["eq"].get("petwing")
        pet = wing.get("pet") if isinstance(wing, dict) else None
        if not isinstance(pet, dict):
            pet = {}
        name, level = pet.get("name"), pet.get("level")
        label = "取得情報なし"
        if isinstance(name, str) and name:
            label = name
            if type(level) is int and level > 0:
                label += f" 個体Lv{level}"
        groups.setdefault(label, []).append(st["C"]["name"])
    lines = []
    for label, names in groups.items():
        who = f"全{len(names)}キャラ" if len(names) == len(state) else "・".join(names)
        lines.append(f"{escape(who)}　<b>{escape(label)}</b>")
    return "<br>".join(lines) or "取得情報なし"


def _row(group: int, slots: tuple[int, ...]) -> str:
    checks = "".join(
        f'<label><input type="checkbox" data-slot="{i}"><span>{i}枠目</span></label>'
        for i in slots
    )
    return f'''<div class="pet-row" data-group="{group}">
<div><b></b><small></small></div><div class="pet-checks">{checks}</div></div>'''


def view(state: dict) -> str:
    buttons = "".join(
        f'<button type="button" class="btn" data-pet-mode="{key}">{name}</button>'
        for key, (name, _, _) in MODES.items()
    )
    genera = "".join(
        f'<button type="button" data-genus="{key}"><b>{name}</b><span></span><small></small></button>'
        for key, name in GENERA.items()
    )
    levels = "".join(f'<option value="{i}">Lv{i}</option>' for i in range(1, 11))
    plans = {
        key: dict(note=note, order=order, goals={g: targets(key, g) for g in GENERA})
        for key, (_, note, order) in MODES.items()
    }
    data = json.dumps(plans, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return f"""
<section class="view" id="pets">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><b>PvEvPペット理解度</b></nav>
<div class="pn pnb">
<div class="pet-line"><h2>PvEvPペット理解度 <span class="tg pv">サーバー共通</span></h2>
<div class="pet-total"><strong></strong><progress aria-label="目標効果の取得状況" max="45" value="0"></progress></div></div>
<p class="note">装着中のペット　{equipped(state)}</p>
<div class="pet-modes" role="group" aria-label="戦闘の目的">{buttons}</div>
<p data-pet-note></p>
</div>
<noscript>種族別の目標とチェックリストの表示にはJavaScriptが必要です。</noscript>
<div class="pet-plan">
<div class="pet-genera" role="group" aria-label="ペットの種族">{genera}</div>
<div class="pn">
<div class="pet-line pnh"><h3></h3><label>種族理解度 <select data-pet-level>
<option value="">未入力</option>{levels}</select></label></div>
<div class="pnb">
<div class="pet-next" role="status"></div>
<div id="pet-rows">{"".join(_row(g, slots) for g, slots in SLOTS.items())}</div>
<p class="note" data-pet-save role="status"></p>
</div></div></div>
<details class="pn pnb"><summary>ペットと種族の育て方・出典</summary>
<p><b>ペット理解度</b>は個体ごとのLvです。新しいペットを集め、同じペットの魂でLvを上げると、種族にも経験値が入ります。</p>
<p><b>種族理解度</b>は5種族ごとに育てます。分析には魂結晶とギーナを使い、Lv9まで1レベルごとに1枠が開きます。Lv7から唯一、Lv9から英雄が出現します。</p>
<p>ロックを増やすと分析費用が上がります。育成中に良い効果が出たらそのプリセットに残し、別のプリセットでLvを上げると費用を抑えられます。</p>
<p class="note">グローバル版の攻略資料を基にした目標例です。更新後はゲーム内の候補を優先してください。<br>
<a href="https://aion2data.com/guides/pets" target="_blank" rel="noopener noreferrer">Aion2Data・種族別の効果 ↗</a>　
<a href="https://aion2-times.com/aion2-pet-understanding-guide/" target="_blank" rel="noopener noreferrer">AION2 Times・育て方 ↗</a>　
<a href="https://game-ojisan.com/reviews/aion2-genus-insight-options" target="_blank" rel="noopener noreferrer">がめおじビビ・目的別の優先順 ↗</a></p>
</details>
<script type="application/json" id="pet-goals">{data}</script>
</section>"""


CSS = """
#pets h2,#pets h3{border:0;margin:0;padding:0;color:#fff}
#pets h2{font-size:1.2rem}#pets h3{font-size:1rem}
#pets .note,.pet-row small,.pet-genera small{color:#afbed1;font-size:.82rem}
.pet-line,.pet-total,.pet-row,.pet-checks,.pet-line label,.pet-checks label{display:flex;gap:8px;align-items:center}
.pet-line,.pet-row{justify-content:space-between;flex-wrap:wrap}
.pet-total{color:var(--add);font-variant-numeric:tabular-nums}
.pet-total progress{width:128px;height:12px;accent-color:var(--add)}
.pet-modes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:12px}
.pet-modes .btn{padding:9px 2px}
.pet-modes .btn[aria-pressed=true],.pet-genera button[aria-pressed=true]{color:#fcd34d;border-color:var(--amb);background:#2b2318}
#pets [data-pet-note]{font-size:.88rem;margin:10px 0 0;color:#cbd5e1}
.pet-plan{display:grid;grid-template-columns:210px minmax(0,1fr);align-items:start;gap:12px}
.pet-plan .pn{margin:0}
.pet-genera{display:grid;gap:8px}
.pet-genera button{display:grid;grid-template-columns:1fr auto;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:8px;color:#fff;cursor:pointer;font:inherit;text-align:left;padding:12px}
.pet-genera button:hover{border-color:#94a3b8}
.pet-genera span{color:var(--add);font-size:.82rem;font-variant-numeric:tabular-nums}
.pet-genera small{grid-column:1/-1}
.pet-line label{font-size:.84rem;color:#cbd5e1}
.pet-line select,.pet-checks label{font:inherit;color:var(--fg);background:#18253b;border:1px solid #384964;border-radius:6px;padding:6px 9px;cursor:pointer}
.pet-next{border-left:3px solid var(--amb);background:#201e1b;color:#ffda8d;padding:7px 10px;font-size:.9rem;font-weight:700}
.pet-row{border-bottom:1px solid var(--line);padding:12px 0}
.pet-row>div:first-child{flex:1 1 260px}
.pet-row small{display:block;margin-top:2px}
.pet-checks label{font-size:.85rem;gap:6px;min-height:38px}
.pet-checks input{accent-color:var(--add);margin:0;width:17px;height:17px;cursor:inherit}
.pet-checks label:has(:checked){background:#0d302b;border-color:#248a70;color:#77eec3}
.pet-checks label:has(:disabled){cursor:default;color:var(--mut);background:transparent;border-style:dashed}
#pets [data-pet-save]{margin:10px 0 0}
#pets details{font-size:.88rem;color:#cbd5e1}
@media(max-width:780px){
  .pet-plan{grid-template-columns:minmax(0,1fr);gap:8px}
  .pet-genera{grid-template-columns:repeat(5,minmax(0,1fr));gap:4px}
  .pet-genera button{display:block;padding:7px 1px;text-align:center;font-size:.85rem}
  .pet-genera span{display:block;font-size:.76rem}
  .pet-genera small{display:none}
  .pet-total{flex:1 0 100%;font-size:.86rem}.pet-total progress{flex:1}
}
@media(max-width:540px){
  .pet-modes .btn{font-size:.78rem}
  .pet-checks{width:100%}.pet-checks label{justify-content:center;min-width:28%;min-height:40px}
  .pet-line.pnh{padding:10px 12px}
}
"""
