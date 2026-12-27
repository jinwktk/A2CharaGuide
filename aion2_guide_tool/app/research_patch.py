# -*- coding: utf-8 -*-
# 2026-11-29 再リサーチの反映（aion2-guides.info 各職ページ 2026-11-27更新 / gaming.tools）。gen を読み込む前に import する
import gdata, builds
import sorcerer
import stigsel as SS
P, STIG, SP = gdata.P, gdata.STIG, gdata.SP
# ---------- 取得した公式データから「現在の値」を読み直す（更新ツールで取り直しても検算が合うように） ----------
import json as _j, os as _os, re as _re, collections as _co
from bd import load as _ld, opened as _op, COST as _COST
SETTINGS = _j.load(open('settings.json', encoding='utf-8')) if _os.path.exists('settings.json') else {}
STIG_OWNED = SETTINGS.get('stig_owned', {})  # 未使用点を確認できない場合は、確認済みの所持点と公式の使用点の大きい方を使う。
def _gear(k):
    c = _co.Counter()
    for f in _os.listdir('items'):
        if f.startswith(k + '_'):
            for x in _j.load(open('items/' + f, encoding='utf-8')).get('subSkills') or []: c[x['name']] += x['level']
    return c
for _C in builds.CHARS:
    _k = _C['k']; _eq = _j.load(open(f'{_k}_equip.json', encoding='utf-8'))['skill']['skillList']
    with open(f'{_k}_info.json', encoding='utf-8') as _source:
        _info = _j.load(_source)
    if _C['cls'] == 'FIGHTER':
        _C['locked'], _C['stig_slots'] = builds.fighter_progress(_info['profile']['characterLevel'], _eq)
    else:
        _C['stig_slots'] = builds.stigma_slots(_info['profile']['characterLevel'], _eq)
    _C['stig_now'] = {SS.stigma_name(x): x['skillLevel'] for x in _eq if x['category'] == 'Dp' and x['skillLevel'] > 0}
    _C['stig_equip_now'] = SS.equipped_skills(_eq)
    _used = sum(gdata.STIG_COST[min(20, v)] for v in _C['stig_now'].values())
    _B = {b: _ld(_k, b) for b in range(1, 8)}; _S = {b: _op(_B[b]) for b in _B}
    _open_ids = {b.get('id') for b in _info.get('daevanion', {}).get('boardList', []) if b.get('open') == 1}
    _C['open_boards'] = [b for b in _B if _B[b][8, 8]['boardId'] in _open_ids]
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
    _C['declared'] = dict(skill=_sk, stig=max(STIG_OWNED.get(_k, 0), _used), normal=_sp((1, 2, 3, 4)),
                          ariel=_sp((5,)), asfel=_sp((6,)), marchutan=_sp((7,)))
    _bc = _C.get('base_change') or {}
    if any(_base.get(n) != a for n, (a, b_) in _bc.items()): _C['base_change'] = {}   # 素Lvの付け替え案は、前提が変わっていたら取り下げる

def setp(cls, name, boss=None, mob=None, pvp=None):
    a, b, c = P[cls][name]; P[cls][name] = (boss or a, mob or b, pvp or c)
# --- テンプラー（PvE: mattshew 準拠 / PvP: SolAshur 準拠）
setp('TEMPLAR', '審判', boss=[3, 5, 4, 1, 2], mob=[3, 5, 4, 1, 2])  # 連撃強化と3連後の権能。Lv20でクリティカルも追加
setp('TEMPLAR', '猛烈な一撃', boss=[5, 3, 4, 2, 1])   # 2026-12-12: inven 12/11更新の ③⑤（Lv16止め）
setp('TEMPLAR', '懲罰', boss=[3, 5, 2, 4, 1], pvp=[2, 3, 5, 4, 1])
setp('TEMPLAR', '連続乱打', boss=[4, 5, 3, 2, 1], pvp=[2, 3, 5, 4, 1])
setp('TEMPLAR', '庇護の一撃', boss=[1, 5, 3, 4, 2])
setp('TEMPLAR', '殲滅', boss=[3, 4, 1, 2, 5], pvp=[3, 4, 5, 2, 1])
setp('TEMPLAR', '捕獲', boss=[1, 4, 2, 5, 3])
setp('TEMPLAR', '衝撃解除', boss=[3, 5, 2, 4, 1])
setp('TEMPLAR', 'シールド強打', pvp=[3, 4, 1, 5, 2])
# --- チャンター
setp('CHANTER', '岩撃砕', boss=[4, 5, 3, 1, 2], mob=[4, 5, 3, 1, 2])  # Lv12〜15は④③、16から④⑤、20で③を戻す
setp('CHANTER', '突進撃破', boss=[4, 5, 3, 1, 2], mob=[4, 5, 3, 1, 2], pvp=[3, 5, 4, 1, 2])   # 2026-12-12: inven 12/11更新の ④⑤
setp('CHANTER', '衝撃解除', boss=[3, 4, 5, 1, 2], mob=[3, 4, 5, 1, 2], pvp=[3, 4, 5, 1, 2])   # 2026-12-12: inven 12/11更新の ③④（Lv12止め）
setp('CHANTER', '波動撃', boss=[4, 2, 5, 1, 3], pvp=[2, 3, 5, 4, 1])
setp('CHANTER', '震動砕', boss=[1, 2, 4, 3, 5], mob=[1, 2, 4, 3, 5])
setp('CHANTER', '回転撃', mob=[1, 3, 5, 4, 2], pvp=[4, 5, 2, 1, 3])
setp('CHANTER', '百裂撃', mob=[3, 5, 4, 1, 2])
setp('CHANTER', '裂波撃', boss=[4, 3, 5, 1, 2], pvp=[2, 4, 1, 5, 3])   # 2026-12-12: inven 12/11更新の ③④
setp('CHANTER', '快癒の呪文', boss=[1, 5, 2, 4, 3], mob=[1, 5, 2, 4, 3], pvp=[1, 4, 2, 5, 3])   # 2026-12-12: inven 12/11更新の ①②⑤
# --- クレリック（PvE: Lucia / Whelps / Kaeria、ソロ: gaming.tools）
setp('CLERIC', '断罪', boss=[4, 5, 2, 3, 1], mob=[4, 5, 2, 1, 3], pvp=[4, 5, 2, 3, 1])
# 霹靂は少数の敵に対する威力と確定クリティカルを優先。移動・回復の多い戦闘では③⑤。
setp('CLERIC', '霹靂', boss=[5, 4, 3, 2, 1], mob=[5, 4, 3, 2, 1], pvp=[2, 3, 5, 1, 4])
setp('CLERIC', '神聖な気', boss=[3, 5, 4, 2, 1])
setp('CLERIC', '大地の裁き', boss=[2, 4, 3, 5, 1], mob=[3, 1, 2, 5, 4], pvp=[2, 4, 5, 3, 1])
setp('CLERIC', '審判の雷', boss=[2, 1, 5, 4, 3], mob=[2, 5, 1, 4, 3])
setp('CLERIC', '治癒の光', boss=[1, 4, 5, 3, 2], mob=[1, 4, 5, 2, 3])
setp('CLERIC', '快癒の光輝', boss=[3, 5, 4, 2, 1])
setp('CLERIC', '再生の光', boss=[3, 5, 2, 1, 4], pvp=[3, 5, 1, 2, 4])
setp('CLERIC', '苦痛の連鎖', boss=[4, 5, 2, 3, 1], mob=[4, 5, 2, 3, 1], pvp=[4, 3, 1, 2, 5])
setp('CLERIC', '弱化の烙印', boss=[2, 4, 5, 3, 1], mob=[2, 4, 5, 3, 1], pvp=[2, 3, 4, 5, 1])
setp('CLERIC', '衝撃解除', pvp=[3, 4, 5, 1, 2])
# 冬の幻影を優先し、Lv16で再使用短縮、Lv20で冬の欠片も取得。
setp('SORCERER', '冬の束縛', boss=[4, 5, 3, 1, 2], mob=[4, 5, 3, 1, 2])
# 長期戦は②の速度と④の冬の束縛短縮。短期戦では④が戻る前に終わるため②③へ替える。
setp('SORCERER', '氷鎖', boss=[2, 4, 3, 1, 5], mob=[2, 4, 3, 1, 5])
STIG['TEMPLAR']['処刑の剣'] = ['CD-15s', '5s間「隙」付与', '確定クリティカル', '衝撃系へのダメージ+50%', '（Lv25の特化は未開放）']; SP['処刑の剣'] = [3, 1, 4, 2, 5]
STIG['CHANTER']['粉砕撃'] = ['CD-15s', '5s間「隙」付与', '確定クリティカル', '衝撃系へのダメージ+50%', '（Lv25の特化は未開放）']; SP['粉砕撃'] = [3, 1, 4, 2, 5]
STIG['CLERIC']['免罪'] = ['CD-30s', 'デバフ全除去', 'HP5%追加回復', '持続回復', '（Lv25の特化は未確認）']
SP['免罪'] = [3, 2, 1, 4, 5]
# 特化の比較は公式の現在値から始める。予算内の推奨配分は選定後にセットする。
for C in builds.CHARS:
    _current = list(C['stig_equip_now'])
    C['stig_plan'] = dict(C['stig_now'])
    C['equip'] = {'boss': _current, 'mob': _current, 'pvp': []}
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
SEASON_HTML = '''<section class="pn" id="season2"><h3 class="pnh">シーズン2の変更点と試算の前提</h3><div class="pnb">
<p><a href="https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2245005afb139813518255" target="_blank" rel="noopener noreferrer">日本公式の12月16日アップデートノート ↗</a>の「クラスの変更事項」を基に、現在の装備と取得済みの技で組み直しました。公式データにない特化、クイックスロット、マクロは、未反映が0件でも各プリセットで確認してください。</p>
<ul>
<li><b>にめいや</b>　<a href="https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2b7f80792f576aeb65659f" target="_blank" rel="noopener noreferrer">12月23日の公式調整 ↗</a>で炎の矢・炸裂・烈火はPvEダメージ+5%、遅延爆発は+10%、氷結は+20%、地獄の火炎・極寒の風は−20%。極寒の風・冷気暴風・火の障壁の召喚攻撃には戦闘速度と再使用短縮を掛けません。氷結時の追加ダメージ、炎の槍⑤、烈火から祈願までの再使用短縮の連鎖、火気中の2発目の増加分は試算外です。</li>
<li><b>Nyrneia</b>　シールド強打・破滅のシールドで審判の再使用を初期化し、5秒間発動可能。1回の起動につき3発、③は2発目以降に下限の25%を加算し、⑤の権能は有効時間の8割を正面から活用すると仮定。4・5発目や保護のシールドでのガード成功は含めません。懲罰は即時化後の日本版係数を確認できないため旧初段で仮置きしています。</li>
<li><b>にめ・にめーや</b>　岩撃砕③はスキルクリティカル+200。⑤で再使用時間をなくしても、起動技の後にしか使えません。右4の暴風の呪文と滅火を同じLvで比較できます。公式告知の「嵐の呪文」は情報室の「暴風の呪文」です。12月23日に自身の治癒増幅を下げる効果が削除されました。生命の祝福による攻撃力からの治癒増幅はLv1で10.4%、以降は1Lvごとに+0.3ポイントです。</li>
<li><b>あーぜま</b>　弱化の烙印から2秒、苦痛の連鎖から3秒だけ断罪を使えます。大地の懲罰はLv5で持続ダメージの間隔半減、Lv20で持続を10秒延長。治癒力強化はLv1で15.4%、以降は1Lvごとに+0.4ポイント。12月23日に高潔な気のPvEダメージが50%増加。Lv20の攻撃間隔短縮を含め、召喚が攻撃を続けられる想定です。回復量やバリアは個人火力に含めません。</li>
<li><b>支援効果</b>　不敗のマントラと保護の光はLv1でPvE増幅・耐性5.5%、以降+0.5ポイント。PvPではその半分です。重複分は加算しません。疾風の権能の速度上昇は本人20%、味方10%です。</li>
<li><b>悪夢のソロモード</b>　全職で背後ダメージ増幅の半分が前方ダメージ増幅に加算され、クレリックはさらにPvEダメージ増幅が15ポイント増えます。通常のボス・雑魚の指数には含めません。</li>
<li><b>Azeyma</b>　12月23日のPvE調整は飛脚+10%、地面強打+20%、全力−15%を反映。暴走や闘気の維持率は未計測で、通常状態を試算します。習得の目安は<a href="https://shugo.gg/ja/skills/fighter" target="_blank" rel="noopener noreferrer">ファイターのスキル表</a>、装着枠は<a href="https://aion2maps.com/guides/skills-and-stigma/" target="_blank" rel="noopener noreferrer">スティグマの解放条件</a>を参照。<a href="https://metabot.gg/ja_JP/aion-2/guides/brawler-guide" target="_blank" rel="noopener noreferrer">MetaBotの育成案</a>を基に、集中ガードを残して空破斬を加えた暫定案です。火力指数には暴走の維持時間や闘気中の追加ダメージを含めていません。</li>
<li><b>マルクタン盤</b>　遠征報酬で育てる7枚目は専用の結晶で管理します。「調整」で所持数を変えると、今の装備で次に開ける候補を比較できます。</li>
</ul>
<p>日本公式で数値を確認できない効果のうち、<a href="https://xn--ok0b896b9wh.kr/wiki/skills/sorcerer/15110000" target="_blank" rel="noopener noreferrer">冬の束縛</a>③の持続10秒・冬の幻影の基本威力比1.2倍と、<a href="https://xn--ok0b896b9wh.kr/wiki/skills/chanter/18160000" target="_blank" rel="noopener noreferrer">暴風の呪文</a>の再使用45秒は韓国版データを使った仮定です。日本版の実測値とは異なる可能性があります。</p>
</div></section>'''
TOP_HTML = '''<section class="pn" id="topcmp"><h3 class="pnh">シーズン1の記録　上位プレイヤーとの比較（2026-12-12）</h3><div class="pnb">
<p>4キャラとユスティエルの戦闘力上位17人（テンプラー5・チャンター6・クレリック6、戦闘力25〜31万）の公式データを同じ日に取り直して比べ、スティグマの上げる順と特化を見直しました。</p>
<ul>
<li><b>スティグマ点:</b> 4キャラは Nyrneia 148・にめ 139・にめーや 116・あーぜま 133。上位は17人中15人が343点（Lv20を4つ＋Lv16を1つ）、2人が300点（Lv20を4つ）。上位は点が余っているので「何を使うか」は参考になるが、「少ない点でどれから上げるか」は読み取れない。上げる順は攻略記事とこのガイドの判断。</li>
<li><b>テンプラー:</b> 破滅のシールド20が4/5人。高潔の甲冑16・ネザカンのシールド20・保護のシールド・二重鎧20が各3/5人（対人寄りの人が多い）。PvE寄りの1人は 神の懲罰・挑発・破滅のシールド・戦場の旗が20、高潔の甲冑16。増枠後は保護のシールドと神の懲罰を併用できます。</li>
<li><b>チャンター:</b> 12月12日の比較では不敗のマントラ20が6/6人、守護の祝福が6/6人（16〜20）、マルクタンの怒り20と疾風の権能20が5/6人、旧・疾走のマントラは3/6人。疾走は12月16日に同一IDの暴風の呪文へ置換されたため、当時の採用数は新しい暴風の評価には流用していません。12月24日現在は2人とも守護の祝福を取得済みです。</li>
<li><b>クレリック:</b> 大地の懲罰20が6/6人、増幅の祈り20が5/6人、ユスティエルの権能20と救援が4/6人、保護の光20と高潔な気20は3/6人。当時は大地の懲罰20を優先していました。12月23日以降は高潔な気の強化を反映しています。</li>
<li><b>特化（チャンター・テンプラー）:</b> inven「스킬 특화 · 스티그마 우선 순위 (모든 클래스)」（2026-12-11更新）に合わせた。チャンターは日本版の効果文と番号が一致することを確認済み: 岩撃砕 ①④⑤（3つ目をHP吸収に）、回転撃 ①③⑤、撃破砕 ③④⑤、百裂撃 ③⑤、打撃砕 ③④、突進撃破 ④⑤、快癒の呪文 ①②⑤、衝撃解除 ③④、裂波撃 ③④。目標の表示Lvは 岩撃砕・回転撃・撃破砕・快癒の呪文が20、百裂撃・打撃砕が16。テンプラーは効果文が一致した 審判 ①③⑤・猛烈な一撃 ③⑤ だけ反映（懲罰などは記事の読み取りと日本版の効果文が合わず、そのまま）。</li>
<li><b>特化（クレリック）:</b> 12月12日の比較時点では資料間の番号不一致から変更を見送りました。12月14日に日本語の効果文を基準に見直し、苦痛の連鎖は④⑤②（Lv12〜15は④②、Lv16〜19は④⑤）、弱化の烙印は②④⑤をPvEの優先順にしました。</li>
<li><b>スキルLv:</b> 主力は4キャラとも素Lvがほぼ上限。上位との表示Lvの差（岩撃砕20.5に対し にめ18・にめーや14、審判20.4に対し17、断罪20.3に対し15）は装備のスキルLvオプションの差。</li>
<li><b>パッシブ:</b> 上位が低くこちらが高いもの: チャンターの激怒の呪文（上位平均6.8、こちら14・16）、テンプラーの庇護のシールド（4に対し12）・守護の印章（9.8に対し15）。上位はその分が 攻撃準備・風の約束、鉄壁防御・激昂 に入っている。</li>
<li><b>盤（通常4盤）:</b> 4キャラとも366点、上位は全員416点。上位が共通で取っていてこちらに無いマス: Nyrneia＝鉄壁防御+4・HP強化+3・ダメージ耐性3%、にめ＝生命の祝福+3・ダメージ耐性3%、あーぜま＝弱化の烙印と苦痛の連鎖を各+2。上位がほとんど取っていないマス: にめの波動撃+4（上位平均1.0）、あーぜまの稲妻乱射+4（4/6人が0）。12月12日の試算では、あーぜまの苦痛の連鎖がLv16になった時に④を外す並びとなり、火力指数が−5.7%になっていました。12月14日に日本語効果を基準として④を維持する並びへ修正済みです。当時は現予算案を火力計算で選んでいました。現在の盤は<a href="#rank">12月23日の調査</a>を参照してください。</li>
<li><b>アリエル盤・アスフェル盤:</b> アリエルは4キャラとも0点、上位は17人中16人が180点。アスフェルは36点に対し上位56〜146点。</li>
<li><b>確かでない点:</b> 上位は戦闘力順で、対人向けのマス（PvP防御力・生存意志など）を多く取っている。韓国の記事はスティグマLv25前提の版で、日本版とは進み方が違う。特化の番号はチャンター以外、ゲーム内の効果文と照合できていない。</li>
</ul></div></section>'''
RESEARCH_HTML = SEASON_HTML + TOP_HTML + '''<section class="pn" id="research"><h3 class="pnh">計算方法と変更履歴（シーズン2対応）</h3><div class="pnb">
<p>2026年11月29日からの調査記録です。上位の装着例はシーズン1のものです。シーズン2の推奨は各キャラの「組み合わせ」に掲載しています。</p>
<ul>
<li><b>プリセットの数:</b> 対ボスと雑魚狩りを「PvE兼用」1つにまとめ、表層PvPと合わせて2つにしました。スティグマの装着とLvは元から共通で、特化はスキルごとに平均の火力が高い方の並びを採っています。</li>
<li><b>職別ビルド:</b> aion2-guides.info の各職ページ（2026-11-27更新・11/25パッチ反映、PvE／PvPタブ）と aion2.gaming.tools のエンドゲームビルド。</li>
<li><b>変えたところ（テンプラー）:</b> 審判・懲罰・連続乱打・猛烈な一撃・庇護の一撃の特化を、Lv16・20で入れ替える並びに修正。</li>
<li><b>変えたところ（チャンター）:</b> 岩撃砕は貫通砕＋再使用時間なし（実際に使った感触で、CDなしの方が強いという判断。このガイドの計算は「CDなしは1.5秒に1回」の仮定。シーズン2では3つ目にスキルクリティカル+200）、突進撃破はチャージを取らない並びに修正。疾風乱舞は使わない。守護の祝福はLv15の風の約束強化まで含めて評価します。追加攻撃を持つパッシブは、スティグマの強化倍率が追加攻撃にも掛かると仮定しました。</li>
<li><b>変えたところ（クレリック）:</b> 断罪・霹靂・神聖な気・大地の裁き・回復スキルの特化を出典の並びに修正。</li>
<li><b>スティグマの装着とLv</b>　<a href="https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2b7f80792f576aeb65659f" target="_blank" rel="noopener noreferrer">12月23日の更新</a>で最大6枠になりました。取得済みの技を、解放枠と所持点の範囲で選びます。所持点は12月24日の使用点を基準に、未割り当ては0点としました。火力指数が高い案は比較用です。防御や回復などの役割を含む推奨構成を自動で置き換えません。表層PvPは別の装着でLv20に正規化します。</li>
<li><b>ダメージ計算式:</b> Xで紹介された式は kanonxo「Aion 2 PVE Guide」（韓国の検証動画が元）と同じ形。調整タブの計算は、Globalの戦闘ログで検証された aion2maps「How damage works」の形に合わせています。<br>
攻撃力 ＝ ((武器＋装備の攻撃力) × (1＋武器ダメージ増幅) × (1＋封魂石) ＋ 追加攻撃力) × (1＋攻撃力増加) ＋ PvE・ボス攻撃力<br>
ダメージ ＝ (攻撃力 × スキル係数 − (防御 − 貫通) × 0.1) × (1 ＋ ダメージ増幅 ＋ PvE・ボス増幅 − 相手の耐性) × クリティカル × 強打 ＋ 多段ヒット分</li>
<li><b>確度が低い点:</b> クリティカル率の換算（(クリティカル − 抵抗) ÷ 10 %、上限50%）とボスの防御・耐性は検証者1人のログが元。多段ヒットの入り方、完璧の追加分は未確定。味方の回復・防御などの効果は個人の火力指数に含めません。</li>
<li><b>スキルLv・特化・スティグマの効果:</b> スキルとスティグマのLv別の威力（固定ダメージ＋攻撃力の○%）、効果時間、再使用時間は、aion2.gaming.tools のスキル詳細ページから読み取りました（スキル36・連続スキル9・パッシブ30・スティグマ39）。
<ul><li>使う回数: 再使用時間のある技は「1÷再使用時間」回、基本攻撃は残りの時間で連続スキルまで出すとした目安。</li>
<li>特化: 表示Lv8・12・16・20で選ぶ分を自動で適用。多段ヒット+50%／必ず多段、確定クリティカル、少ないほど+12〜20%（単体）、免疫対象+100%（ボス）、再使用時間の短縮、他スキルの再使用短縮、断罪の発動条件・スキルクリティカル増加、神聖な気の発射速度・持続、対象の防御・耐性ダウンを数値化。</li>
<li>スティグマ: 最大6枠。Lv1の攻撃技は装着のみで、通常の回しから外します。攻撃スティグマのダメージ、不敗のマントラ・保護の光のPvE増幅、疾風の権能の戦闘速度・再使用短縮、増幅の祈りの攻撃力、高潔な気の攻撃、大地の懲罰の持続間隔半減・時間延長などを、効果時間÷再使用時間の割合で反映。Lv5・10・15・20の特化も反映。</li>
<li>ヒット数: サイトの表示は1ヒット分の値で、連続乱打3・撃破砕2・共鳴砕5・百裂撃2・破裂撃2・波動撃2・滅火3・神の懲罰3 などは複数ヒット。合計値（questlog の表示と一致）で計算。神聖な気は5ヒット。</li>
<li>持続ダメージ: 苦痛の連鎖・弱化の烙印は命中時の1.25倍、大地の懲罰は1倍、破滅の声は2.6倍を、持続中の合計として加算（questlog のスキルデータ。1回分か合計かは未検証のため、合計として控えめに扱う）。特化の「持続+3秒」は×1.3、大地の懲罰は1回の威力が同じと仮定し、持続部分のみLv5で×2、Lv20でさらに×2。</li>
<li>行動にかかる時間: 霹靂と地獄の火炎は最大チャージを含めて2行動、懲罰は即時の1行動。特化の「スキル速度+20〜30%」はその技にかかる時間を短くして、空いた時間を基本攻撃に回すとして計算。</li>
<li>審判の雷の特化「天罰+1回」は天罰をもう1回。処刑の剣・粉砕撃の特化は 再使用−15秒／隙付与／確定クリティカル／衝撃系へ+50%。</li>
<li>戦場の旗: 効果中、防御力（装備の合計）の1.5%が攻撃力に加わるとして計算。Lv15の特化で×1.2。比率は韓国版のプレイヤー計測で、0.57%とする計測もあり確度は低い。</li>
<li>仮定で置いた数値。岩撃砕の貫通砕は元スキルの1.5倍（プレイヤー記述）、そのほかの特化で追加される連続スキル（暴風砕・威嚇の猛打・激動砕）は元スキルの50%、「追加ダメージ」は+20%、再使用なしの技は1.5秒に1回。審判の連続使用は上のシーズン2の前提で計算。</li>
<li>弱化の烙印②の防御低下は80%維持と仮定。苦痛の連鎖の耐性低下は10秒間・再使用20秒のうち80%を活用する前提で、戦闘全体の40%に適用。基本のPvE5%・PvP2.5%に④でPvE10%・PvP5%を追加し、②は持続ダメージだけを延長する扱いです。</li>
<li>まだ入っていないもの: 懲罰の特化「持続ダメージ」（量が不明）、衝撃系の相手への追加ダメージ（ボスには入らない前提）、放電の発動率、通常スキルの詠唱・モーション時間（どのデータベースにも無い）、回復・補助の効果。</li></ul></li>
<li><b>12月23日のPvE方針</b>　にめいやは<a href="#nimeiya-boss-rotation">炎の矢の表示Lv16で特化と回しを切り替え</a>、地獄の火炎の1発目の後に集中の祈願を使います。チャンターはガード用の集中防御を取得したら、左2に置いて大きな攻撃に合わせて使います。<a href="https://aion2.gaming.tools/ja/skills/18140000" target="_blank" rel="noopener noreferrer">集中防御の特化と必要Lv（AION 2 Global Database）</a></li>
<li><b>通常4盤</b>　<a href="#rank">6職の上位調査</a>を基に、キャラごとの特化・役割・取得経路を優先。火力指数は付け替え前後の参考値です。将来案には通常結晶を追加して取るマスだけを載せています。</li>
<li><b>アリエル・アスフェル・マルクタン</b>　<a href="#special-rank">特別3盤の上位調査</a>では、専用結晶の使用点を盤ごとに比較します。育成プランの余り入力は通常4盤用です。専用結晶の残りは「調整」で盤を選んで入力できます。</li>
<li><b>出典で食い違う点:</b> テンプラーの破滅のシールドは、タンク向け（5のまま）とソロ・PvX向け（15で撃破時リセット）で評価が割れます。12月14日の判断では破滅のシールドをLv15以上で維持し、挑発・戦場の旗・高潔の甲冑・神の懲罰と組み合わせます。</li>
</ul></div></section>'''

# ---------- 盤面の推奨を火力計算で求め直す（boardopt） ----------
import plans as PL, boardopt as BO, refbuild as RB
_OPT = {}
import fx as FXM
FX = FXM.build(gdata)
# 氷結連携は必要な時だけ使う。氷鎖は炎の矢と空き時間を分けて通常の試算に含める。
FX['SORCERER']['optional_pve'] = ['氷結', '氷結爆発']
for _mode in ('boss', 'pve'):
    _sorc = FX['SORCERER']
    _sorc['rot'][_mode] = [n for n in _sorc['rot'][_mode] if n not in _sorc['optional_pve']]
    if '氷鎖' not in _sorc['rot'][_mode]:
        _sorc['rot'][_mode].append('氷鎖')
for _char in builds.CHARS:
    if _char.get('locked'):
        _model = FX[_char['cls']]
        _model['leveling'] = True
        _model['limits'].append('通常技・パッシブの習得中は、PvEで防御力とダメージ耐性が0の相手を想定')
        for _pool in ('pas', 'proc'):
            for _name in _char['locked']:
                _model[_pool].pop(_name, None)
        for _mode, _rotation in _model['rot'].items():
            _model['rot'][_mode] = [n for n in _rotation if n not in _char['locked']]
ROT = {c: FX[c]['rot'] for c in FX}
_nn = {C['k']: C['declared']['normal'] for C in builds.CHARS}
EXTRA = {'nimeya': max(20, _nn['nime'] - _nn['nimeya'])}  # にめーやは にめ と同じ結晶数にそろえた時の案


def _model_inputs(k):
    with open(f'{k}_equip.json', encoding='utf-8') as source:
        skills = _j.load(source)['skill']['skillList']
    levels = {SS.stigma_name(x): x['skillLevel'] for x in skills if x['category'] == 'Dp'}
    return {b: _ld(k, b) for b in range(1, 8)}, levels


def _current_model(C):
    # 特化と装着を比べる間は現在の盤を固定し、将来の経路探索は推奨が決まってから行う。
    k, cls = C['k'], C['cls']
    boards, cur = _model_inputs(k)
    return BO.Model(k, boards, cls, FX[cls], cur, list(C['stig_equip_now']), cur)


def _opt(k):
    if k not in _OPT:
        C = next(C for C in builds.CHARS if C['k'] == k)
        boards, cur = _model_inputs(k)
        _OPT[k] = BO.optimize(k, C['cls'], boards, EXTRA.get(k, BO.FUTURE_EXTRA), X=FX[C['cls']],
                              stg={**{n: 0 for n in cur}, **C['stig_plan']}, equip=C['equip']['boss'], stig_cur=cur,
                              prio=RB.TOP_NODES.get(C['cls'], ()), open_boards=C.get('open_boards', BO.BOARDS),
                              study=BO.boardstudy.PROFILES.get(k))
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
# 起動側だけを外すと追撃が途切れる。回しとホットバーの両方に残す。
# 烈火・炎爆発・祈願の連携と火気の2発目は単発の期待値に出ないため、主力から外さない。
KEEPROT = {'打撃砕', '回転撃', '岩撃砕', 'シールド強打', '審判', '弱化の烙印', '苦痛の連鎖', '断罪', '冬の束縛', '炎の矢', '炎爆発', '炎の槍', '地獄の火炎', '氷鎖', '標的の矢', '破裂の矢'}
for _cls in FX:
    _C0 = next(C for C in builds.CHARS if C['cls'] == _cls)
    _M = _current_model(_C0)
    _S0 = {b: _opened(_M.B[b]) for b in _M.B}
    _X = FX[_cls]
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
    # 通常時だけの指数では怒りの回収・暴走中の効用を評価できない。
    if _cls == 'FIGHTER':
        continue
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

# ---------- 装着するスティグマとLvを火力計算で選び直す ----------
SEL = {}
# 同職で共通の取得済み候補を使い、ガード枠は各キャラの取得状況で選ぶ。
SAME: dict[str, list[builds.Character]] = {}
for C in builds.CHARS: SAME.setdefault(C['cls'], []).append(C)
ACQUIRED = {C['k']: SS.acquired(C['k']) for C in builds.CHARS}
SHARED = {c: [n for n in ACQUIRED[v[0]['k']] if all(n in ACQUIRED[x['k']] for x in v)] for c, v in SAME.items() if len(v) > 1}
for C in builds.CHARS:
    _acq = ACQUIRED[C['k']]
    _bud = max(C['declared']['stig'], sum(gdata.STIG_COST[min(20, v)] for v in C['stig_now'].values()))
    _plan = RB.plan(C['cls'], _bud, _acq, gdata.STIG_COST, C['stig_slots'])
    _allowed = SHARED.get(C['cls'])
    if C['cls'] == 'FIGHTER':
        # 13種すべてを総当たりせず、解放済みの推奨枠内で配分を比較する。
        _allowed = list(_plan)
    if _allowed is not None and not set(_plan).issubset(_allowed):
        _allowed = [n for n in _acq if n in _plan or n in _allowed]
    _M2 = _current_model(C)
    r = SS.choose(C, _M2, only=_allowed, fixed=_plan)
    SEL[C['k']] = r
    # 装着のみのLv1が「他の技を使えるようにする」スティグマ（マルクタンの怒り→岩撃砕）なら、毎回使った場合との差を出しておく
    _gt = ''
    _X2 = _M2.X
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
    if C['cls'] == 'FIGHTER':
        _allocation = f'{lv}に{r["used"]}点を配分します。' if order else '今は通常スキルで戦います。'
        _capacity = (f'解放の目安は現在{C["stig_slots"]}枠です。' if C['stig_slots'] else '装着枠はまだ開いていません。')
        _why = (f'{_allocation}{_capacity}'
                f'取得・育成後の目標は次のとおりです。{_rf["rule"]}。{_rf["src"]}です。'
                '火力指数は通常状態の目安です。' + '。'.join(_X2['limits']) + '。')
        C['notes'] = {'boss': _why, 'mob': _why}
        continue
    _personal = ''
    if C['cls'] == 'CHANTER':
        if '集中防御' in order:
            _personal += '左2の集中防御は敵の大技に合わせてガードします。'
        if '守護の祝福' in order:
            _personal += '守護の祝福は開始前に使い、効果が切れたら更新します。'
        if '暴風の呪文' in order:
            _personal += '暴風の呪文は攻撃を集中する直前に使います。'
        if '滅火' in order:
            _personal += '滅火は敵を集めてから使います。'
    elif C['cls'] == 'SORCERER':
        _personal = ('炎の矢は表示Lv16で③から⑤へ切り替え、烈火の命中で炎爆発を再使用します。'
                     '氷結・氷結爆発はボスの通常回しから外します。' + sorcerer.ICE + sorcerer.LIMITS)
    _fillers = [n for n in r['fillers'] if n != '暴風の呪文']
    txt = (_personal + f'シーズン2の効果と役割を優先し、取得済みの中から所持{r["budget"]}点で配分しました。{lv}（{r["used"]}点使用）。'
           f'取得・育成後の目標　{_rf["rule"]}。参考資料は{_rf["src"]}。今の装着から外す技は{drop}。'
           f'このガイドの火力計算では、今の装着とLvから火力指数 {r["gain"]:+.2f}%（個人火力を重視した比較候補は {_olv} で {_o["gain"]:+.2f}%）。'
           '敵対値・被ダメージ・行動力回復・PTへの効果は個人火力の数字に含みません。'
           + (f'{"・".join(_fillers)} は火力に出ない効果のスティグマです。' if _fillers else '')
           + (f'{"・".join(r["idle"])} はLv1の枠埋め。Lv1の攻撃スティグマはダメージが低いので回しに入れず、必要な場面だけ手動で使います。' if r['idle'] else '') + _gt
           + f'PvE兼用は{len(order)}/{C["stig_slots"]}枠。配置表とマクロはこの装着に合わせています。表層PvPはLv20に正規化され、表層用の装着に切り替えます。')
    C['notes'] = {**C.get('notes', {}), 'boss': txt, 'mob': txt}
for _c, _v in SAME.items():
    _shared_slots = [set(SEL[x['k']]['stg']) for x in _v]
    for _mate, _slots_for_char in zip(_v, _shared_slots):
        _available = ACQUIRED[_mate['k']]
        _expected = min(_mate['stig_slots'], len({n for n, _ in RB.steps_for(_c, _available)}), SEL[_mate['k']]['budget'])
        assert len(_slots_for_char) == _expected and _slots_for_char.issubset(_available), (_mate['k'], _shared_slots)
    # 各人が同じ優先技を取得済みなら、所持点の差があっても同じ構成にする。
    if len(_v) > 1 and all(s.issubset(SHARED[_c]) for s in _shared_slots) and len({len(s) for s in _shared_slots}) == 1:
        assert all(s == _shared_slots[0] for s in _shared_slots), ('同職の共通枠が不一致', _c, _shared_slots)
BOARD_RULE = (
    '通常結晶を追加せず、特化の解放段階、職ごとの役割、上位者の取得状況を基に選びました。'
    '火力指数は推奨スティグマを固定し、対ボスと雑魚狩りの比率を同じにした試算です。'
    '被ダメージの軽減や味方の回復量は含みません。クリティカル率は25%付近を想定しています。'
    '将来案は追加{ex}点以内で優先マスとその経路を取り、残りは1点あたりの火力指数の伸びで選びます。'
)
for C in builds.CHARS:
    now, fut, _m = _opt(C['k'])
    C['board_now'] = C['k'] + '_now'
    C['board_future'] = []  # PL.future は _opt で選んだ経路を使う。
    _extra = EXTRA.get(C['k'], BO.FUTURE_EXTRA)
    C['board_rule'] = BOARD_RULE.format(ex=_extra)
    C['study_status'] = _m.study_status
    C['optional_pve'] = _m.X.get('optional_pve', [])
    C['now_gain'] = now['gain'] if now else 0
    _top = _co.Counter(BO.eff(_m.B[b][p]) for b, p in fut['top'])
    _targets = '・'.join(n + (f'×{v}' if v > 1 else '') for n, v in _top.items())
    C['future_note'] = (
        (f'先に{_targets}を取ります。' if _targets else '')
        + f'現予算案からの火力指数は{fut["gain"]:+.2f}%（PvE兼用）。'
        + (f'残り{_extra - fut["addcost"]}点は温存します。' if fut['addcost'] < _extra else '')
    )

# ---------- 配置表のスティグマ行とマクロの説明を、選び直した装着に合わせる（キャラ別） ----------
# スティグマごとの行（縦列, 対ボスの説明, 雑魚狩りの説明, 種類: buff=先に使う / atk=再使用ごとに当てる / tog=常時ON / man=手動）
SLIB = {
 '挑発': ('C 敵対値', '開幕・タゲが外れた時', '単体の強敵に', 'buff'), '破滅のシールド': ('B 火力', '突進で審判の再使用を初期化。5秒以内に審判へ', '突進＋転倒。5秒以内に審判へ', 'atk'),
 '戦場の旗': ('C バフ', 'CD毎', 'CD毎', 'buff'), '高潔の甲冑': ('C バフ', '戦闘前に。2分持続', '狩り開始前', 'buff'),
 '処刑の剣': ('B 火力', 'CD毎。当てると5s防御−30%。直後に審判・殲滅', '群れの中心で。4体まで', 'atk'),
 '神の懲罰': ('B 火力', '再使用ごとに範囲3ヒット＋気絶。Lv15からPvE増幅', '群れの中心で。範囲3ヒット＋気絶', 'atk'),
 '保護のシールド': ('C バフ', '大技の前に。Lv15からガード成功後に審判を優先', '被ダメージが重い時', 'man'), 'ネザカンのシールド': ('C 支援', '味方が集中攻撃を受けた時', '被ダメージが重い時', 'man'),
 '疾風の権能': ('C バフ', '開幕と、バーストに合わせる', '群れに入る直前', 'buff'), 'マルクタンの怒り': ('B 火力', 'CD30s。直後3sは岩撃砕', 'CD毎', 'atk'),
 '滅火': ('B 火力', '敵が集まったら手動で範囲3ヒット＋転倒', '集めた敵に手動で使う', 'man'), '粉砕撃': ('B 火力', 'CD毎。突進。当てると5s防御−30%', '強い個体に。突進で距離も詰める', 'atk'),
 '守護の祝福': ('C バフ', '戦闘前に使用。120秒ごとに更新', '狩りの前に使用。120秒ごとに更新', 'man'),
 '集中防御': ('D 手動', '大きな攻撃を受ける直前にガード', '敵の攻撃が重なる時にガード', 'man'),
 '不敗のマントラ': ('C トグル', '常時ON（入れっぱなし）', '常時ON', 'tog'), '暴風の呪文': ('C バフ', '攻撃を集中する直前に手動', '群れに入る直前に手動', 'man'),
 '大地の懲罰': ('C 維持', '切らさない。持続ダメージ付き', '強い個体に', 'atk'), '増幅の祈り': ('C バフ', 'CD毎・バースト時', 'CD毎', 'buff'),
 '高潔な気': ('C バフ', '戦闘前に召喚', '狩り開始前', 'buff'), '権能爆発': ('B 火力', 'CD60s。グロッキー量50', '強い個体に', 'atk'),
 '保護の光': ('C トグル', '常時ON（チャンターの不敗と重複しない）', '常時ON', 'tog'), '破滅の声': ('B 火力', 'CD毎。20秒の持続ダメージ付き', '群れの中心で', 'atk'),
 '免罪': ('D 手動', '大きな回復が要る時', 'HPが減った時', 'man'),
 '召喚復活': ('D 手動', '味方が倒れたら安全な場所で使う', '味方の蘇生用', 'man'),
 '快癒の手': ('D 手動', '味方のHPが減った時に使う', '回復が必要な時', 'man'),
}
_TAIL = {
 ('TEMPLAR', 'boss'): ['懲罰は即時発動。破滅のシールドかシールド強打で審判を起動し、5秒以内に開始。③⑤なら3秒以内に3連打して審判の権能を得ます。ボスの背中を味方へ向け、正面を維持します。'],
 ('TEMPLAR', 'mob'): ['群れの移動: 捕獲③は撃破でCD初期化。最後の1体を倒す前に次の群れへ。'],
 ('CHANTER', 'boss'): ['回転撃・打撃砕の後は2秒、マルクタンの怒りの後は3秒以内に中1へ戻り、岩撃砕から貫通砕につなぎます。回復が必要な時は快癒の呪文で動作を中断できます。'],
 ('CHANTER', 'mob'): list(gdata.MACROS['CHANTER']['mob'][1:]),
 ('CLERIC', 'boss'): ['弱化の烙印の直後に断罪を使い、再使用を待ってから中2の苦痛の連鎖と断罪へ。回復優先。危ないときは攻撃を中断して治癒の光か快癒の光輝を使えます。'],
 ('CLERIC', 'mob'): ['敵がまとまったら、神聖な気と大地の裁きで削ります。回復は治癒の光と快癒の光輝で。'],
}
SLIB.update({
 '元素強化': ('C バフ', '地獄の火炎の前。火・水属性攻撃力アップ', '群れに入る直前', 'buff'), '遅延爆発': ('B 火力', '地獄の火炎の直前。4秒後に爆発', 'CD毎。群れの中心に', 'atk'),
 '火の障壁': ('B 火力', 'CD毎。足元に置く持続ダメージ', '4体まとめてから', 'atk'), '冷気暴風': ('B 火力', 'CD毎。持続ダメージ', '4体まとめてから', 'atk'),
 '氷河強打': ('B 火力', 'CD毎', 'CD毎', 'atk'), '神聖爆発': ('B 火力', 'CD毎', 'CD毎', 'atk'),
 '鋼鉄のバリア': ('D 手動', '大技を受ける前に', '囲まれた時', 'man'), '氷雪の甲冑': ('D 手動', '被ダメージが重い時', '囲まれた時', 'man'), '冬眠': ('D 手動', '危ない時の緊急回避', '危ない時', 'man'),
})
_TAIL[('SORCERER', 'boss')] = [
    f'ボスの開幕は {sorcerer.OPENING}。右1を長押しし、遅延爆発の4秒に合わせます。',
    f'1発目の後は {sorcerer.PAIR}。戻り切らなければもう一度炎の槍。火気の7秒以内に2発目を当てるとダメージ+150%。',
    '中1で炎の矢 → 炸裂 → 烈火。火の印が付いたら、Lv15以下は再使用ごとに炎爆発。炎の矢Lv16以上で⑤を選んだら、烈火命中の直後にも撃ちます。',
    sorcerer.ICE + '氷鎖がLv12以上なら長期戦は②④、短期戦は②③を優先します。',
]
_TAIL[('SORCERER', 'mob')] = ['敵をまとめて冬の束縛 → 冬の幻影。火の障壁と地獄の火炎を当てます。凍る敵を足止めしたい時だけ、氷結や氷結爆発を手動で使います。']
SLIB.update({
 'バイゼルの権能': ('C バフ', '開幕と再使用ごと。攻撃力+20%', '群れに入る直前', 'buff'), '祝福のボウ': ('C バフ', '開幕と再使用ごと。クリティカル+200・命中+100', '群れに入る直前', 'buff'),
 '支援射撃': ('C バフ', '開幕と再使用ごと。球体の追加射撃とHP30%のバリア', '群れに入る直前', 'buff'),
 'グリフォンの矢': ('B 火力', 'CD毎。紅炎（持続ダメージ）を付ける', '4体まとめてから', 'atk'),
 '爆発の矢': ('B 火力', '破裂の矢の直後（感応中）に撃つと+50%', '破裂の矢の直後に。4体まで', 'atk'),
 '矢嵐': ('B 火力', 'CD毎。範囲気絶', '群れの中心で', 'atk'), '大自然の息吹': ('D 手動', '持続ダメージを解除し、次の被弾に備える', '持続ダメージを受けたら使う', 'man'), '隠れ身': ('D 手動', '戦闘前', '戦闘前', 'man'),
})
_TAIL[('RANGER', 'boss')] = ['ボスの開幕: バフマクロ → 狂風の矢 → 標的の矢（精密）→ 必中の矢（3段溜め）→ 連打マクロ。精密は標的の矢から10秒（③で15秒）なので、再使用ごとに掛け直します。破裂の矢と制圧の矢は精密中だけ使えます。破裂の矢の後5秒（感応）に爆発の矢を重ねると威力が50%上がります。']
_TAIL[('RANGER', 'mob')] = ['敵をまとめてから破裂の矢・グリフォンの矢・爆発の矢を当てます。捕縛の矢と爆発の罠は通常の回しに入れず、足止めが要る時だけ右の空きに置いて手動で使います。']
SLIB['ユスティエルの権能'] = ('D 手動', '大技の前に。PTへバリア', '被ダメージが重い時', 'man')
MOVE = {'破滅のシールド', '粉砕撃'}   # 突進するスティグマは手動
PLAN = {
 'TEMPLAR': dict(m1=['審判', '衰弱の猛打', 'シールド強打', '連続乱打', '猛烈な一撃'], d='0.01s', n1='シールド強打・破滅のシールドの後は審判を最優先。3秒以内に3連打。庇護の一撃・シールド突撃では起動しない',
   m2=['殲滅', '庇護の一撃'], L=[('懲罰', '即時発動。接敵前に使い、執行者を得る'), ('捕獲', '離れた敵・タゲが外れた敵の引き寄せ'), ('シールド突撃', '緊急回避の直後だけ使える')],
   R=[('衝撃解除', '気絶・転倒を受けた瞬間')],
   role={'猛烈な一撃': '敵対値とMP回復の平打ち。MPが切れる・タゲが安定しない時だけ、右の空きに置く'}),
 'CHANTER': dict(m1=['岩撃砕', '打撃砕', '岩撃砕', '百裂撃', '撃破砕'], d='0.1s', n1='打撃砕・回転撃の後2秒、マルクタンの怒りの後3秒は岩撃砕を優先',
   m2=['回転撃', '波動撃', '突進撃破', '裂波撃', '震動砕'], L=[], R=[('快癒の呪文', 'PTのHPが7割を切った時・デバフが付いた時'), ('衝撃解除', '気絶・転倒・つかみを受けた瞬間')],
   role={'撃破砕': 'MP回復の平打ち。MPが切れる時だけ、左の空きに置く', '突進撃破': '接近用。離されることが多い相手の時だけ、左の空きに置く',
         '裂波撃': 'ガード成功の後だけ使える', '震動砕': '緊急回避の直後だけ使える'}),
 'CLERIC': dict(m1=['断罪', '弱化の烙印', '断罪', '大地の裁き', '審判の雷'], d='0.1s', n1='弱化の烙印の後2秒間は断罪を優先。ほかの弱体効果では起動しない',
   m2=['苦痛の連鎖', '断罪', '神聖な気'], L=[('霹靂', '3段チャージ。手が空いた時に')], R=[('再生の光', 'PT戦闘中は維持'), ('治癒の光', '誰かのHPが7割を切った時'), ('快癒の光輝', '大技の後・デバフ解除'), ('衝撃解除', '気絶・転倒時')],
   role={'審判の雷': '雑魚4体以上をまとめた時の範囲用。使うなら連打マクロの最後の技と入れ替える'}),
 'SORCERER': dict(m1=['炎爆発', '極寒の風', '炎の槍', '炎の矢'], d='0.1s', n1='炎の矢を烈火までつなぐ。火の印があれば炎爆発を優先。炎の矢⑤を選んだら烈火命中後にも撃つ',
   m2=[], L=[('元素強化', '地獄の火炎の前に手動で使う'), ('集中の祈願', '地獄の火炎の1発目の後、中1で炎の槍を撃ってから手動で使う'), ('冬の束縛', '④で冬の幻影まで続ける。⑤は再使用45秒を30秒に短縮'), ('遅延爆発', '4秒後の爆発までに地獄の火炎を当てる')],
   R=[('地獄の火炎', '3段まで溜めて放つ。2発目は火気中の命中を優先'), ('氷鎖', sorcerer.ICE), ('', ''), ('衝撃解除', '気絶・転倒・氷結を受けた瞬間')],
   role={'火炎乱射': 'グロッキー中の相手にだけ使える。ボスがグロッキーになった時だけ空きに置く',
         '氷結': '炎系の手数を優先。凍る雑魚をまとめて止める時に使う',
         '氷結爆発': '氷結中の追撃用。行動不可免疫の敵への攻撃でも7%で活性化するため、使える時だけ手動で判断'}),
 'RANGER': dict(m1=['破裂の矢', '鋭穿の矢', '狂風の矢', '狙撃'], d='0.1s', n1='押しっぱなし。再使用が明けたものから出て、空きは狙撃（→連射→螺旋の矢）で埋まる。破裂の矢は精密中だけ出る',
   m2=[], L=[('標的の矢', '精密（クリティカル+300・増幅+5%）を切らさない。再使用ごとに'), ('必中の矢', '3段まで溜めて放つ。精密中は+35%'), ('速射', '移動しながら撃つ時・雑魚をまとめた時')],
   R=[('', ''), ('', ''), ('', ''), ('衝撃解除', '気絶・転倒を受けた瞬間')],
   role={'矢乱射': 'グロッキー中の相手か、感応中の爆発の矢の直後3秒だけ使える', '制圧の矢': '精密中だけ使える気絶技。足止め用',
         '爆発の罠': '足元に置く気絶の罠。雑魚狩り・対人用', '速射': '範囲攻撃。単体のボスでは狙撃の方が強い', '捕縛の矢': '4体に鈍化。雑魚狩り用'}),
}
_CIRC = '①②③④⑤⑥'
def _seq(names, d): return f' → {d} → '.join(_CIRC[i] + n for i, n in enumerate(names))
def _fit(L, R):
    """左右4つずつに収める（あふれた分は反対側へ）"""
    L, R = list(L), list(R)
    while len(R) > 4 and len(L) < 4:
        L.append(R.pop())
    while len(L) > 4 and len(R) < 4:
        R.append(L.pop())
    return L, R


def _bounded_slots(L, macs, R):
    """12枠へ収め、1マクロにつき最大6技にする。"""
    L, R = _fit(L, R)
    macs = [(title, list(names), delay, how) for title, names, delay, how in macs]
    overflow = []
    while len(L) > 4:
        overflow.append(L.pop())
    while len(R) > 4:
        overflow.append(R.pop())
    for name, how in overflow:
        macs.append((
            '単独補助', [name], '0.1s',
            f'{how}。自動連打せず、この中央枠を単独で押す',
        ))

    bounded = []
    for title, names, delay, how in macs:
        for start in range(0, len(names), 6):
            chunk = names[start:start + 6]
            suffix = f' {start // 6 + 1}' if len(names) > 6 else ''
            bounded.append((title + suffix, chunk, delay, how))
    assert len(bounded) <= 4, (L, bounded, R)
    return L, bounded, R


def _slots(L, macs, R):
    L, macs, R = _bounded_slots(L, macs, R)
    out = []
    for i in range(4):
        name, how = L[i] if i < len(L) else ('', '')
        out.append((f'左{i + 1}', '手動', [name] if name else [], name or '（空き）', how))
    for i in range(4):
        if i < len(macs):
            t, names, d, how = macs[i]
            out.append((f'中{i + 1}', 'マクロ', names, f'{t}: ' + _seq(names, d), how))
        else:
            out.append((f'中{i + 1}', 'マクロ', [], '（空き）', ''))
    for i in range(4):
        name, how = R[i] if i < len(R) else ('', '')
        out.append((f'右{i + 1}', '手動', [name] if name else [], name or '（空き）', how))
    return out

def fighter_preset(C, pu, acquired):
    """習得済みの通常技と、解放枠に収まるスティグマだけを配置する。"""
    locked = C['locked']
    if pu == 'pvp':
        priority = ['激怒', '血流遮断', '阻止不可', '空破斬', '瞬歩', '集中ガード', '拳気放出', '破砕']
        equip = [n for n in dict.fromkeys(priority + list(acquired)) if n in acquired][:C['stig_slots']]
    else:
        equip = C['equip'][pu]
    rows = [r for r in builds.LAYOUT['FIGHTER'][pu] if r[1] not in locked]
    left = [(n, how) for pos, n, _, _, how in rows if pos.startswith('左')]
    right = [(n, how) for pos, n, _, _, how in rows if pos.startswith('右')]
    manual = {'集中ガード': '敵の大技に合わせて防ぐ', '阻止不可': '相手の妨害に合わせて使う',
              '瞬歩': '追撃や離脱に使う', '全力': '怒りをため、暴走の前に使う'}
    if pu != 'pvp' and '空破斬' in equip:
        manual = {
            '集中ガード': manual['集中ガード'],
            '空破斬': '接敵・離された時に使う',
        }
    for n, how in manual.items():
        if n in equip and len(right) < 4:
            right.append((n, how))
    macros = []
    for pos, title in (('中1', '通常攻撃'), ('中2', '飛脚')):
        group = [(n, how) for p, n, _, _, how in rows if p == pos]
        if group:
            macros.append((title, [n for n, _ in group], '0.1s', '。'.join(how for _, how in group)))
    reactions = {n: how for n, how in builds.FIGHTER_CONDITIONAL.items() if n not in locked}
    if reactions:
        macros.append(('条件付き', list(reactions), '0.1s', '。'.join(f'{n}は{how}' for n, how in reactions.items())))
    rest = [n for n in equip if n not in dict(right)]
    if rest:
        if pu != 'pvp' and '空破斬' in equip and '全力' in rest:
            rest = ['全力'] + [n for n in rest if n != '全力']
            how = '全力で怒りをため、暴走直前に発動。ほかは習得した技の発動条件に合わせて使う'
        else:
            how = '習得した技の発動条件に合わせて使う。Lv1の攻撃技は装着のみ'
        macros.append(('スティグマ', rest, '0.1s', how))
    note = ('表層PvPで使う際の配置案です。取得済みの技から、接近と妨害を優先します。'
            if pu == 'pvp' else C['notes'][pu])
    tips = ['左と右の各4枠は手動、中央4枠はマクロです。']
    if '連環拳' not in locked and '疾風撃' not in locked:
        tips += builds.MACROS['FIGHTER'][pu]
    if '昇天打' not in locked:
        tips.append('地面強打などで闘気を得たら、効果中に爆裂拳と昇天打を当てます。')
    return dict(L=left, m=macros, R=right, equip=equip, mac=tips, note=note)


def make_lay(C, pu):
    if C['cls'] == 'FIGHTER':
        preset = fighter_preset(C, pu, ACQUIRED[C['k']])
        slots = _slots(preset['L'], preset['m'], preset['R'])
        return dict(slots=slots, off=[], mac=preset['mac'])
    cls = C['cls']; eq = C['equip'][pu]; r = SEL[C['k']]; i = 1 if pu == 'boss' else 2; pl = PLAN[cls]; un = UNUSED[cls]
    L_ = lambda n: SLIB.get(n, ('C スティグマ', '再使用ごとに', '再使用ごとに', 'atk'))
    kind = lambda n: L_(n)[3]
    manual = {n for n, _ in pl['L'] + pl['R']}
    group = SAME[cls]
    # 同職は先頭キャラの順を使い、取得状況が異なるときだけ個別の技を補う。
    eq = [n for n in group[0]['equip'][pu] if n in eq] + [n for n in eq if n not in group[0]['equip'][pu]]
    idle_count = _co.Counter(n for mate in group for n in SEL[mate['k']]['idle'])
    direct = [n for n in eq if idle_count[n] and n not in MOVE and n not in manual and kind(n) == 'atk']
    buffs = [n for n in eq if kind(n) == 'buff' and n not in manual]
    atks = [n for n in eq if kind(n) == 'atk' and n not in MOVE and n not in direct and n not in manual]
    m1 = [n for n in pl['m1'] if n not in un]; m2 = [n for n in pl['m2'] if n not in un] + atks
    macs = [('連打マクロ', m1, pl['d'], pl['n1']), ('CD火力マクロ', m2, '0.1s', '再使用が明けるたびに押す（押しっぱなしでも可）。出せるものから出る')]
    if cls == 'CLERIC':
        macs[1] = ('CD火力マクロ', m2, '0.1s', '断罪が再使用できる時に押す。苦痛の連鎖から3秒以内に断罪へ')
    elif cls == 'SORCERER':
        macs[1] = ('CD火力マクロ', m2, '0.1s', '敵が範囲内に留まる時に使う。火気中は地獄の火炎の2発目を優先')
    def included(row):
        return row[0] not in un and (row[0] not in STIG[cls] or row[0] in eq)
    L = [x for x in pl['L'] if included(x)] + [(n, L_(n)[i]) for n in eq if n in MOVE]
    # 全員が装着するだけのLv1攻撃は、複数なら通常の連打と別の枠にまとめる。
    reserve = [n for n in direct if idle_count[n] == len(group)]
    if len(reserve) >= 2:
        macs.append(('装着のみ', reserve, '0.1s', 'Lv1の装着のみ。通常の回しでは押さない'))
        direct = [n for n in direct if n not in reserve]
    for n in direct:
        note = '枠埋めLv1。回しには入れず、必要な時だけ' if idle_count[n] == len(group) else 'Lv1は装着のみ。Lv2以上は再使用ごとに手動で使う'
        L.append((n, note))
    if len(buffs) >= 2: macs.append(('バフマクロ', buffs, '0.1s', '開幕と、再使用が明けるたびに。' + '／'.join(f'{n}: {L_(n)[i]}' for n in buffs)))
    else: L += [(n, L_(n)[i]) for n in buffs]
    R = [x for x in pl['R'] if included(x)]
    def put(side, entry):
        if ('', '') in side:
            side[side.index(('', ''))] = entry
        else:
            side.append(entry)
    if cls == 'CHANTER':
        # 左2を防御、左3を長時間バフ、右4を攻めに固定。2人のLv差では移動しない。
        guard = '集中防御' if '集中防御' in eq else '暴風の呪文'
        attack = '滅火' if '滅火' in eq else '暴風の呪文'
        def selected(n):
            return (n, L_(n)[i]) if n in eq else ('', '')
        if not L or L[0][0] != '疾風の権能':
            L.insert(0, ('', ''))
        L.insert(1, selected(guard))
        L.insert(2, selected('守護の祝福'))
        R.append(selected('不敗のマントラ'))
        if attack == '滅火' and idle_count['滅火']:
            R.append(('滅火', 'Lv1は装着のみ。Lv2以上は敵を集めて手動で使う'))
        else:
            R.append(selected(attack) if attack != guard else ('', ''))
        for n in eq:
            if kind(n) in ('man', 'tog') and n not in dict(L + R):
                put(L, (n, L_(n)[i]))
    else:
        for n in eq:
            if kind(n) in ('man', 'tog') and n not in manual:
                put(R, (n, L_(n)[i]))
    if cls == 'CLERIC' and len(buffs) == 1:
        # 手動の回復・蘇生を優先。12枠を超すときだけ、単独バフをCD火力の先頭へ移す。
        needed = len(L) + len(R) + sum((len(names) + 5) // 6 for _, names, _, _ in macs)
        if needed > 12:
            buff = buffs[0]
            L.remove((buff, L_(buff)[i]))
            title, names, delay, how = macs[1]
            macs[1] = (title, [buff, *names], delay, f'{buff}を先に使う。{how}')
    slots = _slots(L, macs, R)
    placed = {n for s_ in slots for n in s_[2]}
    for n in C['equip'][pu]:
        assert n in placed, (C['k'], pu, n)
    off = [(n, f'外した方が火力指数 +{un[n]:.1f}%。' + pl['role'].get(n, '')) for n in sorted(un, key=lambda n: -un[n])]
    mac = ['並べ方: 左の4つと右の4つは手動、真ん中の4つがマクロです。攻めに使う手動技を左、守り・回復・常時ONを右に寄せています。']
    # ソーサラーの開幕順は _TAIL に一本化する。装着のみのLv1スティグマも開幕順には出さない。
    if cls == 'CLERIC':
        mac.append('戦い方: 保護の光を維持し、バフマクロ → 連打マクロ → 断罪の再使用後にCD火力マクロ。霹靂は回復に余裕がある時だけ。')
    elif cls != 'SORCERER':
        opening = [x[0] for x in L if (x[0] in eq and x[0] not in direct and kind(x[0]) not in ('man', 'tog')) or x[0] in ('懲罰', '霹靂')]
        if cls == 'CHANTER':
            opening = [n for n in ('守護の祝福', '暴風の呪文', '疾風の権能') if n in eq]
        mac.append('戦い方: ' + ('バフマクロ → ' if len(buffs) >= 2 else '') + ' → '.join(opening) + (' → ' if opening else '')
                   + '連打マクロを押しっぱなし。CD火力マクロは再使用が明けるたびに挟む。雑魚の群れでも同じ並びのまま使えます。')
    for n in direct + (['滅火'] if '滅火' in eq and idle_count['滅火'] else []):
        if n not in r['idle']:
            mac.append(f'{C["name"]}の{n}はLv{r["stg"][n]}。同職で配置をそろえるため、共通マクロの合間に手動で使います。')
    if off: mac.append('ホットバーに入れない技（火力計算で、使わない方が強いもの）: ' + '、'.join(n for n, _ in off) + '。理由は下の表。')
    for n in FX[cls].get('optional_pve', ()):
        off.append((n, pl['role'][n]))
    if '集中防御' in eq:
        mac.append('左2の集中防御は手動で使います。大きな攻撃を受ける直前まで温存してください。')
    if '守護の祝福' in eq:
        mac.append('左3の守護の祝福は開始前に使い、120秒ごとに更新します。')
    if '鋼鉄のバリア' in eq:
        mac.append('右3の鋼鉄のバリアは大技の前に手動で使います。右1の地獄の火炎を優先します。')
    mac.append('スティグマはクイックスロットに登録して初めて有効になります。マクロに入れたスティグマが有効にならない場合は、そのスティグマだけ左右の空きへ直接置いてください（マクロ内での扱いは未確認）。')
    if r['dropped']: mac.append('今回の選び直しで外したスティグマ: ' + '、'.join(r['dropped']) + '。')
    return dict(slots=slots, off=off, mac=mac + _TAIL[(cls, pu)])
for C in builds.CHARS:
    _lb = make_lay(C, 'boss')
    if C['cls'] == 'FIGHTER':
        C['lay'] = {'boss': _lb, 'mob': make_lay(C, 'mob')}
        _lb['mac'] += C['lay']['mob']['mac'][1:2]
        continue
    _lb['mac'] = _lb['mac'] + ['雑魚の群れを狩る時: ' + t for t in _TAIL[(C['cls'], 'mob')]]
    C['lay'] = {'boss': _lb, 'mob': make_lay(C, 'mob')}
    _hm = [n for n, v in HYB[C['cls']].items() if v == '雑魚狩り向け']
    _pre = ('対ボスと雑魚狩りを1つにまとめたPvE兼用のプリセットです。特化は、対ボス向けと雑魚狩り向けで並びが違うスキルについて、平均の火力が高い方を採りました'
            + (f'（雑魚狩り向けを採ったもの: {"・".join(_hm)}。ほかは対ボス向け）。' if _hm else '（すべて対ボス向けの並び）。'))
    _un = UNUSED[C['cls']]
    if _un: _pre += '使わない方が火力が上がる技（' + '・'.join(_un) + '）は回しとホットバーから外しています。'
    C['notes'] = {**C['notes'], 'boss': _pre + C['notes']['boss']}

# ---------- 表層PvPの装着: Lv20で比較し、取得済み・解放済みの枠だけを使う ----------
_MC = {c: gdata.MACROS[c]['pvp'][0] for c in ('TEMPLAR', 'CHANTER', 'CLERIC', 'SORCERER', 'RANGER')}
PVP: dict[str, dict] = {
 'nyr': dict(equip=['破滅のシールド', '処刑の剣', '神の懲罰', 'ネザカンのシールド', '高潔の甲冑', '保護のシールド'],
   m=[('拘束マクロC', ['シールド強打', '殲滅', '審判'], '0.1s', '気絶が入ったら転倒へつなぐ'), ('仕掛けマクロ', ['破滅のシールド', '処刑の剣'], '0.1s', '突進で転倒 → 防御−30%。続けて拘束マクロC'), ('連打マクロ', ['衰弱の猛打', '連続乱打'], '0.01s', '押しっぱなし')],
   L=[('神の懲罰', '範囲気絶。固まった相手に'), ('捕獲', '後衛を引き寄せ'), ('庇護の一撃', '耐性バフ')], R=[('衝撃解除', '拘束を受けた瞬間。①生け捕りで反撃'), ('ネザカンのシールド', '味方が集中攻撃を受けた時'), ('高潔の甲冑', '戦闘前'), ('保護のシールド', '集中攻撃をガードし、成功後に審判を使う')],
   mac=[_MC['TEMPLAR'], '手動: 破滅のシールド（転倒）→ 処刑の剣（防御−30%）→ マクロC の順で畳みかける。神の懲罰は固まった相手への範囲気絶。衝撃解除は①生け捕りで反撃。',
        '挑発と拿捕は外した（拿捕は未取得）。萎縮での火力ダウンは使えなくなる。'],
   note='突進・転倒から処刑の剣につなぎ、神の懲罰で集団を止めます。高潔の甲冑と保護のシールドを併用し、ネザカンのシールドは味方を守るために残します。'),
 'nimeya': dict(equip=['不敗のマントラ', 'マルクタンの怒り', '疾風の権能', '滅火', '暴風の呪文', '守護の祝福'],
   m=[('拘束マクロC', ['打撃砕', '波動撃', '岩撃砕'], '0.1s', '気絶から転倒・追撃につなぐ'), ('仕掛けマクロ', ['疾風の権能', '滅火'], '0.1s', '戦闘速度+20% → 範囲転倒。続けて拘束マクロC'), ('連打マクロ', ['百裂撃', '撃破砕'], '0.1s', '押しっぱなし。百裂撃⑤でガード・回避無視')],
   L=[('マルクタンの怒り', '③被治癒−100%・HP吸収−50%。回復を止めたい相手へ'), ('回転撃', '④封印'), ('突進撃破', '距離を詰めて追撃する'), ('守護の祝福', '交戦前に使用。最大HPを増やす')], R=[('衝撃解除', '拘束を受けた瞬間'), ('快癒の呪文', '味方のデバフ解除'), ('不敗のマントラ', '常時ON'), ('暴風の呪文', '仕掛ける直前に手動')],
   mac=[_MC['CHANTER'], '手動: 疾風の権能 → 滅火（転倒）→ マクロC。衝撃解除は拘束を受けたら即押し。マルクタンの怒りは敵ヒーラーに合わせる。',
        '左4の守護の祝福で交戦前に最大HPを増やします。'],
   note='表層PvPは2人とも守護の祝福を使い、暴風の呪文と滅火を併用します。暴風は常時ONではなく仕掛ける直前に手動で使い、疾風の権能から滅火で転倒させて拘束マクロにつなげます。'),
 'azema': dict(equip=['増幅の祈り', '保護の光', 'ユスティエルの権能', '破滅の声', '免罪', '召喚復活'],
   m=[('回復マクロC', ['治癒の光', '快癒の光輝'], '0.1s', '被弾した味方に合わせて押す'), ('攻撃マクロ', ['弱化の烙印', '断罪', '苦痛の連鎖', '断罪'], '0.1s', '回復の合間に弱化の後2秒、苦痛の後3秒以内に断罪')],
   L=[('増幅の祈り', '仕掛ける時。攻撃力+20%'), ('破滅の声', '回復される相手へ。被治癒−100%・HP吸収−50%'), ('ユスティエルの権能', '集中攻撃を受ける味方へ。バリア'), ('再生の光', '味方に維持')], R=[('衝撃解除', '拘束を受けた瞬間'), ('免罪', 'デバフを受けた味方に。解除＋回復'), ('保護の光', '常時ON'), ('召喚復活', '安全を確保してから倒れた味方に使う')],
   mac=[_MC['CLERIC'], '手動: 免罪はデバフを受けた味方に。破滅の声は敵ヒーラーへ。ユスティエルの権能は狙われた味方へ。',
        '右4の召喚復活は安全な場所で使います。'],
   note='保護の光を維持し、免罪とユスティエルの権能で味方を守ります。敵の回復には破滅の声を合わせ、味方が倒れたら召喚復活を使います。'),
}
# 表層PvPはチャンター2人で同じ装着・配置を使う。
PVP['nime'] = PVP['nimeya'].copy()
PVP['nimeiya'] = dict(equip=['元素強化', '遅延爆発', '鋼鉄のバリア', '氷雪の甲冑', '冬眠', '魂凍結'],
   m=[('氷結連携', ['氷結', '氷結爆発'], '0.1s', '氷結した時だけ氷結爆発へつなぐ'), ('拘束追撃', ['極寒の風', '炎の槍', '冬の束縛'], '0.1s', '相手を止めてから攻撃を重ねる'), ('連打マクロ', ['炎爆発', '炎の矢'], '0.1s', '押しっぱなし'),
      ('封印', ['魂凍結'], '0.1s', '詠唱や回復を止めたい相手へ。中4を単独で押す')],
   L=[('元素強化', '仕掛ける直前に手動で使う'), ('遅延爆発', '地獄の火炎を当てる相手へ'), ('地獄の火炎', '拘束中に3段まで溜める'), ('集中の祈願', 'バースト開始時に手動で使う')],
   R=[('衝撃解除', '拘束を受けた瞬間'), ('鋼鉄のバリア', '狙われた時'), ('氷雪の甲冑', '近接に捕まる前。持続は6秒固定'), ('冬眠', '集中攻撃を受けた時の退避')],
   mac=[_MC['SORCERER'], '手動: 元素強化 → 集中の祈願。氷結が入ったら氷結爆発を挟み、地獄の火炎へつなぎます。衝撃解除と3つの防御スティグマは状況を見て単独で使います。'],
   note='鋼鉄のバリアはPvEと共通。火の障壁・冷気暴風・氷河強打を氷雪の甲冑・冬眠・魂凍結に替えます。中4の魂凍結は相手の詠唱や回復に合わせて単独で使います。')
PVP['nimeia'] = dict(equip=['バイゼルの権能', '祝福のボウ', 'グリフォンの矢', '爆発の矢', '支援射撃', '大自然の息吹'],
   m=[('拘束マクロC', ['捕縛の矢', '制圧の矢', '鋭穿の矢'], '0.1s', '鈍化から気絶へつなぐ（制圧の矢は精密中だけ出る）'), ('バフマクロ', ['バイゼルの権能', '祝福のボウ', '支援射撃'], '0.1s', '仕掛ける直前。支援射撃のバリアも付く'),
      ('連打マクロ', ['破裂の矢', '狙撃'], '0.1s', '押しっぱなし')],
   L=[('標的の矢', '仕掛ける直前に精密を付ける'), ('必中の矢', '拘束中に3段まで溜める'), ('爆発の矢', '破裂の矢の直後に'), ('グリフォンの矢', '紅炎。動く相手ほど痛い')],
   R=[('衝撃解除', '拘束を受けた瞬間'), ('爆発の罠', '近づかれる前に足元へ'), ('速射', '移動しながら削る'), ('大自然の息吹', '持続ダメージを受けたら手動で解除')],
   mac=[_MC['RANGER'], '手動: バフマクロ → 標的の矢 → 拘束マクロC → 必中の矢。破裂の矢の後5秒は爆発の矢の威力が上がります。衝撃解除は拘束を受けたら即押し。'],
   note='PvEと同じ装着を使えます。右4の大自然の息吹で持続ダメージを解除し、爆発の罠と捕縛の矢で距離を保ちます。')

def surface_preset(C, template, acquired):
    """旧スナップショットや未取得の技にも対応し、装着リストと配置を一緒に絞る。"""
    priority = template['equip']
    slots = C['stig_slots']
    alternatives = [n for n, _ in RB.steps_for(C['cls'], acquired)]
    equip = [n for n in dict.fromkeys(priority + alternatives) if n in acquired][:slots]
    if equip == priority:
        return template
    skipped = set(priority) - set(equip)
    left, right = ([(n, how) for n, how in template[side] if n not in skipped] for side in ('L', 'R'))
    macros = []
    for title, names, delay, how in template['m']:
        kept = [n for n in names if n not in skipped]
        if kept:
            macros.append((title, kept, delay, how if kept == names else '残った技を状況に合わせて使います。'))
    extras = [n for n in equip if n not in priority]
    while extras and len(right) < 4:
        right.append((extras.pop(0), '代替の手動枠。相手に合わせて使う'))
    while extras and len(left) < 4:
        left.append((extras.pop(0), '代替の手動枠。相手に合わせて使う'))
    if extras:
        macros.append(('代替枠', extras, '0.1s', '未取得の技に代えて使用'))
    msg = f'表層PvPは取得済みの技で{len(equip)}/{slots}枠を使用します。'
    return dict(equip=equip, L=left, R=right, m=macros, note=msg, mac=[template['mac'][0], msg])


for C in builds.CHARS:
    if C['cls'] == 'FIGHTER':
        PVP[C['k']] = fighter_preset(C, 'pvp', ACQUIRED[C['k']])
    else:
        PVP[C['k']] = surface_preset(C, PVP[C['k']], ACQUIRED[C['k']])
    pv = PVP[C['k']]
    C['equip'] = {**C['equip'], 'pvp': pv['equip']}
    _sl = _slots(pv['L'], pv['m'], pv['R']); _pl = {n for x in _sl for n in x[2]}
    # 通常PvPの回しも実際の配置から作る。氷結の成功率が必要な追撃は含めない。
    _job = C['cls']
    _conditional = builds.FIGHTER_CONDITIONAL if _job == 'FIGHTER' else {'氷結爆発'}
    FX[_job]['rot']['pvp'] = [n for n in FX[_job]['act'] if n in _pl and n not in _conditional]
    for n in pv['equip']: assert n in _pl, (C['k'], n)
    C['lay'] = {**C['lay'], 'pvp': dict(slots=_sl, off=[], mac=['並べ方: 左の4つと右の4つは手動、真ん中の4つがマクロです。'] + pv['mac'][1:])}
    C['notes'] = {**C['notes'], 'pvp': pv['note']}
