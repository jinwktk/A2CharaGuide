"""全職の特別盤メタデータと取得盤の整合を守る回帰テスト。"""

import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from unittest import mock

import bd
import builds
import fetch


ROOT = Path(__file__).resolve().parent


@contextmanager
def working_directory(path):
    before = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


def saved(key, cls):
    info = json.loads((ROOT / f'{key}_info.json').read_text(encoding='utf-8'))
    equipment = json.loads((ROOT / f'{key}_equip.json').read_text(encoding='utf-8'))
    boards = {
        board_id: json.loads((ROOT / f'{key}_b{index}.json').read_text(encoding='utf-8'))
        for index, board_id in enumerate(fetch.BOARDS[cls], 1)
    }
    return info, equipment, boards


def with_changed_special_open_state(boards, board_id, summary_count):
    """取得済みマスが変わった異常応答を、現在の保存状態に依存せず作る。"""
    changed = deepcopy(boards)
    nodes = changed[board_id]['nodeList']
    opened = sum(n.get('open') == 1 and n['type'] != 'Start' for n in nodes)
    node = next(
        n for n in nodes
        if n['type'] not in ('Start', 'None') and opened + (1 if not n['open'] else -1) != summary_count
    )
    node['open'] = 1 - node['open']
    changed[board_id]['openStatEffectList'] = []
    return changed


class SpecialFetchTests(unittest.TestCase):
    def test_saved_metadata_and_all_seven_boards_are_consistent_for_every_character(self):
        for char in builds.CHARS:
            with self.subTest(key=char['k']):
                info, equipment, boards = saved(char['k'], char['cls'])
                profile = info['profile']
                self.assertEqual(
                    (info, equipment),
                    fetch.validate_character(
                        info, equipment, char, profile['characterId'], profile['serverId'], boards,
                    ),
                )

    def test_level_required_for_stigma_slots_on_every_class(self):
        for char in builds.CHARS:
            info, equipment, _ = saved(char['k'], char['cls'])
            profile = info['profile']
            del profile['characterLevel']
            for fields in ({}, {'characterLevel': None}, {'characterLevel': True},
                           {'characterLevel': 0}, {'characterLevel': '45'}):
                with self.subTest(key=char['k'], fields=fields), self.assertRaisesRegex(ValueError, 'キャラクターLv'):
                    fetch.validate_character(
                        dict(info, profile={**profile, **fields}), equipment, char,
                        profile['characterId'], profile['serverId'],
                    )

    def test_bad_special_metadata_or_board_count_is_rejected(self):
        char = next(char for char in builds.CHARS if char['cls'] == 'SORCERER')
        info, equipment, boards = saved(char['k'], char['cls'])
        profile = info['profile']
        cases = {}

        missing = deepcopy(info)
        del missing['daevanion']
        cases['一覧欠落'] = (missing, boards)
        missing_list = deepcopy(info)
        del missing_list['daevanion']['boardList']
        cases['boardList欠落'] = (missing_list, boards)
        wrong_name = deepcopy(info)
        wrong_name['daevanion']['boardList'][6]['name'] = '別の盤'
        cases['種類不正'] = (wrong_name, boards)
        missing_id = deepcopy(info)
        missing_id['daevanion']['boardList'].pop()
        cases['ID不足'] = (missing_id, boards)
        bad_open = deepcopy(info)
        bad_open['daevanion']['boardList'][6]['open'] = 2
        cases['open不正'] = (bad_open, boards)
        bad_total = deepcopy(info)
        bad_total['daevanion']['boardList'][6]['totalNodeCount'] = 151
        cases['total不正'] = (bad_total, boards)
        bad_count = deepcopy(info)
        bad_count['daevanion']['boardList'][6]['openNodeCount'] = 153
        cases['openNodeCount不正'] = (bad_count, boards)
        summary_count = next(b for b in info['daevanion']['boardList'] if b['id'] == 67)['openNodeCount']
        mismatch = with_changed_special_open_state(boards, 67, summary_count)
        cases['取得盤と不一致'] = (info, mismatch)

        for label, (candidate, fetched) in cases.items():
            with self.subTest(label=label), self.assertRaises(ValueError):
                fetch.validate_character(
                    candidate, equipment, char, profile['characterId'], profile['serverId'], fetched,
                )

    def test_lagging_zero_summary_requires_consistent_detail_and_effect_totals(self):
        char = next(c for c in builds.CHARS if c["k"] == "azeyma")
        info, equipment, boards = saved("azeyma", "FIGHTER")
        profile = info["profile"]
        summary = next(b for b in info["daevanion"]["boardList"] if b["id"] == 95)
        summary.update(open=1, openNodeCount=0, openPercent=0)
        data = boards[95]
        for node in data["nodeList"]:
            node["open"] = int((node["row"], node["col"]) == (7, 8))
        data["openStatEffectList"] = [{"desc": "PvE攻撃力 +3"}]
        self.assertTrue(bd.verified_special_detail(data, summary))
        fetch.validate_character(info, equipment, char, profile["characterId"], profile["serverId"], boards)
        # 公式の元データを書き換えず、食い違いがあることを画面に出せるようにする。
        self.assertEqual(0, summary["openNodeCount"])
        for bad in ([], [{"desc": "PvE攻撃力 +6"}], [{"desc": "PvE攻撃力 +3%"}]):
            self.assertFalse(bd.verified_special_detail(dict(data, openStatEffectList=bad), summary))
        self.assertFalse(bd.verified_special_detail(data, dict(summary, open=0)))
        other = deepcopy(data)
        next(n for n in other["nodeList"] if (n["row"], n["col"]) == (1, 8))["open"] = 1
        self.assertFalse(bd.verified_special_detail(other, summary))

    def test_board_metadata_mismatch_preserves_existing_fetch_results(self):
        char = next(char for char in builds.CHARS if char['cls'] == 'SORCERER')
        info, equipment, boards = saved(char['k'], char['cls'])
        summary_count = next(b for b in info['daevanion']['boardList'] if b['id'] == 67)['openNodeCount']
        broken = with_changed_special_open_state(boards, 67, summary_count)

        def getter(url):
            if 'info?' in url:
                return deepcopy(info)
            if 'equipment?' in url:
                return deepcopy(equipment)
            if 'equipment/item?' in url:
                return {'id': int(url.split('id=', 1)[1].split('&', 1)[0])}
            return deepcopy(broken[int(url.rsplit('boardId=', 1)[1])])

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'items').mkdir()
            old = b'{"old":true}'
            for name in (f'{char["k"]}_info.json', f'{char["k"]}_equip.json', f'{char["k"]}_b7.json'):
                (root / name).write_bytes(old)
            (root / 'items' / f'{char["k"]}_MainHand.json').write_bytes(old)
            (root / 'fetched.txt').write_text('old', encoding='utf-8')
            (root / 'fetched.json').write_bytes(old)

            with working_directory(root), mock.patch.object(fetch.builds, 'CHARS', [char]):
                self.assertEqual(1, fetch.run([char['k']], getter=getter))

            for name in (f'{char["k"]}_info.json', f'{char["k"]}_equip.json', f'{char["k"]}_b7.json'):
                self.assertEqual(old, (root / name).read_bytes())
            self.assertEqual(old, (root / 'items' / f'{char["k"]}_MainHand.json').read_bytes())
            self.assertEqual('old', (root / 'fetched.txt').read_text(encoding='utf-8'))
            self.assertEqual(old, (root / 'fetched.json').read_bytes())


if __name__ == '__main__':
    unittest.main()
