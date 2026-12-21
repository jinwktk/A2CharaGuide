# -*- coding: utf-8 -*-
# 公式データ（装備詳細・称号・基本/神ステータス・ディーヴァニオン）から火力計算用のステータスを集計する
import json, os, re, collections
from builds import CHARS

KS = [char['k'] for char in CHARS]
num = lambda v: float(re.sub(r'[^\d.\-]', '', str(v)) or 0)
DESC = [  # ノード・称号の説明文 → キー
    (r'^追加攻撃力 \+([\d.]+)$', 'addAtk'), (r'^PvE攻撃力 \+([\d.]+)$', 'pveAtk'), (r'^ボス攻撃力 \+([\d.]+)$', 'bossAtk'), (r'^PvP攻撃力 \+([\d.]+)$', 'pvpAtk'),
    (r'^クリティカル \+([\d.]+)$', 'crit'), (r'^PvPクリティカル \+([\d.]+)$', 'pvpCrit'),
    (r'^ダメージ増幅 \+([\d.]+)%$', 'amp'), (r'^武器ダメージ増幅 \+([\d.]+)%$', 'wAmp'),
    (r'^PvEダメージ増幅 \+([\d.]+)%$', 'pveAmp'), (r'^ボス ダメージ増幅 \+([\d.]+)%$', 'bossAmp'), (r'^PvPダメージ増幅 \+([\d.]+)%$', 'pvpAmp'),
    (r'^クリティカル ダメージ増幅 \+([\d.]+)%$', 'critAmp'), (r'^戦闘速度 \+([\d.]+)%$', 'speed'), (r'^再使用時間減少 \+([\d.]+)%$', 'cdr'),
    (r'^多段ヒット的中 \+([\d.]+)%$', 'multi'), (r'^攻撃力増加 \+([\d.]+)%$', 'atkPct'), (r'^クリティカル増加 \+([\d.]+)%$', 'critPct'),
    (r'^強打 \+([\d.]+)%$', 'hard'), (r'^追加防御力 \+([\d.]+)$', 'addDef'), (r'^完璧 \+([\d.]+)%$', 'perfect'), (r'^再使用時間 -([\d.]+)%$', 'cdr'),
]
import functools
@functools.lru_cache(maxsize=None)   # 同じ文言を何百万回も解析するので、結果を覚えておく（作り直しの時間の大半がここだった）
def parse_desc(d):
    for rx, key in DESC:
        m = re.match(rx, d.strip())
        if m: return key, float(m.group(1))
    return None, 0
IDMAP = {'AmplifyWeaponDamage': 'wAmp', 'Critical': 'crit', 'DamageRatio': 'atkPct', 'HardHit': 'hard', 'Perfect': 'perfect', 'CombatSpeed': 'speed',
         'AdditionalHitRate': 'multi', 'PvEAmplifyDamage': 'pveAmp', 'DefensePierce': 'pierce', 'SealStoneAddDamage': 'sealAdd',
         'AmplifyCriticalDamage': 'critAmp', 'ArmorDefense': 'defense', 'CriticalAddDamage': 'critAtk', 'FrontAttackDamage': 'frontAtk',
         'AmplifyDamage': 'amp', 'AmplifyAllDamage': 'amp', 'PvPAmplifyDamage': 'pvpAmp'}


def stone_value(stat, value):
    """公式の魔石の増幅値は百分の一ポイント。装備本体や % 表記は表示値のまま。"""
    if IDMAP.get(stat) in {'critAmp', 'wAmp', 'amp', 'pveAmp', 'pvpAmp'} and '%' not in str(value):
        return num(value) / 100
    return num(value)


def collect(k):
    S = collections.defaultdict(float); src = collections.defaultdict(list)
    def add(key, v, where):
        if v: S[key] += v; src[key].append((where, v))
    for f in sorted(os.listdir('items')):
        if not f.startswith(k + '_'): continue
        with open('items/' + f, encoding='utf-8') as item_file:
            d = json.load(item_file)
        slot = f[len(k) + 1:-5]
        for s in d.get('mainStats') or []:
            v = num(s['value']) + num(s.get('extra', 0))
            if s['id'] == 'WeaponFixingDamage':
                if slot == 'MainHand':
                    add('wMax', v, slot); add('wMin', num(s.get('minValue', s['value'])) + num(s.get('extra', 0)), slot)
                else: add('baseAtk', v, slot)
            elif s['id'] in IDMAP: add(IDMAP[s['id']], v, slot)
        for s in (d.get('subStats') or []):
            if s['id'] == 'WeaponFixingDamage': add('baseAtk', num(s['value']), slot + ' サブ')
            elif s['id'] in IDMAP: add(IDMAP[s['id']], num(s['value']), slot + ' サブ')
        for s in (d.get('magicStoneStat') or []):
            if s['id'] == 'WeaponFixingDamage': add('baseAtk', num(s['value']), slot + ' 魔石')
            elif s['id'] in IDMAP: add(IDMAP[s['id']], stone_value(s['id'], s['value']), slot + ' 魔石')
    with open(f'{k}_info.json', encoding='utf-8') as info_file:
        info = json.load(info_file)
    for s in info['stat']['statList']:
        for d in s.get('statSecondList') or []:
            key, v = parse_desc(d); add(key, v, s['name']) if key else None
    for t in info['title']['titleList']:
        for e in t.get('equipStatList') or []:
            key, v = parse_desc(e['desc']); add(key, v, '称号 ' + t['name']) if key else None
    board = collections.defaultdict(float)
    for b in range(1, 8):
        with open(f'{k}_b{b}.json', encoding='utf-8') as board_file:
            nodes = json.load(board_file)['nodeList']
        for n in nodes:
            if n.get('open') and n['type'] == 'Stat':
                for e in n.get('effectList') or []:
                    key, v = parse_desc(e['desc'])
                    if key: board[key] += v
    return dict(S), dict(src), dict(board)
if __name__ == '__main__':
    for k in KS:
        S, src, board = collect(k)
        print(k, {a: round(b, 2) for a, b in sorted(S.items())}); print('   board', {a: round(b, 2) for a, b in sorted(board.items())})
