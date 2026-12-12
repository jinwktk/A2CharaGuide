# -*- coding: utf-8 -*-
# 公式キャラクター情報室のAPIから、キャラのプロフィール・装備・スキル・ディーヴァニオンを取り直す。
# 引数なし = 全キャラ。引数にキャラのキー（nyr など）= そのキャラだけ。同時に送るのは6本まで（公式ページをブラウザで開いた時と同じくらい）。`--slow` を付けると1秒に1回ずつ。
import json, os, re, shutil, sys, time, urllib.parse, urllib.request, datetime
sys.path.insert(0, '.'); sys.stdout.reconfigure(encoding='utf-8')
import builds
BOARDS = {'TEMPLAR': range(21, 27), 'CLERIC': range(71, 77), 'CHANTER': range(81, 87), 'SORCERER': range(61, 67)}
API = 'https://aion2.plaync.com/api/character/'
ONLY = [a for a in sys.argv[1:] if not a.startswith('-')]
assert all(a in [C['k'] for C in builds.CHARS] for a in ONLY), '知らないキャラの指定です'
FAST = '--slow' not in sys.argv
def get(u):
    if not FAST: time.sleep(1)
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode('utf-8'))
TMP = '_new'
shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP + '/items')
try:
    from concurrent.futures import ThreadPoolExecutor
    POOL = ThreadPoolExecutor(max_workers=6 if FAST else 1)
    def fetch_char(C):
        k = C['k']; cid = urllib.parse.unquote(re.search(r'characters/(\d+)/([^?]+)', C['url']).group(2)); sid = int(re.search(r'characters/(\d+)/', C['url']).group(1))
        q = urllib.parse.urlencode({'region': 'as', 'lang': 'ja-JP', 'characterId': cid, 'serverId': sid})
        print(f'{C["name"]}: プロフィール・装備', flush=True)
        info = get(API + 'info?' + q); eq = get(API + 'equipment?' + q)
        assert info.get('profile') and eq.get('equipment') and eq.get('skill'), '公式の応答が想定と違います'
        json.dump(info, open(f'{TMP}/{k}_info.json', 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(eq, open(f'{TMP}/{k}_equip.json', 'w', encoding='utf-8'), ensure_ascii=False)
        def board(ib):
            i, b = ib; d = get(API + 'daevanion/detail?' + q + f'&boardId={b}'); assert d.get('nodeList'), 'ディーヴァニオンの応答が空です'
            json.dump(d, open(f'{TMP}/{k}_b{i}.json', 'w', encoding='utf-8'), ensure_ascii=False)
        list(POOL.map(board, enumerate(BOARDS[C['cls']], 1)))
        items = eq['equipment']['equipmentList']
        print(f'{C["name"]}: 装備の詳細 {len(items)}件', flush=True)
        def item(x):
            iq = urllib.parse.urlencode({'id': x['id'], 'enchantLevel': x['enchantLevel'], 'characterId': cid, 'serverId': sid, 'slotPos': x['slotPos'], 'lang': 'ja-JP', 'region': 'as'})
            json.dump(get(API + 'equipment/item?' + iq), open(f'{TMP}/items/{k}_{x["slotPosName"]}.json', 'w', encoding='utf-8'), ensure_ascii=False)
        list(POOL.map(item, items))
    # キャラも並べて進める（実際に同時に送る数は POOL の本数まで）
    list(ThreadPoolExecutor(max_workers=4 if FAST else 1).map(fetch_char, [C for C in builds.CHARS if not ONLY or C['k'] in ONLY]))
except Exception as e:
    print('取得に失敗しました。前のデータのまま変更していません:', e); shutil.rmtree(TMP, ignore_errors=True); sys.exit(1)
# 全部そろってから入れ替える
ks = ONLY or [C['k'] for C in builds.CHARS]
for f in os.listdir('items'):
    if f.split('_')[0] in ks: os.remove('items/' + f)
for f in os.listdir(TMP + '/items'): shutil.move(f'{TMP}/items/{f}', 'items/' + f)
for f in os.listdir(TMP):
    if f.endswith('.json'): shutil.move(f'{TMP}/{f}', f)
shutil.rmtree(TMP, ignore_errors=True)
NOW = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')
_old = open('fetched.txt', encoding='utf-8').read().strip() if os.path.exists('fetched.txt') else NOW   # 記録が無いキャラは、これまでの全体の日時を引き継ぐ
open('fetched.txt', 'w', encoding='utf-8').write(NOW)
# キャラごとの取得日時（1キャラだけ更新した時に、ほかのキャラの日時を変えないため）
_fj = json.load(open('fetched.json', encoding='utf-8')) if os.path.exists('fetched.json') else {}
_fj = {**{C['k']: _old for C in builds.CHARS}, **_fj}
json.dump({**_fj, **{k: NOW for k in ks}}, open('fetched.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('取得が終わりました')
