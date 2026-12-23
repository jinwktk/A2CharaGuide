"""ファイターの不完全な公式応答で、前回の正常データを壊さない回帰テスト。"""

import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from unittest import mock

import fetch


@contextmanager
def working_directory(path):
    before = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


def board_response(board_id):
    return {"nodeList": [
        {
            "boardId": board_id, "row": row, "col": col,
            "type": "Start" if (row, col) == (8, 8) else "None",
            "grade": "None", "open": 1 if (row, col) == (8, 8) else 0,
            "effectList": [],
        }
        for row in range(1, 16) for col in range(1, 16)
    ]}


CHAR = {
    "k": "azeyma", "name": "Azeyma", "cls": "FIGHTER", "clsj": "ファイター",
    "url": "https://aion2.plaync.com/ja-jp/characters/1505/test-character?region=as",
}
INFO = {
    "profile": {
        "characterId": "test-character", "serverId": 1505, "className": "ファイター",
        "characterLevel": 22, "characterName": "Azeyma", "combatPower": 10000,
    },
    "stat": {"statList": [{"type": "ItemLevel", "value": 10}]},
    "title": {"titleList": []},
    "daevanion": {"boardList": [
        {
            "id": board_id, "name": fetch.BOARD_NAMES[index], "open": 1 if index == 0 else 0,
            "openNodeCount": 0, "totalNodeCount": fetch.BOARD_TOTALS[index],
        }
        for index, board_id in enumerate(range(91, 98))
    ]},
}
ITEM = {"id": 10, "name": "拳甲", "enchantLevel": 0, "slotPos": 1, "slotPosName": "MainHand"}
SKILL = {
    "id": 19010000, "name": "連撃", "category": "Active", "skillLevel": 4,
    "acquired": 1, "icon": "https://example.invalid/skill.png",
}
EQUIPMENT = {"equipment": {"equipmentList": [ITEM]}, "skill": {"skillList": [SKILL]}}


def getter_for(info=INFO, equipment=EQUIPMENT):
    def getter(url):
        if "info?" in url:
            return deepcopy(info)
        if "equipment?" in url:
            return deepcopy(equipment)
        if "equipment/item?" in url:
            return {"id": 10}
        return board_response(int(url.rsplit("boardId=", 1)[1]))
    return getter


class FighterFetchTest(unittest.TestCase):
    def run_fetch(self, root, getter):
        (root / "items").mkdir()
        (root / "items" / "azeyma_MainHand.json").write_text('{"id":9}', encoding="utf-8")
        (root / "azeyma_info.json").write_text('{"old":"info"}', encoding="utf-8")
        (root / "azeyma_equip.json").write_text('{"old":"equipment"}', encoding="utf-8")
        (root / "fetched.txt").write_text("old", encoding="utf-8")
        (root / "fetched.json").write_text('{"azeyma":"old"}', encoding="utf-8")
        with working_directory(root), mock.patch.object(fetch.builds, "CHARS", [CHAR]):
            return fetch.run(["azeyma"], getter=getter)

    def test_complete_fighter_response_is_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = self.run_fetch(root, getter_for())
            self.assertEqual(0, result)
            saved = json.loads((root / "azeyma_info.json").read_text(encoding="utf-8"))
            self.assertEqual(22, saved["profile"]["characterLevel"])
            self.assertEqual(list(range(91, 98)), [b["id"] for b in saved["daevanion"]["boardList"]])
            self.assertEqual({"id": 10}, json.loads((root / "items" / "azeyma_MainHand.json").read_text(encoding="utf-8")))
            self.assertFalse((root / "_new").exists())

    def test_incomplete_or_wrong_response_preserves_previous_files(self):
        cases = {}
        cases["プロフィール欠落"] = ({}, EQUIPMENT)
        cases["レベル欠落"] = (deepcopy(INFO), EQUIPMENT)
        del cases["レベル欠落"][0]["profile"]["characterLevel"]
        cases["別ID"] = (deepcopy(INFO), EQUIPMENT)
        cases["別ID"][0]["profile"]["characterId"] = "someone-else"
        cases["別サーバー"] = (deepcopy(INFO), EQUIPMENT)
        cases["別サーバー"][0]["profile"]["serverId"] = 9999
        cases["別クラス"] = (deepcopy(INFO), EQUIPMENT)
        cases["別クラス"][0]["profile"]["className"] = "クレリック"
        cases["盤一覧欠落"] = (deepcopy(INFO), EQUIPMENT)
        del cases["盤一覧欠落"][0]["daevanion"]
        cases["盤重複"] = (deepcopy(INFO), EQUIPMENT)
        cases["盤重複"][0]["daevanion"]["boardList"][-1]["id"] = 96
        cases["open欠落"] = (deepcopy(INFO), EQUIPMENT)
        del cases["open欠落"][0]["daevanion"]["boardList"][0]["open"]
        cases["盤名不正"] = (deepcopy(INFO), EQUIPMENT)
        cases["盤名不正"][0]["daevanion"]["boardList"][0]["name"] = "別の盤"
        cases["盤の総数不正"] = (deepcopy(INFO), EQUIPMENT)
        cases["盤の総数不正"][0]["daevanion"]["boardList"][0]["totalNodeCount"] = 87
        cases["装備欄欠落"] = (INFO, {"equipment": {}, "skill": {"skillList": [SKILL]}})
        for key in ("stat", "title"):
            cases[key] = (deepcopy(INFO), EQUIPMENT)
            del cases[key][0][key]
        cases["武器欠落"] = (INFO, deepcopy(EQUIPMENT))
        cases["武器欠落"][1]["equipment"]["equipmentList"][0]["slotPosName"] = "Boots"
        cases["基本技欠落"] = (INFO, deepcopy(EQUIPMENT))
        cases["基本技欠落"][1]["skill"]["skillList"][0]["name"] = "暴走"
        cases["スキル項目欠落"] = (INFO, deepcopy(EQUIPMENT))
        del cases["スキル項目欠落"][1]["skill"]["skillList"][0]["skillLevel"]

        for label, (info, equipment) in cases.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                result = self.run_fetch(root, getter_for(info, equipment))
                self.assertEqual(1, result)
                self.assertEqual('{"old":"info"}', (root / "azeyma_info.json").read_text(encoding="utf-8"))
                self.assertEqual('{"old":"equipment"}', (root / "azeyma_equip.json").read_text(encoding="utf-8"))
                self.assertEqual({"id": 9}, json.loads((root / "items" / "azeyma_MainHand.json").read_text(encoding="utf-8")))
                self.assertEqual("old", (root / "fetched.txt").read_text(encoding="utf-8"))
                self.assertEqual({"azeyma": "old"}, json.loads((root / "fetched.json").read_text(encoding="utf-8")))
                self.assertFalse((root / "_new").exists())


if __name__ == "__main__":
    unittest.main()
