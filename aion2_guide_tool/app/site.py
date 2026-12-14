# -*- coding: utf-8 -*-
# 参考: aion2.gaming.tools/ja/builds 風の見た目と構成
#   一覧（職の絞り込み＋ビルドカード）→ キャラ詳細（盤面 → プリセット1〜3タブ → スキルカード）
#   データ・検算は gen/design/editor をそのまま使う
import json, re, sys
sys.path.insert(0, '.')
import editor as ED
import design as D
import gen as G
import pet_guide
import synergy
import tuning
from gen import STATE, E, NUM, PURP, PI, SPEC, P, picks, chk, CHECKS, STIG, SP, SP_PVP, stig_picks

TAGS = {'TEMPLAR': [('タンク', 'tk'), ('DPS', 'dp')], 'CHANTER': [('バッファー', 'bf'), ('DPS', 'dp')], 'CLERIC': [('ヒーラー', 'hl'), ('DPS', 'dp')], 'SORCERER': [('DPS', 'dp'), ('遠距離', 'rg')]}
EMB = {  # 職の紋章（外部画像なし）
    'TEMPLAR': '<path d="M32 6 52 13v17c0 13-9 22-20 28C21 52 12 43 12 30V13z" class="e1"/><path d="M32 14 45 19v11c0 9-6 15-13 20-7-5-13-11-13-20V19z" class="e2"/><path d="M32 20v24M24 29h16" class="e3"/>',
    'CHANTER': '<circle cx="32" cy="32" r="22" class="e1"/><path d="M32 12 37 27 52 32 37 37 32 52 27 37 12 32 27 27z" class="e2"/><circle cx="32" cy="32" r="5" class="e3"/>',
    'SORCERER': '<path d="M32 6 38 26 58 32 38 38 32 58 26 38 6 32 26 26z" class="e1"/><circle cx="32" cy="32" r="9" class="e2"/><path d="M32 22c4 4 4 8 0 10-4-2-4-6 0-10z" class="e3"/>',
    'CLERIC': '<path d="M32 8c6 8 18 10 24 8-2 16-10 30-24 40C18 46 10 32 8 16c6 2 18 0 24-8z" class="e1"/><path d="M32 18v30M22 28h20" class="e3"/>',
}
import base64, os
ICDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'icons64')
ICON = {}  # (職, スキル名) -> CSSクラス
_ICSS = {}
for _k, _st in STATE.items():
    for _s in _st['eq']['skill']['skillList']:
        _b = os.path.basename(_s['icon'])[:-4]; _f = os.path.join(ICDIR, _b + '.webp')
        if os.path.exists(_f):
            _c = 'ic-' + re.sub(r'[^A-Za-z0-9]', '', _b)
            ICON[(_st['C']['cls'], _s['name'])] = _c
            if _c not in _ICSS:
                _ICSS[_c] = base64.b64encode(open(_f, 'rb').read()).decode()
ICON_CSS = ''.join(f'.{c}{{background-image:url(data:image/webp;base64,{b})}}' for c, b in _ICSS.items())

def ico(cls, name, kind=''):
    c = ICON.get((cls, name))
    return f'<span class="ico img {c}" role="img" aria-label="{E(name)}"></span>' if c else f'<span class="ico {kind}">{E(name[0])}</span>'

def emb(cls, size=56):
    return f'<svg class="emb" viewBox="0 0 64 64" width="{size}" height="{size}" aria-hidden="true">{EMB[cls]}</svg>'

def tags(cls, extra=()):
    return ''.join(f'<span class="tg {c}">{t}</span>' for t, c in list(extra) + TAGS[cls])

def chip(cls_specs, name, i):
    return f'<span class="chip n{i}"><i>{NUM[i-1]}</i>{E(cls_specs[name][i-1])}</span>'

def ck(cid, inner, cls=''):
    return f'<label class="ck {cls}"><input type="checkbox" data-c="{E(cid)}"><span>{inner}</span></label>'

# ---------- スキル（カード） ----------
def skill_cards(k, pur):
    st = STATE[k]; C = st['C']; cls = C['cls']; specs = SPEC[cls]; i = PI[pur]; out = []
    for s in st['skills']:
        if s['cat'] != 'Active': continue
        pref = P[cls][s['name']][i]
        lv = 20 if pur == 'pvp' else s['d1']
        now = picks(pref, lv)
        unused = s['name'] in ('疾風乱舞', '閃光乱舞', '稲妻乱射') and pur != 'pvp' and s['d1'] < 12
        off = pur != 'pvp' and s['name'] in getattr(sys.modules.get('research_patch'), 'UNUSED', {}).get(cls, {})
        if pur == 'pvp': lvt = '<span class="mut">表層は正規化</span> <em>Lv 20</em>'
        elif s['d1'] != s['d0']: lvt = f'<span class="mut">素{s["base1"]} + 盤面{s["b1"]} + 装備{s["g"]}</span> <em>{s["d0"]} → {s["d1"]}</em>'
        else: lvt = f'<span class="mut">素{s["base1"]} + 盤面{s["b1"]} + 装備{s["g"]}</span> <em class="eq">Lv {s["d1"]}</em>'
        nxt = next((t for t in (8, 12, 16, 20) if t > s['d1']), None)
        room = (10 - s['base1']) + (s['bmax'] - s['b1'])
        gneed = max(0, nxt - s['d1'] - room) if nxt else 0
        need = ('' if pur == 'pvp' else
                f'次の段階 Lv{nxt}: あと+{nxt - s["d1"]}（素Lv・盤面で{min(room, nxt - s["d1"])}' + (f'、装備で+{gneed}' if gneed else '') + '）' if nxt else 'Lv20到達済み')
        sp = ''.join(f'<li>{ck(f"a:{s["name"]}:{p}", chip(specs, s["name"], p))}</li>' for p in now) or '<li class="mut">表示Lv8未満のため特化なし</li>'
        stages = ''.join(f'<div><span class="stg">Lv{t}</span>{"".join(chip(specs, s["name"], p) for p in picks(pref, t)) or "—"}</div>' for t in (8, 12, 16, 20))
        out.append(f'<div class="sk{" dim" if unused or off else ""}"><div class="skh">{ico(cls, s["name"])}<b>{E(s["name"])}</b>'
                   f'{"<span class=tg>今回は未使用</span>" if unused else ""}{"<span class=tg>ホットバーに入れない</span>" if off else ""}<span class="lvr">{lvt}</span></div>'
                   f'{ck(f"a:{s["name"]}:lv", "適用済み（Lvと特化）", "main")}<ul class="sps">{sp}</ul>'
                   f'<details class="stgs"><summary>段階別の特化{("・" + E(need)) if need else ""}</summary>{stages}</details></div>')
    return ''.join(out)

def passive_cards(k, pur):
    st = STATE[k]; out = []
    for s in st['skills']:
        if s['cat'] != 'Passive': continue
        lv = f'<em>{s["d0"]} → {s["d1"]}</em>' if s['d1'] != s['d0'] else f'<em class="eq">Lv {s["d1"]}</em>'
        if pur == 'pvp': lv = '<span class="mut">表層は正規化</span> <em>Lv 20</em>'
        out.append(f'<div class="sk ps"><div class="skh">{ico(st["C"]["cls"], s["name"], "p")}<b>{E(s["name"])}</b><span class="lvr">{lv}</span></div>{ck(f"p:{s["name"]}", "適用済み", "main")}</div>')
    return ''.join(out)

def stig_desc_rows(cls, n):
    """スティグマの説明文（Lv1〜25）。ゲーム内の説明の先頭2文。回復量など数値が出ない所は「一定量」に"""
    import fx as FXM
    if (cls, n) not in FXM.BYNAME: return []
    out = []
    for r in FXM.BYNAME[(cls, n)][1]['rows']:
        t = r.split(' | ')[0].replace('?～?', '一定量').replace('?', '一定量')
        parts = [x for x in re.split(r'(?<=。)', t) if x.strip()]
        out.append(''.join(parts[:2]).strip())
    return out

def stig_cards(k, pur):
    st = STATE[k]; C = st['C']; cls = C['cls']; out = []
    for n in C['equip'][pur]:
        lv = 20 if pur == 'pvp' else C['stig_plan'].get(n, 0)
        cur = st['stig_cur'].get(n, 0)
        acq = next((s['acquired'] for s in st['eq']['skill']['skillList'] if s['name'] == n), 0)
        if pur == 'pvp': pill = '<span class="lvp">Lv 20<small>表層は正規化</small></span>'
        elif lv != cur: pill = f'<span class="lvp chg">{cur} → {lv}</span>'
        else: pill = f'<span class="lvp">Lv {lv}</span>'
        rows = stig_desc_rows(cls, n); desc = rows[min(max(lv, 1), len(rows)) - 1] if rows else ''
        sp = ''.join(f'<li class="{"on" if lv >= t else "off"}"><i>{t}</i><span>{E(x)}</span></li>' for t, x in zip((5, 10, 15, 20), STIG[cls].get(n, ['（特化の内容は未収録）'] * 4)[:4]))
        out.append(f'<div class="sk st sgc"><div class="sgh">{ico(cls, n, "s")}<div class="sgt"><b>{E(n)}</b>{pill}{"" if acq else "<span class=tg>未取得</span>"}</div></div>'
                   f'<p class="sgd">{E(desc)}</p><ul class="sgsp">{sp}</ul>{ck(f"s:{n}:lv", "装着・Lv適用済み", "main")}</div>')
    return ''.join(out)

def panel(title, body, cls='', pid=''):
    return f'<section class="pn {cls}"{f" id={chr(34)}{pid}{chr(34)}" if pid else ""}><h3 class="pnh">{title}</h3><div class="pnb">{body}</div></section>'

def layout_new(C, pur):
    """左4つ手動・真ん中4つマクロ・右4つ手動の並び"""
    cls = C['cls']; lay = C['lay'][pur]; sl = lay['slots']
    def cell(x):
        pos, kind, names, text, how = x
        if not names: body = '<span class="hbe">空き</span>'
        elif kind == 'マクロ': body = f'<span class="hbm">M{pos[1]}</span><small>{E(text.split(":")[0])}</small>'
        else: body = f'{ico(cls, names[0], "s")}<small>{E(names[0])}</small>'
        return f'<div class="hbc{" mc" if kind == "マクロ" else ""}"><i>{pos}</i>{body}</div>'
    bar = '<div class="hb">' + ''.join(f'<div class="hbg"><h6>{t}</h6><div class="hbr">{"".join(cell(x) for x in sl[a:a + 4])}</div></div>'
                                        for t, a in (('左（手動）', 0), ('真ん中（マクロ）', 4), ('右（手動）', 8))) + '</div>'
    rows = ''.join(f'<tr><td><kbd>{E(pos)}</kbd></td><td>{E(kind)}</td><td>{E(text)}</td><td class="sm">{E(how)}</td></tr>' for pos, kind, names, text, how in sl)
    out = bar + '<div class="tw"><table><thead><tr><th>位置</th><th>種類</th><th>登録するもの</th><th>押し方・条件</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    if lay['off']:
        out += ('<h5>ホットバーに入れない技</h5><div class="tw"><table><thead><tr><th>技</th><th>理由</th></tr></thead><tbody>'
                + ''.join(f'<tr><td>{ico(cls, n, "s")} {E(n)}</td><td class="sm">{E(w)}</td></tr>' for n, w in lay['off']) + '</tbody></table></div>')
    out += '<h5>マクロと手動技</h5><ul class="mac">' + ''.join(f'<li>{E(m)}</li>' for m in lay['mac']) + '</ul>'
    for name in C['equip'][pur]: chk(name in out, f'{C["k"]} {pur} 配置表に {name}')
    chk(len(sl) == 12, f'{C["k"]} {pur} 配置は12枠')
    return out

def fix_layout(html_, C, pur):
    """配置表のスティグマの行とマクロの説明を、このキャラの装着に合わせる（元の表は職ごとの共通データ）"""
    cls = C['cls']; lay = (C.get('lay') or {}).get(pur)
    if not lay: return html_
    for n in STIG[cls]:
        html_ = re.sub(r'<tr><td><kbd>[^<]*</kbd></td><td>' + re.escape(n) + r'</td>.*?</tr>', '', html_, flags=re.S)
    rows = ''.join(f'<tr><td><kbd>{E(a)}</kbd></td><td>{E(b)}</td><td>{E(c)}</td><td>{d}</td><td class="sm">{E(e)}</td></tr>' for a, b, c, d, e in lay['rows'])
    html_ = html_.replace('</tbody>', rows + '</tbody>', 1)
    # 縦列（A→D）・列内の優先の順に並べ直す
    def _sort(m):
        trs = re.findall(r'<tr>.*?</tr>', m.group(1), flags=re.S)
        def key(t):
            c = re.findall(r'<td[^>]*>(.*?)</td>', t, flags=re.S)
            return (c[2][:1] if c[2][:1] in 'ABCD' else 'Z', int(c[3]) if c[3].isdigit() else 99)
        return '<tbody>' + ''.join(sorted(trs, key=key)) + '</tbody>'
    html_ = re.sub(r'<tbody>(.*?)</tbody>', _sort, html_, count=1, flags=re.S)
    mac = ''.join(f'<li>{E(m)}</li>' for m in lay['mac'])
    html_, n = re.subn(r'<ul class="mac">.*?</ul>', lambda m: f'<ul class="mac">{mac}</ul>', html_, count=1, flags=re.S)
    chk(n == 1, f'{C["k"]} {pur} マクロの説明を差し替え')
    for name in C['equip'][pur]: chk(f'<td>{name}</td>' in html_, f'{C["k"]} {pur} 配置表に {name}')
    return html_

def preset(k, pur, label, n):
    st = STATE[k]; C = st['C']
    head = (f'<div class="skbar"><span class="pend">未適用：—</span><button data-x="all">この構成を適用しました</button><button data-x="none">チェックを外す</button></div>'
            '<p class="note">このプリセットで適用したLv・特化・装着スティグマにチェック（プリセットごとにこの端末へ記憶）。琥珀色の枠は未完了です。</p>')
    note = (C.get('notes') or {}).get(pur, '')
    body = (panel(f'{label}', f'<p>{E(C["role"])}。下の「変えること」→「スキル」→「クイックスロット」の順に設定します。</p>' + (f'<p class="rnote">{E(note)}</p>' if note else ''), 'intro')
            + panel('このプリセットで変えること', G.change_table(k, pur))
            + panel('スキル', f'<div class="skills" data-key="aion2guide:v1:{k}:chk:{pur}">{head}<h4 class="sub">アクティブ</h4><div class="skl">{skill_cards(k, pur)}</div>'
                    f'<h4 class="sub">パッシブ（自動発動）</h4><div class="skl two">{passive_cards(k, pur)}</div>'
                    f'<h4 class="sub">スティグマ</h4><div class="skl sg2">{stig_cards(k, pur)}</div>'
                    '<p class="note">スティグマはクイックスロットに登録して初めて有効になります。</p></div>')
            + panel('クイックスロットとマクロ', layout_new(C, pur)))
    return f'<section class="preset" id="{k}-{pur}" data-tab="{pur}">{body}</section>'

# ---------- まだゲームに反映していない変更（公式データの現在値とおすすめの差） ----------
def pending_items(k):
    """[(種類, 対象, 内容)]。スティグマLv・素Lv・通常盤の付け替えだけ（公式データで現在値が分かるもの）"""
    st = STATE[k]; C = st['C']; out = []
    for n in sorted(set(C['stig_now']) | set(C['stig_plan'])):
        a = C['stig_now'].get(n, 0); b = C['stig_plan'].get(n, a)
        if a == b: continue
        out.append(('スティグマ', n, f'Lv{a}→{b}（外す）' if b == 0 else f'Lv0→{b}（新しく装着）' if a == 0 else f'Lv{a}→{b}'))
    for s in st['skills']:
        if s['base0'] != s['base1']: out.append(('素Lv', s['name'], f'{s["base0"]}→{s["base1"]}'))
    p = st['pnow']
    if p and (p['added'] or p['removed']):
        out.append(('通常盤', '付け替え', f'{len(p["added"])}マス開ける／{len(p["removed"])}マス外す'))
    return out

def pending_list(k):
    items = pending_items(k)
    if not items: return '<p class="pdok">公式データ上は、おすすめがすべて反映済みです。</p>'
    return '<ul class="pdl">' + ''.join(f'<li><span class="pdk">{E(a)}</span><b>{E(b)}</b><span>{E(c)}</span></li>' for a, b, c in items) + '</ul>'

PEND_NOTE = ('公式プロフィール（2026-11-28 20:31 日本時間）の現在値と、おすすめを比べた差です。ゲーム内で変えたあとに「今すぐ更新」を押すと、済んだ項目が消えます。'
             '比べているのはスティグマLv・スキルの素Lv・通常盤の付け替えです。クイックスロット・マクロ・特化の選択は公式データから読み取れないので、各プリセットのチェックで管理してください。'
             '結晶が増えた時の将来案は含めていません。')

def pending_home():
    rows = ''
    for k, st in STATE.items():
        C = st['C']; n = len(pending_items(k))
        guide_links = ('<a href="#tuning">装備調律を見る ›</a><br>'
                       '<a href="#pets">PvEvPペット理解度を見る ›</a>') if k == 'nimeiya' else ''
        rows += (f'<div class="pdc" data-cls="{C["cls"]}"><div class="pdh"><a href="#{k}-boss"><b>{E(C["name"])}</b></a>'
                 f'<span class="pdn{"" if n else " z"}">{f"未反映 {n}件" if n else "反映済み"}</span></div>{pending_list(k)}{guide_links}</div>')
    return panel('まだゲームに反映していない変更', f'<p class="note">{PEND_NOTE}</p><div class="pdg">{rows}</div>', 'pend')

def pending_char(k):
    n = len(pending_items(k))
    return panel(f'まだゲームに反映していない変更 <span class="pdn{"" if n else " z"}">{f"{n}件" if n else "反映済み"}</span>',
                 pending_list(k) + f'<p class="note">{PEND_NOTE} 手順と結晶の増減は、下の「このプリセットで変えること」にあります。</p>', 'pend')

PEND_CSS = ('<style>.pdg{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px}'
            '.pdc{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:#0b1323;min-width:0}'
            '.pdh{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px}'
            '.pdn{font-size:.74rem;font-weight:800;padding:2px 8px;border-radius:999px;background:#3a2a08;color:var(--amb);white-space:nowrap}'
            '.pdn.z{background:#0f2a1f;color:var(--add)}'
            '.pdl{list-style:none;margin:0;padding:0;display:grid;gap:4px;font-size:.86rem}'
            '.pdl li{display:flex;flex-wrap:wrap;gap:6px;align-items:baseline}.pdl li span:last-child{color:#cbd5e1}'
            '.pdk{font-size:.7rem;font-weight:800;padding:1px 6px;border-radius:4px;background:#1e293b;color:#cbd5e1}'
            '.pdok{margin:0;font-size:.86rem;color:var(--add)}.pn.pend .pnh .pdn{margin-left:8px;vertical-align:middle}</style>')

PURP2 = [('boss', 'PvE兼用（対ボス・雑魚狩り）'), ('pvp', '表層PvP')]

def char_page(k):
    st = STATE[k]; C = st['C']; p = st['info']['profile']
    tabs = ''.join(f'<a class="ptab" data-tab="{pu}" href="#{k}-{pu}"><small>プリセット {i+1}</small>{l}</a>' for i, (pu, l) in enumerate(PURP2))
    tabs += f'<a class="ptab ed-t" data-tab="edit" href="#{k}-edit"><small>自由に試す</small>✎ 調整</a>'
    summ = re.sub(r'^\s*<p>戦闘力.*?</p>', '', G.char_summary(k), flags=re.S)
    board = G.board_section(k).replace('<h4>ディーヴァニオン（通常結晶）</h4>', '')
    if C.get('board_rule'):
        board = f'<p class="rnote">{E(C["board_rule"])}</p>' + board
        if st['pnow']: board = board.replace('</h5>', f'　火力指数 +{C["now_gain"]:.2f}%</h5>', 1)
    edit = ED.edit_section(k).replace('class="preset p-edit"', 'class="preset p-edit" data-tab="edit"')
    edit = re.sub(r'<header class="ph">.*?</header>', '', edit, flags=re.S)
    rp = sys.modules.get("research_patch")
    combo = synergy.panel(st, rp._opt(k)[2], rp.SEL[k], picks) if rp else ""
    return f'''<article class="char view" id="{k}" data-cls="{C["cls"]}">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><a href="#top">ビルド</a><i>›</i><span>{C["clsj"]}</span><i>›</i><b>{E(C["name"])}</b></nav>
<section class="pn ttl"><div class="pnb"><div class="tt">{emb(C["cls"], 60)}<div><h2>{E(C["name"])} <span class="sub2">{C["clsj"]}ビルド</span>{tags(C["cls"], [("PvE", "pv")])}</h2>
<p>プリセットは2つです：PvE兼用（対ボスと雑魚狩りを1つにまとめたもの）と表層PvP。素Lv・スティグマLv・ディーヴァニオン盤は共通です。　<a href="{C["url"]}" target="_blank" rel="noopener">公式プロフィール ↗</a></p></div></div></div></section>
{combo}
{__import__('growplan').panel(k, C['name'])}
{pending_char(k)}
{panel("キャラクター", D.char_head(k) + '<div class="sel"><span class="dot"></span><div><b>' + E(C["name"]) + '（ユスティエル）</b><small>戦闘力 ' + f'{p["combatPower"]:,}' + '・公式プロフィール 2026-11-28 20:31 時点の装備とスキルで計画</small></div></div>' + summ, "chp")}
{panel("ディーヴァニオン", '<p class="note">スキルのLvを上げる前に、盤面のマスを開いてください。マスにカーソルを合わせるかタップすると詳細が出ます。</p>' + board, "bdp", f"{k}-board")}
<nav class="ptabs" id="{k}-tabs">{tabs}</nav>
{"".join(preset(k, pu, l, i) for i, (pu, l) in enumerate(PURP2))}
{edit}
<p class="top"><a href="#top">↑ ビルド一覧へ</a></p>
</article>'''

def home():
    picks_ = '<button class="cp on" data-f="">すべて</button>' + ''.join(
        f'<button class="cp" data-f="{c}">{emb(c, 26)}{j}</button>' for c, j in [('TEMPLAR', 'テンプラー'), ('CHANTER', 'チャンター'), ('CLERIC', 'クレリック'), ('SORCERER', 'ソーサラー')])
    cards = ''
    for k, st in STATE.items():
        C = st['C']; p = st['info']['profile']
        cards += (f'<a class="bc" data-cls="{C["cls"]}" href="#{k}">{emb(C["cls"], 64)}<div><h3>{E(C["name"])}{tags(C["cls"])}</h3>'
                  f'<p>{C["clsj"]}・{E(C["role"])}。PvE兼用（対ボス・雑魚狩り）と表層PvP の2プリセットと盤面の計画。</p>'
                  f'<small>戦闘力 {p["combatPower"]:,}・結晶 スキル{C["declared"]["skill"]}／スティグマ{C["declared"]["stig"]}／通常{st["n0"]}</small></div></a>')
    common = ''.join(f'<a class="cl" href="#{a}">{b}</a>' for a, b in [('research', '再リサーチ（11/29）'), ('rules', '前提と計算ルール'), ('gust', '疾風乱舞の扱い'), ('compare', 'にめ × にめーや'), ('rank', '上位者の傾向'), ('src', '出典')])
    return f'''<section class="view home" id="top">
<nav class="crumb"><a href="#top">ホーム</a><i>›</i><b>ビルド</b></nav>
<section class="pn hint"><div class="pnb"><div><b>ユスティエル 5キャラのビルド</b><p>公式プロフィール（2026-11-28 20:31 日本時間）の現在値から、PvE兼用と表層PvPの2プリセット、ディーヴァニオンの計画を作りました。キャラを選ぶと詳細が開きます。</p></div><a class="btn" href="#rules">前提を読む</a></div></section>
<div class="cpk">{picks_}</div>
<div class="bcs">{cards}</div>
<section class="pn"><h3 class="pnh">共通の資料</h3><div class="pnb"><div class="cls_">{common}</div></div></section>
</section>'''

DARK = (':root{--bg:#0b1220;--card:#0f172a;--fg:#e5e7eb;--mut:#94a3b8;--line:#22304a;--hd:#0a1020;--acc:#f5a524;'
        '--tem:#f5a524;--cha:#f5a524;--cle:#f5a524;--sor:#f5a524;--add:#34d399;--rm:#f87171;--op:#1f2a40;--cl:#141c2e;--st:#d4a017;'
        '--n1:#94a3b8;--n2:#94a3b8;--n3:#94a3b8;--n4:#a78bfa;--n5:#fb923c;--sh:none;--amb:#f5a524;--blu:#3b82f6;--org:#e07b16}')

SITE_CSS = r'''
html{scroll-padding-top:104px}body{background:var(--bg);color:var(--fg);font-size:14.5px}main{max-width:1000px;padding:0 14px 40px}
a{color:#fbbf24}
/* 上部バー */
.topbar{position:sticky;top:0;z-index:30;background:#0a0f1c;border-bottom:1px solid var(--line);margin:0 -14px}
.topbar .in{max-width:1000px;margin:0 auto;display:flex;align-items:center;gap:12px;padding:10px 14px}
.brand{display:flex;align-items:center;gap:10px;color:#fff;font-weight:900;font-size:1.25rem;letter-spacing:.02em}
.brand small{font-size:.72rem;font-weight:700;color:var(--mut);letter-spacing:.08em}
.brand svg{width:30px;height:30px}
.gnav{display:flex;gap:4px;overflow-x:auto;white-space:nowrap;padding:0 8px 8px;max-width:1000px;margin:0 auto}
.gnav a{color:#e5e7eb;font-weight:700;font-size:.86rem;padding:6px 10px;border-radius:6px}
.gnav a:hover,.gnav a.on{background:#172238;text-decoration:none;color:#fff}.gnav a.on{box-shadow:inset 0 -2px 0 var(--amb)}
/* パンくず */
.crumb{display:flex;flex-wrap:wrap;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:16px 0 12px;font-size:.9rem}
.crumb a{color:#fff;text-decoration:underline}.crumb i{font-style:normal;color:var(--mut)}.crumb b{color:#fff}
/* パネル */
.pn{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:12px 0;overflow:hidden}
.pnh{margin:0;padding:12px 16px;background:var(--hd);border-bottom:1px solid var(--line);font-size:.98rem;color:#fff}
.pnb{padding:12px 16px}.pnb>p:first-child{margin-top:0}
.pn.hint .pnb{display:flex;gap:14px;align-items:center;justify-content:space-between}.pn.hint p{margin:.3em 0 0;color:#cbd5e1;font-size:.88rem}
.btn,.skbar button,.ed button{font:inherit;font-size:.84rem;font-weight:800;cursor:pointer;border:1px solid #334155;background:#1e293b;color:#e5e7eb;border-radius:6px;padding:7px 12px;white-space:nowrap}
.btn:hover,.skbar button:hover{background:#273449;text-decoration:none}
/* 職の絞り込み */
.cpk{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin:12px 0}
.cp{display:flex;align-items:center;gap:8px;font:inherit;font-weight:800;font-size:.86rem;color:#e5e7eb;cursor:pointer;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px;min-height:46px}
.cp.on{border-color:var(--amb);box-shadow:inset 0 0 0 1px var(--amb)}.cp:hover{background:#131d33}
/* ビルドカード */
.bcs{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px}
.bc{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;color:var(--fg)}
.bc:hover{border-color:#3b4a66;background:#111b31;text-decoration:none}.bc h3{margin:0;font-size:1.05rem;color:#fff;display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.bc p{margin:.35em 0;font-size:.86rem;color:#cbd5e1}.bc small{color:var(--mut);font-size:.76rem}
.cls_{display:flex;flex-wrap:wrap;gap:8px}.cls_ a{padding:7px 12px;border:1px solid var(--line);border-radius:6px;background:#0b1323;color:#e5e7eb;font-weight:700;font-size:.85rem}
/* タグ・紋章 */
.tg{display:inline-block;font-size:.72rem;font-weight:800;padding:1px 8px;border-radius:4px;background:#1e293b;color:#cbd5e1;margin-left:2px;vertical-align:middle}
.tg.dp{background:#4c1d2b;color:#fda4af}.tg.tk{background:#0c2f4a;color:#7dd3fc}.tg.hl{background:#0f3b2c;color:#6ee7b7}.tg.bf{background:#3b2a0b;color:#fcd34d}.tg.pv{background:#2e1a55;color:#c4b5fd}
svg.emb{flex:none}.emb .e1{fill:#1b2335;stroke:#c9b27a;stroke-width:2}.emb .e2{fill:#2a3450;stroke:#e6d3a3;stroke-width:1.5}.emb .e3{fill:none;stroke:#f1e4bd;stroke-width:3;stroke-linecap:round}
.bc[data-cls=CHANTER] .e2,.tt .emb .e2{fill:#2a3450}
/* 詳細ヘッダ */
.tt{display:flex;gap:14px;align-items:flex-start}.tt h2{margin:0;font-size:1.3rem;color:#fff;display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.tt .sub2{font-size:1rem;color:#e5e7eb}.tt p{margin:.4em 0 0;font-size:.88rem;color:#cbd5e1}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;background:none;border-radius:0;box-shadow:none}
.kpis div{background:#0b1323;border:1px solid var(--line);border-radius:6px;padding:8px 12px}.kpis b{color:#fff}
.sel{display:flex;gap:10px;align-items:center;border:1px solid #a16207;border-radius:6px;padding:10px 12px;margin:10px 0;background:#0b1323}
.sel .dot{width:14px;height:14px;border-radius:50%;border:4px solid #3b82f6;background:#fff;flex:none}.sel small{display:block;color:var(--mut)}
.details-wrap details,.chp details{background:#0b1323;border:1px solid var(--line);border-radius:6px;padding:8px 12px;margin:8px 0}
summary::marker{color:var(--amb)}
/* プリセットタブ */
.ptabs{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:16px 0 4px}
.ptab{display:block;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:8px 12px;color:#fff;font-weight:800;font-size:.9rem}
.ptab small{display:block;font-size:.72rem;font-weight:700;color:var(--mut)}.ptab:hover{background:#131d33;text-decoration:none}
.ptab.on{background:var(--org);border-color:var(--org)}.ptab.on small{color:#ffe8cc}
section.preset{background:none;border:0;box-shadow:none;margin:0;overflow:visible;border-radius:0}
.pn.intro p{margin:0;color:#cbd5e1}.bdp p.rnote,.pn.intro p.rnote{margin-top:8px;padding:8px 10px;border-left:3px solid var(--amb);background:#0b1323;border-radius:4px;font-size:.86rem}
/* スキルカード */
.hb{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 10px}.hbg{flex:1 1 250px;min-width:0}.hbg h6{margin:0 0 4px;font-size:.76rem;color:var(--mut)}.hbr{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}.hbc{position:relative;background:#0b1323;border:1px solid var(--line);border-radius:8px;padding:14px 2px 5px;text-align:center;min-width:0}.hbc.mc{border-color:#a16207}.hbc i{position:absolute;left:4px;top:1px;font:700 .62rem ui-monospace,monospace;color:var(--mut);font-style:normal}.hbc small{display:block;font-size:.64rem;line-height:1.2;color:#e5e7eb;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.hbc .ico.img{width:30px;height:30px;margin:0 auto;display:block}.hbm{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:6px;background:#a16207;color:#fff;font-weight:900;font-size:.8rem}.hbe{display:inline-block;height:30px;line-height:30px;color:var(--mut);font-size:.7rem}.skbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:6px}.pend{font-weight:800;color:#fbbf24;margin-right:auto}.pend.ok{color:var(--add)}
h4.sub{margin:16px 0 8px;font-size:.92rem;color:#fff}
.skl{display:grid;gap:8px}.skl.two{grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
.sk{border:1px solid #a16207;border-radius:6px;padding:10px 12px;background:#060b16}
.sk.done{border-color:var(--line)}.sk.dim{opacity:.6}
.skh{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.skh b{color:#fff;font-size:.95rem}
.ico{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:5px;background:linear-gradient(135deg,#7c2d12,#ea580c);color:#fff;font-weight:900;font-size:.9rem;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2)}
.ico.p{background:linear-gradient(135deg,#064e3b,#0d9488)}.ico.img{width:34px;height:34px;background-size:cover;background-color:#000;border-radius:4px;box-shadow:0 0 0 1px #334155}.ico.s{background:linear-gradient(135deg,#312e81,#6366f1)}
.lvr{margin-left:auto;font-size:.8rem;text-align:right}.lvr em{font-style:normal;font-weight:900;color:#fbbf24;font-size:.95rem;margin-left:6px}.lvr em.eq{color:#e5e7eb}
.sk.done .lvr em{color:var(--add)}
.ck{display:flex;align-items:center;gap:8px;cursor:pointer;font-size:.86rem;margin:6px 0 0}.ck input{width:16px;height:16px;accent-color:#f59e0b;flex:none}
.ck.main span{color:#cbd5e1}.ck input:checked+span{color:var(--add)}
ul.sps{list-style:none;margin:2px 0 0;padding:0 0 0 24px}ul.sps li{margin:2px 0}ul.sps .ck{margin:3px 0}
.sps .chip{background:transparent;border-color:#a16207;color:#fde68a}.ck input:checked+span .chip{border-color:var(--line);color:#cbd5e1}
.skl.sg2{grid-template-columns:repeat(auto-fill,minmax(360px,1fr));align-items:start}@media(max-width:640px){.skl.sg2{grid-template-columns:1fr}}
.sgc{background:#0b1323;border-radius:10px;padding:12px 14px}
.sgh{display:flex;gap:10px;align-items:center}.sgh .ico.img{width:38px;height:38px;border-radius:8px;flex:none}
.sgt{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;min-width:0}.sgt b{color:#fff;font-size:.98rem}
.lvp{display:inline-flex;align-items:center;gap:6px;font:700 .72rem ui-monospace,Consolas,monospace;padding:1px 9px;border-radius:999px;border:1px solid #166534;background:#052e1a;color:#86efac;white-space:nowrap}
.lvp.chg{border-color:#a16207;background:#2b1d05;color:#fcd34d}.lvp.zero{border-color:#334155;background:#0f172a;color:#94a3b8}.lvp small{font-weight:400;opacity:.8}
.sgd{margin:8px 0 6px;color:#aeb8c8;font-size:.84rem;line-height:1.6}
ul.sgsp{list-style:none;margin:0;padding:0;display:grid;gap:5px}
ul.sgsp li{display:flex;gap:8px;align-items:baseline;font-size:.84rem;font-weight:700;color:#e5e7eb}
ul.sgsp li i{flex:none;font:700 .7rem ui-monospace,Consolas,monospace;font-style:normal;min-width:28px;text-align:center;padding:1px 0;border-radius:5px;background:#0c2a4a;color:#7dd3fc;border:1px solid #1e4976}
ul.sgsp li.off{opacity:.38;font-weight:400}
.sgc .ck.main{margin-top:10px}
details.stgs{margin-top:6px;font-size:.8rem}details.stgs summary{color:var(--mut);font-weight:700}details.stgs div{margin:3px 0}
/* 表・その他（暗色） */
.tw{border-color:var(--line);border-radius:6px}thead th{background:#0a1020;color:#94a3b8}
tbody tr:nth-child(even) td,tbody tr:nth-child(even) th{background:#0c1426}table.act tbody th{background:var(--card)}
.chgbox{border-color:#a16207}.nochg{background:#0f3b2c}
kbd{background:#0b1323;border-color:#334155;color:#fff}ul.mac{counter-reset:m}ul.mac li{counter-increment:m;position:relative;padding-left:44px;background:#0b1323;border-left:0;border:1px solid var(--line)}
ul.mac li:before{content:counter(m);position:absolute;left:10px;top:9px;width:24px;height:24px;border-radius:50%;display:grid;place-items:center;background:var(--org);color:#fff;font-weight:900;font-size:.8rem}
.prio{border-color:var(--amb)}h5{color:#fff}.num{background:var(--org)}
/* 盤面（参考サイト風: 暗いマス・琥珀枠＝今開く・青枠＝今後） */
.boards{grid-template-columns:repeat(auto-fill,minmax(380px,1fr))}.boards figure{background:#060b16;border-color:var(--line);border-radius:6px}
figcaption{color:#fff}
svg.board{background:#060b16;border-radius:4px}svg.board .ax{fill:#475569}
svg.board rect{fill:#161d2b;stroke:#26324a;stroke-width:1}svg.board text{fill:#94a3b8}
svg.board .cl rect{fill:#121826;stroke:#1e293b}svg.board .cl text{opacity:.55}
svg.board .op rect{fill:#1d2638;stroke:var(--amb);stroke-width:1.8}
svg.board .ad rect{fill:#0d1a33;stroke:var(--blu);stroke-width:2}svg.board .ad text{fill:#93c5fd}
svg.board .rm rect{fill:#121826;stroke:var(--rm);stroke-width:1.8;stroke-dasharray:3 2}svg.board .rm text{fill:var(--rm)}
svg.board .st rect{fill:#3a3015;stroke:#e6d3a3;stroke-width:1.5}svg.board .st text{fill:#f1e4bd}
svg.board .sk rect{stroke-width:2.2}
svg.board .gN text{fill:#f1f5f9}svg.board .gR text{fill:#34d399}svg.board .gL text{fill:#60a5fa}svg.board .gU text{fill:#fb923c}svg.board .gN rect{stroke:#94a3b8}svg.board .gR rect{stroke:#15803d}svg.board .gL rect{stroke:#1d4ed8}svg.board .gU rect{stroke:#c2410c}svg.board .op rect,svg.board .op.gN rect,svg.board .op.gR rect,svg.board .op.gL rect,svg.board .op.gU rect{stroke:var(--amb)}svg.board .ad rect,.ed svg.board .ad2 rect{stroke:var(--blu)!important}.ed svg.board .ad2 rect{fill:#0d1a33}svg.board .rm rect{stroke:var(--rm)!important}.lg.gN{color:#f1f5f9}.lg.gR{color:#34d399}.lg.gL{color:#60a5fa}.lg.gU{color:#fb923c}.lgg{display:block;margin-top:4px;color:#cbd5e1}.legend .lgg .lg{margin:0 4px 0 6px}
.legend .lg{background:#161d2b;border-color:#26324a;color:#cbd5e1}.lg.op{background:#1d2638;border:2px solid var(--amb)}.lg.ad{background:#0d1a33;border:2px solid var(--blu);color:#93c5fd}
.lg.rm{background:#121826;border:2px dashed var(--rm);color:var(--rm)}.lg.st{background:#3a3015;color:#f1e4bd}.lg.cl{opacity:.6}
.ed svg.board .ad2 rect{fill:#0d2a1f;stroke:var(--add);stroke-width:2}.ed svg.board .ad2 text{fill:#6ee7b7}
.ed svg.board .rm2 rect{fill:#121826}.ed svg.board .sel rect{stroke:#fff;stroke-width:3}
.ed .grp{background:#0b1323;border-color:var(--line);border-radius:6px}.ed .info{background:#060b16}.ed ul.diff li{background:#060b16}
.ed .pm{background:#0b1323;border-color:#334155}.ed .btabs button.on{background:var(--org);border-color:var(--org)}
.p-edit .ed{padding:0}
p.top{justify-content:flex-start;padding:8px 0}
/* 画面切り替え（JSあり時） */
.js .view{display:none}.js .view.on{display:block}
.js .char .preset{display:none}.js .char .preset.on{display:block}
.js .bc.hide{display:none}
@media(max-width:640px){.ptabs{grid-template-columns:repeat(2,1fr)}.pn.hint .pnb{flex-direction:column;align-items:flex-start}
.bcs{grid-template-columns:1fr}.pnb{padding:10px 12px}.lvr{margin-left:0;width:100%;text-align:left}.lvr em{margin-left:0}
.boards{grid-template-columns:1fr}.tt .emb{width:44px;height:44px}.brand{font-size:1.05rem}}
'''

SITE_JS = r'''
(function(){
document.documentElement.classList.add('js');
const ST=(k,v)=>{try{if(v===undefined){const x=localStorage.getItem(k);return x?JSON.parse(x):null}localStorage.setItem(k,JSON.stringify(v));return true}catch(e){return false}};
const views=[...document.querySelectorAll('.view')],chars=[...document.querySelectorAll('article.char')];
const TABS=['boss','pvp','edit'];
function setTab(a,t){a.querySelectorAll('.preset').forEach(s=>s.classList.toggle('on',s.dataset.tab===t));a.querySelectorAll('.ptab').forEach(x=>x.classList.toggle('on',x.dataset.tab===t));ST('aion2guide:v1:'+a.id+':tab',t)}
function show(v){views.forEach(x=>x.classList.toggle('on',x===v));document.querySelectorAll('.gnav a').forEach(a=>a.classList.toggle('on',a.dataset.v===v.id))}
function route(){
  let h='top';
  try{h=decodeURIComponent(location.hash.slice(1))||'top'}catch{/* 不正なURLは一覧へ */}
  const a=chars.find(c=>h===c.id||h.startsWith(c.id+'-'));
  if(a){show(a);const t=h.slice(a.id.length+1);
    if(TABS.includes(t)){setTab(a,t);document.getElementById(a.id+'-tabs').scrollIntoView()}
    else{if(!a.querySelector('.preset.on')){const tab=ST('aion2guide:v1:'+a.id+':tab');setTab(a,TABS.includes(tab)?tab:'boss')}
      const el=t?document.getElementById(h):null;if(el)el.scrollIntoView();else window.scrollTo(0,0)}
    return}
  const el=document.getElementById(h),v=el&&el.closest('.view');
  if(v){show(v);if(el.tagName==='DETAILS')el.open=true;if(h==='top'||el===v)window.scrollTo(0,0);else el.scrollIntoView()}else{show(document.getElementById('top'));window.scrollTo(0,0)}
}
window.addEventListener('hashchange',route);
// 職の絞り込み
document.querySelectorAll('.cp').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.cp').forEach(x=>x.classList.toggle('on',x===b));
  document.querySelectorAll('.bc').forEach(c=>c.classList.toggle('hide',!!b.dataset.f&&c.dataset.cls!==b.dataset.f))}));
// プリセットごとの進捗チェック
document.querySelectorAll('.skills[data-key]').forEach(box=>{
  const key=box.dataset.key,ins=[...box.querySelectorAll('input[data-c]')],pend=box.querySelector('.pend'),saved=ST(key);let S=new Set(Array.isArray(saved)?saved:[]);
  function paint(){ins.forEach(i=>i.checked=S.has(i.dataset.c));box.querySelectorAll('.sk').forEach(c=>c.classList.toggle('done',[...c.querySelectorAll('input[data-c]')].every(i=>i.checked)));
    const n=ins.filter(i=>!i.checked).length;pend.textContent=n?`未適用：${n}件`:'✓ すべて適用済み';pend.classList.toggle('ok',!n)}
  const save=()=>{if(!ST(key,[...S]))pend.textContent+='（この環境では保存できません）'};
  box.addEventListener('change',e=>{const i=e.target.closest('input[data-c]');if(!i)return;i.checked?S.add(i.dataset.c):S.delete(i.dataset.c);paint();save()});
  box.addEventListener('click',e=>{const b=e.target.closest('button[data-x]');if(!b)return;if(b.dataset.x==='all')ins.forEach(i=>S.add(i.dataset.c));else S.clear();paint();save()});
  paint();
});
route();
})();
'''

def page():
    css = re.sub(r':root\{.*?\}\n@media\(prefers-color-scheme:dark\)\{:root\{.*?\}\}', lambda m: DARK, D.CSS, count=1, flags=re.S)
    chk(css.startswith('\n' + DARK) or DARK in css, '暗色テーマに差し替え')
    bx = lambda f: re.sub(r'^<section id="([^"]+)">\s*<h2>(.*?)</h2>', r'<section class="pn" id="\1"><h3 class="pnh">\2</h3><div class="pnb">', f, count=1, flags=re.S).replace('</section>', '</div></section>')
    commons = [G.rules_section(), G.gust_section(), G.compare_section(), G.ranking_section(), G.sources_section()]
    common = '<section class="view common" id="common"><nav class="crumb"><a href="#top">ホーム</a><i>›</i><b>共通の資料</b></nav>' + ''.join(bx(f) for f in commons) + '</section>'
    gnav = '<a href="#top" data-v="top">ビルド</a>' + ''.join(f'<a href="#{k}" data-v="{k}">{E(st["C"]["name"])}</a>' for k, st in STATE.items())
    gnav += ('<a href="#tuning" data-v="tuning">装備調律</a>'
             '<a href="#pets" data-v="pets">PvEvPペット理解度</a>'
             '<a href="#common" data-v="common">共通の資料</a>')
    top = (f'<header class="topbar"><div class="in"><a class="brand" href="#top" style="text-decoration:none"><svg class="emb" viewBox="0 0 64 64">{EMB["TEMPLAR"]}</svg>'
           f'<span>AION 2 <small>ユスティエル ビルドガイド</small></span></a></div><nav class="gnav">{gnav}</nav></header>')
    data = json.dumps(ED.build_data(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    winter = next((s['d0'] for s in STATE['nimeiya']['skills'] if s['name'] == '冬の束縛'), None)
    body = home() + ''.join(char_page(k) for k in STATE) + tuning.view(winter) + pet_guide.view(STATE) + common
    return f'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>AION2 ユスティエル 5キャラ ビルドガイド（2026-11-28）</title><style>{css}{ED.CSS}{SITE_CSS}{ICON_CSS}{NODE_CSS}{tuning.CSS}{pet_guide.CSS}{synergy.CSS}</style></head><body>{SYM_DEFS}<main>
{top}
{body}
</main><script type="application/json" id="aion-data">{data}</script><script>{ED.JS}</script><script>{SITE_JS}</script><script>{synergy.JS}</script><script>{tuning.JS}</script><script>{pet_guide.JS}</script></body></html>'''

def post(html_):
    html_ = D.post(html_)
    # 凡例: 白1・緑2・青3・橙4
    html_ = html_.replace('　N=ノーマル1・R=レア2・L=レジェンド3・U=ユニーク4結晶（太枠はスキル／ユニーク）</p>', GRADE_LG + '</p>')
    chk(html_.count('class="lgg"') >= 4, f'盤面の凡例に 白1・緑2・青3・橙4（{html_.count(chr(99)+"lass="+chr(34)+"lgg")}件）')
    html_ = html_.replace('ノーマル1・レア2・レジェンド3・ユニーク4', '白（ノーマル）1・緑（レア）2・青（レジェンド）3・橙（ユニーク）4')
    chk('レア2' not in html_ and 'レジェンド3' not in html_, '旧凡例の残りなし')
    L = lambda sym, c: f'<svg class="lgi {c}" viewBox="0 0 10 10" aria-hidden="true"><use href="#{sym}" width="10" height="10"/></svg>'
    for a, b in (('<span class="lg st">★</span>中央（開始）', '中央の紋章＝開始'), ('<span class="lg op">N</span>取得済み', L('nd-N', 'op') + '取得済み（琥珀枠）'),
                 ('<span class="lg ad">1</span>今回追加（数字＝取得順）', L('nd-Nd', 'ad') + '今後開ける（青枠・数字＝取得順）'),
                 ('<span class="lg rm">×</span>今回外す', L('nd-N', 'rm') + '今回外す（赤い点線・×）'), ('<span class="lg cl">N</span>未取得', L('nd-Nd', '') + '未取得')):
        chk(a in html_, f'凡例の置換: {b[-12:]}'); html_ = html_.replace(a, b)
    return html_

GLT = {'Common': 'N', 'Rare': 'R', 'Legend': 'L', 'Unique': 'U'}
def svg_board(k, b, S_base, added=(), removed=(), title=''):
    B = STATE[k]['B'][b]; cs = 22; pad = 18; W = pad + 15 * cs + 4
    addn = {q: i for i, bb, q in added if bb == b}; rem = {q for bb, q in removed if bb == b}
    out = [f'<svg viewBox="0 0 {W} {W}" class="board" role="img" aria-label="{E(title)}">']
    for i in range(15):
        out.append(f'<text x="{pad + i*cs + cs/2}" y="12" class="ax">{i+1}</text><text x="8" y="{pad + i*cs + cs/2 + 4}" class="ax">{i+1}</text>')
    for (r, c), n in B.items():
        x = pad + (c - 1) * cs; y = pad + (r - 1) * cs; g = GLT.get(n['grade'], '')
        if n['type'] == 'Start': cl, lab = 'st', '★'
        elif (r, c) in addn: cl, lab = 'ad', str(addn[(r, c)])
        elif (r, c) in rem: cl, lab = 'rm', '×'
        elif (r, c) in S_base: cl, lab = 'op', g
        else: cl, lab = 'cl', g
        sk = ' sk' if n['type'] == 'SkillLevel' or n['grade'] == 'Unique' else ''
        gc = f' g{g}' if g and cl != 'rm' else ''
        out.append(f'<g class="{cl}{sk}{gc}"><rect x="{x+1}" y="{y+1}" width="{cs-2}" height="{cs-2}" rx="3"/>'
                   f'<text x="{x+cs/2}" y="{y+cs/2+4}">{lab}</text><title>{r}行{c}列 {G.COST[n["grade"]]}結晶 {E(G.eff(n) or "開始")}</title></g>')
    out.append('</svg>')
    return ''.join(out)
G.svg_board = svg_board
GRADE_LG = ('<span class="lgg">マスの色＝必要な結晶：<span class="lg gN">N</span>白 1　<span class="lg gR">R</span>緑 2　<span class="lg gL">L</span>青 3　<span class="lg gU">U</span>橙 4'
            '（太枠はスキルLv／ユニーク）</span>')

# 調整タブの盤面にも等級色
ED.JS = ED.JS.replace('<span class="lg cl">N</span>未取得</p>', '<span class="lg cl">N</span>未取得' + GRADE_LG.replace("'", "\'") + '</p>')
ED.JS = ED.JS.replace('${n[2]}・${n[3]}結晶', "${({N:'白',R:'緑',L:'青',U:'橙'})[n[2]]}・${n[3]}結晶")
ED.JS = ED.JS.replace("if(n[4]===1)cl+=' sk';", "if(n[4]===1)cl+=' sk';if(n[2]&&!/rm2|st/.test(cl))cl+=' g'+n[2];")

# ---------- 盤面マスを画像に（参考サイトと同じ等級スプライト・中央は職の紋章） ----------
NDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'nodes')
_b64 = lambda f: base64.b64encode(open(os.path.join(NDIR, f), 'rb').read()).decode()
SYMS = {}
for _g, _n in (('N', 'common'), ('R', 'rare'), ('L', 'legend'), ('U', 'unique')):
    SYMS[f'nd-{_g}'] = (_b64(f's_{_n}.webp'), 64); SYMS[f'nd-{_g}d'] = (_b64(f's_{_n}_disabled.webp'), 64)
for _c in ('TEMPLAR', 'CHANTER', 'CLERIC', 'SORCERER'):
    _f = f's_{_c.lower()}.webp'   # 画像が無い職（ソーサラー）はチャンターの中央画像で代用
    SYMS[f'nd-{_c}'] = (_b64(_f if os.path.exists(os.path.join(NDIR, _f)) else 's_chanter.webp'), 96)
SYM_DEFS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
            + ''.join(f'<symbol id="{i}" viewBox="0 0 {s} {s}"><image href="data:image/webp;base64,{d}" width="{s}" height="{s}"/></symbol>' for i, (d, s) in SYMS.items())
            + '</defs></svg>')

def svg_board(k, b, S_base, added=(), removed=(), title=''):
    B = STATE[k]['B'][b]; cls = STATE[k]['C']['cls']
    r0 = min(r for r, c in B); r1 = max(r for r, c in B); c0 = min(c for r, c in B); c1 = max(c for r, c in B)
    cs = 32; pad = 16; Wd = pad + (c1 - c0 + 1) * cs + 2; Ht = pad + (r1 - r0 + 1) * cs + 2
    addn = {q: i for i, bb, q in added if bb == b}; rem = {q for bb, q in removed if bb == b}
    out = [f'<svg viewBox="0 0 {Wd} {Ht}" class="board" role="img" aria-label="{E(title)}">']
    out += [f'<text x="{pad + (c - c0) * cs + cs / 2}" y="11" class="ax">{c}</text>' for c in range(c0, c1 + 1)]
    out += [f'<text x="7" y="{pad + (r - r0) * cs + cs / 2 + 4}" class="ax">{r}</text>' for r in range(r0, r1 + 1)]
    for (r, c), n in B.items():
        x = pad + (c - c0) * cs; y = pad + (r - r0) * cs; g = GLT.get(n['grade'], '')
        if n['type'] == 'Start': cl, lab, sym = 'st', '', f'nd-{cls}'
        elif (r, c) in addn: cl, lab, sym = 'ad', str(addn[(r, c)]), f'nd-{g}d'
        elif (r, c) in rem: cl, lab, sym = 'rm', '×', f'nd-{g}'
        elif (r, c) in S_base: cl, lab, sym = 'op', '', f'nd-{g}'
        else: cl, lab, sym = 'cl', '', f'nd-{g}d'
        t = f'<text x="{x + cs / 2}" y="{y + cs / 2 + 5}">{lab}</text>' if lab else ''
        out.append(f'<g class="{cl}"><use href="#{sym}" x="{x + 1}" y="{y + 1}" width="{cs - 2}" height="{cs - 2}"/>'
                   f'<rect class="fr" x="{x + 1.5}" y="{y + 1.5}" width="{cs - 3}" height="{cs - 3}" rx="4"/>{t}'
                   f'<title>{r}行{c}列 {"中央（開始）" if cl == "st" else f"{G.COST[n["grade"]]}結晶 " + E(G.eff(n))}</title></g>')
    out.append('</svg>')
    return ''.join(out)
G.svg_board = svg_board

_lgi = lambda s: f'<svg class="lgi" viewBox="0 0 10 10" aria-hidden="true"><use href="#{s}" width="10" height="10"/></svg>'
_OLD_LG = GRADE_LG
GRADE_LG = (f'<span class="lgg">マスの種類＝必要な結晶：{_lgi("nd-N")}白 1　{_lgi("nd-R")}緑 2　{_lgi("nd-L")}青 3　{_lgi("nd-U")}橙 4'
            '　（明るいマス＝取得済み、暗いマス＝未取得）</span>')
ED.JS = ED.JS.replace(_OLD_LG, GRADE_LG)
_L = lambda sym, c: f'<svg class="lgi {c}" viewBox="0 0 10 10" aria-hidden="true"><use href="#{sym}" width="10" height="10"/></svg>'
_EL0 = '<span class="lg st">★</span>中央<span class="lg op">N</span>取得中<span class="lg ad">N</span>公式から追加<span class="lg rm">×</span>公式から外した<span class="lg cl">N</span>未取得'
chk(_EL0 in ED.JS, '調整タブの凡例を検出')
ED.JS = ED.JS.replace(_EL0, '中央の紋章＝開始' + _L('nd-N', 'op') + '取得中' + _L('nd-N', 'ad') + '公式から追加' + _L('nd-Nd', 'rm') + '公式から外した' + _L('nd-Nd', '') + '未取得')
_s0 = ED.JS.index('  function svg(b){'); _s1 = ED.JS.index('  function infoHTML(b){')
ED.JS = ED.JS[:_s0] + r'''  function svg(b){
    const cur=new Set(C.plans.cur[b]),O=S.open[b],N=BD[b],cs=32,pad=16;
    const r0=Math.min(...N.map(n=>n[0])),r1=Math.max(...N.map(n=>n[0])),c0=Math.min(...N.map(n=>n[1])),c1=Math.max(...N.map(n=>n[1]));
    let o=`<svg viewBox="0 0 ${pad+(c1-c0+1)*cs+2} ${pad+(r1-r0+1)*cs+2}" class="board">`;
    for(let c=c0;c<=c1;c++)o+=`<text x="${pad+(c-c0)*cs+cs/2}" y="11" class="ax">${c}</text>`;
    for(let r=r0;r<=r1;r++)o+=`<text x="7" y="${pad+(r-r0)*cs+cs/2+4}" class="ax">${r}</text>`;
    N.forEach((n,i)=>{const x=pad+(n[1]-c0)*cs,y=pad+(n[0]-r0)*cs;let cl,lab='',sym='nd-'+n[2];
      if(n[4]===2){cl='st';sym='nd-'+C.cls}else if(O.has(i)&&!cur.has(i))cl='ad2';else if(!O.has(i)&&cur.has(i)){cl='rm2';lab='×';sym+='d'}else if(O.has(i))cl='op';else{cl='cl';sym+='d'}
      if(S.sel.b===b&&S.sel.i===i)cl+=' sel';
      o+=`<g class="${cl}" data-i="${i}"><use href="#${sym}" x="${x+1}" y="${y+1}" width="${cs-2}" height="${cs-2}"/><rect class="fr" x="${x+1.5}" y="${y+1.5}" width="${cs-3}" height="${cs-3}" rx="4"/>${lab?`<text x="${x+cs/2}" y="${y+cs/2+5}">${lab}</text>`:''}<title>${n[0]}行${n[1]}列 ${n[4]===2?'中央（開始）':n[3]+'結晶 '+esc(n[5])}</title></g>`});
    return o+'</svg>';
  }
''' + ED.JS[_s1:]

NODE_CSS = r'''
svg.board rect.fr{fill:none!important;stroke:none!important;stroke-dasharray:none}
svg.board .op rect.fr{stroke:var(--amb)!important;stroke-width:2.2!important}
svg.board .ad rect.fr,.ed svg.board .ad2 rect.fr{stroke:var(--blu)!important;stroke-width:2.6!important}
svg.board .rm rect.fr,.ed svg.board .rm2 rect.fr{stroke:var(--rm)!important;stroke-width:2.2!important;stroke-dasharray:4 3}
.ed svg.board .sel rect.fr{stroke:#fff!important;stroke-width:3!important}
svg.board .cl use{opacity:1}svg.board .rm use,.ed svg.board .rm2 use{opacity:.5}
svg.board g text{font-size:14px;font-weight:900;paint-order:stroke;stroke:#000;stroke-width:3.5px;fill:#fff!important;text-anchor:middle}
svg.board .ad text{fill:#bfdbfe!important}svg.board .rm text,.ed svg.board .rm2 text{fill:#fca5a5!important}
svg.board text.ax{font-size:9px;fill:#475569!important;stroke:none}
svg.board g:hover use{filter:brightness(1.3)}
svg.lgi{width:20px;height:20px;vertical-align:-5px;margin:0 4px 0 8px;border-radius:4px}svg.lgi.op{outline:2px solid var(--amb)}svg.lgi.ad{outline:2px solid var(--blu)}svg.lgi.rm{outline:2px dashed var(--rm);opacity:.6}
.legend .lg.op{background:#1d2638;border:2px solid var(--amb)}
'''

if __name__ == '__main__':
    chk('function svg(b){\n    const cur=new Set(C.plans.cur[b]),O=S.open[b],N=BD[b]' in ED.JS and "sym='nd-'+C.cls" in ED.JS, '調整タブの盤面を画像マスに置換')
    chk(_OLD_LG not in ED.JS and 'lgg' in ED.JS, '調整タブの凡例を画像に置換')
    chk(len(SYMS) == 11, f'盤面画像 {len(SYMS)}種（等級4×取得/未取得＋職3）')
    chk("U:'橙'" in ED.JS and 'lgg' in ED.JS, '調整タブの等級表示・凡例')
    chk(all(G.COST[g] == c for g, c in (('Common', 1), ('Rare', 2), ('Legend', 3), ('Unique', 4))), '結晶数 白1・緑2・青3・橙4')
    out = post(page())
    ids = re.findall(r'\bid="([^"]+)"', out); hrefs = {h for h in re.findall(r'href="#([^"]+)"', out) if "${" not in h}
    chk(len(ids) == len(set(ids)), f'id重複なし（{len(ids)}件）')
    chk(hrefs <= set(ids), f'ページ内リンク {len(hrefs)}件（欠け {sorted(hrefs - set(ids))}）')
    chk(not re.search(r'<(script|link|img)\b[^>]*\b(src|href)=', out), '外部読み込みなし（オフライン可）')
    for k in STATE:
        for pu, _ in PURP:
            chk(f'data-key="aion2guide:v1:{k}:chk:{pu}"' in out, f'{k} {pu} スキルカード')
    chk(out.count('<article class="char view"') == len(STATE), f'キャラ詳細 {len(STATE)}件')
    nimg = out.count('class="ico img'); nlet = len(re.findall(r'<span class="ico( p| s)?">', out))
    chk(nlet == 0, f'スキルアイコン画像 {nimg}件・文字のまま {nlet}件')
    open(sys.argv[1], 'w', encoding='utf-8').write(out)
    open('checks.txt', 'w', encoding='utf-8').write('\n'.join(CHECKS))
    print('NG', sum(c.startswith('NG') for c in CHECKS), 'of', len(CHECKS), 'size', len(out))
    for c in CHECKS:
        if c.startswith('NG'): print(c)
