# -*- coding: utf-8 -*-
# 火力モデル（スキルLv＋特化＋スティグマ）。データ（FX）を作り、同じ手順の evaluate() で期待火力を出す。JS 側（planner.py）も同じ手順
import json, re, sys
sys.path.insert(0, '.')
RAW = json.load(open('skills_lv2.json', encoding='utf-8'))
RAW.update(json.load(open('skills_lv2_sorc.json', encoding='utf-8')))   # ソーサラー（2026-12-12 取得）
PRAW = json.load(open('skills_lv.json', encoding='utf-8'))   # パッシブ（前回取得分）
PRAW.update({k: v for k, v in json.load(open('skills_lv_sorc.json', encoding='utf-8')).items() if int(k[2:5]) >= 700})
RAW.update(json.load(open('skills_lv2_ranger.json', encoding='utf-8')))   # レンジャー（2026-12-20 取得）
PRAW.update({k: v for k, v in json.load(open('skills_lv_ranger.json', encoding='utf-8')).items() if int(k[2:5]) >= 700})
RAW.update(json.load(open('skills_lv2_fighter.json', encoding='utf-8')))  # ファイター（2026-12-21 取得）
PRAW.update({k: v for k, v in json.load(open('skills_lv_fighter.json', encoding='utf-8')).items() if int(k[2:5]) >= 700})
CLS = {'12': 'TEMPLAR', '18': 'CHANTER', '17': 'CLERIC', '15': 'SORCERER', '14': 'RANGER', '19': 'FIGHTER'}
TH = (5, 10, 15, 20)
ASSUME = dict(chain=0.5, extra=0.2, debuff_up=0.8, cdnone=1.5, proc_up=0.8)  # 貫通砕だけは別（1.5倍）  # 数値が公開されていない効果の仮定
# 苦痛の連鎖は10秒間／再使用20秒。②の延長は持続ダメージのみとする。
PAIN_UP = 10 / 20 * ASSUME['debuff_up']
DMG = r'([\d.]+) \+ 攻撃力の([\d.]+)%'
def first(r): return r.split(' | ')[0]
def series(rows, rx, grp=1, n=None):
    out = []
    for r in rows:
        m = re.search(rx, first(r)); out.append(float(m.group(grp)) if m else 0.0)
    return out
def pad(v, n=26): return (v + [v[-1]] * n)[:n]
CHAIN = {'猛烈な一撃': ['会心の一撃', '必死の一撃'], '連続乱打': ['戒めの一撃'], '撃破砕': ['共鳴砕', '霹靂砕'], '百裂撃': ['破裂撃'],
         '大地の裁き': ['雷電', '放電'], '審判の雷': ['天罰'], '炎の矢': ['炸裂', '烈火'], '氷鎖': ['冷気波動'],
         '狙撃': ['連射', '螺旋の矢'], '連撃': ['重撃', '強撃']}
BYNAME = {(CLS[i[:2]], s['n']): (i, s) for i, s in RAW.items()}
TICKS = {'神聖な気': 5}
# ヒット数（gaming.tools の説明データ [[damage:min:固定:%:ヒット数]]。表示値は1ヒット分で、questlog の合計値＝表示値×ヒット数と一致）
HITS = {'支援射撃': 4, '連続乱打': 3, '神の懲罰': 3, '閃光乱舞': 4, '稲妻乱射': 4, '撃破砕': 2, '共鳴砕': 5, '百裂撃': 2, '破裂撃': 2, '波動撃': 2, '滅火': 3, '疾風乱舞': 4,
        '連撃': 3, '重撃': 2, '強撃': 2, '飛脚': 3, '回転脚': 2, '台風連打': 4,
        '破砕': 2, '血流遮断': 2}
# 持続ダメージ（questlog のスキルデータ: 命中時の値に対する比。合計値として扱う）
DOT = {'苦痛の連鎖': 1.25, '弱化の烙印': 1.25, '大地の懲罰': 1.0, '破滅の声': 2.6,
       '冷気暴風': 1.0, '火の障壁': 1.0,   # ソーサラーの凍傷・残火は値が「?」のため、大地の懲罰と同じ1倍と仮定
       'グリフォンの矢': 1.0, '鋭穿の矢': 0.5}   # レンジャーの紅炎（10秒）・出血（6秒）も値が「?」。紅炎は1倍、短い出血は半分と仮定
TCOST = {'霹靂': 2.0, '地獄の火炎': 2.0, '必中の矢': 2.0, '爆裂拳': 2.0, '昇天打': 2.0,
         '弱化の烙印': 1 / 1.3}  # 懲罰は即時化。弱化はモーションが30%高速化
FLAG_DEFATK = 0.015             # 戦場の旗: 防御力の1.5%が攻撃力に（プレイヤー計測・確度低。Lv15の特化で×1.2）

# 日本語版「クラスの変更事項」。保存済みのシーズン1の威力に一度だけ適用する。
# 2026-12-16: https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2245005afb139813518255
# 2026-12-23: https://aion2.plaync.com/ja-jp/board/update/view?articleId=6b2b7f80792f576aeb65659f
# 同率で変わった連続技は親にまとめる。戒めだけは連続乱打の2打目に限る。
PVE_DAMAGE = {
    '戒めの一撃': 0.90, '審判': 1.30,
    '百裂撃': 1.10, '岩撃砕': 1.20, '回転撃': 1.20, '風の約束': 1.20,
    '大地の裁き': 1.50, '審判の雷': 1.20, '神聖な気': 1.60, '断罪': 1.50,
    '霹靂': 1.30, '神の恩恵': 1.50, '高潔な気': 1.10 * 1.50,  # 12/16と12/23の調整を順に適用
    # 12/23公式の飛脚・昇降拳・衝拳のうち、保存データで通常時に使うのは飛脚。
    '飛脚': 1.10, '地面強打': 1.20, '全力': 0.85,
    '炎の槍': 1.20, '炎爆発': 1.20, '冬の束縛': 3.50, '強化の恩恵': 1.50,
    '地獄の火炎': 0.80, '極寒の風': 0.80, '氷結': 1.20, '遅延爆発': 1.10,
    # 炸裂・烈火は炎の矢の連続技なので、親へ一度だけ適用する。
    '炎の矢': 1.05,
}
PVP_DAMAGE = {'審判': 1.10, '冬の束縛': 1.05, '氷結爆発': 1.15, '強化の恩恵': 1.50}
COOLDOWNS = {'シールド強打': 7, '審判': 7, '庇護の一撃': 45, '破滅のシールド': 45, '冬の束縛': 45}
FIXED_SUMMON = {'極寒の風', '冷気暴風', '火の障壁'}
# レンジャー: 技を使うと付く自分の状態（精密・狂風・感応）を、効果時間÷再使用時間の割合で常時の効果として扱う。
# 精密（標的の矢 10秒／再使用10秒）は掛け直しの遅れを見て8割、狂風（狂風の矢 10秒／20秒）は5割、感応（破裂の矢 5秒／15秒）は1/3。
SKILL_ST = {
    '標的の矢': {'crit': 300 * ASSUME['debuff_up'], 'amp': 5 * ASSUME['debuff_up']},
    '狂風の矢': {'speed': 3.5, 'pveAmp': 3.5, 'pvpAmp': 1.75},
    '破裂の矢': {'amp': 20 * 5 / 15},
}
# 条件つきの威力: 必中の矢は精密中+35%（精密を8割維持）、爆発の矢は感応中+50%（破裂の矢の直後に合わせて8割）。
COND_MUL = {'必中の矢': 1 + 0.35 * ASSUME['debuff_up'], '爆発の矢': 1 + 0.5 * ASSUME['debuff_up']}
WATER = {'氷鎖', '氷結', '氷結爆発', '冬の束縛', '極寒の風', '冷気暴風', '氷河強打', '冷気召喚'}


def aura_bonus(level: int) -> float:
    """不敗のマントラ／保護の光。PvPの増幅・耐性はPvEの半分。"""
    return 5 + 0.5 * level if level > 0 else 0


def season_values(name, data):
    """Pythonとブラウザに同じ数値を渡す。未変更の項目は持たせない。"""
    if name in COOLDOWNS:
        data['cd'] = COOLDOWNS[name]
    if name in PVE_DAMAGE:
        data['pve'] = PVE_DAMAGE[name]
    if name in PVP_DAMAGE:
        data['pvp'] = PVP_DAMAGE[name]
    if name in FIXED_SUMMON:
        data['fixed'] = True
    if name in WATER:
        data['water'] = True
    return data

# ---- 特化（スキル）: 短い説明文 → 効果 ----
def spec_effect(skill, text):
    t = text; e = {}
    if re.search(r'多段ヒット\+50%', t): e['mp'] = 0.5
    elif re.search(r'必ず多段ヒット|無視の多段ヒット', t): e['mp'] = 1.0
    # 「暴走中のみ」は暴走維持率が分からないため、通常時の無条件クリティカルにしない。
    if '暴走中のみ' not in t and re.search(r'確定クリティカル|無視のクリ', t):
        e['crit'] = 1
    m = re.search(r'少ないほど最大\+(\d+)%', t)
    if m: e['mul'] = 1 + int(m.group(1)) / 100; e['m'] = ['boss', 'pvp']
    m = re.search(r'多いほど最大\+(\d+)%', t)
    if m: e['mul'] = 1 + int(m.group(1)) / 100; e['m'] = ['pve']
    m = re.search(r'免疫対象にダメ\+(\d+)%', t)
    if m:
        e['mul'] = 1 + int(m.group(1)) / 100
        e['m'] = ['boss']
    m = re.fullmatch(r'CD-(\d+)s', t)
    if m: e['cda'] = -int(m.group(1))
    if re.fullmatch(r'CDなし|CD削除', t): e['cdnone'] = ASSUME['cdnone']
    m = re.fullmatch(r'(?:命中で)?(.+?)CD-(\d+)s', t)
    if m and not re.fullmatch(r'CD-(\d+)s', t) and '[' not in m.group(1): e['cdo'] = [m.group(1), int(m.group(2)), 1]
    if t == '[放電]で霹靂CD-7s': e['cdo'] = ['霹靂', 7, 1 / 3]
    m = re.fullmatch(r'スキルクリティカル\+(\d+)(%?)', t)
    if m: e['skillCritPct' if m.group(2) else 'skillCrit'] = int(m.group(1))
    if '[貫通砕]追加' in t: e['ex'] = 1.5      # 「岩撃砕1打目の1.5倍」（プレイヤー記述・確度低）
    elif '[冬の幻影]追加' in t: e['ex'] = 1.2  # 韓国版Lv10の基本係数比（646.25 / 538.55）。氷結ボーナスは除外
    elif re.search(r'\d連続\[.+?\]追加', t): e['ex'] = ASSUME['chain']
    elif t in ('的中時に追加ダメ', '[戒めの一撃]追加ダメ'): e['ex'] = ASSUME['extra']
    if t == '[天罰]+1回': e['chx'] = 1
    m = re.fullmatch(r'スキル速度\+(\d+)%', t)
    if m: e['tcm'] = 1 / (1 + int(m.group(1)) / 100)
    if t == 'DoT+3s': e['dotm'] = 1.3
    if 'DoT間隔半減' in t: e['dotm'] = 1.5
    if t == '発射速度+50%': e['tm'] = 1.5
    if t == '持続+3s' and skill == '神聖な気': e['ta'] = 3
    if t == '持続中に防御-15%': e['st'] = {'defDown': 15 * ASSUME['debuff_up']}
    if t == 'PvE耐性-10%・PvP耐性-5%': e['st'] = {'pveAmp': 10 * PAIN_UP, 'pvpAmp': 5 * PAIN_UP}
    # ソーサラー
    m = re.fullmatch(r'(.+?)CD-(\d+)s\(槍ごと\)', t)
    if m: e['cdo'] = [m.group(1), int(m.group(2)), 1]
    if skill == '冬の束縛' and '冬の欠片' in t:
        # 日本語の告知では持続時間の明示なし。韓国版の10秒で試算し、水属性分は対象技だけに加算。
        e['st'] = {'pveAmp': 7 * 10 / 45, 'pvpAmp': 3.5 * 10 / 45, 'waterAmp': 7 * 10 / 45}
        e['buff_cd'] = 45  # 冬の束縛⑤と併用する場合は短縮後の再使用時間で平均する
    if '火属性増幅+5%(10s)' in t: e['st'] = {'amp': 5}             # 烈火のたびに10s。連打でほぼ常時
    if t == '3s後に遅延ダメ': e['ex'] = ASSUME['extra']
    if t == '火属性の持続ダメ(10s)': e['ex'] = ASSUME['extra']
    # レンジャー
    if skill == '標的の矢':
        if t == '精密+5s': e['st'] = {'crit': 300 * (1 - ASSUME['debuff_up']), 'amp': 5 * (1 - ASSUME['debuff_up'])}   # 15秒／再使用10秒で切れ目なし
        if t == '精密中 完璧+10%': e['st'] = {'perfect': 10 * ASSUME['debuff_up']}
        if t == '連続発動+1回': e['mul'] = 2.0
    if skill == '狂風の矢':
        if t == '狂風+5s':
            e['st'] = {'speed': 1.75, 'pveAmp': 1.75, 'pvpAmp': 0.875}  # 15秒／20秒
            # ⑤の有効率は95%。①を同時取得したときは残りの5%だけ加算。
            e['gale_extend'] = True
        if t == 'CD-10s': e['st'] = {'speed': 3.15, 'pveAmp': 3.15, 'pvpAmp': 1.575}      # 10秒／10秒を掛け直しの遅れ込みで95%
    if skill == '破裂の矢' and t == '感応+2s': e['st'] = {'amp': 20 * 2 / 15}
    if t == '[鋭穿の矢]+1回': e['mul'] = 2.0
    if t == '出血+2s': e['dotm'] = 8 / 6
    # ファイター。暴走の維持時間と闘気を主力へ合わせられる割合は未計測のため、ここでは数えない。
    if skill in ('地面強打', '震脚') and t == '連続発動+1回':
        e['mul'] = 2.0
    if skill == '爆裂拳' and t == '前方ダメージ増幅+10%（10秒）':
        e['st'] = {'dirAmp': 10}
    if skill == '連環拳' and t == '正面でダメージ+20%':
        e['mul'] = 1.2
    return e

# ---- スティグマ: 個別の定義（火力に関わるものだけ）。st=効果中のステータス、spec=Lv5/10/15/20 の特化 ----
def sst(**k): return k
STIG_DEF = {
 'CHANTER': {
  '滅火': dict(dmg=1, spec=[dict(mul=1.2, m=['pve']), {}, dict(crit=1), {}]),
  '不敗のマントラ': dict(tog=1, spec=[dict(st=sst(crit=100)), dict(st=sst(critAmp=5)), {}, dict(st=sst(perfect=10))]),
  'マルクタンの怒り': dict(dmg=1, spec=[dict(mul=1.2, m=['boss', 'pvp']), {}, {}, {}]),
  '疾風の権能': dict(dur=r'^([\d.]+)s間', st=[('speed', r'自分の戦闘速度が([\d.]+)%'), ('cdr', r'スキル再使用時間が([\d.]+)%')],
               spec=[dict(cda=-30), {}, dict(st=sst(crit=200)), dict(st=sst(atkPct=20))]),
  '守護の祝福': dict(tog=1, spec=[{}, {}, dict(pmul={'風の約束': 1.5}), {}]),
  '粉砕撃': dict(dmg=1, stc=sst(defDown=30), up=5, spec=[dict(cda=-15), {}, dict(crit=1), {}]),
  '結縛の烙印': dict(dmg=1, spec=[{}, {}, {}, {}]), '強襲衝撃': dict(dmg=1, spec=[{}, {}, {}, {}])},
 'TEMPLAR': {
  '神の懲罰': dict(dmg=1, spec=[dict(mul=1.2, m=['boss', 'pvp']), {}, dict(st=sst(pveAmp=10), up=10), {}]),
  '挑発': dict(dmg=1, spec=[dict(st=sst(pveAmp=10, pvpAmp=10), up=15), {}, dict(cda=-5), {}]),
  '破滅のシールド': dict(dmg=1, spec=[dict(rst='殲滅'), {}, {}, {}]),
  '高潔の甲冑': dict(tog=1, spec=[{}, dict(pmul={'侮辱の咆哮': 1.5}), dict(pmul={'激昂': 1.5}), {}]),
  '戦場の旗': dict(dur=r'^([\d.]+)s間', defatk=FLAG_DEFATK, spec=[dict(st=sst(multi=10)), dict(st=sst(wAmp=10)), dict(defmul=1.2), dict(cda=-30)]),
  '処刑の剣': dict(dmg=1, stc=sst(defDown=30), up=5, spec=[dict(cda=-15), {}, dict(crit=1), {}]),
  '拿捕': dict(dmg=1, spec=[{}, {}, dict(cda=-30), {}]), '強襲猛撃': dict(dmg=1, spec=[{}, {}, {}, {}])},
 'SORCERER': {
  '元素強化': dict(dur=r'^([\d.]+)s間', st=[('amp', r'火属性攻撃力が([\d.]+)%')],
              spec=[{}, dict(pmul={'炎のローブ': 1.5}), dict(pmul={'強化の恩恵': 1.5}), dict(st=sst(amp=10))]),
  '遅延爆発': dict(dmg=1, stc=sst(amp=15), up=4, spec=[{}, dict(cda=-10), {}, dict(st=sst(amp=10), up=4)]),
  '冷気暴風': dict(dmg=1, spec=[dict(mul=1 + ASSUME['extra']), {}, {}, dict(dotm=2.0)]),
  '火の障壁': dict(dmg=1, spec=[dict(mul=1 + ASSUME['extra'], pveExtra=ASSUME['extra'] * 0.2),
                              {}, {}, dict(dotm=2.0)]),
  '氷河強打': dict(dmg=1, spec=[dict(mul=1.2, m=['pve']), dict(cda=-30), {}, {}]),
  '神聖爆発': dict(dmg=1, spec=[{}, {}, {}, {}]), 'ルミエルの空間': dict(dmg=1, spec=[dict(mul=1.2, m=['pve']), {}, {}, dict(cda=-30)]),
  '魂凍結': dict(dmg=1, spec=[{}, {}, {}, {}]), '強襲爆撃': dict(dmg=1, spec=[dict(st=sst(atkPct=20), up=5), {}, {}, {}])},
 'RANGER': {
  'バイゼルの権能': dict(dur=r'^([\d.]+)s間', st=[('atkPct', r'攻撃力が([\d.]+)%')],
                 spec=[dict(st=sst(perfect=10)), dict(pmul={'集中の眼': 1.5}), dict(pmul={'ハンターの決意': 1.5}), {}]),
  '祝福のボウ': dict(dur=r'^([\d.]+)s間', st=[('crit', r'クリティカルを([\d.]+)')],
              spec=[dict(st=sst(multi=50)), {}, dict(st=sst(critAmp=20)), dict(st=sst(hard=7))]),
  'グリフォンの矢': dict(dmg=1, spec=[{}, dict(dotm=2.0), dict(mul=1 + ASSUME['extra']), dict(dotm=2.0)]),
  # 感応中の再使用50%減は、破裂の矢に合わせて8割で起きるとして 25秒→15秒 相当
  '爆発の矢': dict(dmg=1, spec=[dict(cda=-20), dict(mul=(1 + 1.0 * ASSUME['debuff_up']) / (1 + 0.5 * ASSUME['debuff_up'])), dict(crit=1), dict(cda=-10)]),
  # 球体は攻撃の的中ごとに25%（0.5秒に1回まで）。15秒で4回当たる見込み。発動率+25%と持続+15秒はそれぞれ2倍
  '支援射撃': dict(dmg=1, spec=[dict(mul=2.0), dict(mul=2.0), dict(cda=-30), dict(crit=1)]),
  '矢嵐': dict(dmg=1, spec=[dict(mul=1.2, m=['pve']), {}, {}, {}]), '奇襲蹴り': dict(dmg=1, spec=[{}, {}, {}, {}]),
  '幻影の矢': dict(dmg=1, spec=[{}, {}, {}, dict(mul=2.0)]), '封印の矢': dict(dmg=1, spec=[{}, {}, {}, {}]),
  '結縛の罠': dict(dmg=1, spec=[{}, {}, {}, dict(cda=-30)]), '強襲強打': dict(dmg=1, spec=[dict(st=sst(atkPct=20), up=5), {}, {}, {}])},
 'FIGHTER': {
  # 怒りの実測回復量がないため、激怒は公開されている効果時間内の増幅だけを平均する。
  '激怒': dict(dur=r'.*?([\d.]+)s間',
             st=[('pveAmp', r'PvEダメージ増幅が([\d.]+)%'), ('pvpAmp', r'PvPダメージ増幅が([\d.]+)%')],
             spec=[{}, dict(st=sst(crit=100)), {}, dict(cda=-30)]),
  '空破斬': dict(dmg=1, spec=[{}, {}, {}, dict(crit=1)]),
  '震脚': dict(dmg=1, spec=[{}, {}, {}, dict(mul=2.0)]),
  # 破砕は「8回的中ごと」の成立回数が未計測。1回の発動につき公開値の2ヒットを1組だけ数える。
  '破砕': dict(dmg=1, spec=[{}, {}, {}, dict(mul=1.2)]),
  '血流遮断': dict(dmg=1, spec=[{}, {}, {}, {}]),
  # 分身の発動率は公開値どおりだが、10.5秒間の攻撃回数が実測できないため召喚ダメージは数えない。
  '分身': dict(spec=[{}, dict(st=sst(hard=7), up=10.5), {}, dict(cda=-30)]),
  '集中ガード': dict(spec=[{}, {}, {}, {}]),
  '阻止不可': dict(spec=[{}, {}, {}, {}]),
  # 全力の威力幅は消費怒りで変わる。通常の抽出処理が取る下限値を使い、最大怒りを仮定しない。
  '全力': dict(dmg=1, spec=[{}, {}, dict(cda=-30), {}]),
  '強襲打撃': dict(dmg=1, spec=[dict(st=sst(atkPct=20), up=5), {}, {}, {}]),
  # 斬影拳は公開係数を個別に取り込めるまで加算しない。
  '拳気放出': dict(dmg=1, spec=[{}, {}, dict(crit=1), {}]),
  'エリア召喚': dict(dmg=1, spec=[{}, {}, {}, {}]),
  '瞬歩': dict(dmg=1, spec=[{}, {}, dict(crit=1), {}])},
 'CLERIC': {
  '大地の懲罰': dict(dmg=1, spec=[dict(dotm=2.0), dict(st=sst(hard=10), up=10), dict(st=sst(atkPct=10), up=10), dict(upadd=10, dotm=2.0)]),
  '増幅の祈り': dict(dur=r'^([\d.]+)s間', st=[('atkPct', r'攻撃力が([\d.]+)%')],
               spec=[dict(st=sst(pveAmp=20)), dict(pmul={'神の恩恵': 1.5}), dict(pmul={'大地の恩恵': 1.5}), dict(st=sst(atkPct=15))]),
  '高潔な気': dict(pet=2, spec=[{}, dict(mul=1 + 0.2 * ASSUME['debuff_up']), dict(mul=1.3, m=['boss']), dict(petcd=-1)]),
  '保護の光': dict(tog=1, spec=[{}, {}, {}, dict(st=sst(perfect=10))]),
  '破滅の声': dict(dmg=1, spec=[dict(mul=1.2, m=['pve']), {}, dict(st=sst(crit=200), up=20), dict(dotm=1.5)]),
  '権能爆発': dict(dmg=1, spec=[{}, dict(crit=1), {}, {}]),
  '束縛': dict(dmg=1, spec=[{}, {}, {}, {}]), '強襲烙印': dict(dmg=1, spec=[{}, {}, {}, {}])},
}
PAS_RX = [(r'PvEダメージ増幅が([\d.]+)%', 'pveAmp'), (r'PvPダメージ増幅が([\d.]+)%', 'pvpAmp'), (r'クリティカル ダメージ増幅が([\d.]+)%', 'critAmp'),
          (r'(?<![A-Za-z方])クリティカルが([\d.]+)(?:、|増加)', 'crit'), (r'強打が([\d.]+)%', 'hard'), (r'完璧が([\d.]+)%', 'perfect'),
          (r'前方ダメージ増幅が([\d.]+)%', 'dirAmp'), (r'攻撃力が([\d.]+)%増加', 'atkPct'),
          (r'対象のPvEダメージ耐性を([\d.]+)%', 'pveAmp'), (r'PvPダメージ耐性を([\d.]+)%減少', 'pvpAmp')]
PROC = {'断罪の加護': 0.5 * ASSUME['proc_up'], '神の恩恵': 1.0 * ASSUME['proc_up'], '風の約束': 'crit',
        # ソーサラー（再発動1s・確率。火の印は火属性の的中ごと20%、冷気召喚は鈍化中の対象に50%、生気蒸発はHPが51%超の間）
        '火の印': 0.2 * ASSUME['proc_up'], '冷気召喚': 0.5 * 0.5 * ASSUME['proc_up'], '強化の恩恵': 0.5 * ASSUME['proc_up'], '生気蒸発': 0.5 * ASSUME['proc_up'],
        # レンジャー（再発動1s）。集中砲火は持続ダメージ中の対象に50%（紅炎・出血をおよそ8割維持）、近接射撃は的中ごと25%、
        # 束縛の眼は鈍化・束縛中の対象だけ。おすすめのPvEの回しに鈍化・束縛の技（捕縛の矢など）が無いので 0（火力に数えない）、
        # ハンターの魂はクリティカル時50%
        '集中砲火': 0.5 * 0.8 * ASSUME['proc_up'], '近接射撃': 0.25 * ASSUME['proc_up'],
        '束縛の眼': 0.0, 'ハンターの魂': 'crit',
        # 正面突破は前方攻撃時25%。立ち位置と再発動の遅れを既存の成立率で調整する。
        # 衝撃打（衝撃系・グロッキー中）と軽量化（対象HP50%以上）は成立時間が未計測なので数えない。
        '正面突破': 0.25 * ASSUME['proc_up']}

# 自分にかけるバフの技: dur=効果時間の正規表現、st=(ステータス, 値, そのLvから), cd16=Lv16の特化⑤で再使用短縮
SELFBUFF = {'SORCERER': {'集中の祈願': dict(dur=r'^([\d.]+)s間', cd=60, cd16=0,
                                       st=[('atkPct', 10, 1), ('atkPct', 10, 8), ('speed', 10, 12)])}}
GATE_RX = r'スキル使用時に(\d+(?:\.\d+)?)s間、スキル\[([^\]]+)\]を使用できます'
def gate_sources(X, mode):
    """回しに入っている技を使えるようにする技（スティグマ含む）の名前"""
    return {src for t, d in X.get('gate', {}).items() if t in X['rot'][mode] for src in d}
def build(gd):
    """gd: SPEC / P / LAYOUT を持つモジュール（research_patch 適用後の gdata）"""
    import skillmodel as SMO
    FX = {}
    for cls in CLS.values():
        act = {}; unmapped = []
        for name, specs in gd.SPEC[cls].items():
            if (cls, name) not in BYNAME: continue
            sid, s = BYNAME[(cls, name)]; rows = s['rows']
            ms = [re.findall(DMG, first(r)) for r in rows]
            if not ms[0]: continue
            cdm = re.search(r'再使用時間\s*([\d.]+)s', s['hdr'])
            # 即時化後のグローバル版係数は非公開。旧版の最大チャージは使わず、初段を暫定値とする。
            if name == '懲罰':
                ms = [m[:1] for m in ms]
            h_ = HITS.get(name, 1)
            a = dict(F=pad([float(m[-1][0]) * h_ for m in ms]), c=pad([float(m[-1][1]) * h_ for m in ms]), cd=float(cdm.group(1)) if cdm else 0, t=TICKS.get(name, 1),
                     ch=[], sp=[], dot=DOT.get(name, 0), tc=TCOST.get(name, 1))
            if cls == 'FIGHTER' and name == '連環拳':
                # 通常状態ではクリティカル時だけ使用可能。暴走の維持時間は未計測なので常時使用にはしない。
                a['availability'] = 'crit'
            if name == '苦痛の連鎖':
                a['st'] = {'pveAmp': 5 * PAIN_UP, 'pvpAmp': 2.5 * PAIN_UP}
            if name in SKILL_ST:
                a['st'] = dict(SKILL_ST[name])
            if name in COND_MUL:
                a['F'] = [x * COND_MUL[name] for x in a['F']]; a['c'] = [x * COND_MUL[name] for x in a['c']]
            for cn in CHAIN.get(name, []):
                cr_ = BYNAME[(cls, cn)][1]['rows']; hc = HITS.get(cn, 1)
                a['ch'].append(season_values(cn, dict(F=pad([x * hc for x in series(cr_, DMG, 1)]),
                                                      c=pad([x * hc for x in series(cr_, DMG, 2)]))))
            for t in specs:
                e = spec_effect(name, t); a['sp'].append(e)
                if not e: unmapped.append(f'{name}:{t}')
            if name == '審判':
                # 1回の起動で基本3連までを見込む。③は2打目以降に下限25%だけを計上。
                a['burst'] = 3
                a['sp'][2] = dict(chainExtra=0.25)
                a['sp'][4] = dict(power=10, uptime=ASSUME['proc_up'])
            act[name] = season_values(name, a)
        pas = {}; proc = {}
        for sid, s in PRAW.items():
            if CLS[sid[:2]] != cls or int(sid[2:5]) < 700: continue
            R = SMO.rows(s); st = {}
            for rx, key in PAS_RX:
                v = [(lambda m: float(m.group(1)) if m else 0)(re.search(rx, r)) for r in R]
                if any(v): st[key] = [x + y for x, y in zip(st.get(key, [0] * 26), v)]
            if s['n'] == '激昂':
                st['pveAmp'] = [0.5 * level for level in range(1, 27)]
                st['pvpAmp'] = [0.25 * level for level in range(1, 27)]
            elif s['n'] == '煌めく加護':
                # 攻撃を継続できる時間だけ全属性増幅を見込む。
                st['amp'] = [0.3 * level * ASSUME['proc_up'] for level in range(1, 27)]
            elif cls == 'FIGHTER' and s['n'] == '正面突破':
                # ダメージ行とは別の固定主効果。命中は火力式へ入らないためクリティカルだけを反映する。
                st['crit'] = [100] * 26
            elif cls == 'FIGHTER' and s['n'] == '暴走増幅':
                # 暴走維持率は未計測なので、通常状態の公開値だけを使う。
                st['atkPct'] = pad(series(R, r'\[通常状態\].*?攻撃力が([\d.]+)%'), 26)
            if st: pas[s['n']] = st
            if s['n'] in PROC:
                ms = [re.search(DMG, r) for r in R]
                proc[s['n']] = season_values(s['n'], dict(F=[float(m.group(1)) for m in ms],
                                                         c=[float(m.group(2)) for m in ms], rate=PROC[s['n']]))
        for name, b in SELFBUFF.get(cls, {}).items():   # 自分にかけるバフの技（ダメージなし）は、効果時間÷再使用時間の割合で常時の効果として扱う
            sid, s = BYNAME[(cls, name)]; rows = [first(r) for r in s['rows']]
            dur = pad(series(rows, b['dur']), 26); st = {}
            for L in range(26):
                cd = b['cd'] + (b['cd16'] if L + 1 >= 16 else 0); up = min(1, dur[L] / cd)
                for key, v, need in b['st']:
                    st.setdefault(key, [0] * 26)[L] += (v if L + 1 >= need else 0) * up
            pas[name] = st
        stig = {}
        for name, d in STIG_DEF[cls].items():
            sid, s = BYNAME[(cls, name)]; rows = s['rows']; cdm = re.search(r'再使用時間\s*([\d.]+)s', s['hdr'])
            g = dict(cd=float(cdm.group(1)), spec=d['spec'], tog=d.get('tog', 0), pet=d.get('pet', 0), dmg=d.get('dmg', 0), stc=d.get('stc', {}), up=d.get('up', 0),
                     dot=DOT.get(name, 0), defatk=d.get('defatk', 0))
            hs_ = HITS.get(name, 1)
            hs_ *= COND_MUL.get(name, 1)
            if d.get('dmg') or d.get('pet'): g['F'] = pad([x * hs_ for x in series(rows, DMG, 1)], 25); g['c'] = pad([x * hs_ for x in series(rows, DMG, 2)], 25)
            if d.get('dur'): g['dur'] = pad(series(rows, d['dur']), 25)
            g['st'] = {key: pad(series(rows, rx), 25) for key, rx in d.get('st', [])}
            if name in ('不敗のマントラ', '保護の光'):
                levels = [aura_bonus(i) for i in range(1, 26)]
                g['st'] = {'pveAmp': levels, 'pvpAmp': [v / 2 for v in levels]}
            stig[name] = season_values(name, g)
        if cls == 'CHANTER':
            # 情報室の暴風の呪文は告知の「嵐の呪文」。旧トグルのCD5秒は使わない。
            # 再使用45秒。持続は公式の基本10秒＋Lvごとに0.5秒で試算。
            stig['暴風の呪文'] = dict(
                cd=45, tog=0, dmg=0, pet=0, stc={}, up=0,
                dur=[10 + level * 0.5 for level in range(1, 26)],
                st={'atkPct': [10] * 25},
                spec=[{}, dict(st=sst(perfect=10)), dict(st=sst(wAmp=10)), dict(st=sst(atkPct=10))],
            )
        rot = {}
        for mode, pu in (('boss', 'boss'), ('pve', 'mob'), ('pvp', 'pvp')):
            text = ' '.join(str(row[1]) for row in gd.LAYOUT[cls][pu]); rot[mode] = [n for n in act if n in text]
        pref = {mode: {n: gd.P[cls][n][i] for n in act} for i, mode in enumerate(('boss', 'pve', 'pvp'))}
        # 「スキル使用時に Ns間、スキル[X]を使用できます」= X はその技の後 N 秒だけ使える（例: 岩撃砕は打撃砕・回転撃・マルクタンの怒りの後）
        gate = {}
        for (c_, src), (sid, s) in BYNAME.items():
            if c_ != cls or not s.get('rows'): continue
            for m in re.finditer(GATE_RX, s['rows'][0]):
                if m.group(2) in act and (src in act or src in stig): gate.setdefault(m.group(2), {})[src] = float(m.group(1))
        if cls == 'TEMPLAR':
            gate['審判'] = {'シールド強打': 5, '破滅のシールド': 5}
        elif cls == 'CLERIC':
            gate['断罪'] = {'弱化の烙印': 2, '苦痛の連鎖': 3}
        elif cls == 'RANGER':
            # 破裂の矢・制圧の矢は精密状態（標的の矢から10秒）の間だけ使える
            gate.update({n: {'標的の矢': 10} for n in ('破裂の矢', '制圧の矢') if n in act})
        limits = []
        if cls == 'FIGHTER':
            limits = ['暴走の維持時間と暴走中の即時化・再使用短縮は未計測のため未算入',
                      '闘気中の爆裂拳・昇天打のダメージ増加は、3秒内に合わせる割合が未計測のため未算入',
                      '衝撃打・軽量化の条件付き追加ダメージは成立時間が未計測のため未算入',
                      '分身・拳気放出の斬影拳は発動回数・個別係数をモデルへ取り込めるまで未算入',
                      '爆裂拳・昇天打・全力は公開値の下限を使用。Lvごとの伸びが不明なパッシブはLv1の効果で固定']
        FX[cls] = dict(act=act, pas=pas, proc=proc, stig=stig, rot=rot, pref=pref, gate=gate, gate_lv1=0,
                       unmapped=unmapped, limits=limits)
    return FX

def picks(pref, lv):
    if lv < 8: return []
    slots = 1 if lv < 12 else 2 if lv < 20 else 3
    avail = {1, 2, 3} | ({4} if lv >= 12 else set()) | ({5} if lv >= 16 else set())
    return [x for x in pref if x in avail][:slots]

def evaluate(X, I, bs, sb, skbase, stg, equip, mode, P, En, seal, crit_shift=None, detail=False):
    """X=FX[職]、I=盤面以外のステータス、bs=盤面のステータス、sb=盤面のスキルLv、stg=スティグマLv、equip=解放済みの装着リスト（最大6枠）、En=相手
    crit_shift: None なら (クリ−抵抗)/1000、数値 c0 なら 25% + (クリ−c0)/1000（盤面の推奨の前提）"""
    G = dict(bs); add = lambda k, v: G.__setitem__(k, G.get(k, 0) + v)
    lv = lambda n: max(0, min(26, skbase.get(n, 0) + sb.get(n, 0)))
    ok = lambda e: 'm' not in e or mode in e['m']
    # 1) スティグマ（装着中・Lv1以上）
    pmul = {}; rst = []; sdm = []; pet = None; suse = {}; gsrc = gate_sources(X, mode) if X.get('gate_lv1') else set()   # gate_lv1: Lv1でも使う場合を試算する時だけ立てる
    side = 'pvp' if mode == 'pvp' else 'pve'
    for n in equip:
        L = int(stg.get(n, 0)); s = X['stig'].get(n)
        if not s or L <= 0: continue
        L = min(L, TH[-1])
        sp = [e for threshold, e in zip(TH, s['spec']) if L >= threshold]
        cd = max(1, s['cd'] + sum(e.get('cda', 0) for e in sp))
        up = 1 if s['tog'] else min(1, s['dur'][L - 1] / cd) if s.get('dur') else 0
        for k, ser in s['st'].items(): add(k, ser[L - 1] * up)
        upadd = sum(e.get('upadd', 0) for e in sp)
        for e in sp:
            u = min(1, (e['up'] + upadd) / cd) if 'up' in e else up
            for k, v in e.get('st', {}).items(): add(k, v * u)
            # 元素強化・増幅の祈りの倍率は発動中に限る。トグル効果は常時。
            for k, v in e.get('pmul', {}).items(): pmul[k] = pmul.get(k, 1) * (1 + (v - 1) * u)
            if 'rst' in e: rst.append((e['rst'], 1 / cd))
        for k, v in s['stc'].items(): add(k, v * min(1, s['up'] / cd))
        if s.get('defatk'):
            dm = 1
            for e in sp: dm *= e.get('defmul', 1)
            add('addAtk', (I.get('defense', 0) + I.get('addDef', 0) + G.get('addDef', 0)) * s['defatk'] * dm * up)
        mul = 1
        dotm = 1
        for e in sp: dotm *= e.get('dotm', 1)
        mul_dot = 1 + s.get('dot', 0) * dotm
        for e in sp:
            if 'mul' in e and ok(e):
                mul *= e['mul'] + (e.get('pveExtra', 0) if side == 'pve' else 0)
        # Lv1 の攻撃スティグマは枠埋め（装着のみ）扱いで、回しには入れない。他の技を使えるようにするもの（マルクタンの怒り→岩撃砕）をLv1でも使う場合は gate_lv1 で試算できる
        if s['dmg'] and (L >= 2 or n in gsrc): suse[n] = 1 / cd
        if s['dmg'] and (L >= 2 or n in gsrc): sdm.append(dict(n=n, L=L, r=1 / cd, F=s['F'][L - 1], c=s['c'][L - 1], mul=mul * mul_dot, crit=any(e.get('crit') for e in sp)))
        if s['pet']: pet = dict(n=n, L=L, r=1 / max(1, s['pet'] + sum(e.get('petcd', 0) for e in sp)), F=s['F'][L - 1], c=s['c'][L - 1], mul=mul)
    # 2) パッシブ
    for n, st in X['pas'].items():
        L = lv(n)
        if L:
            for k, ser in st.items(): add(k, ser[L - 1] * pmul.get(n, 1))
    # 3) スキルの特化（Lv8/12/16/20 で選ぶ分）
    names = [n for n in X['rot'][mode] if lv(n) > 0]; eff = {}
    # シールド強打と破滅は審判を初期化する。ガード成功が必要な保護は回数を推定しない。
    bursts = {}
    for n in names:
        a = X['act'][n]; es = [a['sp'][i - 1] for i in picks(X['pref'][mode][n], lv(n))]; eff[n] = es
        if a.get('burst'):
            bursts[n] = sum(1 / X['act'][src]['cd'] if src in names else suse.get(src, 0)
                            for src in X['gate'][n])
        if 'st' in a:
            for k, v in a['st'].items(): add(k, v)
        for e in es:
            if 'power' in e:
                uptime = min(1, bursts[n] * e['power']) * e['uptime']
                add('atkPct', 20 * uptime)
                add('dirAmp', 10 * uptime)
            scale = 1
            if 'buff_cd' in e:
                scale = e['buff_cd'] / max(1, e['buff_cd'] + sum(x.get('cda', 0) for x in es))
            if e.get('gale_extend') and any(x.get('cda') == -10 for x in es):
                scale = 0.05 / 0.25
            for k, v in e.get('st', {}).items(): add(k, v * scale)
    g = lambda k: I.get(k, 0) + G.get(k, 0)
    wavg = (I.get('wMin', 0) + I.get('wMax', 0)) / 2; wmax = I.get('wMax', 0); eq = I.get('baseAtk', 0)
    wa = 1 + g('wAmp') / 100; se = 1 + seal / 100; ap = 1 + g('atkPct') / 100
    sit = g('pvpAtk') if mode == 'pvp' else g('pveAtk') + (g('bossAtk') if mode == 'boss' else 0)
    A = lambda w: ((w + eq) * wa * se + g('addAtk')) * ap + sit + I.get('sealAdd', 0)
    defv = max(0, En['def'] * (1 - min(60, g('defDown')) / 100) - g('pierce')) * P['defK'][mode]
    amp = g('amp') + (g('pvpAmp') if mode == 'pvp' else g('pveAmp') + (g('bossAmp') if mode == 'boss' else 0))
    general = max(0.05, 1 + (amp - En['res']) / 100)
    M = general * (1 + g('dirAmp') / 100)
    water = max(0.05, 1 + (amp + g('waterAmp') - En['res']) / 100) / general
    def factor(skill):
        return skill.get(side, 1) * (water if skill.get('water') else 1)
    critval = (g('crit') + (G.get('pvpCrit', 0) if mode == 'pvp' else 0)) * (1 + g('critPct') / 100)
    raw_crit = (critval - En['critRes']) / P['critDiv'] if crit_shift is None else 0.25 + (critval - crit_shift) / P['critDiv']
    cr = max(0, min(P['critCap'], raw_crit)); cm = P['critBase'][mode] + g('critAmp') / 100
    pd = min(1, max(0, g('hard') / 100)); pp = min(1, max(0, g('perfect') / 100)); mh = g('multi') / 100; catk = I.get('critAtk', 0)
    rate = max(0.01, (1 + g('speed') / 100) / (1 - min(60, g('cdr')) / 100 * P['cdrShare']))
    def hit(Fl, c, crp=None, mpa=0):
        c = c / 100; q = cr if crp is None else crp
        body = lambda w: (1 - q) * max(1, A(w) * c + Fl - defv) + q * max(1, A(w) * c + Fl + catk - defv) * cm
        p1 = min(1, 0.2 + mh + mpa); p2 = min(1, 0.5 + mh); N = p1 * (1 + p2 + p2 ** 2 + p2 ** 3)
        return M * (1 + pd * (P['hardMult'][mode] - 1)) * ((1 - pp) * body(wavg) + pp * body(wmax)) + N * 0.10 * (wavg + eq) * ap * c * M
    # 4) スキルごとの 1回のダメージと再使用
    H = {}; CDE = {}; TC = {}
    for n in names:
        a = X['act'][n]; L = lv(n); es = eff[n]
        mul = 1; ex = 0; mpa = 0; tm = 1; ta = 0; cd = a['cd']; dotm = 1; tc = a.get('tc', 1); chx = 0
        for e in es:
            if 'mul' in e and ok(e): mul *= e['mul']
            ex += e.get('ex', 0); mpa += e.get('mp', 0); tm *= e.get('tm', 1); ta += e.get('ta', 0); cd += e.get('cda', 0)
            dotm *= e.get('dotm', 1); tc *= e.get('tcm', 1); chx += e.get('chx', 0)
        ex += a.get('dot', 0) * dotm; TC[n] = tc
        bonus = sum(e.get('skillCrit', 0) / P['critDiv'] + e.get('skillCritPct', 0) / 100 for e in es)
        crp = 1.0 if any(e.get('crit') for e in es) else max(0, min(P['critCap'], raw_crit + bonus))
        hs = [hit(a['F'][L - 1], a['c'][L - 1], crp, mpa)] + [
            hit(c_['F'][L - 1], c_['c'][L - 1], crp, mpa) * factor(c_) for c_ in a['ch']]
        nact = len(hs)                       # 行動数（連続スキルは1つずつ押す）
        if chx and a['ch']: hs += [hs[-1]] * chx   # 追加で出る連続スキル（行動数は増えない）
        if n in bursts:
            ex += sum(e.get('chainExtra', 0) for e in es) * (a['burst'] - 1) / a['burst']
        H[n] = sum(hs) / nact * mul * (1 + ex) * (a['t'] * tm + ta) * factor(a)
        if a['cd']:
            cd = max(1, cd)
            for e in es:
                if e.get('cdnone'): cd = e['cdnone']
            CDE[n] = cd
    rt = {n: 1 / CDE[n] for n in CDE}; fl = [n for n in names if n not in CDE]
    for n in CDE:
        if X['act'][n].get('availability') == 'crit':
            rt[n] *= cr
    busy = sum(rt[n] * TC[n] for n in rt) + sum(s['r'] for s in sdm); rest0 = max(0.25, 1 - busy)
    for n in fl: rt[n] = rest0 / len(fl)
    for n in names:
        for e in eff[n]:
            if 'cdo' in e and e['cdo'][0] in CDE: rt[e['cdo'][0]] = rt[e['cdo'][0]] * (1 + e['cdo'][1] * e['cdo'][2] * rt[n])
    for tgt, r in rst:
        if tgt in CDE: rt[tgt] += r
    for n in CDE: rt[n] = min(rt[n], 1 / 1.5)
    # 使える時間が決まっている技は、「使えるようにする技の回数 × その時間内に撃てる回数」まで
    for tg, srcs in X.get('gate', {}).items():
        if tg in bursts:
            rt[tg] = min(1 / ASSUME['cdnone'], bursts[tg] * X['act'][tg]['burst'])
        elif tg in CDE:
            rt[tg] = min(rt[tg], sum((rt[s_] if s_ in CDE else suse.get(s_, 0)) * max(1.0, w / CDE[tg]) for s_, w in srcs.items() if s_ in CDE or s_ in suse))
    rest = max(0.25, 1 - sum(rt[n] * TC[n] for n in CDE) - sum(s['r'] for s in sdm))
    for n in fl: rt[n] = rest / len(fl)
    tot = 0; det = []
    for n in names:
        v = rt[n] * H[n] / (rate if X['act'][n].get('fixed') else 1)
        tot += v
        det.append((n, lv(n), H[n], v))
    for s in sdm:
        skill = X['stig'][s['n']]
        h = hit(s['F'], s['c'], 1.0 if s['crit'] else None) * s['mul'] * factor(skill)
        v = s['r'] * h / (rate if skill.get('fixed') else 1)
        tot += v
        det.append((s['n'] + '（スティグマ）', s['L'], h, v))
    if pet:
        h = hit(pet['F'], pet['c']) * pet['mul'] * factor(X['stig'][pet['n']])
        v = pet['r'] * h
        tot += v
        det.append((pet['n'] + '（スティグマ）', pet['L'], h, v))
    for n, pr in X['proc'].items():
        L = lv(n)
        if L:
            r = cr * 0.5 * ASSUME['proc_up'] if pr['rate'] == 'crit' else pr['rate']
            # 風の約束・神の恩恵・強化の恩恵はステータス以外に追加攻撃を持つ。
            h = hit(pr['F'][L - 1], pr['c'][L - 1]) * factor(pr) * pmul.get(n, 1)
            v = r * h
            tot += v
            det.append((n + '（追加）', L, h, v))
    return dict(dps=tot * rate, hit=tot, rate=rate, atk=A(wavg), cr=cr, cm=cm, det=det, critval=critval) if detail else tot * rate

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); import research_patch, gdata
    FX = build(gdata)
    for cls, X in FX.items():
        print('==', cls, 'act', len(X['act']), 'stig', list(X['stig']), 'rot', {m: len(v) for m, v in X['rot'].items()})
        print('  特化で数値化なし:', len(X['unmapped']), ' / '.join(X['unmapped']))
