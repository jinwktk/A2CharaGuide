"""グローバル版のソーサラー「にめいや」向けペット理解度。"""

import json
from html import escape
from pathlib import Path

JS = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")

# 先頭の枠をグループのキーにする。同じ効果を狙える枠も進捗は個別に記録する。
SLOTS = {4: (4,), 7: (7,), 1: (1, 5), 3: (3, 6, 9), 2: (2, 8)}
MODES = {
    "both": (
        "PvEvP兼用",
        "狩りと表層を同じ設定で回るなら、両方で効く増幅と耐性を優先。命中が足りたらクリティカルを伸ばします。",
        (4, 7, 1, 3, 2),
    ),
    "pve": (
        "PvE",
        "ボスと雑魚狩り向け。「地獄の火炎」や「冷気暴風」を撃つ位置が変わっても効く増幅を優先します。",
        (4, 1, 3, 7, 2),
    ),
    "pvp": (
        "PvP",
        "表層の集団戦向け。耐性と命中を確保し、「氷結」や「極寒の風」で足を止めて「地獄の火炎」につなげます。",
        (7, 3, 4, 1, 2),
    ),
}
GENERA = {
    "cogni": "知性",
    "fera": "野生",
    "natura": "自然",
    "varian": "変形",
    "special": "特殊",
}

# 4・7枠目は種族別。兼用案はソーサラーの候補からPvE限定効果を除いて組む。
SHARED = {
    "cogni": ("ダメージ増幅", "ダメージ耐性"),
    "fera": ("武器ダメージ増幅", "武器ダメージ耐性"),
    "natura": ("多段ヒット的中", "鉄壁"),
    "varian": ("前方ダメージ増幅", "鉄壁"),
    "special": ("強打", "ダメージ耐性"),
}
FOCUS = {
    "both": SHARED,
    "pve": {
        key: pair if key == "special" else ("PvEダメージ増幅", "PvEダメージ耐性")
        for key, pair in SHARED.items()
    },
    "pvp": {
        **SHARED,
        "natura": ("状態異常的中", "状態異常抵抗"),
        "varian": ("前方ダメージ増幅", "状態異常抵抗"),
    },
}
HINTS = {
    "強打": "特殊の4枠目だけで狙えます。強打抵抗が高い相手にはダメージ増幅も候補です。",
    "ダメージ増幅": "「炎の槍」も「極寒の風」も、攻撃方向を問わず強化できます。",
    "武器ダメージ増幅": "「にめいや」の装備調律と同じく武器ダメージ増幅を優先。ダメージ増幅も候補です。",
    "多段ヒット的中": "狩りと対人で火力を伸ばす候補です。すでに高い値の完璧が付いていれば残せます。",
    "前方ダメージ増幅": "正面から迫る敵を迎え撃つ想定です。背後から撃つ機会が多ければ後方ダメージ増幅も候補です。",
    "PvEダメージ増幅": "前後を問わず、ボスにも雑魚にも有効です。",
    "状態異常的中": "「氷結」で凍らせ、「極寒の風」で束縛するための枠です。攻撃自体が外れるなら追加命中を補います。",
    "ダメージ耐性": "詠唱中に被弾したときのダメージを抑えます。鉄壁も候補です。",
    "武器ダメージ耐性": "敵に距離を詰められたときの守りに。ダメージ耐性も候補です。",
    "鉄壁": "自然と変形で、狩りと対人のどちらにも使える防御効果です。",
    "PvEダメージ耐性": "ボスの範囲攻撃で倒されるなら、この枠を先にそろえます。",
    "状態異常抵抗": "相手の妨害で詠唱や離脱を止められにくくします。",
}
PRECISION = {
    "both": (
        "追加命中",
        "「集中の祈願」が切れても攻撃が当たるなら、残りの枠はクリティカルに。",
    ),
    "pve": (
        "クリティカル",
        "ボスに攻撃を防がれやすい間は、PvE命中か追加命中を先に補います。",
    ),
    "pvp": (
        "追加命中",
        "「冬の束縛」からの連続攻撃を当てるため、3枠とも追加命中を狙います。",
    ),
}


def targets(mode: str, genus: str) -> dict[int, tuple[str, str]]:
    attack, defense = FOCUS[mode][genus]
    attack_hint = HINTS[attack]
    if mode == "pvp" and genus == "special":
        attack_hint = (
            "集団戦では強打、1対1で正面から撃ち合うなら前方ダメージ増幅が候補です。"
        )
    return {
        4: (attack, attack_hint),
        7: (defense, HINTS[defense]),
        1: ("最大攻撃力", "「地獄の火炎」の一撃を重視。追加攻撃力も候補です。"),
        3: PRECISION[mode],
        2: (
            "HP増加",
            "火力の枠をそろえた後、被弾に備えてHPを増やします。"
            if mode == "pve"
            else "表層用の「鋼鉄のバリア」は、最大HPが高いほど吸収量も増えます。",
        ),
    }


def equipped(state: dict) -> str:
    """にめいやの個体Lvだけを表示する。種族Lvはゲーム内の値を手入力する。"""
    wing = state.get("nimeiya", {}).get("eq", {}).get("petwing")
    pet = wing.get("pet") if isinstance(wing, dict) else None
    if (
        not isinstance(pet, dict)
        or not isinstance(pet.get("name"), str)
        or not pet["name"]
    ):
        return "取得情報なし"
    level = pet.get("level")
    suffix = f" 個体Lv{level}" if type(level) is int and level > 0 else ""
    return escape(pet["name"]) + suffix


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
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><a href="#nimeiya">にめいや</a><i>›</i><b>PvEvPペット理解度</b></nav>
<div class="pn pnb">
<div class="pet-line"><h2>PvEvPペット理解度 <span class="tg pv">ソーサラー基準</span></h2>
<div class="pet-total"><strong></strong><progress aria-label="目標効果の取得状況" max="45" value="0"></progress></div></div>
<p class="note">にめいやの装着ペット　<b>{equipped(state)}</b></p>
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
<div class="pet-next"><span role="status"></span>
<div id="pet-review" hidden>
<button type="button" class="btn" value="yes">新しい効果を取得済み</button>
<button type="button" class="btn" value="no">未取得</button>
</div></div>
<div id="pet-rows">{"".join(_row(g, slots) for g, slots in SLOTS.items())}</div>
<p class="note" data-pet-save role="status"></p>
</div></div></div>
<details class="pn pnb"><summary>ペットと種族の育て方・出典</summary>
<p><b>ペット理解度</b>は個体ごとのLvです。新しいペットを集め、同じペットの魂でLvを上げると、種族にも経験値が入ります。</p>
<p><b>種族理解度</b>は5種族ごとに育てます。分析には魂結晶とギーナを使い、Lv9まで1レベルごとに1枠が開きます。Lv7から唯一、Lv9から英雄が出現します。</p>
<p>ロックを増やすと分析費用が上がります。育成中に良い効果が出たらそのプリセットに残し、別のプリセットでLvを上げると費用を抑えられます。</p>
<p class="note">グローバル版のソーサラー向け資料と、にめいやのスキル構成を基にした目標例です。兼用は狩りと対人の両方で使える効果を選んでいます。<br>
<a href="https://aion2maps.com/guides/sorcerer/" target="_blank" rel="noopener noreferrer">Aion 2 Maps・ソーサラーのPvEとPvP ↗</a>　
<a href="https://www.aion2guidance.com/ja/sorcerer/" target="_blank" rel="noopener noreferrer">AION2 Guide・ソーサラーの種族分析 ↗</a>　
<a href="https://aion2data.com/guides/pets" target="_blank" rel="noopener noreferrer">Aion2Data・種族別の効果 ↗</a>　
<a href="https://aion2-times.com/aion2-pet-understanding-guide/" target="_blank" rel="noopener noreferrer">AION2 Times・育て方 ↗</a></p>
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
.pet-next button{margin:6px 4px 2px 0}
.pet-genera span.pet-review{color:#ffda8d}
.pet-checks label:has(:indeterminate){border-color:var(--amb);color:#ffda8d}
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
