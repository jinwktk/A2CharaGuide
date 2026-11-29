# -*- coding: utf-8 -*-
# 公式キャラクター情報室のAPIから、4キャラのプロフィール・装備・スキル・ディーヴァニオンを取り直す（1秒に1回まで）
import json, os, re, shutil, sys, time, urllib.parse, urllib.request, datetime
sys.path.insert(0, '.'); sys.stdout.reconfigure(encoding='utf-8')
import builds
BOARDS = {'TEMPLAR': range(21, 27), 'CLERIC': range(71, 77), 'CHANTER': range(81, 87)}
API = 'https://aion2.plaync.com/api/character/'
def get(u):
    time.sleep(1)
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode('utf-8'))
TMP = '_new'
shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP + '/items')
try:
    for C in builds.CHARS:
        k = C['k']; cid = urllib.parse.unquote(re.search(r'characters/(\d+)/([^?]+)', C['url']).group(2)); sid = int(re.search(r'characters/(\d+)/', C['url']).group(1))
        q = urllib.parse.urlencode({'region': 'as', 'lang': 'ja-JP', 'characterId': cid, 'serverId': sid})
        print(f'{C["name"]}: プロフィール・装備', flush=True)
        info = get(API + 'info?' + q); eq = get(API + 'equipment?' + q)
        assert info.get('profile') and eq.get('equipment') and eq.get('skill'), '公式の応答が想定と違います'
        json.dump(info, open(f'{TMP}/{k}_info.json', 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(eq, open(f'{TMP}/{k}_equip.json', 'w', encoding='utf-8'), ensure_ascii=False)
        for i, b in enumerate(BOARDS[C['cls']], 1):
            d = get(API + 'daevanion/detail?' + q + f'&boardId={b}'); assert d.get('nodeList'), 'ディーヴァニオンの応答が空です'
            json.dump(d, open(f'{TMP}/{k}_b{i}.json', 'w', encoding='utf-8'), ensure_ascii=False)
        items = eq['equipment']['equipmentList']
        print(f'{C["name"]}: 装備の詳細 {len(items)}件', flush=True)
        for x in items:
            iq = urllib.parse.urlencode({'id': x['id'], 'enchantLevel': x['enchantLevel'], 'characterId': cid, 'serverId': sid, 'slotPos': x['slotPos'], 'lang': 'ja-JP', 'region': 'as'})
            json.dump(get(API + 'equipment/item?' + iq), open(f'{TMP}/items/{k}_{x["slotPosName"]}.json', 'w', encoding='utf-8'), ensure_ascii=False)
except Exception as e:
    print('取得に失敗しました。前のデータのまま変更していません:', e); shutil.rmtree(TMP, ignore_errors=True); sys.exit(1)
# 全部そろってから入れ替える
ks = [C['k'] for C in builds.CHARS]
for f in os.listdir('items'):
    if f.split('_')[0] in ks: os.remove('items/' + f)
for f in os.listdir(TMP + '/items'): shutil.move(f'{TMP}/items/{f}', 'items/' + f)
for f in os.listdir(TMP):
    if f.endswith('.json'): shutil.move(f'{TMP}/{f}', f)
shutil.rmtree(TMP, ignore_errors=True)
open('fetched.txt', 'w', encoding='utf-8').write(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M'))
print('取得が終わりました')
