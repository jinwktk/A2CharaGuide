# -*- coding: utf-8 -*-
# 2026-11-29 再リサーチの反映（aion2-guides.info 各職ページ 2026-11-27更新 / gaming.tools）。gen を読み込む前に import する
import gdata, builds
import stigsel as SS
P, STIG, SP = gdata.P, gdata.STIG, gdata.SP
# ---------- 取得した公式データから「現在の値」を読み直す（更新ツールで取り直しても検算が合うように） ----------
import json as _j, os as _os, re as _re, collections as _co
from bd import load as _ld, opened as _op, COST as _COST
SETTINGS = _j.load(open('settings.json', encoding='utf-8')) if _os.path.exists('settings.json') else {}
STIG_OWNED = {'nyr': 109, 'azema': 84, 'nime': 102, 'nimeya': 76, **SETTINGS.get('stig_owned', {})}   # スティグマの所持点数（本人確認の値。settings.json で上書き）
def _gear(k):
    c = _co.Counter()
    for f in _os.listdir('items'):
        if f.startswith(k + '_'):
            for x in _j.load(open('items/' + f, encoding='utf-8')).get('subSkills') or []: c[x['name']] += x['level']
    return c
for _C in builds.CHARS:
    _k = _C['k']; _eq = _j.load(open(f'{_k}_equip.json', encoding='utf-8'))['skill']['skillList']
    _C['stig_now'] = {x['name']: x['skillLevel'] for x in _eq if x['category'] == 'Dp' and x['skillLevel'] > 0}
    _used = sum(gdata.STIG_COST[min(20, v)] for v in _C['stig_now'].values())
    _B = {b: _ld(_k, b) for b in range(1, 7)}; _S = {b: _op(_B[b]) for b in _B}
    _sp = lambda bs: sum(_COST[_B[b][q]['grade']] for b in bs for q in _S[b] if _B[b][q]['type'] != 'Start')
    _bb: _co.Counter[str] = _co.Counter()
    for b in range(1, 5):
        for q in _S[b]:
            if _B[b][q]['type'] == 'SkillLevel':
                for e in _B[b][q]['effectList']:
                    _match = _re.match(r'(.+) \+(\d+)$', e['desc'])
                    if not _match:
                        raise ValueError(f'{_k} 盤{b} {q} のスキルLvを確認できません')
                    _bb[_match.group(1)] += int(_match.group(2))
    _g = _gear(_k); _base = {x['name']: x['skillLevel'] - _bb.get(x['name'], 0) - _g.get(x['name'], 0) for x in _eq if x['category'] != 'Dp'}
    _sk = sum(gdata.SKILL_COST.get(v, 0) for v in _base.values())
    _C['declared'] = dict(skill=_sk, stig=max(STIG_OWNED.get(_k, 0), _used), normal=_sp((1, 2, 3, 4)), asfel=_sp((6,)))
    _bc = _C.get('base_change') or {}
    if any(_base.get(n) != a for n, (a, b_) in _bc.items()): _C['base_change'] = {}   # 素Lvの付け替え案は、前提が変わっていたら取り下げる

def setp(cls, name, boss=None, mob=None, pvp=None):
    a, b, c = P[cls][name]; P[cls][name] = (boss or a, mob or b, pvp or c)
# --- テンプラー（PvE: mattshew 準拠 / PvP: SolAshur 準拠）
setp('TEMPLAR', '審判', boss=[3, 5, 1, 4, 2], mob=[3, 5, 1, 4, 2])   # 2026-12-12: inven 12/11更新の ①③⑤（3つ目をHP吸収に）
setp('TEMPLAR', '猛烈な一撃', boss=[5, 3, 4, 2, 1])   # 2026-12-12: inven 12/11更新の ③⑤（Lv16止め）
setp('TEMPLAR', '懲罰', boss=[3, 5, 2, 4, 1], pvp=[2, 3, 5, 4, 1])
setp('TEMPLAR', '連続乱打', boss=[4, 5, 3, 2, 1], pvp=[2, 3, 5, 4, 1])
setp('TEMPLAR', '庇護の一撃', boss=[1, 5, 3, 4, 2])
setp('TEMPLAR', '殲滅', boss=[3, 4, 1, 2, 5], pvp=[3, 4, 5, 2, 1])
setp('TEMPLAR', '捕獲', boss=[1, 4, 2, 5, 3])
setp('TEMPLAR', '衝撃解除', boss=[3, 5, 2, 4, 1])
setp('TEMPLAR', 'シールド強打', pvp=[3, 4, 1, 5, 2])
# --- チャンター
setp('CHANTER', '岩撃砕', boss=[4, 5, 1, 3, 2], mob=[4, 5, 1, 3, 2])   # ユーザーの判断でCDなしを優先。3つ目（Lv20）は inven 12/11更新の ①④⑤ に合わせてHP吸収
setp('CHANTER', '突進撃破', boss=[4, 5, 3, 1, 2], mob=[4, 5, 3, 1, 2], pvp=[3, 5, 4, 1, 2])   # 2026-12-12: inven 12/11更新の ④⑤
setp('CHANTER', '衝撃解除', boss=[3, 4, 5, 1, 2], mob=[3, 4, 5, 1, 2], pvp=[3, 4, 5, 1, 2])   # 2026-12-12: inven 12/11更新の ③④（Lv12止め）
setp('CHANTER', '波動撃', boss=[4, 2, 5, 1, 3], pvp=[2, 3, 5, 4, 1])
setp('CHANTER', '震動砕', boss=[1, 2, 4, 3, 5], mob=[1, 2, 4, 3, 5])
setp('CHANTER', '回転撃', mob=[1, 3, 5, 4, 2], pvp=[4, 5, 2, 1, 3])
setp('CHANTER', '百裂撃', mob=[3, 5, 4, 1, 2])
setp('CHANTER', '裂波撃', boss=[4, 3, 5, 1, 2], pvp=[2, 4, 1, 5, 3])   # 2026-12-12: inven 12/11更新の ③④
setp('CHANTER', '快癒の呪文', boss=[1, 5, 2, 4, 3], mob=[1, 5, 2, 4, 3], pvp=[1, 4, 2, 5, 3])   # 2026-12-12: inven 12/11更新の ①②⑤
# --- クレリック（PvE: Lucia / Whelps / Kaeria、ソロ: gaming.tools）
setp('CLERIC', '断罪', boss=[4, 5, 2, 3, 1], mob=[4, 2, 5, 1, 3], pvp=[4, 5, 2, 3, 1])
setp('CLERIC', '霹靂', boss=[3, 5, 4, 2, 1], pvp=[2, 3, 5, 1, 4])
setp('CLERIC', '神聖な気', boss=[3, 5, 4, 2, 1])
setp('CLERIC', '大地の裁き', boss=[2, 4, 3, 5, 1], mob=[3, 1, 2, 5, 4], pvp=[2, 4, 5, 3, 1])
setp('CLERIC', '審判の雷', boss=[2, 1, 5, 4, 3], mob=[2, 5, 1, 4, 3])
setp('CLERIC', '治癒の光', boss=[1, 4, 5, 3, 2], mob=[1, 4, 5, 2, 3])
setp('CLERIC', '快癒の光輝', boss=[3, 5, 4, 2, 1])
setp('CLERIC', '再生の光', boss=[3, 5, 2, 1, 4], pvp=[3, 5, 1, 2, 4])
setp('CLERIC', '苦痛の連鎖', boss=[4, 5, 2, 3, 1], mob=[4, 5, 2, 3, 1], pvp=[4, 3, 1, 2, 5])
setp('CLERIC', '弱化の烙印', boss=[2, 4, 5, 3, 1], mob=[2, 4, 5, 3, 1], pvp=[2, 3, 4, 5, 1])
setp('CLERIC', '衝撃解除', pvp=[3, 4, 5, 1, 2])
STIG['TEMPLAR']['処刑の剣'] = ['CD-15s', '5s間「隙」付与', '確定クリティカル', '衝撃系へのダメージ+50%', '（Lv25の特化は未開放）']; SP['処刑の剣'] = [3, 1, 4, 2, 5]
STIG['CHANTER']['粉砕撃'] = ['CD-15s', '5s間「隙」付与', '確定クリティカル', '衝撃系へのダメージ+50%', '（Lv25の特化は未開放）']; SP['粉砕撃'] = [3, 1, 4, 2, 5]
STIG['CLERIC']['免罪'] = ['CD-30s', 'デバフ全除去', 'HP5%追加回復', '持続回復', '（Lv25の特化は未確認）']
SP['免罪'] = [3, 2, 1, 4, 5]
SRC = 'aion2-guides.info（2026-11-27更新）'
N: dict[str, dict] = {
 'nyr': dict(
   stig_plan={'神の懲罰': 0, '挑発': 15, '破滅のシールド': 10, '高潔の甲冑': 15, '戦場の旗': 10, '保護のシールド': 3},
   equip=dict(boss=['挑発', '高潔の甲冑', '戦場の旗', '保護のシールド', '破滅のシールド'],
              mob=['破滅のシールド', '戦場の旗', '高潔の甲冑', '挑発', '保護のシールド'],
              pvp=['破滅のシールド', '神の懲罰', 'ネザカンのシールド', '高潔の甲冑', '挑発']),
   future_note='攻撃系ユニーク（戦闘速度・再使用時間・ダメージ増幅・クリダメ増幅・多段ヒット）は取得済み。次は防御ユニークか、捕獲・シールド突撃の+1マス。',
   notes=dict(
     boss=f'再リサーチ（{SRC}・mattshew）: タンクは「挑発をできるだけ早く15、高潔の甲冑15、戦場の旗10」が先。4枠目は保護のシールド（最終20）、破滅のシールドは5〜10で足りる。神の懲罰は使わない構成なので0にして、その点を挑発と甲冑へ回す。特化は審判・懲罰・連続乱打・猛烈な一撃を16・20で入れ替える（下のカード）。',
     mob='ソロは神の懲罰・ネザカンのシールドを使う構成（SolAshur）もあるが、どちらも点数が要る。タンク優先の配分のまま、破滅のシールド10（ガード+200）・旗・甲冑で狩る。破滅15の「撃破でCD初期化」は無くなる点に注意。',
     pvp='表層はLvが正規化される。サイトの1対1は 処刑の剣・神の懲罰・破滅のシールド・ネザカンのシールド＋二重鎧（処刑の剣と二重鎧は特化データ未収録のため、ここでは取得済みの5つを表示）。')),
 'nime': dict(
   stig_plan={'滅火': 5, '不敗のマントラ': 20, '疾走のマントラ': 5, 'マルクタンの怒り': 1, '疾風の権能': 7},
   equip=dict(pvp=['不敗のマントラ', '守護の祝福', 'マルクタンの怒り', '疾走のマントラ', '遮断の権能']),
   future_note='主力4つ（岩撃砕・撃破砕・回転撃・百裂撃）は盤面+4済み。次は震動砕・突進撃破・打撃砕の+1マスと攻撃力・クリティカルのマス。',
   notes=dict(
     boss=f'再リサーチ（{SRC}・Grobs/WallyJTV）: 「何より先に不敗のマントラを20」。疾風の権能は5で起動、マルクタンの怒りはPvEでは1で十分、疾走のマントラは10より上げない。5枠目は守護の祝福（未取得。入手したら滅火の5点をそのまま回す）。滅火はグロッキーのあるボス用に5だけ残す。',
     mob='ソロ専用の構成は出典に無いので対ボスと同じ配分。回転撃はCD-5s＋少ないほど+20%、百裂撃は少ないほど+12%＋多段。',
     pvp='表層はLv20に正規化。サイトのソロは 不敗・守護の祝福・マルクタン・集中防御・疾走。集中防御は、にめは取得済み、にめーやは未取得なので、2人共通の表層プリセットでは使いません。')),
 'nimeya': dict(
   stig_plan={'滅火': 5, '不敗のマントラ': 15, '疾走のマントラ': 5, 'マルクタンの怒り': 10, '疾風の権能': 10},
   equip=dict(pvp=['不敗のマントラ', '守護の祝福', 'マルクタンの怒り', '疾走のマントラ', '遮断の権能']),
   notes=dict(
     boss='スティグマは今の配分のまま（変更なし）。75点の範囲で全通りを火力計算（対ボスと雑魚狩りの平均）で比べた結果、今の配分は最良の案と1.5%差でほぼ最適。最良は「不敗15・疾風の権能15・疾走5、滅火とマルクタンは0」（+1.54%）だが、攻撃スティグマ2枠が空になるので採らない。出典の「不敗を最優先で20」は75点では届かず、18で止めると特化が増えないため計算上は−0.45%。次に点が増えたら疾風の権能を15（クリティカル+200）へ。',
     mob='ソロ専用の構成は出典に無いので対ボスと同じ配分。',
     pvp='表層はLvが正規化。サイトのソロは 不敗・守護の祝福・マルクタン・集中防御・疾走。')),
 'azema': dict(
   stig_plan={'権能爆発': 0, '増幅の祈り': 10, '大地の懲罰': 15, '破滅の声': 0, '高潔な気': 11, '保護の光': 5, '免罪': 5},
   equip=dict(boss=['大地の懲罰', '増幅の祈り', '高潔な気', '保護の光', '免罪'],
              mob=['大地の懲罰', '増幅の祈り', '高潔な気', '保護の光', '免罪'],
              pvp=['増幅の祈り', '保護の光', 'ユスティエルの権能', '破滅の声', '免罪']),
   future_note='橙の攻撃系・攻撃力とクリティカルのマスを先に。弱化の烙印・苦痛の連鎖は現状のLvで足りる（Whelpsの実値13/12）。',
   notes=dict(
     boss=f'再リサーチ（{SRC}・Lucia/Whelps/Kaeria）: 権能爆発0・大地の懲罰15は出典どおり。20にする順は 大地の懲罰 → 増幅の祈り → 保護の光。破滅の声はPvEの5枠に入らないので0にし、5枠目は免罪（11/25パッチ。15以上で本領、今は5）。PTにチャンターがいるなら保護の光は外して召喚復活に（マントラと重ならないため）。',
     mob='ソロも同じ5つ。大地の裁きはMP回復＋多段、神聖な気は広域化。',
     pvp='表層はLvが正規化。増幅の祈り・保護の光・ユスティエルの権能・破滅の声・免罪（フィールドでは免罪の代わりに召喚復活も）。')),
  'nimeiya': dict(
   stig_plan={'元素強化': 20, '遅延爆発': 20, '火の障壁': 20, '冷気暴風': 20, '氷河強打': 16},
   equip=dict(pvp=['元素強化', '遅延爆発', '火の障壁', '冷気暴風', '鋼鉄のバリア']),
   notes=dict(
     boss='上位ソーサラー7人と同じ形（元素強化・遅延爆発・火の障壁・冷気暴風をLv20、5枠目を16）。343点はすでに上限まで使っている。',
     mob='雑魚狩りも同じ5つ。炎系を軸にし、氷結連携は必要な場面だけ使う。',
     pvp='表層はLvが正規化。上位の対人寄りの人は5枠目に鋼鉄のバリア。')),
}
for C in builds.CHARS:
    u = N.get(C['k'])
    if not u: continue
    C['stig_plan'] = u['stig_plan']; C['equip'] = {**C['equip'], **u['equip']}
    if u.get('future_note'): C['future_note'] = u['future_note']
    C['notes'] = u['notes']
# 配置表の文言を新しい装着に合わせる
def rep(cls, purs, a, b):
    for pu in purs:
        gdata.LAYOUT[cls][pu] = [tuple(x.replace(a, b) if isinstance(x, str) else x for x in row) for row in gdata.LAYOUT[cls][pu]]
        gdata.MACROS[cls][pu] = [m.replace(a, b) for m in gdata.MACROS[cls][pu]]
rep('TEMPLAR', ('boss', 'mob'), '神の懲罰', '保護のシールド')
rep('CLERIC', ('boss', 'mob'), '破滅の声', '免罪')
def fix(cls, pu, name, row):
    gdata.LAYOUT[cls][pu] = [((r[0],) + row) if r[1] == name else r for r in gdata.LAYOUT[cls][pu]]
fix('TEMPLAR', 'boss', '保護のシールド', ('保護のシールド', 'C バフ', 5, '大技の前にPTへ（手動でもよい）'))
fix('TEMPLAR', 'mob', '保護のシールド', ('保護のシールド', 'C バフ', 1, '被ダメージが重い時'))
fix('CLERIC', 'boss', '免罪', ('免罪', 'D 手動', 4, '大きな回復が要る時'))
fix('CLERIC', 'mob', '免罪', ('免罪', 'D 手動', 3, 'HPが減った時'))
gdata.MACROS['CLERIC']['mob'] = [m.replace('神聖な気②（広域）と免罪を群れの中心に。', '神聖な気②（広域）を群れの中心に。免罪は回復用に手動。') for m in gdata.MACROS['CLERIC']['mob']]
TOP_HTML = '''<section class="pn" id="topcmp"><h3 class="pnh">上位プレイヤーとの比較と見直し（2026-12-12）</h3><div class="pnb">
<p>4キャラとユスティエルの戦闘力上位17人（テンプラー5・チャンター6・クレリック6、戦闘力25〜31万）の公式データを同じ日に取り直して比べ、スティグマの上げる順と特化を見直しました。</p>
<ul>
<li><b>スティグマ点:</b> 4キャラは Nyrneia 148・にめ 139・にめーや 116・あーぜま 133。上位は17人中15人が343点（Lv20を4つ＋Lv16を1つ）、2人が300点（Lv20を4つ）。上位は点が余っているので「何を使うか」は参考になるが、「少ない点でどれから上げるか」は読み取れない。上げる順は攻略記事とこのガイドの判断。</li>
<li><b>テンプラー:</b> 破滅のシールド20が4/5人。高潔の甲冑16・ネザカンのシールド20・保護のシールド・二重鎧20が各3/5人（対人寄りの人が多い）。PvE寄りの1人は 神の懲罰・挑発・破滅のシールド・戦場の旗が20、高潔の甲冑16。Nyrneia は今の「15を4つ＋挑発」のまま、次に増えた点を破滅のシールド20へ。</li>
<li><b>チャンター:</b> 不敗のマントラ20が6/6人、守護の祝福が6/6人（16〜20）、マルクタンの怒り20と疾風の権能20が5/6人、疾走のマントラは3/6人。上げる順を 不敗20 → 疾風15 → マルクタン10 → 疾走10 → 疾風20 に変更（これまでは疾走が先）。守護の祝福は2人とも未取得。</li>
<li><b>クレリック:</b> 大地の懲罰20が6/6人、増幅の祈り20が5/6人、ユスティエルの権能20と救援が4/6人、保護の光20と高潔な気20は3/6人。あーぜまは保護の光を15に戻し、大地の懲罰を20にする（同じ点数）。</li>
<li><b>特化（チャンター・テンプラー）:</b> inven「스킬 특화 · 스티그마 우선 순위 (모든 클래스)」（2026-12-11更新）に合わせた。チャンターは日本版の効果文と番号が一致することを確認済み: 岩撃砕 ①④⑤（3つ目をHP吸収に）、回転撃 ①③⑤、撃破砕 ③④⑤、百裂撃 ③⑤、打撃砕 ③④、突進撃破 ④⑤、快癒の呪文 ①②⑤、衝撃解除 ③④、裂波撃 ③④。目標の表示Lvは 岩撃砕・回転撃・撃破砕・快癒の呪文が20、百裂撃・打撃砕が16。テンプラーは効果文が一致した 審判 ①③⑤・猛烈な一撃 ③⑤ だけ反映（懲罰などは記事の読み取りと日本版の効果文が合わず、そのまま）。</li>
<li><b>特化（クレリック）:</b> 12月12日の比較時点では資料間の番号不一致から変更を見送りました。12月14日に日本語の効果文を基準に見直し、苦痛の連鎖は④⑤②（Lv12〜15は④②、Lv16〜19は④⑤）、弱化の烙印は②④⑤をPvEの優先順にしました。</li>
<li><b>スキルLv:</b> 主力は4キャラとも素Lvがほぼ上限。上位との表示Lvの差（岩撃砕20.5に対し にめ18・にめーや14、審判20.4に対し17、断罪20.3に対し15）は装備のスキルLvオプションの差。</li>
<li><b>パッシブ:</b> 上位が低くこちらが高いもの: チャンターの激怒の呪文（上位平均6.8、こちら14・16）、テンプラーの庇護のシールド（4に対し12）・守護の印章（9.8に対し15）。上位はその分が 攻撃準備・風の約束、鉄壁防御・激昂 に入っている。</li>
<li><b>盤（通常4盤）:</b> 4キャラとも366点、上位は全員416点。上位が共通で取っていてこちらに無いマス: Nyrneia＝鉄壁防御+4・HP強化+3・ダメージ耐性3%、にめ＝生命の祝福+3・ダメージ耐性3%、あーぜま＝弱化の烙印と苦痛の連鎖を各+2。上位がほとんど取っていないマス: にめの波動撃+4（上位平均1.0）、あーぜまの稲妻乱射+4（4/6人が0）。12月12日の試算では、あーぜまの苦痛の連鎖がLv16になった時に④を外す並びとなり、火力指数が−5.7%になっていました。12月14日に日本語効果を基準として④を維持する並びへ修正済みです。現予算案は火力計算、将来案は上位共通マスを優先してから残りを火力計算で選びます。</li>
<li><b>アリエル盤・アスフェル盤:</b> アリエルは4キャラとも0点、上位は17人中16人が180点。アスフェルは36点に対し上位56〜146点。</li>
<li><b>確かでない点:</b> 上位は戦闘力順で、対人向けのマス（PvP防御力・生存意志など）を多く取っている。韓国の記事はスティグマLv25前提の版で、日本版とは進み方が違う。特化の番号はチャンター以外、ゲーム内の効果文と照合できていない。</li>
</ul></div></section>'''
RESEARCH_HTML = TOP_HTML + '''<section class="pn" id="research"><h3 class="pnh">再リサーチと計算し直し（2026-11-29）</h3><div class="pnb">
<p>各職の最新ガイドと、ダメージ計算式の検証記事を読み直し、推奨を計算し直しました。</p>
<ul>
<li><b>プリセットの数:</b> 対ボスと雑魚狩りを「PvE兼用」1つにまとめ、表層PvPと合わせて2つにしました。スティグマの装着とLvは元から共通で、特化はスキルごとに平均の火力が高い方の並びを採っています。</li>
<li><b>職別ビルド:</b> aion2-guides.info の各職ページ（2026-11-27更新・11/25パッチ反映、PvE／PvPタブ）と aion2.gaming.tools のエンドゲームビルド。</li>
<li><b>変えたところ（テンプラー）:</b> 審判・懲罰・連続乱打・猛烈な一撃・庇護の一撃の特化を、Lv16・20で入れ替える並びに修正。</li>
<li><b>変えたところ（チャンター）:</b> 岩撃砕は貫通砕＋再使用時間なし（実際に使った感触で、CDなしの方が強いという判断。このガイドの計算は「CDなしは1.5秒に1回」の仮定で、確定クリティカルの方が少し上に出る。2026-12-12 から、3つ目が選べるLv20では韓国の最新記事に合わせてHP吸収）、突進撃破はチャージを取らない並びに修正。疾風乱舞は使わない。守護の祝福は未取得のため計算の対象外（入手したら5枠目の候補）。</li>
<li><b>変えたところ（クレリック）:</b> 断罪・霹靂・神聖な気・大地の裁き・回復スキルの特化を出典の並びに修正。</li>
<li><b>スティグマの装着とLv:</b> 11月29日は火力計算で選び直しましたが、その後に方針を更新しました。12月12日は上位プレイヤーと攻略記事を比較し、12月14日は実際の操作感、日本語効果、役割を優先して5枠と上げる順を確定しています。火力指数の最良案は比較用であり、現在の5枠を自動で置き換えません。表層PvPはLv20に正規化し、取得済みの5枠だけで組んでいます。</li>
<li><b>ダメージ計算式:</b> Xで紹介された式は kanonxo「Aion 2 PVE Guide」（韓国の検証動画が元）と同じ形。調整タブの計算は、Globalの戦闘ログで検証された aion2maps「How damage works」の形に合わせています。<br>
攻撃力 ＝ ((武器＋装備の攻撃力) × (1＋武器ダメージ増幅) × (1＋封魂石) ＋ 追加攻撃力) × (1＋攻撃力増加) ＋ PvE・ボス攻撃力<br>
ダメージ ＝ (攻撃力 × スキル係数 − (防御 − 貫通) × 0.1) × (1 ＋ ダメージ増幅 ＋ PvE・ボス増幅 − 相手の耐性) × クリティカル × 強打 ＋ 多段ヒット分</li>
<li><b>確度が低い点:</b> クリティカル率の換算（(クリティカル − 抵抗) ÷ 10 %、上限50%）とボスの防御・耐性は検証者1人のログが元。多段ヒットの入り方、完璧の追加分は未確定。スティグマの効果は火力指数に入れていません。</li>
<li><b>スキルLv・特化・スティグマの効果:</b> スキルとスティグマのLv別の威力（固定ダメージ＋攻撃力の○%）、効果時間、再使用時間は、aion2.gaming.tools のスキル詳細ページから読み取りました（スキル36・連続スキル9・パッシブ30・スティグマ39）。
<ul><li>使う回数: 再使用時間のある技は「1÷再使用時間」回、基本攻撃は残りの時間で連続スキルまで出すとした目安。</li>
<li>特化: 表示Lv8・12・16・20で選ぶ分を自動で適用。多段ヒット+50%／必ず多段、確定クリティカル、少ないほど+12〜20%（単体）、免疫対象+100%（ボス）、再使用時間の短縮、他スキルの再使用短縮、断罪のクリティカル時リセット、神聖な気の発射速度・持続、対象の防御・耐性ダウンを数値化。</li>
<li>スティグマ: 用途ごとのおすすめ5枠のうちLv1以上のもの。攻撃スティグマのダメージ、不敗のマントラ・保護の光のPvE増幅、疾風の権能の戦闘速度・再使用短縮、増幅の祈りの攻撃力、高潔な気の攻撃、大地の懲罰の「断罪が確定クリ」などを、効果時間÷再使用時間の割合で反映。Lv5・10・15・20の特化も反映。</li>
<li>ヒット数: サイトの表示は1ヒット分の値で、連続乱打3・撃破砕2・共鳴砕5・百裂撃2・破裂撃2・波動撃2・滅火3・神の懲罰3 などは複数ヒット。合計値（questlog の表示と一致）で計算。神聖な気は5ヒット。</li>
<li>持続ダメージ: 苦痛の連鎖・弱化の烙印は命中時の1.25倍、大地の懲罰は1倍、破滅の声は2.6倍を、持続中の合計として加算（questlog のスキルデータ。1回分か合計かは未検証のため、合計として控えめに扱う）。特化の「持続+3秒」は×1.3、「間隔半減」は×1.5、大地の懲罰Lv20の「持続+10秒」は×2。</li>
<li>行動にかかる時間: 懲罰と霹靂は最大チャージ（1.5秒）を含めて2行動ぶん。特化の「スキル速度+20〜30%」はその技にかかる時間を短くして、空いた時間を基本攻撃に回すとして計算。</li>
<li>審判の雷の特化「天罰+1回」は天罰をもう1回。処刑の剣・粉砕撃の特化は 再使用−15秒／隙付与／確定クリティカル／衝撃系へ+50%。</li>
<li>戦場の旗: 効果中、防御力（装備の合計）の1.5%が攻撃力に加わるとして計算。Lv15の特化で×1.2。比率は韓国版のプレイヤー計測で、0.57%とする計測もあり確度は低い。</li>
<li>仮定で置いた数値。岩撃砕の貫通砕は元スキルの1.5倍（プレイヤー記述）、そのほかの特化で追加される連続スキル（暴風砕・威嚇の猛打・激動砕）は元スキルの50%、「追加ダメージ」は+20%、再使用なしの技は1.5秒に1回（審判は3秒に1回）。</li>
<li>弱化の烙印②の防御低下は80%維持と仮定。苦痛の連鎖の耐性低下は10秒間・再使用20秒のうち80%を活用する前提で、戦闘全体の40%に適用。基本のPvE5%・PvP2.5%に④でPvE10%・PvP5%を追加し、②は持続ダメージだけを延長する扱いです。</li>
<li>まだ入っていないもの: 懲罰の特化「持続ダメージ」（量が不明）、衝撃系の相手への追加ダメージ（ボスには入らない前提）、放電の発動率、通常スキルの詠唱・モーション時間（どのデータベースにも無い）、回復・補助の効果。</li></li></ul></li>
<li><b>12月16日のPvE方針</b>　にめいやは炎系を軸にし、氷鎖・氷結・氷結爆発は通常の回しと盤面の追加候補から外します。チャンターの5枠目は、にめがガード用の集中防御、にめーやが滅火です。どちらも実戦での使い方を優先しました。<a href="https://aion2.gaming.tools/ja/skills/18140000" target="_blank" rel="noopener noreferrer">集中防御の特化と必要Lv（AION 2 Global Database）</a></li>
<li><b>盤面の推奨:</b> 現予算案は火力計算（対ボスと雑魚狩りの平均・期待値）で求めます。スキルLvの効果も計算に入れています。12月12日以降の将来案は、上位が共通で取る耐久・役割マスを先に開け、残りを火力計算で選びます。</li>
<li><b>出典で食い違う点:</b> テンプラーの破滅のシールドは、タンク向け（5のまま）とソロ・PvX向け（15で撃破時リセット）で評価が割れます。12月14日の判断では破滅のシールドをLv15以上で維持し、挑発・戦場の旗・高潔の甲冑・神の懲罰と組み合わせます。</li>
</ul></div></section>'''

# ---------- 盤面の推奨を火力計算で求め直す（boardopt） ----------
import plans as PL, boardopt as BO, refbuild as RB
from bd import load
_OPT = {}
import fx as FXM, json as _json
FX = FXM.build(gdata)
# 氷結連携は必要な時だけ使う。通常の試算と追加マスの探索で同じ方針を使う。
FX['SORCERER']['optional_pve'] = ['氷鎖', '氷結', '氷結爆発']
for _mode in ('boss', 'pve'):
    _sorc = FX['SORCERER']
    _sorc['rot'][_mode] = [n for n in _sorc['rot'][_mode] if n not in _sorc['optional_pve']]
ROT = {c: FX[c]['rot'] for c in FX}
_nn = {C['k']: C['declared']['normal'] for C in builds.CHARS}
EXTRA = {'nimeya': max(20, _nn['nime'] - _nn['nimeya'])}  # にめーやは にめ と同じ結晶数にそろえた時の案
def _opt(k):
    if k not in _OPT:
        C = next(C for C in builds.CHARS if C['k'] == k)
        eqj = _json.load(open(f'{k}_equip.json', encoding='utf-8'))
        cur = {x['name']: x['skillLevel'] for x in eqj['skill']['skillList'] if x['category'] == 'Dp'}
        _OPT[k] = BO.optimize(k, C['cls'], {b: load(k, b) for b in range(1, 7)}, EXTRA.get(k, BO.FUTURE_EXTRA), X=FX[C['cls']],
                              stg={**{n: 0 for n in cur}, **C['stig_plan']}, equip=C['equip']['boss'], stig_cur=cur, prio=RB.TOP_NODES.get(C['cls'], ()))
    return _OPT[k]
def _build_all():
    for C in builds.CHARS: PL.PLANS[C['k'] + '_now'] = _opt(C['k'])[0]
    return PL.PLANS
PL.build_all = _build_all
PL.future = lambda k, base_plan, adds: _opt(k)[1]
# ---------- 対ボスと雑魚狩りを1つにまとめる（PvE兼用）: スキルごとに、対ボス向け・雑魚狩り向けの特化の並びのうち平均の火力が高い方を採る ----------
from bd import opened as _opened
HYB: dict[str, dict[str, str]] = {}
UNUSED: dict[str, dict[str, float]] = {}
KEEPROT = {'打撃砕'}   # 打撃砕は岩撃砕を使えるようにする役目があるので外さない
for _cls in FX:
    _C0 = next(C for C in builds.CHARS if C['cls'] == _cls); _M = _opt(_C0['k'])[2]; _S0 = {b: _opened(_M.B[b]) for b in _M.B}
    _X = FX[_cls]; _keep = _M.equip; _M.equip = [n for n in _C0['stig_now'] if _C0['stig_now'][n] > 0]
    _b = {m: _M.ev(_S0, mode=m, stg=_M.stig_cur) for m in ('boss', 'pve')}
    _sc = lambda: sum(_M.ev(_S0, mode=m, stg=_M.stig_cur) / _b[m] for m in ('boss', 'pve'))
    HYB[_cls] = {}
    for _n in list(P[_cls]):
        _a, _bm, _pv = P[_cls][_n]; _h = _a
        if _n in _X['act'] and _a != _bm:
            _res = []
            for _cand in (_a, _bm):
                _X['pref']['boss'][_n] = _X['pref']['pve'][_n] = _cand; _res.append(_sc())
            _h = _bm if _res[1] > _res[0] + 1e-9 else _a
            HYB[_cls][_n] = '雑魚狩り向け' if _h is _bm else '対ボス向け'
        if _n in _X['act']: _X['pref']['boss'][_n] = _X['pref']['pve'][_n] = _h
        P[_cls][_n] = (_h, _h, _pv)
    # 使わない方が火力が上がる技を、回し（火力計算）から外す。CDなしの連打技は少しでも上がれば、CD技は+2%を超えたら外す
    UNUSED[_cls] = {}
    while True:
        _base = _sc(); _best = None
        for _n in sorted(set(_X['rot']['boss']) | set(_X['rot']['pve'])):
            if _n in KEEPROT: continue
            _kp = {m: _X['rot'][m] for m in ('boss', 'pve')}
            for m in _kp: _X['rot'][m] = [x for x in _kp[m] if x != _n]
            _d = (_sc() / _base - 1) * 100
            for m in _kp: _X['rot'][m] = _kp[m]
            if _d > (2.0 if _X['act'][_n]['cd'] else 0.05) and (_best is None or _d > _best[1]): _best = (_n, _d)
        if not _best: break
        UNUSED[_cls][_best[0]] = _best[1]
        for m in ('boss', 'pve'): _X['rot'][m] = [x for x in _X['rot'][m] if x != _best[0]]
    _M.equip = _keep
_OPT.clear()

# ---------- 装着するスティグマとLvを火力計算で選び直す ----------
SEL = {}
# 同職で共通の取得済み候補を使い、にめのガード枠だけは本人の取得状況で選ぶ。
SAME: dict[str, list[builds.Character]] = {}
for C in builds.CHARS: SAME.setdefault(C['cls'], []).append(C)
ACQUIRED = {C['k']: SS.acquired(C['k']) for C in builds.CHARS}
SHARED = {c: [n for n in ACQUIRED[v[0]['k']] if all(n in ACQUIRED[x['k']] for x in v)] for c, v in SAME.items() if len(v) > 1}
for C in builds.CHARS:
    _acq = ACQUIRED[C['k']]
    _bud = max(C['declared']['stig'], sum(gdata.STIG_COST[min(20, v)] for v in C['stig_now'].values()))
    _plan = RB.plan(C['cls'], _bud, _acq, gdata.STIG_COST, key=C['k'])
    _allowed = SHARED.get(C['cls'])
    if '集中防御' in _plan and _allowed is not None:
        _allowed = [n for n in _acq if n in _plan]
    r = SS.choose(C, _opt(C['k'])[2], only=_allowed, fixed=_plan)
    SEL[C['k']] = r
    # 装着のみのLv1が「他の技を使えるようにする」スティグマ（マルクタンの怒り→岩撃砕）なら、毎回使った場合との差を出しておく
    _gt = ''
    _M2 = _opt(C['k'])[2]; _X2 = _M2.X
    for _n in [n for n in r['idle'] if n in FXM.gate_sources(_X2, 'boss')]:
        _S2 = {b: _opened(_M2.B[b]) for b in _M2.B}; _kp = _M2.equip; _M2.equip = list(r['stg']); _v = []
        for _f in (0, 1): _X2['gate_lv1'] = _f; _v.append(sum(_M2.ev(_S2, mode=m, stg=r['stg']) for m in ('boss', 'pve')))
        _X2['gate_lv1'] = 0; _M2.equip = _kp; _w = _X2['gate'][next(t for t in _X2['gate'] if _n in _X2['gate'][t])]
        _tg = next(t for t in _X2['gate'] if _n in _X2['gate'][t])
        _gt += (f'{_n}は使うと{_w[_n]:g}秒だけ{_tg}が撃てますが、Lv1のまま再使用ごとに使った場合の火力指数は {(_v[1] / _v[0] - 1) * 100:+.2f}%（{_n}と{_tg}の2手ぶん、主力の連打が減るため）。ほぼ同じなので、使っても使わなくても構いません。')
    order = sorted(r['stg'], key=lambda n: -r['stg'][n])
    C['stig_plan'] = {**{n: 0 for n in C['stig_now']}, **r['stg']}
    C['equip'] = {**C['equip'], 'boss': order, 'mob': order}
    lv = '・'.join(f'{n}{r["stg"][n]}' for n in order)
    drop = '、'.join(r['dropped']) or 'なし'
    _rf = RB.REF[C['cls']]; _o = r['opt']; _olv = '・'.join(f'{n}{_o["stg"][n]}' for n in sorted(_o['stg'], key=lambda n: -_o['stg'][n]))
    _personal = ''
    if '集中防御' in order:
        _personal = 'ガードを確保するため、5枠目は集中防御を残します。敵の攻撃に合わせて手動で使います。'
    elif C['cls'] == 'CHANTER':
        _personal = '5枠目は滅火を使います。'
    elif C['cls'] == 'SORCERER':
        _personal = '炎系を優先し、氷鎖・氷結・氷結爆発は通常の回しに含めません。装着するスティグマ5枠は維持します。'
    txt = (_personal + f'上位プレイヤーのビルドを参考に、取得済みの中から所持{r["budget"]}点で配分しました。{lv}（{r["used"]}点使用）。'
           f'方針: {_rf["rule"]}。出典: {_rf["src"]}。外れるもの: {drop}。'
           f'このガイドの火力計算では、今の装着とLvから火力指数 {r["gain"]:+.2f}%（計算上の最良案は {_olv} で {_o["gain"]:+.2f}%）。'
           '火力計算に出ない効果（敵対値・被ダメージ・行動力回復・PTへの効果）は数字に入っていません。'
           + (f'{"・".join(r["fillers"])} は火力に出ない効果のスティグマです。' if r['fillers'] else '')
           + (f'{"・".join(r["idle"])} はLv1の枠埋め。Lv1の攻撃スティグマはダメージが低いので回しに入れず、必要な場面だけ手動で使います。' if r['idle'] else '') + _gt
           + 'PvE兼用ではこの5枠を使います。表層PvPではLv20に正規化されるため、表層用の5枠へ装着を切り替えます。特化はスキルカードのとおり。')
    C['notes'] = {**C.get('notes', {}), 'boss': txt, 'mob': txt}
for _c, _v in SAME.items():
    _shared_slots = [set(SEL[x['k']]['stg']) for x in _v]
    _required = 4 if _c == 'CHANTER' and '集中防御' in SEL['nime']['stg'] else 5
    assert len(set.intersection(*_shared_slots)) >= _required, ('同職の共通枠が不足', _c, _shared_slots)
_OPT.clear()
BOARD_RULE = ('盤面の推奨は火力計算（対ボスと雑魚狩りの平均・期待値）で求めています。現予算案は「火力に効かない末端のマス（' + '{rm}' + '）を外し、その結晶で伸びが一番大きいマスへ付け替える」、'
              '将来案は「結晶が+{ex}増えたら、まず上位プレイヤーが共通で取っているマス（{top}）を近い順に開け、残りを道のりの結晶も含めて1結晶あたりの伸びが大きい順に開ける」です。'
              'クリティカル率は0%にも上限50%にも張り付いていない前提（25%付近）で計算。スキルLv・特化・スティグマ（推奨のLvと対ボスの装着）の効果も入れています。スキルLvのマスとユニークは外しません。')
for C in builds.CHARS:
    now, fut, _m = _opt(C['k']); C['board_now'] = C['k'] + '_now'
    C['board_rule'] = BOARD_RULE.format(top='・'.join(x.rstrip(' +') for x in RB.TOP_NODES[C['cls']]), ex=EXTRA.get(C['k'], BO.FUTURE_EXTRA), rm='・'.join(x.split(' ')[0] for x in BO.REMOVABLE[C['cls']]))
    C['optional_pve'] = _m.X.get('optional_pve', [])
    if C['optional_pve']:
        C['board_rule'] = '炎系を優先します。氷鎖・氷結・氷結爆発を新たに開ける経路と、そのための迂回は提案しません。' + C['board_rule']
    C['now_gain'] = now['gain'] if now else 0
    C['future_note'] = (f'上位プレイヤーと同じマス: {"・".join(n + (f"×{v}" if v > 1 else "") for n, v in _co.Counter(BO.eff(_m.B[b][p]) for b, p in fut["top"]).items())}。' if fut['top'] else '') + f'火力指数 {fut["gain"]:+.2f}%（PvE兼用）。' + ('' if fut['addcost'] == EXTRA.get(C['k'], BO.FUTURE_EXTRA) else f'{fut["addcost"]}結晶で、残りは次の候補に届かないため温存。')

# ---------- 配置表のスティグマ行とマクロの説明を、選び直した装着に合わせる（キャラ別） ----------
_MA = {c: {pu: gdata.MACROS[c][pu][0] for pu in ('boss', 'mob')} for c in ('TEMPLAR', 'CHANTER', 'CLERIC', 'SORCERER')}
# スティグマごとの行（縦列, 対ボスの説明, 雑魚狩りの説明, 種類: buff=先に使う / atk=再使用ごとに当てる / tog=常時ON / man=手動）
SLIB = {
 '挑発': ('C 敵対値', '開幕・タゲが外れた時', '単体の強敵に', 'buff'), '破滅のシールド': ('B 火力', '開幕の突進。審判が3s使える', '突進＋転倒。審判が3s使える', 'atk'),
 '戦場の旗': ('C バフ', 'CD毎', 'CD毎', 'buff'), '高潔の甲冑': ('C バフ', '戦闘前に。2分持続', '狩り開始前', 'buff'),
 '処刑の剣': ('B 火力', 'CD毎。当てると5s防御−30%。直後に審判・殲滅', '群れの中心で。4体まで', 'atk'),
 '神の懲罰': ('B 火力', 'CD毎。範囲3ヒット＋気絶。グロッキー量50', '群れの中心で。範囲3ヒット＋気絶', 'atk'),
 '保護のシールド': ('C バフ', '大技の前に', '被ダメージが重い時', 'man'), 'ネザカンのシールド': ('C 支援', '味方が集中攻撃を受けた時', '被ダメージが重い時', 'man'),
 '疾風の権能': ('C バフ', '開幕と、バーストに合わせる', '群れに入る直前', 'buff'), 'マルクタンの怒り': ('B 火力', 'CD30s。直後3sは岩撃砕', 'CD毎', 'atk'),
 '滅火': ('B 火力', 'CD毎。範囲3ヒット＋転倒。グロッキー量50', '4体以上まとめた時', 'atk'), '粉砕撃': ('B 火力', 'CD毎。突進。当てると5s防御−30%', '強い個体に。突進で距離も詰める', 'atk'),
 '集中防御': ('D 手動', '大きな攻撃を受ける直前にガード', '敵の攻撃が重なる時にガード', 'man'),
 '不敗のマントラ': ('C トグル', '常時ON（入れっぱなし）', '常時ON', 'tog'), '疾走のマントラ': ('C トグル', '常時ON', '常時ON（移動速度）', 'tog'),
 '大地の懲罰': ('C 維持', '切らさない。持続ダメージ付き', '強い個体に', 'atk'), '増幅の祈り': ('C バフ', 'CD毎・バースト時', 'CD毎', 'buff'),
 '高潔な気': ('C バフ', '戦闘前に召喚', '狩り開始前', 'buff'), '権能爆発': ('B 火力', 'CD60s。グロッキー量50', '強い個体に', 'atk'),
 '保護の光': ('C トグル', '常時ON（チャンターの不敗と重複しない）', '常時ON', 'tog'), '破滅の声': ('B 火力', 'CD毎。20秒の持続ダメージ付き', '群れの中心で', 'atk'),
 '免罪': ('D 手動', '大きな回復が要る時', 'HPが減った時', 'man'),
}
_TAIL = {
 ('TEMPLAR', 'boss'): ['開幕は懲罰を3段まで溜めて放つ（溜め1.5秒）。ボスの背中をPT側へ向ける。'],
 ('TEMPLAR', 'mob'): ['群れの移動: 捕獲③は撃破でCD初期化。最後の1体を倒す前に次の群れへ。'],
 ('CHANTER', 'boss'): ['疾風乱舞は登録しない（共通の資料の検証を参照）。'],
 ('CHANTER', 'mob'): list(gdata.MACROS['CHANTER']['mob'][1:]),
 ('CLERIC', 'boss'): ['回復（手動）: 再生の光は常時維持。治癒の光はHPが一番低い味方に自動で飛ぶ。大技の直後は快癒の光輝。'],
 ('CLERIC', 'mob'): ['神聖な気②（広域）を群れの中心に。回復は治癒の光と快癒の光輝で。'],
}
SLIB.update({
 '元素強化': ('C バフ', '地獄の火炎の前。火・水属性攻撃力アップ', '群れに入る直前', 'buff'), '遅延爆発': ('B 火力', '地獄の火炎の直前。4秒後に爆発', 'CD毎。群れの中心に', 'atk'),
 '火の障壁': ('B 火力', 'CD毎。足元に置く持続ダメージ', '4体まとめてから', 'atk'), '冷気暴風': ('B 火力', 'CD毎。持続ダメージ', '4体まとめてから', 'atk'),
 '氷河強打': ('B 火力', 'CD毎', 'CD毎', 'atk'), '神聖爆発': ('B 火力', 'CD毎', 'CD毎', 'atk'),
 '鋼鉄のバリア': ('D 手動', '大技を受ける前に', '囲まれた時', 'man'), '氷雪の甲冑': ('D 手動', '被ダメージが重い時', '囲まれた時', 'man'), '冬眠': ('D 手動', '危ない時の緊急回避', '危ない時', 'man'),
})
_TAIL[('SORCERER', 'boss')] = ['ボスの開幕（手動）: 元素強化 → 集中の祈願 → 冬の束縛 → 遅延爆発 → 地獄の火炎（3段溜め）。冬の束縛③の増幅5秒と遅延爆発の4秒に、地獄の火炎を重ねます。火の障壁・冷気暴風はボスが範囲内に留まる時だけ置きます。']
_TAIL[('SORCERER', 'mob')] = ['敵をまとめて火の障壁と地獄の火炎を当てます。氷結連携は通常の回しから外し、足止めが必要な時だけ使います。']
SLIB['ユスティエルの権能'] = ('D 手動', '大技の前に。PTへバリア', '被ダメージが重い時', 'man')
MOVE = {'破滅のシールド', '粉砕撃'}   # 突進するスティグマは手動
PLAN = {
 'TEMPLAR': dict(m1=['審判', '衰弱の猛打', 'シールド強打', '連続乱打', '猛烈な一撃'], d='0.01s', n1='押しっぱなし。使える条件を満たしたものから出る（審判はシールド強打・庇護の一撃・破滅のシールドの後、衰弱の猛打はガード成功の後）',
   m2=['殲滅', '庇護の一撃'], L=[('懲罰', '3段まで溜めて放つ（溜め1.5秒）。雑魚は1段で可'), ('捕獲', '離れた敵・タゲが外れた敵の引き寄せ'), ('シールド突撃', '緊急回避の直後だけ使える')],
   R=[('衝撃解除', '気絶・転倒を受けた瞬間')],
   role={'猛烈な一撃': '敵対値とMP回復の平打ち。MPが切れる・タゲが安定しない時だけ、右の空きに置く'}),
 'CHANTER': dict(m1=['岩撃砕', '打撃砕', '岩撃砕', '百裂撃', '撃破砕'], d='0.1s', n1='押しっぱなし。岩撃砕は打撃砕・回転撃の後2〜3秒だけ使えるので、最優先で入れる',
   m2=['回転撃', '波動撃', '突進撃破', '裂波撃', '震動砕'], L=[], R=[('快癒の呪文', 'PTのHPが7割を切った時・デバフが付いた時'), ('衝撃解除', '気絶・転倒・つかみを受けた瞬間')],
   role={'撃破砕': 'MP回復の平打ち。MPが切れる時だけ、左の空きに置く', '突進撃破': '接近用。離されることが多い相手の時だけ、左の空きに置く',
         '裂波撃': 'ガード成功の後だけ使える', '震動砕': '緊急回避の直後だけ使える'}),
 'CLERIC': dict(m1=['苦痛の連鎖', '断罪', '弱化の烙印', '大地の裁き', '審判の雷'], d='0.1s', n1='押しっぱなし。苦痛の連鎖は再使用ごとに入れ、弱化の烙印を維持。耐性低下中は断罪（CD3秒）を優先',
   m2=['神聖な気'], L=[('霹靂', '3段チャージ。手が空いた時に')], R=[('再生の光', 'PT戦闘中は維持'), ('治癒の光', '誰かのHPが7割を切った時'), ('快癒の光輝', '大技の後・デバフ解除'), ('衝撃解除', '気絶・転倒時')],
   role={'審判の雷': '雑魚4体以上をまとめた時の範囲用。使うなら連打マクロの最後の技と入れ替える'}),
 'SORCERER': dict(m1=['炎爆発', '極寒の風', '炎の槍', '炎の矢'], d='0.1s', n1='押しっぱなし。再使用が明けたものから出て、空きは炎の矢（→炸裂→烈火）で埋まる',
   m2=[], L=[('元素強化', '地獄の火炎の前に手動で使う'), ('集中の祈願', '元素強化の直後。攻撃力・戦闘速度を上げる'), ('冬の束縛', '③の増幅5秒を地獄の火炎に重ねる'), ('遅延爆発', '4秒後の爆発までに地獄の火炎を当てる')],
   R=[('地獄の火炎', '3段まで溜めて放つ（単独のキーに置く）'), ('', ''), ('', ''), ('衝撃解除', '気絶・転倒・氷結を受けた瞬間')],
   role={'火炎乱射': 'グロッキー中の相手にだけ使える。ボスがグロッキーになった時だけ空きに置く', '氷結爆発': '氷結中の相手にだけ使える（ボスは氷結しない）',
         '氷結': '氷結が入った時だけ氷結爆発へつなぐ。状態異常抵抗や免疫を確認', '氷鎖': '4体に鈍化。雑魚狩り用'}),
}
_CIRC = '①②③④⑤⑥'
def _seq(names, d): return f' → {d} → '.join(_CIRC[i] + n for i, n in enumerate(names))
def _fit(L, R):
    """左右4つずつに収める（あふれた分は反対側へ）"""
    L, R = list(L), list(R)
    while len(R) > 4 and len(L) < 4: L.append(R.pop())
    while len(L) > 4 and len(R) < 4: R.append(L.pop())
    assert len(L) <= 4 and len(R) <= 4, (L, R)
    return L, R
def _slots(L, macs, R):
    L, R = _fit(L, R); out = []
    for i in range(4): out.append((f'左{i + 1}', '手動', [L[i][0]] if i < len(L) else [], L[i][0] if i < len(L) else '（空き）', L[i][1] if i < len(L) else ''))
    for i in range(4):
        if i < len(macs): t, names, d, how = macs[i]; out.append((f'中{i + 1}', 'マクロ', names, f'{t}: ' + _seq(names, d), how))
        else: out.append((f'中{i + 1}', 'マクロ', [], '（空き）', ''))
    for i in range(4):
        name, how = R[i] if i < len(R) else ('', '')
        out.append((f'右{i + 1}', '手動', [name] if name else [], name or '（空き）', how))
    return out
def make_lay(C, pu):
    cls = C['cls']; eq = C['equip'][pu]; r = SEL[C['k']]; i = 1 if pu == 'boss' else 2; pl = PLAN[cls]; un = UNUSED[cls]
    L_ = lambda n: SLIB.get(n, ('C スティグマ', '再使用ごとに', '再使用ごとに', 'atk'))
    kind = lambda n: L_(n)[3]
    manual = {n for n, _ in pl['L'] + pl['R']}
    # 同職では共通の4枠を同じ順にし、キャラ固有の1枠は左2で手動使用する。
    group = SAME[cls]
    common = set.intersection(*(set(mate['equip'][pu]) for mate in group))
    personal = [n for n in eq if n not in common]
    eq = [n for n in group[0]['equip'][pu] if n in common]
    idle_count = _co.Counter(n for mate in group for n in SEL[mate['k']]['idle'])
    direct = [n for n in eq if idle_count[n] and n not in MOVE and n not in manual]
    buffs = [n for n in eq if kind(n) == 'buff' and n not in manual]
    atks = [n for n in eq if kind(n) == 'atk' and n not in MOVE and n not in direct and n not in manual]
    m1 = [n for n in pl['m1'] if n not in un]; m2 = [n for n in pl['m2'] if n not in un] + atks
    macs = [('連打マクロ', m1, pl['d'], pl['n1']), ('CD火力マクロ', m2, '0.1s', '再使用が明けるたびに押す（押しっぱなしでも可）。出せるものから出る')]
    L = [x for x in pl['L'] if x[0] not in un] + [(n, L_(n)[i]) for n in eq if n in MOVE]
    for n in direct:
        note = '枠埋めLv1。回しには入れず、必要な時だけ' if idle_count[n] == len(group) else 'Lv1は装着のみ。Lv2以上は再使用ごとに手動で使う'
        L.append((n, note))
    if len(buffs) >= 2: macs.append(('バフマクロ', buffs, '0.1s', '開幕と、再使用が明けるたびに。' + '／'.join(f'{n}: {L_(n)[i]}' for n in buffs)))
    else: L += [(n, L_(n)[i]) for n in buffs]
    for n in personal:
        how = 'Lv1は装着のみ。通常の回しでは使いません' if n in r['idle'] else L_(n)[i]
        L.insert(1, (n, how))
    R = list(pl['R']) + [(n, L_(n)[i]) for n in eq if kind(n) in ('man', 'tog')]
    slots = _slots(L, macs, R)
    placed = {n for s_ in slots for n in s_[2]}
    for n in C['equip'][pu]:
        assert n in placed, (C['k'], pu, n)
    off = [(n, f'外した方が火力指数 +{un[n]:.1f}%。' + pl['role'].get(n, '')) for n in sorted(un, key=lambda n: -un[n])]
    mac = ['並べ方: 左の4つと右の4つは手動、真ん中の4つがマクロです。攻めに使う手動技を左、守り・回復・常時ONを右に寄せています。']
    # ソーサラーは5手の手動順を _TAIL に一本化する。装着のみのLv1スティグマも開幕順には出さない。
    if cls != 'SORCERER':
        opening = [x[0] for x in L if (x[0] in eq and x[0] not in direct) or x[0] in ('懲罰', '霹靂')]
        mac.append('戦い方: ' + ('バフマクロ → ' if len(buffs) >= 2 else '') + ' → '.join(opening) + (' → ' if opening else '')
                   + '連打マクロを押しっぱなし。CD火力マクロは再使用が明けるたびに挟む。雑魚の群れでも同じ並びのまま使えます。')
    for n in direct:
        if n not in r['idle']:
            mac.append(f'{C["name"]}の{n}はLv{r["stg"][n]}。同職で配置をそろえるため、共通マクロの合間に手動で使います。')
    if off: mac.append('ホットバーに入れない技（火力計算で、使わない方が強いもの）: ' + '、'.join(n for n, _ in off) + '。理由は下の表。')
    for n in FX[cls].get('optional_pve', ()):
        off.append((n, '炎系を優先するため、通常のPvEでは使いません。'))
    if personal:
        mac.append(f'左2は{C["name"]}専用の手動枠です。{personal[0]}を置き、ほかの11枠とマクロは2人でそろえます。')
    mac.append('スティグマはクイックスロットに登録して初めて有効になります。マクロに入れたスティグマが有効にならない場合は、そのスティグマだけ左右の空きへ直接置いてください（マクロ内での扱いは未確認）。')
    if r['dropped']: mac.append('今回の選び直しで外したスティグマ: ' + '、'.join(r['dropped']) + '。')
    return dict(slots=slots, off=off, mac=mac + _TAIL[(cls, pu)])
for C in builds.CHARS:
    _lb = make_lay(C, 'boss')
    _lb['mac'] = _lb['mac'] + ['雑魚の群れを狩る時: ' + t for t in _TAIL[(C['cls'], 'mob')]]
    C['lay'] = {'boss': _lb, 'mob': make_lay(C, 'mob')}
    _hm = [n for n, v in HYB[C['cls']].items() if v == '雑魚狩り向け']
    _pre = ('対ボスと雑魚狩りを1つにまとめたPvE兼用のプリセットです。特化は、対ボス向けと雑魚狩り向けで並びが違うスキルについて、平均の火力が高い方を採りました'
            + (f'（雑魚狩り向けを採ったもの: {"・".join(_hm)}。ほかは対ボス向け）。' if _hm else '（すべて対ボス向けの並び）。'))
    _un = UNUSED[C['cls']]
    if _un: _pre += '使わない方が火力が上がる技（' + '・'.join(_un) + '）は回しとホットバーから外しています。'
    C['notes'] = {**C['notes'], 'boss': _pre + C['notes']['boss']}
    C['notes'] = {**C['notes'], **{pu: C['notes'][pu].replace('PvE兼用ではこの5枠を使います。', '配置表とマクロの説明も新しい装着に合わせています。PvE兼用ではこの5枠を使います。') for pu in ('boss', 'mob')}}

# ---------- 表層PvPの装着: 出典のPvP構成をLv20で比較し、取得済みの5枠だけを使う ----------
_MC = {c: gdata.MACROS[c]['pvp'][0] for c in ('TEMPLAR', 'CHANTER', 'CLERIC', 'SORCERER')}
PVP: dict[str, dict] = {
 'nyr': dict(equip=['破滅のシールド', '処刑の剣', '神の懲罰', 'ネザカンのシールド', '高潔の甲冑'],
   m=[('拘束マクロC', ['シールド強打', '殲滅', '審判'], '0.1s', '気絶が入ったら転倒へつなぐ'), ('仕掛けマクロ', ['破滅のシールド', '処刑の剣'], '0.1s', '突進で転倒 → 防御−30%。続けて拘束マクロC'), ('連打マクロ', ['衰弱の猛打', '連続乱打'], '0.01s', '押しっぱなし')],
   L=[('神の懲罰', '範囲気絶。固まった相手に'), ('捕獲', '後衛を引き寄せ'), ('庇護の一撃', '耐性バフ')], R=[('衝撃解除', '拘束を受けた瞬間。①生け捕りで反撃'), ('ネザカンのシールド', '味方が集中攻撃を受けた時'), ('高潔の甲冑', '戦闘前')],
   mac=[_MC['TEMPLAR'], '手動: 破滅のシールド（転倒）→ 処刑の剣（防御−30%）→ マクロC の順で畳みかける。神の懲罰は固まった相手への範囲気絶。衝撃解除は①生け捕りで反撃。',
        '挑発と拿捕は外した（拿捕は未取得）。萎縮での火力ダウンは使えなくなる。'],
   note='表層PvPの装着を選び直し: 出典（SolAshur）の1対1構成 処刑の剣・神の懲罰・破滅のシールド・ネザカンのシールド は4つとも取得済みなので採用。5枠目の二重鎧は未取得のため、取得済みの中からLv20の火力計算で伸びの大きい高潔の甲冑（激昂・侮辱の咆哮が1.5倍）を入れた。次点は挑発。'),
 'nime': dict(equip=['不敗のマントラ', 'マルクタンの怒り', '疾風の権能', '粉砕撃', '疾走のマントラ'],
   m=[('拘束マクロC', ['打撃砕', '波動撃', '岩撃砕'], '0.1s', '気絶から転倒・追撃につなぐ'), ('仕掛けマクロ', ['疾風の権能', '粉砕撃'], '0.1s', '戦闘速度+20% → 突進して防御−30%。続けて拘束マクロC'), ('連打マクロ', ['百裂撃', '撃破砕'], '0.1s', '押しっぱなし。百裂撃⑤でガード・回避無視')],
   L=[('マルクタンの怒り', '③治癒・薬-70%を敵ヒーラーに'), ('回転撃', '④封印'), ('突進撃破', '①衝撃系抵抗-20%を付けてから気絶'), ('震動砕', '緊急回避後に距離を詰める')], R=[('衝撃解除', '拘束を受けた瞬間'), ('快癒の呪文', '味方のデバフ解除'), ('不敗のマントラ', '常時ON'), ('疾走のマントラ', '常時ON')],
   mac=[_MC['CHANTER'], '手動: 疾風の権能 → 粉砕撃（防御−30%）→ マクロC。衝撃解除は拘束を受けたら即押し。マルクタンの怒りは敵ヒーラーに合わせる。',
        '結縛の烙印・遮断の権能・守護の祝福は未取得のため外した。入手したら守護の祝福を粉砕撃と入れ替えるのが先。'],
   note='表層PvPの装着を選び直し: 出典のソロ構成 不敗・守護の祝福・マルクタン・集中防御・疾走 のうち、取得済みは不敗・マルクタン・疾走の3つ。残り2枠は取得済みの中からPvP・全Lv最大の火力計算で、疾風の権能と粉砕撃（出典でも穴埋め候補）を入れた。次点は滅火。'),
 'nimeya': dict(equip=['不敗のマントラ', 'マルクタンの怒り', '疾風の権能', '滅火', '疾走のマントラ'],
   m=[('拘束マクロC', ['打撃砕', '波動撃', '岩撃砕'], '0.1s', '気絶から転倒・追撃につなぐ'), ('仕掛けマクロ', ['疾風の権能', '滅火'], '0.1s', '戦闘速度+20% → 範囲転倒。続けて拘束マクロC'), ('連打マクロ', ['百裂撃', '撃破砕'], '0.1s', '押しっぱなし。百裂撃⑤でガード・回避無視')],
   L=[('マルクタンの怒り', '③治癒・薬-70%を敵ヒーラーに'), ('回転撃', '④封印'), ('突進撃破', '①衝撃系抵抗-20%を付けてから気絶'), ('震動砕', '緊急回避後に距離を詰める')], R=[('衝撃解除', '拘束を受けた瞬間'), ('快癒の呪文', '味方のデバフ解除'), ('不敗のマントラ', '常時ON'), ('疾走のマントラ', '常時ON')],
   mac=[_MC['CHANTER'], '手動: 疾風の権能 → 滅火（転倒）→ マクロC。衝撃解除は拘束を受けたら即押し。マルクタンの怒りは敵ヒーラーに合わせる。',
        '結縛の烙印・遮断の権能・守護の祝福は未取得のため外した。'],
   note='表層PvPの装着を選び直し: 取得済みのスティグマはちょうど5つ（不敗・マルクタン・疾風の権能・滅火・疾走）なので、その5つを装着。出典のソロ構成にある守護の祝福・集中防御は未取得。PvP・全Lv最大の火力計算では、疾風の権能の伸びが一番大きい。'),
 'azema': dict(equip=['増幅の祈り', '保護の光', 'ユスティエルの権能', '破滅の声', '免罪'],
   m=[('回復マクロC', ['治癒の光', '快癒の光輝'], '0.1s', '被弾した味方に合わせて押す'), ('攻撃マクロ', ['苦痛の連鎖', '断罪'], '0.1s', '手が空いた時に')],
   L=[('増幅の祈り', '仕掛ける時。攻撃力+20%'), ('破滅の声', '敵ヒーラーへ。回復を-60%'), ('ユスティエルの権能', '集中攻撃を受ける味方へ。バリア'), ('再生の光', '味方に維持')], R=[('衝撃解除', '拘束を受けた瞬間'), ('免罪', 'デバフを受けた味方に。解除＋回復'), ('保護の光', '常時ON')],
   mac=[_MC['CLERIC'], '手動: 免罪はデバフを受けた味方に。破滅の声は敵ヒーラーへ。ユスティエルの権能は狙われた味方へ。',
        '救援は未取得のため外した。召喚復活も外したので、倒れた味方の復活はできなくなる（フィールド戦では免罪と入れ替える手もある）。'],
   note='表層PvPの装着: 出典の構成 増幅の祈り・保護の光・ユスティエルの権能・破滅の声・免罪 の5つとも取得済みなので、そのまま採用。回復役の立ち回りが主なので、火力の差は参考程度。'),
}
# 同じジョブは表層PvPも同じ装着・同じ配置にする（にめは、にめーやが未取得の粉砕撃を使わない形にそろえる）
PVP['nime'] = {**PVP['nimeya'], 'note': '表層PvPは、にめーやも取得済みの不敗・マルクタン・疾風の権能・滅火・疾走にそろえます。にめは集中防御と粉砕撃も取得済みですが、にめーやが未取得のため共通プリセットでは使いません。守護の祝福を入手したら再検討します。'}
PVP['nimeiya'] = dict(equip=['元素強化', '遅延爆発', '鋼鉄のバリア', '氷雪の甲冑', '冬眠'],
   m=[('氷結連携', ['氷結', '氷結爆発'], '0.1s', '氷結した時だけ氷結爆発へつなぐ'), ('拘束追撃', ['極寒の風', '炎の槍', '冬の束縛'], '0.1s', '相手を止めてから攻撃を重ねる'), ('連打マクロ', ['炎爆発', '炎の矢'], '0.1s', '押しっぱなし')],
   L=[('元素強化', '仕掛ける直前に手動で使う'), ('遅延爆発', '地獄の火炎を当てる相手へ'), ('地獄の火炎', '拘束中に3段まで溜める'), ('集中の祈願', 'バースト開始時に手動で使う')],
   R=[('衝撃解除', '拘束を受けた瞬間'), ('鋼鉄のバリア', '狙われた時'), ('氷雪の甲冑', '近接に捕まる前'), ('冬眠', '集中攻撃を受けた時の退避')],
   mac=[_MC['SORCERER'], '手動: 元素強化 → 集中の祈願。氷結が入ったら氷結爆発を挟み、地獄の火炎へつなぎます。衝撃解除と3つの防御スティグマは状況を見て単独で使います。'],
   note='表層PvPはLv20に正規化され、装備・ペット理解度の能力値差は出ません。PvEの火の障壁・冷気暴風・氷河強打を外し、取得済みの鋼鉄のバリア・氷雪の甲冑・冬眠へ切り替えます。対人向けの魂凍結・呪い：木は未取得なので採用していません。')
for C in builds.CHARS:
    pv = PVP[C['k']]; C['equip'] = {**C['equip'], 'pvp': pv['equip']}
    _sl = _slots(pv['L'], pv['m'], pv['R']); _pl = {n for x in _sl for n in x[2]}
    for n in pv['equip']: assert n in _pl, (C['k'], n)
    C['lay'] = {**C['lay'], 'pvp': dict(slots=_sl, off=[], mac=['並べ方: 左の4つと右の4つは手動、真ん中の4つがマクロです。'] + pv['mac'][1:])}
    C['notes'] = {**C['notes'], 'pvp': pv['note']}
