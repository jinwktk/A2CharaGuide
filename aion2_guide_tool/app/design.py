# -*- coding: utf-8 -*-
# 見た目の層: gen.py の生成ロジックはそのまま、部品とCSSを差し替える
import re, sys
sys.path.insert(0, '.')
import gen as G
from gen import STATE, E, NUM, PURP, PI, SPEC, P, picks, chk, CHECKS

CLS_COLOR = {'TEMPLAR': 'tem', 'CHANTER': 'cha', 'CLERIC': 'cle', 'SORCERER': 'sor', 'RANGER': 'ran', 'FIGHTER': 'fig'}
PICON = {'boss': '⚔', 'mob': '🌀', 'pvp': '🛡'}

def lvb(lv, text=None):
    t = 0 if lv < 8 else 1 if lv < 12 else 2 if lv < 16 else 3 if lv < 20 else 4
    return f'<span class="lv t{t}">{text if text is not None else lv}</span>'

def fmt_p(cls_specs, name, ps):
    if not ps: return '<span class="mut">—</span>'
    return ''.join(f'<span class="chip n{i}"><i>{NUM[i-1]}</i>{E(cls_specs[name][i-1])}</span>' for i in ps)
G.fmt_p = fmt_p

def actives_table(k, pur):
    st = STATE[k]; cls = st['C']['cls']; specs = SPEC[cls]; i = PI[pur]; rows = []
    for s in st['skills']:
        if s['cat'] != 'Active': continue
        pref = P[cls][s['name']][i]
        lv = 25 if pur == 'pvp' else s['d1']
        now = picks(pref, lv)
        nxt = next((t for t in (8, 12, 16, 20) if t > s['d1']), None)
        room = (10 - s['base1']) + (s['bmax'] - s['b1'])
        gneed = max(0, nxt - s['d1'] - room) if nxt else 0
        if pur == 'pvp': need = '<span class="mut">—</span>'
        elif nxt:
            need = (f'<b>Lv{nxt}</b>まで +{nxt - s["d1"]}<br><span class="mut">素Lv・盤面 {min(room, nxt - s["d1"])}／</span>'
                    + (f'<span class="gear">装備 +{gneed}</span>' if gneed else '<span class="mut">装備 0</span>'))
        else: need = '<span class="ok">Lv20到達</span>'
        unused = s['name'] in ('疾風乱舞', '閃光乱舞', '稲妻乱射') and pur != 'pvp' and s['d1'] < 12
        rows.append(f'<tr{" class=dim" if unused else ""}><th scope="row">{E(s["name"])}{"<small class=tag-off>今回は未使用</small>" if unused else ""}</th>'
                    f'<td class="c">{lvb(25, "Max") if pur=="pvp" else lvb(s["d1"])}</td>'
                    f'<td class="now">{fmt_p(specs, s["name"], now)}</td>'
                    f'<td class="sm"><span class="stg">Lv8</span>{fmt_p(specs, s["name"], picks(pref, 8))}<br><span class="stg">Lv12</span>{fmt_p(specs, s["name"], picks(pref, 12))}</td>'
                    f'<td class="sm">{fmt_p(specs, s["name"], picks(pref, 16))}</td><td class="sm">{fmt_p(specs, s["name"], picks(pref, 20))}</td>'
                    f'<td class="sm">{need}</td></tr>')
    return ('<div class="tw"><table class="act"><thead><tr><th>アクティブ</th><th>表示Lv</th><th>今選ぶ特化</th><th>Lv8／Lv12の段階</th><th>表示Lv16で選ぶ</th><th>表示Lv20で選ぶ3つ</th><th>次の段階まで</th></tr></thead><tbody>'
            + ''.join(rows) + '</tbody></table></div>')
G.actives_table = actives_table

def passives_table(k):
    st = STATE[k]
    rows = ''.join(f'<li><span>{E(s["name"])}</span>{lvb(s["d1"])}</li>' for s in st['skills'] if s['cat'] == 'Passive')
    return f'<p class="note">装着不要で常時有効（全プリセット共通）。数字は表示Lv。</p><ul class="pas">{rows}</ul>'
G.passives_table = passives_table

def sec(title, n, body):
    return f'<div class="blk"><h4><span class="num">{n}</span>{title}</h4>{body}</div>'

def preset(k, pur, label):
    C = STATE[k]['C']
    return f'''<section class="preset p-{pur}" id="{k}-{pur}">
<header class="ph"><span class="pic">{PICON[pur]}</span><div><small>{E(C["name"])}</small><h3>{label}</h3></div></header>
{sec("今から変えるところだけ", 1, G.change_table(k, pur))}
{sec("アクティブと特化", 2, G.actives_table(k, pur))}
{sec("パッシブ", 3, G.passives_table(k))}
{sec("スティグマ", 4, G.stig_table(k, pur))}
{sec("スキル配置とマクロ", 5, G.layout_table(k, pur))}
<p class="top"><a href="#{k}">↑ {E(C["name"])}の先頭</a><a href="#top">目次</a></p></section>'''
G.preset = preset

def char_head(k):
    st = STATE[k]; C = st['C']; p = st['info']['profile']
    il = next(s['value'] for s in st['info']['stat']['statList'] if s['type'] == 'ItemLevel')
    wep = next(x for x in st['eq']['equipment']['equipmentList'] if x['slotPosName'] == 'MainHand')
    return (f'<div class="kpis"><div><small>戦闘力</small><b>{p["combatPower"]:,}</b></div><div><small>アイテムLv</small><b>{il:,}</b></div>'
            f'<div><small>武器</small><b>+{wep["enchantLevel"]} {E(wep["name"])}</b></div>'
            f'<div><small>結晶（スキル/スティグマ/通常）</small><b>{C["declared"]["skill"]} / {C["declared"]["stig"]} / {st["n0"]}</b></div></div>')

def char_page(k):
    C = STATE[k]['C']
    tabs = ''.join(f'<a class="seg" href="#{k}-{p}"><span>{PICON[p]}</span>{l}</a>' for p, l in PURP) + f'<a class="seg" href="#{k}-board"><span>▦</span>盤面</a>'
    summ = G.char_summary(k)
    summ = re.sub(r'^\s*<p>戦闘力.*?</p>', '', summ, flags=re.S)
    return f'''<article class="char {CLS_COLOR[C["cls"]]}" id="{k}">
<header class="ch"><div><span class="badge">{C["clsj"]}</span><h2>{E(C["name"])}</h2><p>{E(C["role"])}　<a href="{C["url"]}" target="_blank" rel="noopener">公式プロフィール ↗</a></p></div></header>
{char_head(k)}
<nav class="segs">{tabs}</nav>
<div class="details-wrap">{summ}</div>
{"".join(preset(k, p, l) for p, l in PURP)}
<section class="preset p-board" id="{k}-board"><header class="ph"><span class="pic">▦</span><div><small>{E(C["name"])}</small><h3>ディーヴァニオン</h3></div></header>{G.board_section(k).replace("<h4>ディーヴァニオン（通常結晶）</h4>", "")}</section>
</article>'''
G.char_page = char_page

CSS = r'''
:root{--bg:#f4f6fa;--card:#fff;--fg:#1a2030;--mut:#667085;--line:#e3e7ee;--hd:#f7f9fc;--acc:#4f6bed;
--tem:#3b82f6;--cha:#f59e0b;--cle:#10b981;--sor:#a855f7;--ran:#0d9488;--add:#16a34a;--rm:#dc2626;--op:#cfe0ff;--cl:#eef1f5;--st:#f5b301;
--n1:#64748b;--n2:#64748b;--n3:#64748b;--n4:#7c3aed;--n5:#c2410c;--sh:0 1px 2px rgba(16,24,40,.06),0 4px 16px rgba(16,24,40,.06)}
@media(prefers-color-scheme:dark){:root{--bg:#0f1218;--card:#171b23;--fg:#e7eaf0;--mut:#98a2b3;--line:#2a303c;--hd:#1d222c;--op:#26406e;--cl:#20252e;
--n1:#94a3b8;--n2:#94a3b8;--n3:#94a3b8;--n4:#a78bfa;--n5:#fb923c;--sh:none}}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:64px}
body{margin:0;font:15px/1.65 system-ui,-apple-system,"Hiragino Sans","Yu Gothic UI",Meiryo,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:1180px;margin:0 auto;padding:0 14px 40px}a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
.mut{color:var(--mut)}.note{color:var(--mut);font-size:.84rem;margin:.5em 0}small{font-weight:normal}
/* ヒーロー */
.hero{margin:0 -14px;padding:28px 18px 22px;background:linear-gradient(135deg,#27306b,#4f6bed 55%,#7c3aed);color:#fff}
.hero h1{margin:0;font-size:1.6rem;letter-spacing:.02em}.hero p{margin:.3em 0 0;opacity:.85;font-size:.9rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:18px 0 0}
.card{background:var(--card);color:var(--fg);border-radius:14px;padding:14px 14px 12px;box-shadow:var(--sh);border-top:5px solid var(--c)}
.card.tem{--c:var(--tem)}.card.cha{--c:var(--cha)}.card.cle{--c:var(--cle)}.card.sor{--c:var(--sor)}.card.ran{--c:var(--ran)}
.card h3{margin:0;font-size:1.15rem}.card .cls{color:var(--c);font-weight:700;font-size:.8rem}.card .cp{color:var(--mut);font-size:.82rem}
.card .go{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.card .go a{flex:1 1 auto;text-align:center;padding:6px 8px;border-radius:8px;background:var(--hd);border:1px solid var(--line);font-size:.82rem;color:var(--fg)}
.card .go a:hover{border-color:var(--c);text-decoration:none}
/* 目次 */
nav.toc{position:sticky;top:0;z-index:20;margin:0 -14px;padding:8px 14px;background:color-mix(in srgb,var(--bg) 85%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);display:flex;gap:6px;overflow-x:auto;white-space:nowrap}
nav.toc a{padding:5px 12px;border-radius:999px;background:var(--card);border:1px solid var(--line);font-size:.82rem;color:var(--fg)}
nav.toc a i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:var(--c,var(--acc))}
nav.toc a.tem{--c:var(--tem)}nav.toc a.cha{--c:var(--cha)}nav.toc a.cle{--c:var(--cle)}nav.toc a.sor{--c:var(--sor)}nav.toc a.ran{--c:var(--ran)}
/* 汎用セクション */
section.box{background:var(--card);border-radius:14px;padding:6px 18px 14px;margin:18px 0;box-shadow:var(--sh)}
section.box>h2{font-size:1.2rem;margin:.8em 0 .5em;padding-left:10px;border-left:5px solid var(--acc)}
/* キャラ */
article.char{--c:var(--acc);margin-top:30px}article.char.tem{--c:var(--tem)}article.char.cha{--c:var(--cha)}article.char.cle{--c:var(--cle)}article.char.sor{--c:var(--sor)}article.char.ran{--c:var(--ran)}
header.ch{border-radius:16px 16px 0 0;padding:18px 18px 14px;background:linear-gradient(120deg,var(--c),color-mix(in srgb,var(--c) 55%,#1a2030));color:#fff}
header.ch h2{margin:.1em 0 0;font-size:1.7rem;border:0}header.ch p{margin:.2em 0 0;opacity:.95}header.ch a{color:#fff;text-decoration:underline}
.badge{display:inline-block;background:rgba(255,255,255,.22);border:1px solid rgba(255,255,255,.4);border-radius:999px;padding:1px 10px;font-size:.78rem;font-weight:700}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:var(--line);border-radius:0 0 16px 16px;overflow:hidden;box-shadow:var(--sh)}
.kpis div{background:var(--card);padding:10px 14px}.kpis small{display:block;color:var(--mut);font-size:.74rem}.kpis b{font-size:1.02rem}
.segs{display:flex;gap:8px;margin:14px 0;flex-wrap:wrap}.seg{flex:1 1 120px;text-align:center;padding:10px;border-radius:12px;background:var(--card);border:1px solid var(--line);color:var(--fg);font-weight:700;box-shadow:var(--sh)}
.seg span{margin-right:6px}.seg:hover{border-color:var(--c);text-decoration:none}
.details-wrap details{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 14px;margin:8px 0}
summary{cursor:pointer;font-weight:700;color:var(--fg)}summary::marker{color:var(--c)}
/* プリセット */
section.preset{background:var(--card);border-radius:16px;margin:18px 0;box-shadow:var(--sh);overflow:hidden;border:1px solid var(--line)}
header.ph{display:flex;align-items:center;gap:12px;padding:12px 16px;background:color-mix(in srgb,var(--c) 12%,var(--card));border-bottom:1px solid var(--line)}
header.ph .pic{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:var(--c);color:#fff;font-size:1.2rem}
header.ph small{color:var(--mut);font-size:.78rem}header.ph h3{margin:0;font-size:1.15rem}
.blk{padding:4px 16px 12px}.blk h4{display:flex;align-items:center;gap:8px;font-size:1rem;margin:14px 0 8px}
.num{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:var(--c);color:#fff;font-size:.75rem}
h5{font-size:.92rem;margin:14px 0 6px}
p.top{display:flex;justify-content:flex-end;gap:14px;font-size:.82rem;padding:0 16px 12px;margin:0}
/* 表 */
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid var(--line);border-radius:12px}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:.86rem;min-width:560px}
th,td{padding:7px 9px;vertical-align:top;text-align:left;border-bottom:1px solid var(--line)}
thead th{background:var(--hd);font-size:.78rem;color:var(--mut);font-weight:700;white-space:nowrap}
tbody tr:nth-child(even) td,tbody tr:nth-child(even) th{background:color-mix(in srgb,var(--hd) 60%,transparent)}
tbody tr:last-child td,tbody tr:last-child th{border-bottom:0}tfoot td{font-weight:700;background:var(--hd);border-top:1px solid var(--line);border-bottom:0}
td.sm{font-size:.8rem}td.nw,kbd{white-space:nowrap}td.c{text-align:center}tbody th{font-weight:700;white-space:nowrap}
table.act{min-width:1100px}table.act td.sm,table.act td.now{min-width:150px}table.act tbody th{position:sticky;left:0;background:var(--card);z-index:1}
table.act td.now{background:color-mix(in srgb,var(--c) 8%,transparent)!important}
tr.dim th,tr.dim td{opacity:.55}tr.chg td{background:color-mix(in srgb,var(--c) 10%,transparent)!important}
.tag-off{display:block;color:var(--mut);font-size:.72rem}
.chip{white-space:nowrap;display:inline-flex;align-items:center;gap:4px;margin:2px 4px 2px 0;padding:1px 8px 1px 2px;border-radius:999px;border:1px solid var(--line);background:var(--card);font-size:.78rem;line-height:1.5}
.chip i{font-style:normal;display:inline-grid;place-items:center;min-width:20px;height:20px;border-radius:50%;color:#fff;font-size:.72rem;font-weight:700;background:var(--n1)}
.chip.n4 i{background:var(--n4)}.chip.n5 i{background:var(--n5)}.chip.n4{border-color:color-mix(in srgb,var(--n4) 40%,var(--line))}.chip.n5{border-color:color-mix(in srgb,var(--n5) 40%,var(--line))}
.stg{display:inline-block;font-size:.68rem;color:var(--mut);border:1px solid var(--line);border-radius:4px;padding:0 4px;margin-right:4px}
.lv{display:inline-grid;place-items:center;min-width:30px;height:24px;padding:0 6px;border-radius:7px;font-weight:800;font-size:.82rem;color:#fff}
.lv.t0{background:#98a2b3}.lv.t1{background:#0ea5e9}.lv.t2{background:#6366f1}.lv.t3{background:#7c3aed}.lv.t4{background:#c2410c}
.gear{color:var(--n5);font-weight:700}.ok{color:var(--add);font-weight:700}
ul.pas{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:6px;list-style:none;padding:0;margin:0}
ul.pas li{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 10px;border:1px solid var(--line);border-radius:10px;background:var(--hd);font-size:.85rem}
/* 変更表 */
.chgbox{border:2px solid var(--c);border-radius:12px}.chgbox p{margin:10px 14px}
.typ{display:inline-block;padding:1px 8px;border-radius:6px;font-size:.74rem;font-weight:800;color:#fff;white-space:nowrap}
.typ.y1{background:#0ea5e9}.typ.y2{background:#7c3aed}.typ.y3{background:#db2777}.typ.y4{background:#0d9488}.typ.y5{background:#64748b}
.ret{color:var(--add);font-weight:800}.use{color:var(--rm);font-weight:800}
.nochg{display:inline-block;margin:10px 14px;padding:4px 12px;border-radius:999px;background:color-mix(in srgb,var(--add) 15%,transparent);color:var(--add);font-weight:800}
/* 配置 */
kbd{display:inline-block;min-width:28px;text-align:center;border:1px solid var(--line);border-bottom-width:3px;border-radius:6px;padding:1px 6px;background:var(--hd);font:700 .8rem ui-monospace,Consolas,monospace}
.col{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:5px;color:#fff;font-weight:800;font-size:.72rem;margin-right:6px}
.cA{background:#ef4444}.cB{background:#f59e0b}.cC{background:#6366f1}.cD{background:#10b981}
.prio{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;border:2px solid var(--c);font-weight:800;font-size:.75rem}
ul.mac{list-style:none;padding:0;margin:0;display:grid;gap:8px}ul.mac li{padding:10px 12px;border-radius:10px;background:var(--hd);border-left:4px solid var(--c);font-size:.86rem}
/* 盤面 */
.boards{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:12px;margin:10px 0}
.boards figure{margin:0;background:var(--hd);border:1px solid var(--line);border-radius:12px;padding:8px}figcaption{font-weight:800;font-size:.86rem;margin-bottom:4px}
svg.board{width:100%;height:auto}svg.board text{font-size:10px;text-anchor:middle;fill:var(--fg);font-weight:700}svg.board .ax{fill:var(--mut);font-size:8px;font-weight:400}
svg.board rect{stroke:var(--line);fill:var(--cl)}svg.board .cl text{fill:var(--mut);font-weight:400}svg.board .op rect{fill:var(--op)}
svg.board .ad rect{fill:var(--add)}svg.board .ad text,svg.board .rm text{fill:#fff}svg.board .rm rect{fill:var(--rm)}svg.board .st rect{fill:var(--st)}
svg.board .sk rect{stroke:var(--fg);stroke-width:1.4}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;font-size:.8rem;color:var(--mut)}
.legend .lg{display:inline-grid;place-items:center;min-width:22px;height:20px;border-radius:5px;border:1px solid var(--line);margin-right:-8px;font-weight:700;color:var(--fg)}
.lg.st{background:var(--st)}.lg.op{background:var(--op)}.lg.ad{background:var(--add);color:#fff}.lg.rm{background:var(--rm);color:#fff}.lg.cl{background:var(--cl)}
tr.adr td:first-child{color:var(--add);font-weight:800}tr.rmr td:first-child{color:var(--rm);font-weight:800}
section.box ul{padding-left:1.2em}section.box li{margin:.3em 0}
@media(max-width:640px){.chgbox table{min-width:0}.chgbox thead{display:none}.chgbox tbody tr{display:grid;grid-template-columns:auto 1fr;gap:4px 8px;padding:9px 12px;border-bottom:1px solid var(--line)}
.chgbox tbody td{border:0;padding:0;background:none!important}.chgbox tbody td:nth-child(3),.chgbox tbody td:nth-child(6){grid-column:1/-1}.chgbox tbody td:nth-child(2){font-weight:800}
.chgbox tbody td:nth-child(6){color:var(--mut);font-size:.8rem}body{font-size:14px}.hero h1{font-size:1.3rem}header.ch h2{font-size:1.4rem}table{font-size:.8rem}.blk{padding:2px 10px 10px}.seg{flex:1 1 40%}}
'''

def page():
    toc = ''.join(f'<a class="{CLS_COLOR[STATE[k]["C"]["cls"]]}" href="#{k}"><i></i>{E(STATE[k]["C"]["name"])}</a>' for k in STATE)
    toc += ''.join(f'<a href="#{a}">{b}</a>' for a, b in [('gust', '疾風乱舞'), ('compare', 'にめ×にめーや'), ('rank', '上位者'), ('rules', '前提'), ('src', '出典')])
    cards = ''
    for k, st in STATE.items():
        C = st['C']
        go = ''.join(f'<a href="#{k}-{p}">{PICON[p]} {l}</a>' for p, l in PURP) + f'<a href="#{k}-board">▦ 盤面</a>'
        cards += (f'<div class="card {CLS_COLOR[C["cls"]]}"><span class="cls">{C["clsj"]}</span><h3><a href="#{k}" style="color:inherit">{E(C["name"])}</a></h3>'
                  f'<div class="cp">{E(C["role"])}・戦闘力 {st["info"]["profile"]["combatPower"]:,}</div><div class="go">{go}</div></div>')
    body = ''.join(G.char_page(k) for k in STATE)
    bx = lambda f: re.sub(r'^<section id="([^"]+)">', r'<section class="box" id="\1">', f)
    rules = bx(G.rules_section())
    boxes = ''.join(bx(f) for f in (G.gust_section(), G.compare_section(), G.ranking_section(), G.sources_section()))
    return f'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AION2 ユスティエル {len(STATE)}キャラ ビルドガイド（2026-11-28）</title><style>{CSS}</style></head><body><main>
<header class="hero" id="top"><h1>AION2 ユスティエル {len(STATE)}キャラ ビルドガイド</h1>
<p>日本版（Global・AS）・PvE中心｜公式プロフィール確認 2026-11-28 20:31（日本時間）｜キャラ → 用途で開いてください</p>
<div class="cards">{cards}</div></header>
<nav class="toc">{toc}</nav>
{rules}
{body}
{boxes}
</main></body></html>'''

def post(html_):
    # 変更表の種類タグ・結晶の増減
    tmap = {'素Lv': 'y1', 'スティグマ': 'y2', '盤面': 'y3', '通常盤': 'y4', '装着': 'y5'}
    html_ = re.sub(r'<tr><td>(素Lv|スティグマ|盤面|通常盤|装着)</td>', lambda m: f'<tr><td><span class="typ {tmap[m.group(1)]}">{m.group(1)}</span></td>', html_)
    html_ = re.sub(r'<td>戻る (\d+)</td>', r'<td class="ret">+\1 戻る</td>', html_)
    html_ = re.sub(r'<td>使う (\d+)</td>', r'<td class="use">−\1 使う</td>', html_)
    html_ = html_.replace('<div class="chgbox"><p><b>変更なし</b></p></div>', '<div class="chgbox"><span class="nochg">✓ 変更なし</span></div>')
    # スティグマ特化をチップに
    html_ = re.sub(r'<b>([①②③④⑤])</b>([^<]+?)(?= <b>[①②③④⑤]|</td>)',
                   lambda m: f'<span class="chip n{NUM.index(m.group(1))+1}"><i>{m.group(1)}</i>{m.group(2).strip()}</span>', html_)
    # 配置表の縦列タグと優先
    html_ = re.sub(r'<td>([ABCD]) ([^<]{1,10})</td><td>(\d+)</td>', r'<td class="nw"><span class="col c\1">\1</span>\2</td><td class="c"><span class="prio">\3</span></td>', html_)
    return html_

if __name__ == '__main__':
    out = post(page())
    ids = re.findall(r'id="([^"]+)"', out); hrefs = set(re.findall(r'href="#([^"]+)"', out))
    chk(len(ids) == len(set(ids)), f'id重複なし（{len(ids)}件）')
    chk(hrefs <= set(ids), f'デザイン版ページ内リンク {len(hrefs)}件（欠け {sorted(hrefs - set(ids))}）')
    chk(not re.search(r'<(script|link|img)\b', out), '外部読み込みなし（オフライン可）')
    open(sys.argv[1], 'w', encoding='utf-8').write(out)
    open('checks.txt', 'w', encoding='utf-8').write('\n'.join(CHECKS))
    print('NG', sum(c.startswith('NG') for c in CHECKS), 'of', len(CHECKS), 'size', len(out))
