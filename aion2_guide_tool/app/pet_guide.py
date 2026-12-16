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
        "狩りと通常PvPを同じ設定で回るなら、両方で効く増幅と耐性を優先。命中が足りたらクリティカルを伸ばします。",
        (4, 7, 1, 3, 2),
    ),
    "pve": (
        "PvE",
        "ボスと雑魚狩り向け。「地獄の火炎」や「冷気暴風」を撃つ位置が変わっても効く増幅を優先します。",
        (4, 1, 3, 7, 2),
    ),
    "pvp": (
        "通常PvP",
        "装備差が出る通常PvP向け。耐性と命中を確保し、「氷結」や「極寒の風」で足を止めて「地獄の火炎」につなげます。表層では能力値が統一されます。",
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

# 4・7枠目は唯一以上の下限と英雄上限。その他は英雄上限に対する運用目安。
# 目安未満でも、育成中は良い効果を別プリセットに残してよい。
TARGET_VALUES = {
    "強打": (1.5, 3.0, "%"),
    "ダメージ増幅": (1.5, 3.0, "%"),
    "武器ダメージ増幅": (1.5, 3.0, "%"),
    "多段ヒット的中": (1.5, 3.0, "%"),
    "前方ダメージ増幅": (1.5, 3.0, "%"),
    "PvEダメージ増幅": (2.0, 4.0, "%"),
    "状態異常的中": (1.5, 3.0, "%"),
    "ダメージ耐性": (1.5, 3.0, "%"),
    "武器ダメージ耐性": (1.5, 3.0, "%"),
    "鉄壁": (1.5, 3.0, "%"),
    "PvEダメージ耐性": (2.0, 4.0, "%"),
    "状態異常抵抗": (1.5, 3.0, "%"),
    "最大攻撃力": (16, 20, ""),
    "追加命中": (32, 40, ""),
    "PvE命中": (40, 50, ""),
    "クリティカル": (25, 30, ""),
    "HP増加": (1.3, 1.6, "%"),
}

LOCK_COSTS = {
    0: (4, 1_000),
    1: (12, 3_000),
    2: (20, 5_000),
    3: (40, 10_000),
    4: (80, 20_000),
    5: (160, 40_000),
    6: (240, 60_000),
    7: (320, 80_000),
    8: (400, 100_000),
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
            else "通常PvP用の「鋼鉄のバリア」は、最大HPが高いほど吸収量も増えます。",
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
        f'''<div class="pet-slot"><label><input type="checkbox" data-slot="{i}"><span>{i}枠目</span></label>
<label class="pet-value"><span>値</span><input type="number" min="0" step="0.1" inputmode="decimal" data-pet-roll="{i}"></label>
<small data-roll-result></small></div>'''
        for i in slots
    )
    return f'''<div class="pet-row" data-group="{group}">
<div><b></b><small></small></div><div class="pet-checks">{checks}</div></div>'''


def view(state: dict) -> str:
    buttons = "".join(
        f'<button type="button" class="btn" id="pets-{key}" data-pet-mode="{key}">{name}</button>'
        for key, (name, _, _) in MODES.items()
    )
    genera = "".join(
        f'<button type="button" data-genus="{key}"><b>{name}</b><span></span><small></small></button>'
        for key, name in GENERA.items()
    )
    levels = "".join(f'<option value="{i}">Lv{i}</option>' for i in range(1, 11))
    plans = {
        key: dict(
            note=note,
            order=order,
            goals={g: targets(key, g) for g in GENERA},
            values={name: value for name, value in TARGET_VALUES.items()},
            costs=LOCK_COSTS,
        )
        for key, (_, note, order) in MODES.items()
    }
    data = json.dumps(plans, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return f"""
<section class="view" id="pets">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><a href="#nimeiya">にめいや</a><i>›</i><b>PvEvPペット理解度</b></nav>
<div class="pn pnb pet-hero">
<div class="pet-line"><div><span class="pet-kicker">PET GENUS GUIDE</span><h1>PvEvPペット理解度 <span class="tg pv">ソーサラー基準</span></h1></div>
<div class="pet-total"><strong></strong><progress aria-label="目標効果の取得状況" max="45" value="0"></progress></div></div>
<p class="note">にめいやの装着ペット　<b>{equipped(state)}</b></p>
<div class="pet-modes" role="group" aria-label="戦闘の目的">{buttons}</div>
<p data-pet-note></p>
<div data-conditions></div>
<a href="#pet-fourth">5キャラの特殊④　強打とダメージ増幅を比較 ›</a>
</div>
<noscript>種族別の目標とチェックリストの表示にはJavaScriptが必要です。</noscript>
<div class="pet-plan">
<div class="pet-genera" role="group" aria-label="ペットの種族">{genera}</div>
<div class="pn pet-workspace">
<div class="pet-line pnh"><h3></h3><div class="pet-settings"><label>種族理解度 <select data-pet-level>
<option value="">未入力</option>{levels}</select></label><label>ロック数 <select data-pet-locks>
{"".join(f'<option value="{i}">{i}枠</option>' for i in LOCK_COSTS)}</select></label></div></div>
<div class="pnb">
<div class="pet-next"><span role="status"></span>
<div id="pet-review" hidden>
<button type="button" class="btn" value="yes">新しい効果を取得済み</button>
<button type="button" class="btn" value="no">未取得</button>
</div></div>
<p class="pet-cost" data-pet-cost></p>
<div id="pet-rows">{"".join(_row(g, slots) for g, slots in SLOTS.items())}</div>
<p class="note" data-pet-save role="status"></p>
</div></div></div>
<details class="pn pnb pet-help"><summary>ペットと種族の育て方・出典</summary>
<p><b>ペット理解度</b>は個体ごとのLvです。新しいペットを集め、同じペットの魂でLvを上げると、種族にも経験値が入ります。</p>
<p><b>種族理解度</b>は5種族ごとに育てます。分析には魂結晶とギーナを使い、Lv9まで1レベルごとに1枠が開きます。Lv7から唯一、Lv9から英雄が出現します。</p>
<p>Lv8まではロックせず、良い効果は別プリセットに残して育成します。Lv9から4枠目の唯一以上を狙い始め、本格的なロックはLv10から。特殊には共用魂結晶を優先します。</p>
<p>④の試算は、唯一以上の確率（種族Lv9で11%、Lv10で20%）を候補数（特殊12種・他14種）で割った目安。毎回同じ条件で独立に抽選し、目標の種類が出れば成功とします。最大値を引く確率とは異なり、回数の保証はありません。</p>
<p>1回の分析費用はロック0〜8枠で、魂結晶4／12／20／40／80／160／240／320／400、ギーナ1,000／3,000／5,000／10,000／20,000／40,000／60,000／80,000／100,000です。費用・出現Lv・上限と4・7枠の唯一以上の下限は下記資料、それ以外のロック候補値は英雄上限から置いた本ガイドの運用仮定です。相手や現在値によって残す判断は変わります。</p>
<p class="note">グローバル版のソーサラー向け資料と、にめいやのスキル構成を基にした目標例です。兼用は狩りと対人の両方で使える効果を選んでいます。<br>
<a href="https://aion2maps.com/guides/sorcerer/" target="_blank" rel="noopener noreferrer">Aion 2 Maps・ソーサラーのPvEとPvP ↗</a>　
<a href="https://aion2data.com/guides/pets" target="_blank" rel="noopener noreferrer">Aion2Data・種族別の効果 ↗</a>　
<a href="https://aion2maps.com/guides/pet-genus/" target="_blank" rel="noopener noreferrer">Aion 2 Maps・種族理解度と費用 ↗</a></p>
</details>
<script type="application/json" id="pet-goals">{data}</script>
</section>"""


CSS = """
#pets{--pet-soft:color-mix(in srgb,var(--op) 72%,transparent)}
#pets h1,#pets h3{border:0;margin:0;padding:0;color:var(--fg)}
#pets h1{font-size:clamp(1.35rem,2.4vw,1.65rem);letter-spacing:.01em}#pets h3{font-size:1.05rem}
#pets .note,.pet-row small,.pet-genera small{color:var(--mut);font-size:.82rem}
.pet-hero{background:linear-gradient(135deg,color-mix(in srgb,var(--acc) 8%,var(--card)),var(--card) 58%);border-color:color-mix(in srgb,var(--acc) 25%,var(--line))}
.pet-kicker{display:block;margin-bottom:3px;color:var(--acc);font-size:.68rem;font-weight:900;letter-spacing:.16em}
.pet-line,.pet-total,.pet-row,.pet-checks,.pet-line label,.pet-checks label,.pet-settings{display:flex;gap:8px;align-items:center}
.pet-line,.pet-row{justify-content:space-between;flex-wrap:wrap}
.pet-total{color:var(--add);font-variant-numeric:tabular-nums}
.pet-total strong{white-space:nowrap}.pet-total progress{min-width:0;width:150px;height:10px;accent-color:var(--add);border-radius:999px;overflow:hidden}
.pet-modes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin-top:16px;padding:5px;border:1px solid var(--line);border-radius:14px;background:color-mix(in srgb,var(--bg) 45%,transparent)}
.pet-modes .btn{min-height:44px;padding:9px 5px;border:0;background:transparent;color:var(--mut)}
.pet-modes .btn:hover{background:var(--op);color:var(--fg)}
.pet-modes .btn[aria-pressed=true],.pet-genera button[aria-pressed=true]{color:var(--fg);border-color:color-mix(in srgb,var(--acc) 55%,var(--line));background:color-mix(in srgb,var(--acc) 15%,var(--op));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--acc) 38%,transparent)}
#pets [data-pet-note]{font-size:.88rem;margin:12px 0 0;color:var(--mut);line-height:1.75}
.pet-plan{display:grid;grid-template-columns:220px minmax(0,1fr);align-items:start;gap:14px;margin-top:14px}
.pet-plan .pn{margin:0}
.pet-genera{display:grid;gap:8px}
.pet-genera button{display:grid;grid-template-columns:1fr auto;gap:5px;background:var(--card);border:1px solid var(--line);border-radius:12px;color:var(--fg);cursor:pointer;font:inherit;text-align:left;padding:13px 14px;min-height:67px}
.pet-genera button:hover{border-color:color-mix(in srgb,var(--acc) 45%,var(--line));background:color-mix(in srgb,var(--acc) 6%,var(--card))}
.pet-genera span{color:var(--add);font-size:.82rem;font-variant-numeric:tabular-nums}
.pet-genera small{grid-column:1/-1}
.pet-workspace>.pnh{padding:14px 16px}
.pet-settings{flex-wrap:wrap;justify-content:flex-end}
.pet-line label{font-size:.84rem;color:var(--mut);white-space:nowrap}
.pet-line select,.pet-checks label,.pet-value input{font:inherit;color:var(--fg);background:var(--op);border:1px solid var(--line);border-radius:9px;padding:7px 10px;cursor:pointer}
.pet-line select{min-height:38px}
.pet-next{border:1px solid color-mix(in srgb,var(--amb) 28%,var(--line));border-left:3px solid var(--amb);background:color-mix(in srgb,var(--amb) 7%,var(--card));color:var(--amb);padding:10px 12px;border-radius:8px;font-size:.9rem;font-weight:800;line-height:1.6}
.pet-next button{margin:6px 4px 2px 0}
.pet-genera span.pet-review{color:var(--amb)}
.pet-checks label:has(:indeterminate){border-color:var(--amb);color:var(--amb)}
.pet-row{border-bottom:1px solid var(--line);padding:15px 0;gap:12px}
.pet-row>div:first-child{flex:1 1 260px}
.pet-row small{display:block;margin-top:2px}
.pet-checks{flex-wrap:wrap;justify-content:flex-end}
.pet-checks label{font-size:.85rem;gap:6px;min-height:40px}
.pet-checks input[type=checkbox]{accent-color:var(--add);margin:0;width:17px;height:17px;cursor:inherit}
.pet-slot{display:grid;grid-template-columns:auto 94px;gap:4px 6px;align-items:center}.pet-value{font-size:.72rem;color:var(--mut);gap:3px!important}.pet-value input{width:54px;min-width:0;flex:1;cursor:text;padding:4px;color:var(--fg);background:var(--hd);border:1px solid #424b65;border-radius:5px}
.pet-checks .pet-value{padding:5px 7px;display:flex;align-items:center;min-width:0}
.pet-value input::placeholder{color:var(--mut)}.pet-slot>[data-roll-result]{grid-column:1/-1;text-align:right;min-height:1em}.pet-slot.good>[data-roll-result]{color:var(--add)}.pet-slot.best>[data-roll-result]{color:var(--amb)}
.pet-checks label:has(:checked){background:color-mix(in srgb,var(--add) 12%,var(--card));border-color:color-mix(in srgb,var(--add) 55%,var(--line));color:var(--add)}
.pet-checks label:has(:disabled){cursor:default;color:var(--mut);background:transparent;border-style:dashed}
#pets [data-pet-save]{margin:10px 0 0}
#pets .pet-cost{margin:11px 0 0;padding:10px 12px;background:var(--pet-soft);border:1px solid var(--line);border-radius:10px;color:var(--mut);font-size:.82rem;line-height:1.7}
#pets details{font-size:.88rem;color:var(--mut)}
#pets .pet-help{margin-top:14px}.pet-help summary{cursor:pointer;color:var(--fg);font-weight:800;padding:2px 0}.pet-help summary::marker{color:var(--acc)}
@media(max-width:780px){
  .pet-plan{grid-template-columns:minmax(0,1fr);gap:8px}
  .pet-genera{grid-template-columns:repeat(5,minmax(0,1fr));gap:4px}
  .pet-genera button{display:block;padding:9px 2px;text-align:center;font-size:.85rem;min-height:48px;border-radius:9px}
  .pet-genera span{display:block;font-size:.76rem}
  .pet-genera small{display:none}
  .pet-total{flex:1 0 100%;font-size:.86rem}.pet-total progress{flex:1}
}
@media(max-width:540px){
  .pet-modes .btn{font-size:.78rem}
  .pet-checks{width:100%;justify-content:flex-start}.pet-checks label{justify-content:center;min-width:28%;min-height:42px}
  .pet-line.pnh{padding:10px 12px}
  .pet-settings{width:100%;justify-content:flex-start}.pet-settings label{flex:1 1 130px;display:grid;gap:4px;white-space:normal}.pet-settings select{width:100%}
  .pet-total progress{width:auto;flex:1 1 0}
}
@media(max-width:360px){
  .pet-genera button{font-size:.78rem}.pet-modes .btn{font-size:.72rem;padding-inline:2px}
  .pet-slot{grid-template-columns:auto 94px}
}
"""
