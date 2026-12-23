# -*- coding: utf-8 -*-
import json, re, sys, collections, html
import bd
import boardstudy
import boardview
sys.path.insert(0, '.')
from bd import *
from gdata import *
from builds import *
import plans as PL
import stigsel as SS

E = html.escape
NUM = '①②③④⑤'
PURP = [('boss', '対ボス（PT）'), ('mob', '雑魚狩り（ソロ）'), ('pvp', '表層PvP')]
PI = {'boss': 0, 'mob': 1, 'pvp': 2}
CHECKS = []

def chk(cond, msg):
    CHECKS.append(('OK' if cond else 'NG') + ' ' + msg)
    if not cond: print('CHECK FAILED:', msg)

# ---------- 読み込み ----------
def gear_bonus(k):
    import os
    c = collections.Counter()
    for f in os.listdir('items'):
        if f.startswith(k + '_'):
            for x in json.load(open('items/' + f, encoding='utf-8')).get('subSkills') or []: c[x['name']] += x['level']
    return dict(c)

def board_bonus(k, S, B):
    c = collections.Counter()
    for b in range(1, 5):
        for p in S[b]:
            n = B[b][p]
            if n['type'] == 'SkillLevel':
                for e in n['effectList']:
                    m = re.match(r'(.+) \+(\d+)$', e['desc']); c[m.group(1)] += int(m.group(2))
    return c

def board_max(B):
    c = collections.Counter()
    for b in range(1, 5):
        for n in B[b].values():
            if n['type'] == 'SkillLevel':
                for e in n['effectList']:
                    m = re.match(r'(.+) \+(\d+)$', e['desc']); c[m.group(1)] += int(m.group(2))
    return c

def spent(S, B, boards):
    return sum(COST[B[b][p]['grade']] for b in boards for p in S[b] if B[b][p]['type'] != 'Start')

def picks(pref, lv):
    if lv < 8: return []
    slots = 1 if lv < 12 else 2 if lv < 20 else 3
    avail = {1, 2, 3} | ({4} if lv >= 12 else set()) | ({5} if lv >= 16 else set())
    return [x for x in pref if x in avail][:slots]

def stig_picks(pref, lv):
    avail = {i for i, t in zip(range(1, 6), (5, 10, 15, 20, 25)) if lv >= t}
    return [x for x in pref if x in avail]

def fmt_p(cls_specs, name, ps):
    if not ps: return '<span class="mut">なし（Lv8未満）</span>'
    return ' '.join(f'<b>{NUM[i-1]}</b>{E(cls_specs[name][i-1])}' for i in ps)

# ---------- キャラ状態 ----------
STATE = {}
PL.build_all()
for C in CHARS:
    k = C['k']
    eq = json.load(open(f'{k}_equip.json', encoding='utf-8'))
    for s in eq['skill']['skillList']:
        if s['category'] == 'Dp' and SS.stigma_name(s) != s['name']:
            s['name'] = SS.stigma_name(s)
            s['icon'] = s['icon'].replace('ICON_CH_SKILL_016.png', 'ICON_CH_SKILL_026.png')
    info = json.load(open(f'{k}_info.json', encoding='utf-8'))
    B = PL.mkstate(k)
    S0 = {b: opened(B[b]) for b in B}
    pnow = PL.PLANS.get(C['board_now']) if C['board_now'] else None
    S1 = pnow['S'] if pnow else S0
    gb = gear_bonus(k)
    bb0 = board_bonus(k, S0, B); bb1 = board_bonus(k, S1, B); bmax = board_max(B)
    skills = []
    for s in eq['skill']['skillList']:
        # 情報室は習得レベル前の技にもLv1を返す。現在の内訳・チェック・育成の対象から除く。
        if s['category'] == 'Dp' or s['name'] in C.get('locked', {}):
            continue
        n = s['name']; d0 = s['skillLevel']; g = gb.get(n, 0); b0 = bb0.get(n, 0)
        base0 = d0 - b0 - g
        base1 = C['base_change'].get(n, (base0, base0))[1]
        if n in C['base_change']: chk(C['base_change'][n][0] == base0, f'{k} {n} 素Lv現在値 {base0}')
        d1 = base1 + bb1.get(n, 0) + g
        skills.append(dict(name=n, cat=s['category'], d0=d0, g=g, b0=b0, b1=bb1.get(n, 0), base0=base0, base1=base1,
                           d1=d1, bmax=bmax.get(n, 0)))
    sk0 = sum(SKILL_COST[x['base0']] for x in skills); sk1 = sum(SKILL_COST[x['base1']] for x in skills)
    chk(sk0 == C['declared']['skill'], f"{k} スキル結晶 現在使用{sk0} = 申告{C['declared']['skill']}")
    chk(sk1 <= C['declared']['skill'], f"{k} スキル結晶 推奨後{sk1} ≤ {C['declared']['skill']}")
    stig_cur = {s['name']: s['skillLevel'] for s in eq['skill']['skillList'] if s['category'] == 'Dp'}
    for nme, lv in C['stig_now'].items(): chk(stig_cur.get(nme) == lv, f'{k} スティグマ現在 {nme} Lv{lv}')
    st0 = sum(STIG_COST[v] for v in C['stig_now'].values()); st1 = sum(STIG_COST[v] for v in C['stig_plan'].values())
    chk(st1 <= max(st0, C['declared']['stig']), f"{k} スティグマ 推奨{st1} ≤ 所持{max(st0, C['declared']['stig'])}")
    n0 = spent(S0, B, (1, 2, 3, 4))
    n1 = spent(S1, B, (1, 2, 3, 4))
    ar0 = spent(S0, B, (5,))
    a0 = spent(S0, B, (6,))
    m0 = spent(S0, B, (7,))
    chk(n0 == C['declared']['normal'], f"{k} 通常結晶 現在{n0} = 申告{C['declared']['normal']}")
    chk(n1 == n0, f'{k} 通常結晶 現予算案{n1} = 現在{n0}')
    chk(a0 == C['declared']['asfel'], f'{k} アスフェル {a0} = {C["declared"]["asfel"]}')
    chk(ar0 == C['declared']['ariel'], f'{k} アリエル {ar0} = {C["declared"]["ariel"]}')
    chk(m0 == C['declared']['marchutan'], f'{k} マルクタン {m0} = {C["declared"]["marchutan"]}')
    for b in B: chk(connected(B[b], S1[b]), f'{k} 盤{b} 現予算案の接続')
    fut = PL.future(k, pnow, C['board_future'])
    for b in B: chk(connected(B[b], fut['S'][b]), f'{k} 盤{b} 将来案の接続')
    STATE[k] = dict(C=C, eq=eq, info=info, B=B, S0=S0, S1=S1, pnow=pnow, fut=fut, skills=skills,
                    sk0=sk0, sk1=sk1, st0=st0, st1=st1, n0=n0, n1=n1, stig_cur=stig_cur,
                    ariel=ar0, marchutan=m0)

# 経路検算: 追加マスは追加順に、既存または前の追加マスと隣接していること
def verify_order(k, plan, S_before):
    B = STATE[k]['B']; S = {b: set(s) for b, s in S_before.items()}
    if plan.get('steps'):
        balance = 0
        for i, (b, pos, delta, left) in enumerate(plan['steps'], 1):
            cost = bd.COST[B[b][pos]['grade']]
            if delta > 0:
                ok = pos in S[b] and delta == cost
                S[b].discard(pos)
            else:
                ok = pos not in S[b] and -delta == cost and any(q in S[b] for q in bd.nb(pos, B[b]))
                S[b].add(pos)
            balance += delta
            chk(ok and balance == left >= 0 and bd.connected(B[b], S[b]),
                f'{k} 付け替え{i} 盤{b} r{pos[0]}c{pos[1]} 接続と残り{left}点')
        chk(balance == 0 and S == plan['S'], f'{k} 付け替え後の収支と全盤一致')
        return
    for i, b, q in plan['added']:
        ok = any(nb_ in S[b] for nb_ in nb(q, B[b])); chk(ok, f'{k} 追加{i} 盤{b} r{q[0]}c{q[1]} 隣接'); S[b].add(q)
    for b, p in plan['removed']:
        S[b].discard(p); chk(connected(B[b], S[b]), f'{k} 盤{b} r{p[0]}c{p[1]}を外した後の接続')
for k, st in STATE.items():
    if st['pnow']: verify_order(k, st['pnow'], st['S0'])
    verify_order(k, st['fut'], st['S1'])

# ---------- 描画部品 ----------
GL = {'Common': 'N', 'Rare': 'R', 'Legend': 'L', 'Unique': 'U'}
def svg_board(k, b, S_base, added=(), removed=(), title=''):
    B = STATE[k]['B'][b]; cs = 22; pad = 18; W = pad + 15 * cs + 4
    addn = {q: i for i, bb, q in added if bb == b}
    rem = {q for bb, q in removed if bb == b}
    out = [f'<svg viewBox="0 0 {W} {W}" class="board" role="img" aria-label="{E(title)}">']
    for i in range(15):
        out.append(f'<text x="{pad + i*cs + cs/2}" y="12" class="ax">{i+1}</text>')
        out.append(f'<text x="8" y="{pad + i*cs + cs/2 + 4}" class="ax">{i+1}</text>')
    for (r, c), n in B.items():
        x = pad + (c - 1) * cs; y = pad + (r - 1) * cs
        if n['type'] == 'Start': cl = 'st'; lab = '★'
        elif (r, c) in addn: cl = 'ad'; lab = str(addn[(r, c)])
        elif (r, c) in rem: cl = 'rm'; lab = '×'
        elif (r, c) in S_base: cl = 'op'; lab = GL[n['grade']]
        else: cl = 'cl'; lab = GL[n['grade']]
        sk = ' sk' if n['type'] == 'SkillLevel' or n['grade'] == 'Unique' else ''
        out.append(f'<g class="{cl}{sk}"><rect x="{x+1}" y="{y+1}" width="{cs-2}" height="{cs-2}" rx="3"/>'
                   f'<text x="{x+cs/2}" y="{y+cs/2+4}">{lab}</text><title>{r}行{c}列 {E(eff(n) or "開始")}</title></g>')
    out.append('</svg>')
    return ''.join(out)

LEGEND = ('<p class="legend"><span class="lg st">★</span>中央（開始）<span class="lg op">N</span>取得済み'
          '<span class="lg ad">1</span>今回追加（数字＝取得順）<span class="lg rm">×</span>今回外す'
          '<span class="lg cl">N</span>未取得　N=ノーマル1・R=レア2・L=レジェンド3・U=ユニーク4結晶（太枠はスキル／ユニーク）</p>')

def plan_table(k, plan, S_before):
    B = STATE[k]['B']; rows = []
    for b, q in plan['removed']:
        n = B[b][q]; rows.append(f'<tr class="rmr"><td>外す</td><td>{BN[b]}</td><td>{q[0]}行</td><td>{q[1]}列</td><td>–</td><td>{E(eff(n))}</td><td>−{COST[n["grade"]]}</td></tr>')
    for i, b, q in plan['added']:
        n = B[b][q]; rows.append(f'<tr class="adr"><td>開ける</td><td>{BN[b]}</td><td>{q[0]}行</td><td>{q[1]}列</td><td>{i}</td><td>{E(eff(n))}</td><td>+{COST[n["grade"]]}</td></tr>')
    tot = plan['addcost'] - plan['rmcost']
    return ('<div class="tw board-plan"><table><thead><tr><th>操作</th><th>盤</th><th>上から</th><th>左から</th><th>順</th><th>効果</th><th>結晶</th></tr></thead><tbody>'
            + ''.join(rows) + f'</tbody><tfoot><tr><td colspan="6">番号順に開けるときの必要点（開ける{plan["addcost"]} − 戻る{plan["rmcost"]}）</td><td>{tot:+d}</td></tr></tfoot></table></div>')

def boards_html(k, plan, S_before, label):
    bs = sorted({b for _, b, _ in plan['added']} | {b for b, _ in plan['removed']})
    figs = ''.join(f'<figure><figcaption>{BN[b]}（{label}）</figcaption>{svg_board(k, b, S_before[b], plan["added"], plan["removed"], BN[b])}</figure>' for b in bs)
    return f'<div class="boards">{figs}</div>'

# ---------- セクション ----------
def char_summary(k):
    st = STATE[k]; C = st['C']; rows = []
    for s in st['skills']:
        ch = s['base1'] != s['base0'] or s['b1'] != s['b0']
        rows.append(f'<tr{" class=chg" if ch else ""}><td>{E(s["name"])}</td><td>{"A" if s["cat"]=="Active" else "P"}</td><td>{s["base0"]}</td><td>+{s["b0"]}</td><td>+{s["g"]}</td><td><b>{s["d0"]}</b></td><td>{s["base1"]}</td><td>+{s["b1"]}</td><td><b>{s["d1"]}</b></td></tr>')
    stg = ''.join(f'<tr><td>{E(n)}</td><td>{st["stig_cur"].get(n,0)}</td><td>{C["stig_plan"].get(n, st["stig_cur"].get(n,0))}</td></tr>' for n in sorted(set(C['stig_now']) | set(C['stig_plan'])))
    if not stg:
        stg = '<tr><td colspan="3">まだポイントを振っていません。</td></tr>'
    p = st['info']['profile']
    eqs = st['eq']['equipment']['equipmentList']
    wep = next(x for x in eqs if x['slotPosName'] == 'MainHand')
    return f'''
<p>戦闘力 <b>{p["combatPower"]:,}</b>／アイテムLv {next(s["value"] for s in st["info"]["stat"]["statList"] if s["type"]=="ItemLevel")}／武器 +{wep["enchantLevel"]} {E(wep["name"])}　<a href="{C["url"]}" target="_blank" rel="noopener">公式プロフィール</a></p>
<details><summary>スキルLvの内訳（素Lv・盤面・装備／表示）</summary>
<div class="tw"><table><thead><tr><th>スキル</th><th></th><th>素Lv</th><th>盤面</th><th>装備等</th><th>表示</th><th>推奨素Lv</th><th>推奨盤面</th><th>推奨表示</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p class="note">装備等＝武器・防具・アクセサリー・アルカナのスキルLvオプション合計（公式APIの各装備詳細から集計）。素Lv＝表示−盤面−装備等。素Lvの結晶は 現在{st["sk0"]}／推奨後{st["sk1"]}（所持{C["declared"]["skill"]}）。</p></details>
<details><summary>スティグマLv（全プリセット共通の点数）</summary><div class="tw"><table><thead><tr><th>スティグマ</th><th>現在</th><th>推奨</th></tr></thead><tbody>{stg}</tbody></table></div>
<p class="note">点数＝Lv1〜5は1点/Lv、6〜10は2点、11〜15は4点、16〜20は8点の累計。現在の表示Lvでの計算値 {st["st0"]}点 → 推奨 {st["st1"]}点。計画予算 {C["declared"]["stig"]}点。</p></details>'''

def stage_note(s):
    if s['cat'] == 'Passive':
        return f'パッシブ効果がLv{s["d0"]}→{s["d1"]}に上がる' if s['d1'] > s['d0'] else f'パッシブ効果がLv{s["d0"]}→{s["d1"]}に下がる'
    lab = lambda lv: '特化なし' if lv < 8 else '①〜③から1つ' if lv < 12 else '①〜④から2つ' if lv < 16 else '①〜⑤から2つ' if lv < 20 else '①〜⑤から3つ'
    a, b = lab(s['d0']), lab(s['d1'])
    return f'特化は「{a}」のまま変わらず' if a == b else f'特化が「{a}」→「{b}」'

def change_table(k, pur):
    st = STATE[k]; C = st['C']; rows = []
    if pur == 'pvp':
        return '<div class="chgbox"><p><b>結晶の変更なし。</b>表層は能力値とスキル・スティグマLvがLv20に正規化されます。装備調律・ペット理解度の差は出ないため、「特化3枠」「装着スティグマ」「操作」だけを切り替えます。未取得のスティグマ（下表の※）は入手が必要です。</p></div>'
    for s in st['skills']:
        if s['base1'] != s['base0']:
            d = SKILL_COST[s['base0']] - SKILL_COST[s['base1']]
            unlock = '素Lvの結晶を回収（特化なし→なし）' if s['d1'] < 8 and s['d0'] < 8 else ''
            rows.append(f'<tr><td>素Lv</td><td>{E(s["name"])}</td><td>{s["base0"]}→{s["base1"]}（表示{s["d0"]}→{s["d1"]}）</td><td>{"戻る "+str(d) if d>0 else ""}</td><td>{"使う "+str(-d) if d<0 else ""}</td><td>{unlock or ("特化段階は変わらず。火力のみ上昇" if d<0 else "表示8未満のため特化は元々なし")}</td></tr>')
    spare = C['declared']['skill'] - st['sk1']
    if spare > 0:
        rows.append(f'<tr><td>素Lv</td><td>未使用</td><td>{spare}点が余る</td><td></td><td></td><td>次の候補: 百裂撃9→10（4点）。それまで温存</td></tr>')
    for s in st['skills']:
        if s['b1'] != s['b0']:
            rows.append(f'<tr><td>盤面</td><td>{E(s["name"])}</td><td>盤面+{s["b0"]}→+{s["b1"]}（表示{s["d0"]}→{s["d1"]}）</td><td colspan="2"><a href="#{k}-board">盤面表に含む</a></td><td>{stage_note(s)}</td></tr>')
    for n in sorted(set(C['stig_now']) | set(C['stig_plan'])):
        a = C['stig_now'].get(n, 0); b = C['stig_plan'].get(n, a)
        if a != b:
            d = STIG_COST[a] - STIG_COST[b]
            newsp = [NUM[i-1] for i, t in zip(range(1, 6), (5, 10, 15, 20, 25)) if b >= t > a]
            rows.append(f'<tr><td>スティグマ</td><td>{E(n)}</td><td>Lv{a}→{b}</td><td>{"戻る "+str(d) if d>0 else ""}</td><td>{"使う "+str(-d) if d<0 else ""}</td><td>{("特化"+"".join(newsp)+"が開く") if newsp else (("特化"+"".join(NUM[i] for i,t in enumerate((5,10,15,20,25)) if a>=t>b)+"が使えなくなる") if b<a and any(a>=t>b for t in (5,10,15,20,25)) else "")}</td></tr>')
    if st['pnow']:
        p = st['pnow']
        rows.append(f'<tr><td>通常盤</td><td>付け替え</td><td>{len(p["added"])}マス開ける／{len(p["removed"])}マス外す</td><td>戻る {p["rmcost"]}</td><td>使う {p["addcost"]}</td><td><a href="#{k}-board">ディーヴァニオンの手順を見る</a></td></tr>')
    eq_now = sorted(C['stig_now']); eq_new = sorted(C['equip'][pur])
    if eq_now != eq_new:
        rows.append(f'<tr><td>装着</td><td>スティグマ</td><td>外す: {E("、".join(sorted(set(eq_now)-set(eq_new))) or "なし")}／付ける: {E("、".join(sorted(set(eq_new)-set(eq_now))) or "なし")}</td><td></td><td></td><td>点数は上の行に含む</td></tr>')
    if not rows:
        return '<div class="chgbox"><p><b>変更なし</b></p></div>'
    return ('<div class="tw chgbox"><table><thead><tr><th>種類</th><th>対象</th><th>現在→推奨</th><th>戻る結晶</th><th>使う結晶</th><th>使えるようになるもの</th></tr></thead><tbody>'
            + ''.join(rows) + '</tbody></table></div><p class="note">素Lv・スティグマLv・盤面は全プリセット共通。この表の変更は3用途すべてに効きます（用途ごとに違うのは特化・装着・配置）。</p>')

def actives_table(k, pur):
    st = STATE[k]; cls = st['C']['cls']; specs = SPEC[cls]; i = PI[pur]; rows = []
    for s in st['skills']:
        if s['cat'] != 'Active': continue
        pref = P[cls][s['name']][i]
        lv = 20 if pur == 'pvp' else s['d1']
        now = picks(pref, lv)
        nxt = next((t for t in (8, 12, 16, 20) if t > s['d1']), None)
        room = (10 - s['base1']) + (s['bmax'] - s['b1'])
        gneed = max(0, nxt - s['d1'] - room) if nxt else 0
        need = (f'次はLv{nxt}: あと+{nxt - s["d1"]}' + (f'（素Lv・盤面で{min(room, nxt-s["d1"])}、装備で+{gneed}）' if nxt else '')) if nxt else 'Lv20到達済み'
        unused = s['name'] in ('疾風乱舞', '閃光乱舞', '稲妻乱射') and pur != 'pvp' and s['d1'] < 12
        rows.append(f'<tr><td><b>{E(s["name"])}</b>{"<br><span class=mut>今回は未使用</span>" if unused else ""}</td><td>{"Lv20（表層）" if pur=="pvp" else s["d1"]}</td>'
                    f'<td>{fmt_p(specs, s["name"], now)}</td>'
                    f'<td class="sm">Lv8: {fmt_p(specs, s["name"], picks(pref, 8))}<br>Lv12: {fmt_p(specs, s["name"], picks(pref, 12))}</td>'
                    f'<td class="sm">{fmt_p(specs, s["name"], picks(pref, 16))}</td><td class="sm">{fmt_p(specs, s["name"], picks(pref, 20))}</td>'
                    f'<td class="sm">{"–" if pur=="pvp" else E(need)}</td></tr>')
    return ('<div class="tw"><table class="act"><thead><tr><th>アクティブ</th><th>表示Lv</th><th>今選ぶ特化</th><th>Lv8／Lv12</th><th>表示Lv16で選ぶ</th><th>表示Lv20で選ぶ3つ</th><th>装備補正の必要量</th></tr></thead><tbody>'
            + ''.join(rows) + '</tbody></table></div>')

def passives_table(k):
    st = STATE[k]
    rows = ''.join(f'<li>{E(s["name"])} <b>Lv{s["d1"]}</b>（素{s["base1"]}）</li>' for s in st['skills'] if s['cat'] == 'Passive')
    return f'<p class="note">パッシブは装着不要で常時有効。全プリセット共通:</p><ul class="pas">{rows}</ul>'

def stig_table(k, pur):
    st = STATE[k]; C = st['C']; cls = C['cls']; rows = []; tot = 0
    for n in C['equip'][pur]:
        lv = 20 if pur == 'pvp' else C['stig_plan'].get(n, 0)
        pref = (SP_PVP.get(n) or SP.get(n)) if pur == 'pvp' else SP.get(n)
        ps = stig_picks(pref, lv)
        own = st['stig_cur'].get(n, 0) > 0 or C['stig_plan'].get(n, 0) > 0
        acq = next((s['acquired'] for s in st['eq']['skill']['skillList'] if s['name'] == n), 0)
        mark = '' if acq else '※未取得'
        if pur != 'pvp': tot += STIG_COST[lv]
        sp = ' '.join(f'<b>{NUM[x-1]}</b>{E(STIG[cls][n][x-1])}' for x in ps[:3]) or '<span class=mut>Lv5未満</span>'
        rows.append(f'<tr><td>{E(n)} <span class="mut">{mark}</span></td><td>{"Lv20（表層）" if pur=="pvp" else lv}</td><td class="sm">{sp}</td></tr>')
    allpts = st['st1']
    foot = (f'装着5枠の点数 {tot}点（未装着のLv分を含む総使用 {allpts}点）' if pur != 'pvp' else '表層では装着した5枠がLv20に正規化')
    if cls == 'CHANTER' and pur != 'pvp':
        fifth = ('左2の集中防御は、大きな攻撃を受ける直前に手動で使います。'
                 if '集中防御' in C['equip'][pur] else '集中防御の取得までは滅火を使います。Lv1では装着だけにし、Lv2から使います。')
        extra = f'<p class="note">{fifth} 各スティグマのLvは所持点に合わせます。</p>'
    else:
        extra = ''
    return extra + ('<div class="tw"><table><thead><tr><th>装着スティグマ（5枠）</th><th>Lv</th><th>特化（解放済みの優先順・上から最大3つ）</th></tr></thead><tbody>'
            + ''.join(rows) + f'</tbody><tfoot><tr><td colspan="3">{foot}</td></tr></tfoot></table></div>')

def layout_table(k, pur):
    cls = STATE[k]['C']['cls']
    rows = ''.join(f'<tr><td><kbd>{E(a)}</kbd></td><td>{E(b)}</td><td>{E(c)}</td><td>{d}</td><td class="sm">{E(e)}</td></tr>' for a, b, c, d, e in LAYOUT[cls][pur])
    mac = ''.join(f'<li>{E(m)}</li>' for m in MACROS[cls][pur])
    return ('<div class="tw"><table><thead><tr><th>キー</th><th>スキル</th><th>縦列</th><th>列内の優先</th><th>押し方・条件</th></tr></thead><tbody>'
            + rows + f'</tbody></table></div><h5>マクロと手動技</h5><ul class="mac">{mac}</ul>'
            '<p class="note">キーは例。列A＝常に押す連打、列B＝CDが上がり次第の攻撃、列C＝バフ・スティグマ、列D＝状況を見て手動。遅延は「0.1s前後から試し、空振りが出たら0.05s刻みで延ばす」目安。</p>')

def board_section(k):
    st = STATE[k]; C = st['C']; out = ['<h4>ディーヴァニオン（通常結晶）</h4>']
    out.append(boardstudy.panel(k, st))
    if not any(b <= 4 for b in C.get('open_boards', (1, 2, 3, 4))):
        out.append('<h5>通常盤は未解放です</h5><p>以下は通常4盤が解放された後の参考例です。</p>')
    elif st['pnow']:
        out.append(f'<h5>現予算案（{C["declared"]["normal"]}点のまま付け替え）</h5>')
        if st['pnow'].get('steps'):
            out.append(boardview.exchange(k, st, svg_board))
        else:
            out.append(plan_table(k, st['pnow'], st['S0']))
            out.append(boards_html(k, st['pnow'], st['S0'], '現予算'))
    else:
        out.append(f'<h5>現予算案</h5><p>通常盤は現在の{st["n0"]}点を維持します。</p>')
    f = st['fut']
    if any(bd.eff(st['B'][b][p]).startswith('冷気のローブ +') for _, b, p in f['added']):
        out.append('<p class="note">将来案の「冷気のローブ」は防御用のパッシブです。氷系の攻撃を使わなくても効果があります。</p>')
    out.append(f'<h5>将来案（結晶が増えたら +{f["addcost"]}点）</h5><p class="note">{E(C["future_note"])} 現予算案を反映したあと、番号順に開けます。</p>')
    out.append(plan_table(k, f, st['S1']))
    out.append(boards_html(k, f, st['S1'], '将来'))
    out.append(LEGEND)
    if 'open_boards' in C and not any(b > 4 for b in C['open_boards']):
        out.append('<p class="note">アリエル・アスフェル・マルクタンの各盤は未解放です。調整タブで解放後の効果を試せます。</p>')
        return ''.join(out)
    board, current, target = st['B'][6], st['S0'][6], (8, 15)
    note = f'アスフェルは{C["declared"]["asfel"]}点、アリエルは{st["ariel"]}点を使用中です。'
    if target in board and 6 in C.get('open_boards', (6,)):
        effect = E(bd.eff(board[target]))
        if target in current:
            note += f'アスフェルの8行15列（{effect}）は開放済みです。'
        else:
            costs, prev = bd.dist_from(board, current)
            if target in costs:
                steps = len(bd.path(prev, current, target))
                note += f'アスフェルの8行15列（{effect}）へはあと{steps}マス・{costs[target]}結晶です。'
    if not st['ariel'] and 5 in C.get('open_boards', (5,)):
        note += 'アリエルは開始点に近いPvEダメージ増幅・ボスダメージ増幅を優先します。'
    if 7 in C.get('open_boards', (7,)):
        note += (f'マルクタンは独立した結晶で、現在{st["marchutan"]}点を使用中です。'
                 '調整タブでは現在の開放分を火力指数へ含め、所持数に合わせた次の候補を1結晶あたりの伸び順で表示します。')
    else:
        note += 'マルクタン盤は未解放です。'
    out.append(f'<p class="note">{note}</p>')
    return ''.join(out)

# ---------- ページ ----------
def preset(k, pur, label):
    return f'''<section class="preset" id="{k}-{pur}"><h3>{E(STATE[k]["C"]["name"])}｜{label}</h3>
<h4>今から変えるところだけ</h4>{change_table(k, pur)}
<h4>アクティブ（特化）</h4>{actives_table(k, pur)}
<h4>パッシブ</h4>{passives_table(k)}
<h4>スティグマ</h4>{stig_table(k, pur)}
<h4>スキル配置</h4>{layout_table(k, pur)}
<p class="top"><a href="#{k}">↑ {E(STATE[k]["C"]["name"])}</a>　<a href="#top">目次</a></p></section>'''

def char_page(k):
    C = STATE[k]['C']
    nav = ''.join(f'<a class="pill" href="#{k}-{p}">{l}</a>' for p, l in PURP)
    return f'''<article class="char" id="{k}"><h2>{E(C["name"])} <small>{C["clsj"]}・{C["role"]}</small></h2>
<nav class="pills">{nav}<a class="pill" href="#{k}-board">盤面</a></nav>
{char_summary(k)}
{"".join(preset(k, p, l) for p, l in PURP)}
<section id="{k}-board">{board_section(k)}</section></article>'''

# ---------- 共通セクション ----------
def agg(k, S):
    B = STATE[k]['B']; c = collections.Counter()
    for b in range(1, 5):
        for p in S[b]:
            for e in B[b][p]['effectList']:
                m = re.match(r'(.+?) \+([\d.]+)(%?)$', e['desc'])
                if m: c[m.group(1) + m.group(3)] += float(m.group(2))
    return c

def compare_section():
    keys = ['追加攻撃力', 'クリティカル', 'HP', 'ダメージ耐性%', 'ダメージ増幅%', '追加防御力', 'クリティカル抵抗', 'MP',
            '撃破砕', '百裂撃', '岩撃砕', '回転撃', '突進撃破', '打撃砕', '震動砕', '波動撃', '裂波撃',
            '快癒の呪文', '生命の祝福', '激怒の呪文', '衝撃解除']
    headings = []
    columns = []
    for k in ('nime', 'nimeya'):
        st = STATE[k]
        for label, selected in [('現在', st['S0']), ('現予算案', st['S1']), ('将来案', st['fut']['S'])]:
            total = spent(selected, st['B'], (1, 2, 3, 4))
            headings.append(f'<th>{E(st["C"]["name"])}<br>{label} {total}点</th>')
            columns.append(agg(k, selected))
    rows = ''.join(f'<tr><th scope="row">{E(key)}</th>'
                   + ''.join(f'<td>{column[key]:g}</td>' for column in columns) + '</tr>' for key in keys)
    return f'''<section id="compare"><h2>にめ と にめーや の盤面比較（チャンター同士）</h2>
<p>通常4盤の合計です。技の数字は盤から得るLvのみを示します。装備、素Lv、専用結晶の効果は含みません。</p>
<div class="tw"><table><thead><tr><th>効果</th>{"".join(headings)}</tr></thead><tbody>{rows}</tbody></table></div>
<p>同じ職でも、次の特化までの距離と既に取っているマスが違います。表示Lvと手順は
<a href="#nime-board">にめの盤面</a>・<a href="#nimeya-board">にめーやの盤面</a>で確認してください。</p></section>'''


def gust_section():
    rows = []
    for k in ('nime', 'nimeya'):
        st = STATE[k]; s = next(x for x in st['skills'] if x['name'] == '疾風乱舞')
        B = st['B']; S = st['S1']
        tot = 0
        for b in range(1, 5):
            D, prev = dist_from(B[b], S[b])
            tgt = next(p for p, n in B[b].items() if eff(n) == '疾風乱舞 +1')
            tot += D[tgt]
        c12 = SKILL_COST[8] - SKILL_COST[s['base0']]; c16 = SKILL_COST[10] - SKILL_COST[s['base0']]
        rows.append(f'<tr><td>{E(st["C"]["name"])}</td><td>素{s["base0"]}＋盤{s["b0"]}＋装備{s["g"]}＝{s["d0"]}</td><td>{tot}</td><td>{c12}</td><td>{c16}（＋装備+2が必要）</td><td>{"素Lv5→1で5点回収" if s["base0"]>1 else "素Lv1のまま"}</td></tr>')
    return f'''<section id="gust"><h2>疾風乱舞の再検証</h2>
<ul><li><b>条件:</b> グロッキー状態の対象にだけ使える単体攻撃（射程4m、静止して使用）。威力は120＋攻撃力の82.5%（Lv1）。雑魚の群れはグロッキーにならないので、雑魚狩りでは使い道がない。</li>
<li><b>特化:</b> ①HP吸収 ②MP120回復 ③移動可能 ④（表示Lv12）必ず多段ヒット ⑤（表示Lv16）的中ごとに全スキルCD-1s。韓国の攻略では、⑤はグロッキー1回で合計11〜14秒前後のCD短縮になり、Lv16止め（④⑤）が定番。</li>
<li><b>素Lvに振るコスト:</b> 素Lv8で13点、素Lv10で21点。余りのスキル結晶だけで足りない場合は、既存の技との配分調整が必要です。盤面は各盤に1マスずつ（計+4）。</li>
<li><b>表示Lv16の④⑤を使える場合の価値:</b> グロッキー中の連打で全スキルCDが回り、回転撃・疾風の権能・滅火を早く再使用できる。ただし素10＋盤4＝14が上限で、<b>⑤には装備の疾風乱舞+2が必要</b>。2人とも現装備に疾風乱舞のオプションは0。</li></ul>
<div class="tw"><table><thead><tr><th>キャラ</th><th>現在の表示Lv</th><th>盤4マスの結晶</th><th>表示12（④）に素Lvで要る点</th><th>表示16（⑤）に素Lvで要る点</th><th>今回の扱い</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p><b>結論:</b> 2人とも<b>ボス・雑魚ともに今は投資しない</b>。ボスで④だけ（表示12〜14）にしても、⑤のCD短縮がないと主力1つを捨てる損の方が大きい。装備で疾風乱舞+2が付いた時点で「素10＋盤4＋装備2＝16」を狙い、主力からの付け替えを再検討する。上位チャンター6人も疾風乱舞は低Lvか未装着だった。</p></section>'''

def ranking_section():
    tp = json.load(open('../top/official_index.json', encoding='utf-8'))
    dp = json.load(open('../top/dps/official_index.json', encoding='utf-8'))
    def link(cid): return 'https://aion2.plaync.com/ja-jp/characters/1505/' + cid.replace('=', '%3D') + '?region=as'
    cj = {'Templar': 'テンプラー', 'Chanter': 'チャンター', 'Cleric': 'クレリック'}
    r1 = ''.join(f'<tr><td>{cj[x["mb"][2]]}</td><td><a href="{link(x["characterId"])}" target="_blank" rel="noopener">{E(x["mb"][1])}</a></td><td>#{x["mb"][0]}</td><td>{x["mb"][4]:,}</td></tr>' for x in tp)
    r2 = ''.join(f'<tr><td>{cj[x["mb"][2]]}</td><td>' + (f'<a href="{link(x["characterId"])}" target="_blank" rel="noopener">{E(x["mb"][1])}</a>' if x.get('characterId') else E(x['mb'][1]) + '（公式検索で未発見）') + '</td></tr>' for x in dp)
    return f'''<section id="rank"><h2>ディーヴァニオンの上位調査</h2>
{boardstudy.overview(STATE)}
<details class="reason"><summary>過去の資料　ユスティエルの上位者（2026-11-28 23時台に取得）</summary>
<p><b>戦闘力順位とボスDPS順位は別物です。</b>戦闘力上位17人は、DPS記録サイトの上位に1人も入っていませんでした。公式サイトに全体ランキングのページはなく、公式APIの順位欄も空でした。</p>
<h4>戦闘力（MetaBot「Top 100 on Yustiel」のサーバー内順位、値は公式の戦闘力と一致）</h4>
<div class="tw"><table><thead><tr><th>職</th><th>名前（公式プロフィール）</th><th>サーバー順位</th><th>戦闘力</th></tr></thead><tbody>{r1}</tbody></table></div>
<h4>ボスDPS（AionFlex、DPSメーター利用者が上げた記録・全期間、ユスティエル絞り込み）</h4>
<div class="tw"><table><thead><tr><th>職</th><th>名前</th></tr></thead><tbody>{r2}</tbody></table></div>
<p class="note">DPS上位は記録を上げた人だけの順位で、戦闘力9万〜20万台。サーバー全体の順位ではない。</p>
<h4>上位者に実際に共通している育成</h4>
<ul><li><b>テンプラー（5人）:</b> 表示Lvは審判が全員20〜21、懲罰・連続乱打が約19。閃光乱舞は1〜3。スティグマは破滅のシールド・高潔の甲冑が4/5、ネザカンのシールド・保護のシールドが3/5（ほぼLv20）。パッシブは激昂が最も高い。</li>
<li><b>チャンター（6人）:</b> 岩撃砕20.7・百裂撃19.0・回転撃と撃破砕18.3。疾風乱舞は低Lvか未装着。スティグマは不敗のマントラ6/6（Lv20）・守護の祝福6/6、マルクタン・疾走・疾風の権能が5/6。にめ・にめーやのPvEではガードを優先し、集中防御を左2に置く。クイックスロットとマクロは共通で、Lvは所持点に合わせる。</li>
<li><b>クレリック（6人）:</b> 断罪20.3が最高。スティグマは大地の懲罰6/6・増幅の祈り5/6・保護の光5/6・高潔な気4/6・破滅の声3/6。あーぜまの推奨5枠はこれと同じ組み合わせ。</li>
<li>3職とも衝撃解除はアクティブ枠に装着していなかった。盤の開放率は通常4盤が約65〜71%、アリエル約71〜74%、アスフェル約39〜47%（アスフェルは後回し）。</li>
<li>特化番号・マクロは公開されていない。このページの特化とマクロは、現行の日本版スキル効果と用途からの提案。</li></ul></details></section>'''

def rules_section():
    return '''<section id="rules"><h2>前提と読み方</h2>
<ul><li><b>特化:</b> 表示スキルLv8で①②③、12で④、16で⑤が選べるようになる。同時に付けられる数は表示Lv8で1つ、12で2つ、20で3つ。表示Lv＝素Lv＋盤面＋装備・アルカナのスキルLvオプション（判定に加算分が入るのは攻略情報からの推定）。</li>
<li><b>スキル結晶（素Lv）:</b> 素Lv2〜4は1点、5〜7は2点、8〜10は4点（素Lv10まで累計21点）。各自の使用点は公式の表示Lvから盤面・装備分を引いて計算しています。</li>
<li><b>スティグマ:</b> Lv1〜5は1点、6〜10は2点、11〜15は4点、16〜20は8点。特化は①Lv5 ②Lv10 ③Lv15 ④Lv20 ⑤Lv25（⑤は推定）。にめ95点・にめーや75点は表示Lvからの計算と一致。Nyrneia（申告86点）とあーぜま（申告49点）は表示Lvから計算すると103点・79点になり、申告より多い。にめの申告と同じく申告値が古い可能性が高いため、<b>この案は現在使っている103点・79点の中で組み替え</b>ている。申告値どおりしかない場合は、表の「戻る」側だけを先に行い、増やす側は足りる分だけにする。</li>
<li><b>盤面の結晶:</b> ノーマル1・レア2・レジェンド3・ユニーク4。取得済みマスの合計は申告（366／356／366／324、アスフェル36）と一致。</li>
<li><b>共通と用途別:</b> 素Lv・スティグマLv・盤面は全プリセット共通、用途で替えるのは特化・装着スティグマ・キー配置。</li>
<li>個別のマスを外せる・素Lvを振り直せる前提。ゲーム内で振り直しに費用や制限がある場合は、その分を差し引いて判断してください。</li></ul></section>'''

def sources_section():
    return '''<section id="src"><h2>確認日時・出典・分からなかった点</h2>
<p><b>確認日時:</b> 公式プロフィール 2026-11-28 20:31（日本時間）、上位者 2026-11-28 23:4x〜23:58（日本時間）。</p>
<ul><li>公式キャラクター情報室（プロフィール・装備詳細・ディーヴァニオン詳細の公開API）: aion2.plaync.com</li>
<li>スキル・特化・スティグマの効果と必要Lv: metabot.gg 日本語版（グローバル版 build 0.0.4387.0、11/04アップデート対応）、Game8（2026-10-06）</li>
<li>採用率・上位者: metabot.gg build／leaderboards（ユスティエル Top 100）、AionFlex ボスランキング</li>
<li>攻略の傾向: Inven（韓国、チャンター・クレリックのPvEガイド）、vortexgaming、allthings.how（テンプラー）</li></ul>
<p><b>公開情報で分からなかった点</b></p>
<ul><li>各キャラが今付けている特化（公式プロフィールに出ない）。マクロも非公開。</li>
<li>特化の判定が表示Lv（加算込み）で行われることの公式な明記。スティグマ⑤の解放Lv（25と推定）と、スティグマの特化を同時に付けられる数。</li>
<li>Nyrneia・あーぜまのスティグマ点数の申告値と表示Lvの差の理由。</li>
<li>疾風乱舞・快癒の呪文のCD（データ上空欄）。HP吸収系特化の数値（データベース側の表示異常）。</li>
<li>混沌のエレシュランタ表層の人数・形式（Lv45・アイテムLv1,000で入場、週3時間、装備・スキル・スティグマLvが正規化されることは確認）。表層専用のビルド記事は見つからなかった。</li>
<li>専用結晶の未使用分と、現在のゲーム内での解除費用。</li></ul></section>'''

CSS = '''
:root{--bg:#fff;--fg:#1b1f24;--mut:#5c6670;--line:#d9dee3;--acc:#2f6fdb;--add:#1f9d55;--rm:#d64545;--op:#c9d8f2;--cl:#f2f4f6;--st:#f0b429;--hd:#f6f8fa}
@media(prefers-color-scheme:dark){:root{--bg:#14171a;--fg:#e6e9ec;--mut:#9aa4ad;--line:#2e343a;--acc:#7aa7ff;--op:#2a3d5e;--cl:#1e2328;--hd:#1b2024}}
*{box-sizing:border-box}body{margin:0;font:15px/1.6 system-ui,-apple-system,"Hiragino Sans","Yu Gothic UI",Meiryo,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:1100px;margin:0 auto;padding:12px}h1{font-size:1.4rem;margin:.4em 0}h2{font-size:1.25rem;border-bottom:2px solid var(--acc);padding-bottom:.2em;margin-top:2em}
h3{font-size:1.1rem;background:var(--hd);padding:.4em .6em;border-left:4px solid var(--acc);margin-top:1.6em}h4{font-size:1rem;margin:1.2em 0 .4em}h5{font-size:.95rem;margin:1em 0 .3em}
small{color:var(--mut);font-weight:normal}a{color:var(--acc)}.mut{color:var(--mut)}.note{color:var(--mut);font-size:.85rem}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;font-size:.88rem;min-width:520px}
th,td{border:1px solid var(--line);padding:4px 6px;vertical-align:top;text-align:left}th{background:var(--hd);position:sticky;top:0}
td.sm{font-size:.82rem}tr.chg td{background:rgba(47,111,219,.08)}tr.adr td:first-child{color:var(--add);font-weight:bold}tr.rmr td:first-child{color:var(--rm);font-weight:bold}
tfoot td{font-weight:bold}.chgbox{border:2px solid var(--acc);border-radius:6px;padding:4px}
nav.toc{position:sticky;top:0;background:var(--bg);z-index:5;padding:6px 0;border-bottom:1px solid var(--line)}
.pill{display:inline-block;margin:2px;padding:4px 10px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:.85rem}
.pills{margin:.4em 0}.boards{display:flex;flex-wrap:wrap;gap:12px}.boards figure{margin:0;flex:1 1 300px;max-width:380px}figcaption{font-weight:bold;font-size:.9rem}
svg.board{width:100%;height:auto}svg.board text{font-size:10px;text-anchor:middle;fill:var(--fg)}svg.board .ax{fill:var(--mut);font-size:8px}
svg.board rect{stroke:var(--line);fill:var(--cl)}svg.board .op rect{fill:var(--op)}svg.board .ad rect{fill:var(--add)}svg.board .ad text{fill:#fff;font-weight:bold}
svg.board .rm rect{fill:var(--rm)}svg.board .rm text{fill:#fff;font-weight:bold}svg.board .st rect{fill:var(--st)}svg.board .sk rect{stroke:var(--fg);stroke-width:1.5}
.legend .lg{display:inline-block;min-width:1.6em;text-align:center;margin:0 4px 0 10px;border-radius:3px;border:1px solid var(--line)}
.lg.st{background:var(--st)}.lg.op{background:var(--op)}.lg.ad{background:var(--add);color:#fff}.lg.rm{background:var(--rm);color:#fff}.lg.cl{background:var(--cl)}
ul.pas{columns:2;font-size:.88rem}kbd{border:1px solid var(--line);border-radius:4px;padding:0 5px;background:var(--hd);font-size:.85rem}
.top{font-size:.85rem;text-align:right}details{margin:.5em 0}summary{cursor:pointer;color:var(--acc)}
@media(max-width:600px){table{font-size:.8rem}ul.pas{columns:1}}
'''

def page():
    toc = ''.join(f'<a class="pill" href="#{k}">{E(STATE[k]["C"]["name"])}</a>' for k in STATE)
    toc += '<a class="pill" href="#gust">疾風乱舞</a><a class="pill" href="#compare">にめ×にめーや</a><a class="pill" href="#rank">上位者</a><a class="pill" href="#rules">前提</a><a class="pill" href="#src">出典</a>'
    quick = ''.join(f'<li><b>{E(STATE[k]["C"]["name"])}</b>（{STATE[k]["C"]["clsj"]}）: ' + '・'.join(f'<a href="#{k}-{p}">{l}</a>' for p, l in PURP) + f'・<a href="#{k}-board">盤面</a></li>' for k in STATE)
    body = ''.join(char_page(k) for k in STATE)
    return f'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AION2 ユスティエル {len(STATE)}キャラ ビルドガイド（2026-11-28）</title><style>{CSS}</style></head><body><main>
<h1 id="top">AION2 ユスティエル {len(STATE)}キャラ ビルドガイド</h1>
<p class="note">日本版（Global・AS）／PvE中心。公式プロフィール確認 2026-11-28 20:31（日本時間）。キャラ→用途で開いてください。</p>
<nav class="toc">{toc}</nav>
<ul>{quick}</ul>
{rules_section()}
{body}
{gust_section()}
{compare_section()}
{ranking_section()}
{sources_section()}
</main></body></html>'''

if __name__ == '__main__':
    out = page()
    # ページ内リンクの検算
    ids = set(re.findall(r'id="([^"]+)"', out)); hrefs = set(re.findall(r'href="#([^"]+)"', out))
    chk(hrefs <= ids, f'ページ内リンク {len(hrefs)}件 すべて存在（欠け: {sorted(hrefs - ids)}）')
    for k in STATE:
        for p, _ in PURP: chk(f'{k}-{p}' in ids, f'{k}-{p} セクション')
    open(sys.argv[1], 'w', encoding='utf-8').write(out)
    open('checks.txt', 'w', encoding='utf-8').write('\n'.join(CHECKS))
    print('NG count', sum(c.startswith('NG') for c in CHECKS), 'of', len(CHECKS))
