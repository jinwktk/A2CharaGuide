# -*- coding: utf-8 -*-
# 公式キャラクター情報室のAPIから、キャラのプロフィール・装備・スキル・ディーヴァニオンを取り直す。
# 引数なし = 全キャラ。引数にキャラのキー（nyr など）= そのキャラだけ。同時に送るのは6本まで（公式ページをブラウザで開いた時と同じくらい）。`--slow` を付けると1秒に1回ずつ。
import datetime
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, '.')
import builds
from bd import verified_special_detail

BOARDS = {
    'TEMPLAR': range(21, 28),
    'CLERIC': range(71, 78),
    'CHANTER': range(81, 88),
    'SORCERER': range(61, 68),
    'RANGER': range(31, 38),
    'FIGHTER': range(91, 98),
}
BOARD_NAMES = ('ネザカン', 'ジケル', 'バイゼル', 'トリニエル', 'アリエル', 'アスフェル', 'マルクタン')
BOARD_TOTALS = (88, 88, 88, 116, 152, 152, 152)
API = 'https://aion2.plaync.com/api/character/'
TMP = '_new'


def get(url, fast=True):
    if not fast:
        time.sleep(1)
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode('utf-8'))


def validate_board(data, expected_id):
    """別盤や途中までの応答を、既存の成功データへ上書きしないための検査。"""
    if not isinstance(data, dict) or not isinstance(data.get('nodeList'), list):
        raise ValueError('ディーヴァニオンの応答が空です')
    nodes = data['nodeList']
    if len(nodes) != 15 * 15:
        raise ValueError(f'盤{expected_id}のマス数が不正です: {len(nodes)}')
    coords = []
    for node in nodes:
        if node.get('boardId') != expected_id:
            raise ValueError(f'要求した盤{expected_id}と違う盤が返りました')
        row, col = node.get('row'), node.get('col')
        if not isinstance(row, int) or not isinstance(col, int) or not (1 <= row <= 15 and 1 <= col <= 15):
            raise ValueError(f'盤{expected_id}の座標が不正です: {row},{col}')
        coords.append((row, col))
    expected_coords = {(row, col) for row in range(1, 16) for col in range(1, 16)}
    if len(set(coords)) != len(coords) or set(coords) != expected_coords:
        raise ValueError(f'盤{expected_id}の座標に重複または欠落があります')
    starts = [node for node in nodes if node.get('type') == 'Start']
    if len(starts) != 1:
        raise ValueError(f'盤{expected_id}の開始点が1個ではありません: {len(starts)}')
    if (starts[0]['row'], starts[0]['col']) != (8, 8):
        raise ValueError(f'盤{expected_id}の開始点が中央にありません')
    return data


def validate_character(data, equipment, char, character_id, server_id, boards=None):
    """生成に必要なプロフィール・解放状況・装備・技が揃うまで成功扱いにしない。"""
    if not isinstance(data, dict) or not isinstance(equipment, dict):
        raise ValueError('公式の応答が想定と違います')
    profile = data.get('profile')
    equip_list = equipment.get('equipment', {}).get('equipmentList')
    skill_list = equipment.get('skill', {}).get('skillList')
    if not isinstance(profile, dict) or not profile or not isinstance(equip_list, list) or not isinstance(skill_list, list):
        raise ValueError('公式の応答が想定と違います')

    # 特別盤も全職で使う。プロフィールの要約と取得した盤を別々に信頼しない。
    daevanion = data.get('daevanion')
    board_list = daevanion.get('boardList') if isinstance(daevanion, dict) else None
    expected_ids = tuple(BOARDS[char['cls']])
    if not isinstance(board_list, list) or len(board_list) != len(expected_ids):
        raise ValueError('ディーヴァニオン一覧が不完全です')
    summaries = {}
    for board in board_list:
        if not isinstance(board, dict):
            raise ValueError('ディーヴァニオン一覧が不正です')
        board_id = board.get('id')
        if board_id in summaries or board_id not in expected_ids:
            raise ValueError('ディーヴァニオン一覧に重複または別の盤があります')
        summaries[board_id] = board
    if set(summaries) != set(expected_ids):
        raise ValueError('ディーヴァニオン一覧にIDの欠落があります')
    for board_id, name, total in zip(expected_ids, BOARD_NAMES, BOARD_TOTALS):
        board = summaries[board_id]
        opened = board.get('open')
        opened_count = board.get('openNodeCount')
        total_count = board.get('totalNodeCount')
        if board.get('name') != name or type(opened) is not int or opened not in (0, 1):
            raise ValueError(f'盤{board_id}の種類または解放状態が不正です')
        if (type(opened_count) is not int or type(total_count) is not int
                or total_count != total or not 0 <= opened_count <= total_count
                or (not opened and opened_count)):
            raise ValueError(f'盤{board_id}のマス数または解放数が不正です')
    if boards is not None:
        if set(boards) != set(expected_ids):
            raise ValueError('取得したディーヴァニオン盤にIDの欠落があります')
        for board_id in expected_ids:
            board = validate_board(boards[board_id], board_id)
            nodes = board['nodeList']
            opened_count = sum(node.get('open') == 1 and node.get('type') != 'Start' for node in nodes)
            summary = summaries[board_id]
            if summary['openNodeCount'] != opened_count:
                if board_id in expected_ids[4:] and verified_special_detail(board, summary):
                    print(f'{char["name"]} {summary["name"]} 一覧{summary["openNodeCount"]}マス、'
                          f'詳細{opened_count}マス。詳細の位置・効果合計が一致したため詳細を採用します。')
                    continue
                raise ValueError(f'盤{board_id}の取得内容がプロフィールの解放状況と一致しません')

    # 全職でスティグマの解放枠数をキャラクターLvから求める。
    level = profile.get('characterLevel')
    if not isinstance(level, int) or isinstance(level, bool) or level < 1:
        raise ValueError('キャラクターLvが不正です')
    if char['cls'] != 'FIGHTER':
        return data, equipment
    if (profile.get('characterId') != character_id or profile.get('serverId') != server_id
            or profile.get('className') != char.get('clsj')):
        raise ValueError('別のキャラクターまたはクラスのプロフィールが返りました')
    stats = data.get('stat', {}).get('statList') or []
    item_level = next((s.get('value') for s in stats if s.get('type') == 'ItemLevel'), None)
    if not isinstance(profile.get('combatPower'), int) or not isinstance(item_level, int):
        raise ValueError('戦闘力またはアイテムLvを確認できません')
    if not isinstance(data.get('title', {}).get('titleList'), list):
        raise ValueError('称号の一覧を確認できません')

    if not equip_list or not skill_list:
        raise ValueError('装備またはスキルの一覧が空です')
    required_item = ('id', 'enchantLevel', 'slotPos', 'slotPosName')
    if any(not isinstance(item, dict) or any(field not in item for field in required_item) for item in equip_list):
        raise ValueError('装備の一覧に必要な項目がありません')
    if not any(item['slotPosName'] == 'MainHand' and item.get('name') for item in equip_list):
        raise ValueError('メイン武器を確認できません')
    required_skill = ('id', 'name', 'category', 'skillLevel', 'acquired', 'icon')
    if any(not isinstance(skill, dict) or any(field not in skill for field in required_skill) for skill in skill_list):
        raise ValueError('スキルの一覧に必要な項目がありません')
    if not any(skill['name'] == '連撃' and skill['category'] == 'Active' for skill in skill_list):
        raise ValueError('ファイターの基本技を確認できません')

    return data, equipment


def run(argv=None, getter=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    only = [arg for arg in argv if not arg.startswith('-')]
    if not all(arg in [char['k'] for char in builds.CHARS] for arg in only):
        raise ValueError('知らないキャラの指定です')
    fast = '--slow' not in argv
    board7_only = '--board7-only' in argv
    getter = getter or (lambda url: get(url, fast=fast))

    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP + '/items')
    pool = None
    failure = None
    try:
        from concurrent.futures import ThreadPoolExecutor

        pool = ThreadPoolExecutor(max_workers=6 if fast else 1)

        def fetch_char(char):
            key = char['k']
            match = re.search(r'characters/(\d+)/([^?]+)', char['url'])
            character_id = urllib.parse.unquote(match.group(2))
            server_id = int(match.group(1))
            query = urllib.parse.urlencode({
                'region': 'as', 'lang': 'ja-JP', 'characterId': character_id, 'serverId': server_id,
            })
            if board7_only:
                print(f'{char["name"]}: マルクタン盤', flush=True)
                equipment = None
            else:
                print(f'{char["name"]}: プロフィール・装備', flush=True)
                info = pool.submit(getter, API + 'info?' + query).result()
                equipment = pool.submit(getter, API + 'equipment?' + query).result()
                validate_character(info, equipment, char, character_id, server_id)

            def board(index_and_id):
                index, board_id = index_and_id
                data = getter(API + 'daevanion/detail?' + query + f'&boardId={board_id}')
                validate_board(data, board_id)
                return index, board_id, data

            board_ids = BOARDS[char['cls']]
            targets = [(7, board_ids[6])] if board7_only else enumerate(board_ids, 1)
            fetched_boards = list(pool.map(board, targets))
            if board7_only:
                index, _, data = fetched_boards[0]
                with open(f'{TMP}/{key}_b{index}.json', 'w', encoding='utf-8') as file:
                    json.dump(data, file, ensure_ascii=False)
                return

            validate_character(
                info, equipment, char, character_id, server_id,
                {board_id: data for _, board_id, data in fetched_boards},
            )
            with open(f'{TMP}/{key}_info.json', 'w', encoding='utf-8') as file:
                json.dump(info, file, ensure_ascii=False)
            with open(f'{TMP}/{key}_equip.json', 'w', encoding='utf-8') as file:
                json.dump(equipment, file, ensure_ascii=False)
            for index, _, data in fetched_boards:
                with open(f'{TMP}/{key}_b{index}.json', 'w', encoding='utf-8') as file:
                    json.dump(data, file, ensure_ascii=False)

            items = equipment['equipment']['equipmentList']
            if not items or not equipment['skill']['skillList']:
                raise ValueError('装備またはスキルの一覧が空です')
            slots = [item['slotPosName'] for item in items]
            if any(not re.fullmatch(r'[a-zA-Z0-9_]+', slot) for slot in slots) or len(set(slots)) != len(slots):
                raise ValueError('装備の部位名が不正または重複しています')
            print(f'{char["name"]}: 装備の詳細 {len(items)}件', flush=True)

            def item(item_data):
                item_query = urllib.parse.urlencode({
                    'id': item_data['id'], 'enchantLevel': item_data['enchantLevel'],
                    'characterId': character_id, 'serverId': server_id,
                    'slotPos': item_data['slotPos'], 'lang': 'ja-JP', 'region': 'as',
                })
                data = getter(API + 'equipment/item?' + item_query)
                if not isinstance(data, dict) or data.get('id') != item_data['id']:
                    raise ValueError('装備の詳細が取得できないか、装備IDが一致しません')
                with open(f'{TMP}/items/{key}_{item_data["slotPosName"]}.json', 'w', encoding='utf-8') as file:
                    json.dump(data, file, ensure_ascii=False)

            list(pool.map(item, items))

        chars = [char for char in builds.CHARS if not only or char['k'] in only]
        with ThreadPoolExecutor(max_workers=4 if fast else 1) as char_pool:
            list(char_pool.map(fetch_char, chars))
    except Exception as error:
        failure = error
    finally:
        if pool is not None:
            pool.shutdown(wait=True)
    if failure is not None:
        print('取得に失敗しました。前のデータのまま変更していません:', failure)
        shutil.rmtree(TMP, ignore_errors=True)
        return 1

    # 全対象が取得・検証できてから入れ替える。
    keys = only or [char['k'] for char in builds.CHARS]
    if not board7_only:
        for name in os.listdir('items'):
            if name.split('_')[0] in keys:
                os.remove('items/' + name)
    for name in os.listdir(TMP + '/items'):
        shutil.move(f'{TMP}/items/{name}', 'items/' + name)
    for name in os.listdir(TMP):
        if name.endswith('.json'):
            shutil.move(f'{TMP}/{name}', name)
    shutil.rmtree(TMP, ignore_errors=True)
    if board7_only:
        print('マルクタン盤の取得が終わりました')
        return 0

    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')
    if os.path.exists('fetched.txt'):
        with open('fetched.txt', encoding='utf-8') as file:
            old = file.read().strip()
    else:
        old = now
    with open('fetched.txt', 'w', encoding='utf-8') as file:
        file.write(now)
    if os.path.exists('fetched.json'):
        with open('fetched.json', encoding='utf-8') as file:
            fetched = json.load(file)
    else:
        fetched = {}
    fetched = {**{char['k']: old for char in builds.CHARS}, **fetched}
    with open('fetched.json', 'w', encoding='utf-8') as file:
        json.dump({**fetched, **{key: now for key in keys}}, file, ensure_ascii=False)
    print('取得が終わりました')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(run())
