# -*- coding: utf-8 -*-
# ビルド一覧・キャラクター詳細と各ガイドを単一のHTMLにまとめる。
import base64
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, '.')
import cpplan
import cpview
import growplan
import boardstudy
import boardview
import shortplan
import specialboard
import updater
from guide_art import FAVICON, LOGO, SYMBOLS, art_css, icon
import editor as ED
import design as D
import gen as G
import pet_guide
import sorcerer
import synergy
import tuning
from gen import STATE, E, NUM, PURP, PI, SPEC, P, picks, chk, CHECKS, STIG

EMB = {  # 職の紋章（外部画像なし）
    'FIGHTER': '<path class="e1" d="M11 27V17l9-4 9-5 10 3 9 4 5 14-7 13-2 13H20l-2-12-8-8z"/><path class="e2" d="M19 43h27l-2 12H20z"/><path class="e3" d="M20 14v11m9-16v15m10-12v14M12 26l19-2 6 6-11 4 6 8m-11 8h22"/>',
    'TEMPLAR': '<path d="M32 6 52 13v17c0 13-9 22-20 28C21 52 12 43 12 30V13z" class="e1"/><path d="M32 14 45 19v11c0 9-6 15-13 20-7-5-13-11-13-20V19z" class="e2"/><path d="M32 20v24M24 29h16" class="e3"/>',
    'CHANTER': '<circle cx="32" cy="32" r="22" class="e1"/><path d="M32 12 37 27 52 32 37 37 32 52 27 37 12 32 27 27z" class="e2"/><circle cx="32" cy="32" r="5" class="e3"/>',
    'SORCERER': '<path d="M32 6 38 26 58 32 38 38 32 58 26 38 6 32 26 26z" class="e1"/><circle cx="32" cy="32" r="9" class="e2"/><path d="M32 22c4 4 4 8 0 10-4-2-4-6 0-10z" class="e3"/>',
    'RANGER': '<path d="M18 8c22 8 22 40 0 48" class="e1" fill="none"/><path d="M18 8v48" class="e2"/><path d="M10 32h44M46 25l8 7-8 7" class="e3" fill="none"/>',
    'CLERIC': '<path d="M32 8c6 8 18 10 24 8-2 16-10 30-24 40C18 46 10 32 8 16c6 2 18 0 24-8z" class="e1"/><path d="M32 18v30M22 28h20" class="e3"/>',
}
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
                _ICSS[_c] = base64.b64encode(Path(_f).read_bytes()).decode()
ICON_CSS = ''.join(f'.{c}{{background-image:url(data:image/webp;base64,{b})}}' for c, b in _ICSS.items())

def ico(cls, name, kind=''):
    c = ICON.get((cls, name))
    return f'<span class="ico img {c}" role="img" aria-label="{E(name)}"></span>' if c else f'<span class="ico {kind}">{E(name[0])}</span>'

def emb(cls, size=56):
    return f'<svg class="emb" viewBox="0 0 64 64" width="{size}" height="{size}" aria-hidden="true">{EMB[cls]}</svg>'

def chip(cls_specs, name, i):
    return f'<span class="chip n{i}"><i>{NUM[i-1]}</i>{E(cls_specs[name][i-1])}</span>'

def ck(cid, inner, cls='', target=''):
    stamp = f' data-target="{E(target)}"' if target else ''
    return f'<label class="ck {cls}"><input type="checkbox" data-c="{E(cid)}"{stamp}><span>{inner}</span></label>'


# 旧仕様と同じ番号の特化もある。該当する行だけチェックをやり直し、他の保存内容は引き継ぐ。
CHANGED_SPECS = {
    '審判': (3, 4, 5), 'シールド強打': (4,), '猛烈な一撃': (4,), '懲罰': (3,), '衰弱の猛打': (3,),
    '冬の束縛': (3,), '極寒の風': (1, 5), '炎の槍': (3,), '断罪': (4, 5), '快癒の光輝': (3,),
    '百裂撃': (2,), '岩撃砕': (3,), '快癒の呪文': (5,),
    '閃光乱舞': (5,), '疾風乱舞': (5,), '稲妻乱射': (5,), '火炎乱射': (5,),
}

# ---------- スキル（カード） ----------
def skill_cards(k, pur):
    st = STATE[k]; C = st['C']; cls = C['cls']; specs = SPEC[cls]; i = PI[pur]; out = []
    for s in st['skills']:
        if s['cat'] != 'Active': continue
        pref = P[cls][s['name']][i]
        lv = 20 if pur == 'pvp' else s['d1']
        # 回しの比較と同じ番号順で見せる。選ぶ優先順は計算と共有する。
        fire = k == 'nimeiya' and pur != 'pvp'
        chosen = picks(pref, lv)
        now = sorted(chosen) if fire else chosen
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
        name = s['name']
        changed = CHANGED_SPECS.get(name, ())
        # 保存済みの s2 キーは従来の優先順。表示順の変更だけで再確認を求めない。
        target = f's2-{lv}-' + ''.join(map(str, chosen)) if changed else ''
        if pur != 'pvp' and ((cls == 'RANGER' and name in ('標的の矢', '狂風の矢')) or
                             (cls == 'CLERIC' and name == '霹靂') or
                             (fire and name == '衝撃解除')):
            target = f'six-{lv}-' + ''.join(map(str, sorted(chosen)))
        if fire and name in ('炎の矢', '炎爆発') and lv >= 16:
            target = f'fire-{lv}-' + ''.join(map(str, now))
        sp = ''.join(f'<li>{ck(f"a:{name}:{p}", chip(specs, name, p), target="s2" if p in changed else "")}</li>' for p in now) or '<li class="mut">表示Lv8未満のため特化なし</li>'
        stage_picks = {t: picks(pref, t) for t in (8, 12, 16, 20)}
        stages = ''.join(f'<div><span class="stg">Lv{t}</span>{"".join(chip(specs, name, p) for p in (sorted(ps) if fire else ps)) or "—"}</div>' for t, ps in stage_picks.items())
        if pur != 'pvp' and s['name'] in C.get('optional_pve', ()):
            # 使わない連携の特化を、育成プランの未チェック件数に含めない。
            out.append(f'<div class="sk dim"><div class="skh">{ico(cls, s["name"])}<b>{E(s["name"])}</b>'
                       f'<span class="tg">PvEでは任意</span><span class="lvr">{lvt}</span></div>'
                       f'<details class="stgs"><summary>使う場合の特化</summary>{stages}</details></div>')
            continue
        out.append(f'<div class="sk{" dim" if unused or off else ""}"><div class="skh">{ico(cls, s["name"])}<b>{E(s["name"])}</b>'
                   f'{"<span class=tg>今回は未使用</span>" if unused else ""}{"<span class=tg>ホットバーに入れない</span>" if off else ""}<span class="lvr">{lvt}</span></div>'
                   f'{ck(f"a:{s["name"]}:lv", "適用済み（Lvと特化）", "main", target)}<ul class="sps">{sp}</ul>'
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
    """スティグマの説明文（Lv1〜20）。ゲーム内の説明の先頭2文。回復量など数値が出ない所は「一定量」に"""
    import fx as FXM
    fixed = {
        ('CHANTER', '暴風の呪文'): '基本10秒間、攻撃力が10%上がり、スキルLvごとに持続時間が0.5秒延びます。治癒増幅が0%になる効果は2026年12月23日の変更で削除されました。',
        ('CHANTER', '集中防御'): 'ガード成功時に集中防御の再使用時間が0.1秒減少します。大きな攻撃に合わせて手動で使う防御スキルです。',
        ('TEMPLAR', '破滅のシールド'): '再使用時間は45秒です。使用時に審判の再使用時間を初期化し、5秒間活性化します。',
        ('TEMPLAR', '保護のシールド'): 'ガード成功時に保護のシールドの再使用時間が0.1秒減少します。特化③で審判を初期化して5秒間活性化できます。',
        ('CLERIC', '破滅の声'): '受ける治癒量を100%、HP吸収を50%減少させます。持続ダメージも与えます。',
        ('SORCERER', '冷気暴風'): '移動しながら使用できます。召喚攻撃は戦闘速度と再使用時間減少の影響を受けません。',
        ('SORCERER', '火の障壁'): '移動しながら使用でき、残火の継続ダメージには火属性が適用されます。召喚攻撃は戦闘速度と再使用時間減少の影響を受けず、残火対象へのPvE追加ダメージが20%増加します。',
        ('SORCERER', '氷河強打'): '氷結状態の対象に150%の追加ダメージを与えます。',
        ('SORCERER', '氷雪の甲冑'): '持続時間は6秒で、スキルLvごとに再使用時間が1秒短縮されます。魔力置換のHP・MP置換率は40%／10%です。',
    }
    if (cls, n) == ('CHANTER', '疾風の権能'):
        return [f'{row.split("s間", 1)[0]}秒間、自分の戦闘速度が20%増加し、再使用時間が20%減少します。'
                'パーティーは戦闘速度が10%増加し、再使用時間が10%減少します。'
                for row in FXM.BYNAME[(cls, n)][1]['rows']]
    if (cls, n) in fixed:
        return [fixed[(cls, n)]] * 20
    if (cls, n) in (('CHANTER', '不敗のマントラ'), ('CLERIC', '保護の光')):
        label = '不敗のマントラ' if cls == 'CHANTER' else '保護の光'
        return [f'{label}Lv{lv}はPvEダメージ増幅・耐性を{FXM.aura_bonus(lv):g}%、PvPダメージ増幅・耐性を{FXM.aura_bonus(lv) / 2:g}%増加させます。'
                for lv in range(1, 21)]
    if (cls, n) not in FXM.BYNAME: return []
    out = []
    for r in FXM.BYNAME[(cls, n)][1]['rows']:
        t = r.split(' | ')[0].replace('?～?', '一定量').replace('?', '一定量')
        parts = [x for x in re.split(r'(?<=。)', t) if x.strip()]
        out.append(''.join(parts[:2]).strip())
    return out

def stig_cards(k, pur):
    st = STATE[k]; C = st['C']; cls = C['cls']; out = []
    slots = C.get('stig_slots', 6)
    if not C['equip'][pur]:
        if not slots:
            return '<p class="note">装着枠は未解放です。Lv22を目安に最初の枠が開きます。</p>'
        return f'<p class="note">現在は0/{slots}枠です。候補のスティグマを取得後に更新し、余った点は育成プランに入力してください。</p>'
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
                   f'<p class="sgd">{E(desc)}</p><ul class="sgsp">{sp}</ul>{ck(f"s:{n}:lv", "装着・Lv適用済み", "main", str(lv) if pur == "boss" else "")}</div>')
    if len(C['equip'][pur]) < slots:
        out.append(f'<p class="note">現在は{len(C["equip"][pur])}/{slots}枠です。残り{slots - len(C["equip"][pur])}枠は、候補のスティグマを取得してから設定します。</p>')
    return ''.join(out)

def panel(title, body, cls='', pid=''):
    classes = f'pn {cls}' if cls else 'pn'
    identifier = f' id="{E(pid)}"' if pid else ''
    return f'<section class="{classes}"{identifier}><h3 class="pnh">{title}</h3><div class="pnb">{body}</div></section>'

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

def preset(k, pur, label):
    C = STATE[k]['C']
    head = ('<div class="skbar"><span class="pend" role="status">未適用 —</span><button data-x="all">この構成を適用しました</button><button data-x="none">チェックを外す</button></div>'
            '<p class="note">ゲームで適用したLv・特化・装着スティグマをチェックしてください。琥珀色の枠は未完了です。チェックはプリセットごとにこの端末に保存します。</p>')
    note = (C.get('notes') or {}).get(pur, '')
    key = f'{k}-{pur}'
    sections = [('changes', '変更点'), ('skills', 'スキル'), ('hotbar', 'クイックスロット')]
    rotation = ''
    if k == 'nimeiya' and pur == 'boss':
        sections.insert(0, ('rotation', '特化と回し'))
        rotation = panel('炎の矢の特化とボスの回し', sorcerer.rotation(STATE[k]['skills'], picks, ico, C['equip'][pur]),
                         'fire', f'{key}-rotation')
    links = ''.join(f'<a href="#{key}-{section}"><i>{i}</i>{text}</a>'
                    for i, (section, text) in enumerate(sections, 1))
    intro = f'<nav class="steps" aria-label="{label}の設定手順">{links}</nav>'
    if C.get('locked'):
        upcoming = sorted(C['locked'].items(), key=lambda item: item[1])
        roadmap = '　'.join(f'Lv{lv} {E(name)}' for name, lv in upcoming)
        intro += (f'<details class="reason"><summary>これから習得する技（次はLv{upcoming[0][1]}）</summary>'
                  f'<p class="rnote">{roadmap}</p></details>')
    if note:
        intro += f'<details class="reason"><summary>この構成を選んだ理由と試算</summary><p class="rnote">{E(note)}</p></details>'
    body = (panel(label, intro, 'intro')
            + rotation
            + panel('このプリセットで変えること', G.change_table(k, pur), pid=f'{key}-changes')
            + panel('スキル', f'<div class="skills" data-key="aion2guide:v1:{k}:chk:{pur}">{head}<h4 class="sub">アクティブ</h4><div class="skl">{skill_cards(k, pur)}</div>'
                    f'<h4 class="sub">パッシブ（自動発動）</h4><div class="skl two">{passive_cards(k, pur)}</div>'
                    f'<h4 class="sub">スティグマ（{len(C["equip"][pur])}/{C.get("stig_slots", 6)}枠）</h4><div class="skl sg2">{stig_cards(k, pur)}</div>'
                    '<p class="note">スティグマはクイックスロットに登録して初めて有効になります。</p></div>', pid=f'{key}-skills')
            + panel('クイックスロットとマクロ', layout_new(C, pur), pid=f'{key}-hotbar'))
    return f'<section class="preset" id="{k}-{pur}" data-tab="{pur}">{body}</section>'

# ---------- 公式の現在値と戦闘力案・実戦用PvE案をそれぞれ比較 ----------
def pending_items(k):
    """[(種類, 対象, 内容)]。スティグマLv・素Lv・現予算での盤の付け替えだけ（公式データで現在値が分かるもの）"""
    st = STATE[k]; C = st['C']; out = []
    for n in sorted(set(C['stig_now']) | set(C['stig_plan'])):
        a = C['stig_now'].get(n, 0); b = C['stig_plan'].get(n, a)
        if a == b: continue
        detail = f'Lv{a}→{b}'
        if b == 0:
            detail += '（外す）' if n in C['stig_equip_now'] else '（ポイントを戻す）'
        elif a == 0:
            detail += '（新しく装着）'
        out.append(('スティグマ', n, detail))
    for s in st['skills']:
        if s['base0'] != s['base1']: out.append(('素Lv', s['name'], f'{s["base0"]}→{s["base1"]}'))
    p = st['pnow']
    if p and (p['added'] or p['removed']):
        out.append(('通常盤', '付け替え', f'{len(p["added"])}マス開ける／{len(p["removed"])}マス外す'))
    elif C.get('study_status') in ('levels', 'layout', 'changed'):
        out.append(('通常盤', '要確認', boardstudy.REASONS[C['study_status']]))
    for b, plan in st.get('special', {}).items():
        if plan['steps']:
            removed = sum(delta > 0 for _, _, delta, _ in plan['steps'])
            out.append((G.BN[b], '付け替え', f'{len(plan["steps"])-removed}マス開ける／{removed}マス外す'))
        elif plan['status'] == 'hold':
            out.append((G.BN[b], '要確認', '盤面の更新により手順を保留中です。'))
    return out

def pending_list(k):
    items = pending_items(k)
    if not items: return '<p class="pdok">素Lv・スティグマLv・現在の結晶での盤面はPvE案と一致しています。</p>'
    rows = []
    for category, name, detail in items:
        anchor = {'通常盤': 'board', **{G.BN[b]: slug for b, slug in specialboard.GROUP.items()}}.get(category)
        link_name = '盤面' if name == '要確認' else name
        label = f'<a href="#{k}-{anchor}">{E(link_name)}を見る</a>' if anchor else E(name)
        rows.append(f'<li><span class="pdk">{E(category)}</span><b>{label}</b><span>{E(detail)}</span></li>')
    return '<ul class="pdl">' + ''.join(rows) + '</ul>'

PEND_NOTE = (
    '公式データを2つの案と照合しています。戦闘力優先の配分を使うと差が残りますが、'
    'PvE案に合わせて戻す必要はありません。'
    '特化の選択・クイックスロットの配置・マクロはゲーム内で確認してください。'
)

# 当日の複数の案にまたがる照合記録。下の各キャラの比較は、更新時に公式値から作り直す。
RESPEC_RECORD = '''<details class="respec-record" id="respec-20261225">
<summary>12月25日の振り直し記録　<small>22:49時点</small></summary>
<p>通常盤は7人とも当時の目標位置と一致しました。スキルの素Lvも計154技を照合しました。</p>
<ul><li><b>にめいや</b>　16:49版の戦闘力案にある素Lvと通常盤36手の最終配置に一致。旧PvE手順の保留は、この36手の振り漏れを示すものではありません。スキル結晶は以前の383点に対し382点使用。差の1点だけで上げられる技はありません。</li>
<li><b>サブ6人</b>　実戦用の通常盤に一致。ネザカンからトリニエルまで、Nyrneiaは15手、にめは24手、あーぜまは18手、にめーやは54手、にめいあは23手、Azeymaは18手の最終配置を確認しました。</li>
<li><b>特別3盤</b>　7人とも実戦用の配置と一致しました。特別盤を戦闘力に寄せる別案は、Azeymaを除く6人で差が残りました。</li>
<li><b>にめいあ</b>　ジケル8行4列とスティグマ6技が20:07版の修正案どおりです。公式戦闘力は180,990から182,047に上がりました。</li></ul>
<p class="note">2026年12月25日22:28、22:32、22:49の公式データを照合した記録です。以降の変更は下のキャラ別比較に反映されます。</p>
</details>'''


def roster():
    # メインを先頭にし、サブキャラは従来の順序を保つ。
    return sorted(STATE, key=lambda key: key != "nimeiya")


@lru_cache(maxsize=None)
def power_plan(k):
    """同じ取得データからホームとキャラ別の表示を生成する。"""
    return cpplan.build(STATE[k], G._research_patch._opt(k)[2])


def portrait(k):
    return f'<span class="portrait" data-portrait="{k}" aria-hidden="true"></span>'


def copy_name_button(name, profile):
    server = profile.get("serverName") or "ユスティエル"
    short = "ユステ" if server == "ユスティエル" else server
    text = E(f"{name}[{short}]")
    return (f'<button type="button" class="copy-name" data-copy-name="{text}" '
            f'aria-label="{text} をコピー" title="{text} をコピー">{icon("copy")}<span>コピー</span></button>')


def level_label(profile):
    level = str(profile.get("characterLevel", ""))
    return f'<span>Lv.{level}</span>' if re.fullmatch(r"[1-9][0-9]*", level) else ""


def flagged_stigmas(st):
    """Lv0にもequip=1がある。ポイントを使った技のうち明示的な0だけを確認候補にする。"""
    rows = st.get('eq', {}).get('skill', {}).get('skillList') or []
    return {s['name']: s['skillLevel'] for s in rows
            if s.get('category') == 'Dp' and s.get('acquired') == 1 and s.get('equip') == 0
            and s.get('name') and isinstance(s.get('skillLevel'), int) and s['skillLevel'] > 0}


def slot_notice(k, st):
    flags = flagged_stigmas(st)
    if not flags:
        return ''
    slots = st['C'].get('lay', {}).get('boss', {}).get('slots', ())
    lines = []
    for name, level in flags.items():
        pos = next((pos for pos, _, names, *_ in slots if name in names), '')
        place = f'（配置例 <span style="white-space:nowrap">{E(pos)}</span>）' if pos else ''
        lines.append(f'<b>{E(name)} Lv{level}</b>{place}')
    return (f'<aside class="slot-notice"><strong>ゲーム内で枠を確認</strong>　{"、".join(lines)}'
            '<br>ポイントは振られています。情報室の装着値が0のため、スティグマ枠とクイックスロットを確認してください。'
            '登録済みなら変更は不要です。'
            f' <a href="#{E(k)}-boss-hotbar">配置例を見る {icon("arrow")}</a></aside>')


def pending_badge(k):
    if flagged_stigmas(STATE[k]):
        return '<span class="pdn">枠を確認</span>'
    items = pending_items(k)
    if any(name == '要確認' for _, name, _ in items):
        return '<span class="pdn">PvE保留</span>'
    n = len(items)
    if n:
        return f'<span class="pdn">PvE差 {n}件</span>'
    return f'<span class="pdn z">{icon("check")}PvE一致</span>'


def comparison(k):
    st = STATE[k]
    return (slot_notice(k, st)
            + '<div class="build-check"><h4>戦闘力優先（CP）</h4>'
            + cpview.allocation_check(k, st, power_plan(k))
            + '<h4>実戦用（PvE）</h4>'
            + pending_list(k)
            + f'<a href="#{k}-boss-changes">PvEの変更手順と結晶を見る {icon("arrow")}</a></div>')


def short_changes():
    """現在から実行できる変更だけを、CP全体案・PvEプリセットとは分けて表示する。"""
    targets = {
        'nimeiya': ('極寒の風と氷結を上げる', '氷結は通常の回しに加える必要はありません。火の印の追加ダメージは下がります。'),
        'azema': ('保護の光から高潔な気へ', '召喚が攻撃し続けた場合の試算です。保護の光の支援効果を優先するなら現状維持。'),
        'nime': ('アリエルでPvEダメージ増幅を取る', 'ボス防御力30とPvE防御力30を手放します。'),
        'nimeya': ('アリエルでクリティカルを上げる', 'クリティカル抵抗が10下がります。対人戦で耐久を優先するなら現状維持。'),
        'nimeia': ('マルクタンでクリティカルを上げる', 'HP100、ガード5、クリティカル抵抗5を手放します。'),
        'azeyma': ('分身から全力へ', '分身の威勢強化を失います。分身の追加攻撃や暴走中の差は試算に含みません。'),
    }
    rows = []
    for key, (title, note) in targets.items():
        st = STATE[key]
        result = shortplan.evaluate(key, st, G._research_patch._opt(key)[2])
        if not result:
            continue
        plan, steps = result
        if key == 'nime':
            level = next((s['d0'] for s in st['skills'] if s['name'] == '岩撃砕'), 0)
            if 16 <= level < 20:
                note += f' 岩撃砕は表示Lv{level}。連打するなら④⑤を選べます。'
        items = []
        for kind, name, change, delta in steps:
            unit = '個' if kind in ('外す', '開ける') else '点'
            action = '戻る' if delta > 0 else '使う'
            items.append(
                f'<li><span class="diff-target"><span class="pdk">{E(kind)}</span><b>{E(name)}</b></span>'
                f'<span class="diff-value">{E(change.replace(";", " ／ "))}</span>'
                f'<span class="diff-cost">{abs(delta)}{unit}{action}</span></li>'
            )
        impact = []
        if plan.gain:
            impact.append(f'<b>CP {plan.gain:+,}</b>')
        impact.append(f'<span>ボス {plan.boss:+.2f}%</span><span>雑魚 {plan.mob:+.2f}%</span>')
        rows.append(f'''<details class="diff-row" id="diff-{key}">
<summary>{portrait(key)}<b>{E(st["C"]["name"])}</b><span class="diff-title">{E(title)}</span>
<span class="diff-gain">{"".join(impact)}</span><small>{len(steps)}手</small>{icon("down")}</summary>
<div><ol>{"".join(items)}</ol><p class="note">{E(note)}</p></div></details>''')
    content = (f'<div class="change-list">{"".join(rows)}</div>' if rows else
               '<p class="pdok">今回の候補に、今の配分からそのまま実行できる変更はありません。</p>')
    return f'''<section id="diff" aria-labelledby="diff-title">
<h2 id="diff-title">振り直しの差分<small>2026-11-28 20:31 取得</small></h2>
<p class="note">今の装備と使用点でできる変更だけを表示。キャラを選ぶと手順が開きます。CPと火力は現在からの推定差です。</p>
{content}<p class="note">座標は上から行、左から列。下の<a href="#cp-overview">戦闘力優先</a>と<a href="#changes">PvEの全体案</a>は別の配分です。</p></section>'''


def pending_home():
    rows = []
    for k in roster():
        C = STATE[k]['C']
        rows.append(f'''<details class="change-row" id="changes-{k}">
<summary>{portrait(k)}<b>{E(C["name"])}</b><span class="row-class">{E(C["clsj"])}</span>
{pending_badge(k)}{icon("down")}</summary>
<div>{comparison(k)}</div></details>''')
    return f'''<section class="changes" id="changes"><h2>振り直しの確認</h2>
<p class="note">{PEND_NOTE}</p>{RESPEC_RECORD}<div class="change-list">{"".join(rows)}</div></section>'''


def pending_char(k):
    return panel(f'振り直しの確認 {pending_badge(k)}',
                 f'<p class="note">{PEND_NOTE}</p>' + comparison(k)
                 + '<p class="note"><a href="#respec-20261225">12月25日の振り直し記録を見る</a></p>',
                 'pending', f'{k}-pending')


PURP2 = [('boss', 'PvE兼用（対ボス・雑魚狩り）'), ('pvp', '表層PvP')]


def character_nav(k, name):
    sections = [('cp', '戦闘力', 'CP'), ('combo', '組み合わせ', '概要'), ('grow', '育成プラン', '育成'),
                ('pending', '振り直しの確認', '差分'), ('board', '盤面', '盤面'),
                ('boss', 'PvE兼用', 'PvE'), ('pvp', '表層PvP', 'PvP'), ('edit', '調整', '調整')]
    links = ''.join(f'<a href="#{k}-{key}" aria-label="{label}"><span>{label}</span><span>{short}</span></a>'
                    for key, label, short in sections)
    return f'''<nav class="jump" aria-label="{E(name)}のページ内移動">
<a class="return" href="#{k}">{portrait(k)}{E(name)}</a>{links}</nav>'''


def char_page(k):
    st = STATE[k]
    C = st['C']
    p = st['info']['profile']
    tabs = ''.join(f'<a class="ptab" data-tab="{pu}" href="#{k}-{pu}"><small>プリセット {i+1}</small>{label.split("（")[0]}</a>' for i, (pu, label) in enumerate(PURP2))
    tabs += f'<a class="ptab ed-t" data-tab="edit" href="#{k}-edit"><small>自由に試す</small>調整</a>'
    summ = re.sub(r'^\s*<p>戦闘力.*?</p>', '', G.char_summary(k), flags=re.S)
    board = G.board_section(k).replace('<h4>ディーヴァニオン（通常結晶）</h4>', '')
    if C.get('board_rule') and st['pnow']:
        board = board.replace('</h5>', f' <span class="gain">火力指数 {C["now_gain"]:+.2f}%</span></h5>', 1)
    edit = ED.edit_section(k).replace('class="preset p-edit"', 'class="preset p-edit" data-tab="edit"')
    edit = re.sub(r'<header class="ph">.*?</header>', '', edit, flags=re.S)
    rp = sys.modules.get("research_patch")
    combo = synergy.panel(st, rp._opt(k)[2], rp.SEL[k], picks, ico) if rp else ""
    return f'''<article class="char view" id="{k}" data-cls="{C["cls"]}">
<nav class="crumb" aria-label="現在位置"><a href="#top">ホーム</a><i>›</i><span>{E(C["clsj"])}</span><i>›</i><b>{E(C["name"])}</b></nav>
<header class="character-head">{portrait(k)}
<div><div class="job">{emb(C["cls"], 20)}{E(C["clsj"])}{level_label(p)}</div>
<div class="name-line"><h1>{E(C["name"])}</h1>{copy_name_button(C["name"], p)}</div>
<p>{E(C["role"])}　<a href="{E(C["url"])}" target="_blank" rel="noopener">公式プロフィール {icon("external")}</a></p></div>
<div class="character-power"><small>戦闘力</small><strong>{p["combatPower"]:,}</strong>
<a class="tu-entry" href="#{tuning.anchor(k)}" aria-label="{E(C['name'])}の装備調律">{icon("gem")}装備調律 ›</a></div></header>
{character_nav(k, C["name"])}
{panel("戦闘力優先", cpview.character(k, st, power_plan(k), svg_board, picks), "cp-guide", f"{k}-cp")}
{combo}
{growplan.panel(k, C["name"])}
{pending_char(k)}
{panel("キャラクター情報", D.char_head(k) + '<p class="note">素Lv・スティグマLv・ディーヴァニオン盤はPvEと表層PvPで共通です。</p>' + summ, "char-info")}
{panel("ディーヴァニオン", f'<p><a class="btn" href="#{k}-edit">盤ごとの育成・調整を開く →</a></p><p class="note">7盤のタブで1盤ずつ、次のマスを確認して取得できます。</p><details id="{k}-board-details"><summary>現予算案・振り直しの参考資料</summary>{board}</details>', "bdp", f"{k}-board")}
<nav class="ptabs" id="{k}-tabs" aria-label="プリセットと調整">{tabs}</nav>
{"".join(preset(k, pu, label) for pu, label in PURP2)}
{edit}
<p class="top"><a href="#{k}">↑ {E(C["name"])}の先頭</a><a href="#top">キャラクター一覧</a></p>
</article>'''


COMMON_LINKS = [('season2', 'シーズン2の変更点'), ('research', '計算方法と履歴'), ('rules', '前提と計算ルール'), ('gust', '疾風乱舞の扱い'),
                ('compare', 'にめ × にめーや'), ('rank', '通常4盤の上位調査'), ('special-rank', '特別3盤の上位調査'), ('src', '出典')]


def common_links():
    return '<nav class="ref-links" aria-label="資料の目次">' + ''.join(
        f'<a href="#{key}">{label}{icon("next")}</a>' for key, label in COMMON_LINKS
    ) + '</nav>'


def card(k):
    st = STATE[k]
    C = st['C']
    p = st['info']['profile']
    main = f'<span class="main-label">{icon("crown")}メイン</span>' if k == "nimeiya" else ''
    return f'''<article class="bc" data-cls="{C["cls"]}">
<div class="build-body">
<div class="art">{portrait(k)}{main}</div>
<div class="identity"><div class="name-line"><h3><a class="open-build" href="#{k}">{E(C["name"])}</a></h3>{copy_name_button(C["name"], p)}</div>
<div class="job">{emb(C["cls"], 20)}{E(C["clsj"])}{level_label(p)}</div></div>
<div class="power">{icon("power")}<span>戦闘力</span><strong>{p["combatPower"]:,}</strong></div>
<div class="crystals"><span>スキル {C["declared"]["skill"]}</span><span>スティグマ {C["declared"]["stig"]}</span><span>通常 {st["n0"]}</span></div>
</div>
<div class="card-foot"><a class="board-jump" href="#{k}-board" aria-label="{E(C['name'])}の盤面を確認">{boardstudy.short_label(st)}</a>
<a class="card-action" href="#changes-{k}" aria-label="{E(C["name"])}の戦闘力案・PvE案との差を確認">{pending_badge(k)}{icon("next")}</a></div>
</article>'''


def home():
    jobs = {st["C"]["cls"]: st["C"]["clsj"] for st in STATE.values()}
    options = ''.join(f'<option value="{key}">{E(title)}</option>' for key, title in jobs.items())
    return f'''<section class="view home on" id="top">
<header class="sky"><div>
<div class="eyebrow"><span></span>YUSTIEL · SEASON 2</div>
<h1>ビルドガイド</h1>
<p class="realm">ユスティエル <span>Global · AS</span></p>
<p class="last-read">{icon("clock")}最終更新 <time>2026-11-28 20:31</time> <small>JST</small></p>
<div class="check-links"><a class="cp-link" href="#diff">{icon("check")} 差分だけ見る {icon("down")}</a>
<a class="cp-link" href="#cp-overview">{icon("power")} 戦闘力の伸びしろ {icon("down")}</a>
<a class="cp-link" href="#changes">CP・PvEと比較 {icon("down")}</a></div>
</div></header>
<section aria-labelledby="roster-title">
<div class="roster-bar">
<h2 id="roster-title">キャラクター<span id="shown" aria-live="polite">{len(STATE)}</span></h2>
<div class="roster-controls">
<label class="job-filter">{icon("filter")}<select id="jobFilter" aria-label="クラスで絞り込み">
<option value="">すべてのクラス</option>{options}</select>{icon("down")}</label>
<div class="layout" role="group" aria-label="表示形式">
<button type="button" data-layout="grid" aria-label="カード表示" title="カード表示">{icon("grid")}</button>
<button type="button" data-layout="list" aria-label="リスト表示" title="リスト表示">{icon("list")}</button></div></div></div>
<div class="bcs">{"".join(card(k) for k in roster())}</div>
</section>
{short_changes()}
{cpview.home(STATE, roster(), power_plan)}
{synergy.home(STATE)}
{pending_home()}
<section class="references"><h2>共通資料</h2>{common_links()}</section>
</section>'''


def topbar():
    links = ''.join(f'<a href="#{k}" data-v="{k}">{portrait(k)}<b>{E(STATE[k]["C"]["name"])}</b>'
                    f'<small>{E(STATE[k]["C"]["clsj"])}</small></a>' for k in roster())
    nav = ''.join(f'<a href="#{key}" data-v="{key}">{icon(glyph)}{label}</a>'
                  for key, glyph, label in [('tuning', 'gem', '装備調律'), ('pets', 'paw', 'ペット理解度'), ('common', 'book', '共通資料')])
    return f'''<header class="topbar"><div class="topbar-inner">
<a class="brand" href="#top" aria-label="AION 2 ホーム">{LOGO}<span>AION <b>2</b></span></a>
<nav class="gnav" aria-label="メインメニュー">
<a href="#top" data-v="top">{icon("home")}ホーム</a>
<details class="switch"><summary>{icon("users")}<span>キャラ<span>クター</span></span><b class="switch-now"></b>{icon("down")}</summary>
<div>{links}</div></details>{nav}</nav>
{updater.HTML}</div></header>{updater.PANEL}'''


APP = Path(__file__).resolve().parent
SITE_CSS = (APP / "site.css").read_text(encoding="utf-8")
SITE_JS = (APP / "site.js").read_text(encoding="utf-8")


FAVICON_LINK = f'<link rel="icon" type="image/svg+xml" href="{FAVICON}">'


def offline_assets(html):
    """自前の埋め込みアイコンだけを許し、他の外部読み込みを検出する。"""
    if html.count(FAVICON_LINK) != 1:
        return False
    return not re.search(r'<(script|link|img)\b[^>]*\b(src|href)\s*=',
                         html.replace(FAVICON_LINK, ''), re.I)


def page():
    chk('color-scheme: dark' in SITE_CSS, '暗色テーマに差し替え')
    bx = lambda f: re.sub(r'^<section id="([^"]+)">\s*<h2>(.*?)</h2>', r'<section class="pn" id="\1"><h3 class="pnh">\2</h3><div class="pnb">', f, count=1, flags=re.S).replace('</section>', '</div></section>')
    commons = [G.rules_section(), G.gust_section(), G.compare_section(), G.ranking_section(), G.sources_section()]
    common = ('<section class="view common" id="common"><nav class="crumb"><a href="#top">ホーム</a><i>›</i><b>共通資料</b></nav>'
              '<h1>共通資料</h1>' + common_links() + ''.join(bx(f) for f in commons) + '</section>')
    data = json.dumps(ED.build_data(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    rp = sys.modules.get("research_patch")
    characters = [STATE[k]['C'] for k in roster()]
    gear = ''.join(tuning.view(STATE[k], rp._opt(k)[2] if rp else None, characters) for k in roster())
    pages = {k: char_page(k) for k in STATE}
    body = home() + ''.join(pages.values()) + gear + pet_guide.view(STATE) + common
    chk('回転撃・疾風の権能・滅火を早く再使用できる' not in body
        and '2人とも現装備に疾風乱舞のオプションは0' not in body
        and E(SPEC['CHANTER']['疾風乱舞'][4]) in body,
        '疾風乱舞の特化⑤は現行の効果を使い、装備補正を固定しない')
    for k in STATE:
        chk(gear.count(f'data-tu-character="{k}"') == 1
            and f'class="tu-entry" href="#{tuning.anchor(k)}"' in pages[k]
            and f'data-tu-next="{k}"' in pages[k],
            f'{k} 本人の装備調律とビルドからのリンク')
        chk(body.count(f'id="{k}-cp"') == 1 and f'href="#{k}-cp"' in body,
            f'{k} 戦闘力優先の配分とホームからのリンク')
    return f'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script>document.documentElement.classList.add('js')</script>
<meta name="color-scheme" content="dark"><meta name="theme-color" content="#0c0f18">
{FAVICON_LINK}
<title>AION2 ユスティエル {len(STATE)}キャラ ビルドガイド（2026-11-28）</title>
<style>{art_css(STATE)}{ICON_CSS}{SITE_CSS}{NODE_CSS}{tuning.CSS}{pet_guide.CSS}{synergy.CSS}{boardstudy.CSS}{cpview.CSS}</style>
{growplan.CSS}{boardview.CSS}</head><body>{SYM_DEFS}{SYMBOLS}
{topbar()}<main>{body}</main>
<div id="copy-status" role="status"></div>
<dialog id="copy-manual" aria-labelledby="copy-label">
<form method="dialog">
<div class="dialog-heading"><h2 id="copy-label">キャラ名をコピー</h2>
<button class="btn settings" aria-label="閉じる">{icon("cross")}</button></div>
<p class="note">自動でコピーできませんでした。下の文字列を選択してコピーしてください。</p>
<input readonly autofocus aria-label="サーバー名付きのキャラ名">
</form></dialog>
<script type="application/json" id="aion-data">{data}</script><script>{ED.JS}</script><script>{synergy.JS}</script><script>{tuning.JS}</script><script>{pet_guide.JS}</script>
{updater.JS}{growplan.JS}{boardview.JS}<script>{SITE_JS}</script></body></html>'''


def post(html_):
    html_ = D.post(html_)
    # 凡例: 白1・緑2・青3・橙4
    html_ = html_.replace('　N=ノーマル1・R=レア2・L=レジェンド3・U=ユニーク4結晶（太枠はスキル／ユニーク）</p>', GRADE_LG + '</p>')
    chk(html_.count('class="lgg"') >= 4, f'盤面の凡例に 白1・緑2・青3・橙4（{html_.count(chr(99)+"lass="+chr(34)+"lgg")}件）')
    html_ = html_.replace('ノーマル1・レア2・レジェンド3・ユニーク4', '白（ノーマル）1・緑（レア）2・青（レジェンド）3・橙（ユニーク）4')
    chk('レア2' not in html_ and 'レジェンド3' not in html_, '旧凡例の残りなし')
    L = lambda sym, c: f'<svg class="lgi {c}" viewBox="0 0 10 10" aria-hidden="true"><use href="#{sym}" width="10" height="10"/></svg>'
    for a, b in (('<span class="lg st">★</span>中央（開始）', '中央の紋章＝開始'), ('<span class="lg op">N</span>取得済み', L('nd-N', 'op') + '取得済み（琥珀枠）'),
                 ('<span class="lg ad">1</span>今回追加（数字＝取得順）', L('nd-Nd', 'ad') + '開ける（青枠・手順番号）'),
                 ('<span class="lg rm">×</span>今回外す', L('nd-N', 'rm') + '外す（赤い点線・手順番号）'), ('<span class="lg cl">N</span>未取得', L('nd-Nd', '') + '未取得')):
        chk(a in html_, f'凡例の置換: {b[-12:]}'); html_ = html_.replace(a, b)
    return html_

GLT = {'Common': 'N', 'Rare': 'R', 'Legend': 'L', 'Unique': 'U'}
GRADE_LG = ('<span class="lgg">マスの色＝必要な結晶：<span class="lg gN">N</span>白 1　<span class="lg gR">R</span>緑 2　<span class="lg gL">L</span>青 3　<span class="lg gU">U</span>橙 4'
            '（太枠はスキルLv／ユニーク）</span>')

# 調整タブの盤面にも等級色
ED.JS = ED.JS.replace('<span class="lg cl">N</span>未取得</p>', '<span class="lg cl">N</span>未取得' + GRADE_LG.replace("'", "\'") + '</p>')
ED.JS = ED.JS.replace('${n[2]}・${n[3]}結晶', "${({N:'白',R:'緑',L:'青',U:'橙'})[n[2]]}・${n[3]}結晶")
ED.JS = ED.JS.replace("if(n[4]===1)cl+=' sk';", "if(n[4]===1)cl+=' sk';if(n[2]&&!/rm2|st/.test(cl))cl+=' g'+n[2];")

# ---------- 盤面マスを画像に（参考サイトと同じ等級スプライト・中央は職の紋章） ----------
NDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'nodes')
def _b64(filename):
    return base64.b64encode((Path(NDIR) / filename).read_bytes()).decode()
SYMS = {}
for _g, _n in (('N', 'common'), ('R', 'rare'), ('L', 'legend'), ('U', 'unique')):
    SYMS[f'nd-{_g}'] = (_b64(f's_{_n}.webp'), 64); SYMS[f'nd-{_g}d'] = (_b64(f's_{_n}_disabled.webp'), 64)
for _c in ('TEMPLAR', 'CHANTER', 'CLERIC', 'SORCERER', 'RANGER'):
    _f = f's_{_c.lower()}.webp'   # 画像が無い職（ソーサラー・レンジャー）はチャンターの中央画像で代用
    SYMS[f'nd-{_c}'] = (_b64(_f if os.path.exists(os.path.join(NDIR, _f)) else 's_chanter.webp'), 96)
SYMS['nd-FIGHTER'] = (_ICSS[ICON[('FIGHTER', '連撃')]], 64)
SYM_DEFS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
            + ''.join(f'<symbol id="{i}" viewBox="0 0 {s} {s}"><image href="data:image/webp;base64,{d}" width="{s}" height="{s}"/></symbol>' for i, (d, s) in SYMS.items())
            + '</defs></svg>')

def svg_board(k, b, S_base, added=(), removed=(), title='', *, step_order=None):
    B = STATE[k]['B'][b]; cls = STATE[k]['C']['cls']
    r0 = min(r for r, c in B); r1 = max(r for r, c in B); c0 = min(c for r, c in B); c1 = max(c for r, c in B)
    cs = 32; pad = 16; Wd = pad + (c1 - c0 + 1) * cs + 2; Ht = pad + (r1 - r0 + 1) * cs + 2
    addn = {q: i for i, bb, q in added if bb == b}; rem = {q for bb, q in removed if bb == b}
    plan = STATE[k]['special'][b] if b > 4 else STATE[k].get('pnow')
    moves = (plan or {}).get('steps', ()) if rem else ()
    order = {q: i for i, (board, q, _, _) in enumerate(moves, 1) if board == b}
    restored = {}
    if step_order is not None:
        scoped = [(i, q, cost) for i, (board, q, cost) in enumerate(step_order, 1) if board == b]
        order = {q: i for i, q, cost in scoped if cost < 0}
        by_pos = {}
        for i, q, cost in scoped:
            by_pos.setdefault(q, []).append((i, cost))
        for q, marks in by_pos.items():
            removed_at = next((i for i, cost in marks if cost < 0), None)
            added_at = next((i for i, cost in marks if cost > 0 and removed_at is not None and i > removed_at), None)
            if removed_at is not None and added_at is not None:
                restored[q] = (removed_at, added_at)
    out = [f'<svg viewBox="0 0 {Wd} {Ht}" class="board" role="img" aria-label="{E(title)}">']
    out += [f'<text x="{pad + (c - c0) * cs + cs / 2}" y="11" class="ax">{c}</text>' for c in range(c0, c1 + 1)]
    out += [f'<text x="7" y="{pad + (r - r0) * cs + cs / 2 + 4}" class="ax">{r}</text>' for r in range(r0, r1 + 1)]
    for (r, c), n in sorted(B.items()):
        x = pad + (c - c0) * cs; y = pad + (r - r0) * cs; g = GLT.get(n['grade'], '')
        hint = ''
        if n['type'] == 'Start': cl, lab, sym = 'st', '', f'nd-{cls}'
        elif (r, c) in restored:
            cl, lab, sym = 'redo', '', f'nd-{g}'
            removed_at, added_at = restored[(r, c)]
            t = (f'<text class="rm-step" x="{x + cs / 2}" y="{y + 13}">{removed_at}</text>'
                 f'<text class="ad-step" x="{x + cs / 2}" y="{y + 27}">{added_at}</text>')
            hint = f'・{removed_at}手目に一時解除し{added_at}手目に戻す'
        elif (r, c) in addn: cl, lab, sym = 'ad', str(addn[(r, c)]), f'nd-{g}d'
        elif (r, c) in rem: cl, lab, sym = 'rm', str(order.get((r, c), '×')), f'nd-{g}'
        elif (r, c) in S_base: cl, lab, sym = 'op', '', f'nd-{g}'
        else: cl, lab, sym = 'cl', '', f'nd-{g}d'
        if cl != 'redo':
            t = f'<text x="{x + cs / 2}" y="{y + cs / 2 + 5}">{lab}</text>' if lab else ''
        out.append(f'<g class="{cl}" data-row="{r}" data-col="{c}"><use href="#{sym}" x="{x + 1}" y="{y + 1}" width="{cs - 2}" height="{cs - 2}"/>'
                   f'<rect class="fr" x="{x + 1.5}" y="{y + 1.5}" width="{cs - 3}" height="{cs - 3}" rx="4"/>{t}'
                   f'<title>{r}行{c}列 {"中央（開始）" if cl == "st" else f"{G.COST[n["grade"]]}結晶 " + E(G.eff(n))}{hint}</title></g>')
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
svg.board .redo text{font-size:11px}svg.board .redo .rm-step{fill:#fca5a5!important}svg.board .redo .ad-step{fill:#bfdbfe!important}
svg.board .redo rect.fr{stroke:var(--amb)!important;stroke-width:2.2!important}
svg.board text.ax{font-size:10px;fill:var(--mut)!important;stroke:none}
svg.board g:hover use{filter:brightness(1.3)}
svg.lgi{width:20px;height:20px;vertical-align:-5px;margin:0 4px 0 8px;border-radius:4px}svg.lgi.op{outline:2px solid var(--amb)}svg.lgi.ad{outline:2px solid var(--blu)}svg.lgi.rm{outline:2px dashed var(--rm);opacity:.6}
.legend .lg.op{background:#1d2638;border:2px solid var(--amb)}
'''

if __name__ == '__main__':
    chk('function svg(b){\n    const cur=new Set(C.plans.cur[b]),O=S.open[b],N=BD[b]' in ED.JS and "sym='nd-'+C.cls" in ED.JS, '調整タブの盤面を画像マスに置換')
    chk(_OLD_LG not in ED.JS and 'lgg' in ED.JS, '調整タブの凡例を画像に置換')
    chk(len(SYMS) == 8 + len(EMB), f'盤面画像 {len(SYMS)}種（等級4×取得/未取得＋職{len(EMB)}）')
    chk("U:'橙'" in ED.JS and 'lgg' in ED.JS, '調整タブの等級表示・凡例')
    chk(all(G.COST[g] == c for g, c in (('Common', 1), ('Rare', 2), ('Legend', 3), ('Unique', 4))), '結晶数 白1・緑2・青3・橙4')
    out = post(page())
    ids = re.findall(r'\bid="([^"]+)"', out); hrefs = {h for h in re.findall(r'href="#([^"]+)"', out) if "${" not in h}
    chk(len(ids) == len(set(ids)), f'id重複なし（{len(ids)}件）')
    chk(hrefs <= set(ids), f'ページ内リンク {len(hrefs)}件（欠け {sorted(hrefs - set(ids))}）')
    chk(offline_assets(out), '外部読み込みなし（オフライン可）')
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
