"""シーズン2のマルクタン盤を独立予算で扱う回帰テスト。"""

import json
import os
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import bd
import fetch
import research_patch  # noqa: F401  # 現行の盤面推奨を適用してから gen/editor を読む
import editor
import gen
import stats


ROOT = Path(__file__).resolve().parent


@contextmanager
def working_directory(path):
    before = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


def board_response(board_id):
    nodes = []
    for row in range(1, 16):
        for col in range(1, 16):
            nodes.append({
                "boardId": board_id,
                "row": row,
                "col": col,
                "nodeId": board_id * 10000 + row * 100 + col,
                "type": "Start" if (row, col) == (8, 8) else "None",
                "grade": "None",
                "open": 1 if (row, col) == (8, 8) else 0,
                "effectList": [],
            })
    return {"nodeList": nodes, "openSkillEffectList": [], "openStatEffectList": []}


def board_list(cls):
    return [
        {
            "id": board_id, "name": fetch.BOARD_NAMES[index], "open": 1,
            "openNodeCount": 0, "totalNodeCount": fetch.BOARD_TOTALS[index],
        }
        for index, board_id in enumerate(fetch.BOARDS[cls])
    ]


class MarchutanBoardTests(unittest.TestCase):
    def test_all_classes_fetch_seventh_board(self):
        self.assertEqual(27, fetch.BOARDS["TEMPLAR"][6])
        self.assertEqual(77, fetch.BOARDS["CLERIC"][6])
        self.assertEqual(87, fetch.BOARDS["CHANTER"][6])
        self.assertEqual(67, fetch.BOARDS["SORCERER"][6])
        self.assertEqual(97, fetch.BOARDS["FIGHTER"][6])
        self.assertEqual("マルクタン", bd.BN[7])

    def test_board_validation_rejects_wrong_or_partial_responses(self):
        valid = board_response(67)
        self.assertIs(valid, fetch.validate_board(valid, 67))

        wrong_id = board_response(66)
        duplicate = board_response(67)
        duplicate["nodeList"][-1]["row"] = 1
        duplicate["nodeList"][-1]["col"] = 1
        no_start = board_response(67)
        no_start["nodeList"][7 * 15 + 7]["type"] = "None"
        two_starts = board_response(67)
        two_starts["nodeList"][0]["type"] = "Start"
        off_center_start = board_response(67)
        off_center_start["nodeList"][7 * 15 + 7]["type"] = "None"
        off_center_start["nodeList"][0]["type"] = "Start"
        cases = {
            "empty": {"nodeList": []},
            "partial": {"nodeList": valid["nodeList"][:-1]},
            "wrong id": wrong_id,
            "duplicate and missing coordinate": duplicate,
            "no start": no_start,
            "two starts": two_starts,
            "off-center start": off_center_start,
        }
        for label, response in cases.items():
            with self.subTest(label=label), self.assertRaises(ValueError):
                fetch.validate_board(response, 67)

    def test_failed_board7_fetch_preserves_existing_data_and_timestamps(self):
        char = {
            "k": "nimeiya", "name": "にめいや", "cls": "SORCERER",
            "url": "https://aion2.plaync.com/characters/100/test-character",
        }
        cases = {
            "empty": lambda _url: {"nodeList": []},
            "partial": lambda _url: {"nodeList": board_response(67)["nodeList"][:-1]},
            "wrong id": lambda _url: board_response(66),
            "connection lost": lambda _url: (_ for _ in ()).throw(ConnectionError("切断")),
            "timeout": lambda _url: (_ for _ in ()).throw(TimeoutError("時間切れ")),
        }
        for label, getter in cases.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                old_board = b'{"old":"successful board"}'
                old_fetched = b'{"nimeiya":"2026-12-16 23:00"}'
                (root / "nimeiya_b7.json").write_bytes(old_board)
                (root / "fetched.json").write_bytes(old_fetched)
                (root / "fetched.txt").write_bytes(b"2026-12-16 23:00")
                with working_directory(root), mock.patch.object(fetch.builds, "CHARS", [char]):
                    result = fetch.run(["nimeiya", "--board7-only"], getter=getter)
                self.assertEqual(1, result)
                self.assertEqual(old_board, (root / "nimeiya_b7.json").read_bytes())
                self.assertEqual(old_fetched, (root / "fetched.json").read_bytes())
                self.assertEqual(b"2026-12-16 23:00", (root / "fetched.txt").read_bytes())
                self.assertFalse((root / "_new").exists())

    def test_valid_board7_fetch_replaces_only_board7(self):
        char = {
            "k": "nimeiya", "name": "にめいや", "cls": "SORCERER",
            "url": "https://aion2.plaync.com/characters/100/test-character",
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "nimeiya_b7.json").write_text('{"old":true}', encoding="utf-8")
            (root / "fetched.json").write_text('{"nimeiya":"old"}', encoding="utf-8")
            (root / "fetched.txt").write_text("old", encoding="utf-8")
            with working_directory(root), mock.patch.object(fetch.builds, "CHARS", [char]):
                result = fetch.run(["nimeiya", "--board7-only"], getter=lambda _url: board_response(67))
            self.assertEqual(0, result)
            saved = json.loads((root / "nimeiya_b7.json").read_text(encoding="utf-8"))
            fetch.validate_board(saved, 67)
            self.assertEqual('{"nimeiya":"old"}', (root / "fetched.json").read_text(encoding="utf-8"))
            self.assertEqual("old", (root / "fetched.txt").read_text(encoding="utf-8"))

    def test_full_fetch_validates_all_seven_boards_before_replacing_any_file(self):
        char = {
            "k": "nimeiya", "name": "にめいや", "cls": "SORCERER",
            "url": "https://aion2.plaync.com/characters/100/test-character",
        }

        last_board_requested = threading.Event()

        def getter(url):
            if "info?" in url:
                return {"profile": {"name": "test", "characterLevel": 45},
                        "daevanion": {"boardList": board_list(char["cls"])}}
            if "equipment?" in url:
                return {"equipment": {"equipmentList": []}, "skill": {"skillList": [{"name": "test"}]}}
            board_id = int(url.rsplit("boardId=", 1)[1])
            data = board_response(board_id)
            if board_id == 67:
                last_board_requested.set()
                data["nodeList"].pop()
            return data

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = {}
            for index in range(1, 8):
                old[index] = f'{{"old":{index}}}'.encode()
                (root / f"nimeiya_b{index}.json").write_bytes(old[index])
            (root / "fetched.json").write_text('{"nimeiya":"old"}', encoding="utf-8")
            (root / "fetched.txt").write_text("old", encoding="utf-8")
            with working_directory(root), mock.patch.object(fetch.builds, "CHARS", [char]):
                result = fetch.run(["nimeiya"], getter=getter)
            self.assertTrue(last_board_requested.is_set())
            self.assertEqual(1, result)
            for index in range(1, 8):
                self.assertEqual(old[index], (root / f"nimeiya_b{index}.json").read_bytes())
            self.assertEqual('{"nimeiya":"old"}', (root / "fetched.json").read_text(encoding="utf-8"))
            self.assertEqual("old", (root / "fetched.txt").read_text(encoding="utf-8"))

    def test_profile_equipment_and_boards_share_request_limit_and_preserve_good_items(self):
        char = {
            "k": "nimeiya", "name": "にめいや", "cls": "SORCERER",
            "url": "https://aion2.plaync.com/characters/100/test-character",
        }
        valid = {"id": 10, "enchantLevel": 2, "slotPos": 1, "slotPosName": "MainHand"}
        cases = [
            ("正常", [valid], {"id": 10}, 0),
            ("一覧欠落", [], {}, 1),
            ("詳細欠落", [valid], {}, 1),
            ("別の装備", [valid], {"id": 11}, 1),
            ("部位重複", [valid, valid], {"id": 10}, 1),
            ("部位名不正", [dict(valid, slotPosName="../old")], {"id": 10}, 1),
        ]
        for label, items, detail, expected in cases:
            threads = set()

            def getter(url):
                threads.add(threading.get_ident())
                if "info?" in url:
                    return {"profile": {"name": "test", "characterLevel": 45},
                            "daevanion": {"boardList": board_list(char["cls"])}}
                if "equipment?" in url:
                    return {"equipment": {"equipmentList": items}, "skill": {"skillList": [{"name": "test"}]}}
                if "equipment/item?" in url:
                    return detail
                return board_response(int(url.rsplit("boardId=", 1)[1]))

            with self.subTest(label=label), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "items").mkdir()
                item_file = root / "items" / "nimeiya_MainHand.json"
                item_file.write_text('{"id": 9}', encoding="utf-8")
                with working_directory(root), mock.patch.object(fetch.builds, "CHARS", [char]):
                    result = fetch.run(["nimeiya", "--slow"], getter=getter)
                self.assertEqual(expected, result)
                self.assertEqual(1, len(threads))
                self.assertEqual({"id": 9 if expected else 10}, json.loads(item_file.read_text(encoding="utf-8")))
                self.assertEqual(not expected, (root / "fetched.json").exists())
                self.assertFalse((root / "_new").exists())

    def test_saved_board_data_is_complete_and_connected(self):
        for key in gen.STATE:
            with self.subTest(key=key):
                raw = json.loads((ROOT / f"{key}_b7.json").read_text(encoding="utf-8"))
                self.assertEqual(225, len(raw["nodeList"]))
                board = bd.load(key, 7)
                current = bd.opened(board)
                self.assertTrue(bd.connected(board, current))
                board_id = fetch.BOARDS[gen.STATE[key]["C"]["cls"]][6]
                summaries = gen.STATE[key]["info"]["daevanion"]["boardList"]
                summary = next(b for b in summaries if b["id"] == board_id)
                self.assertEqual(summary["openNodeCount"], len(current) - 1)
                self.assertEqual(summary["totalNodeCount"], len(board) - 1)

    def test_all_saved_boards_have_the_expected_id_and_15_by_15_shape(self):
        for key, state in gen.STATE.items():
            board_ids = fetch.BOARDS[state["C"]["cls"]]
            for index, board_id in enumerate(board_ids, 1):
                with self.subTest(key=key, index=index, board_id=board_id):
                    raw = json.loads((ROOT / f"{key}_b{index}.json").read_text(encoding="utf-8"))
                    fetch.validate_board(raw, board_id)

    def test_marchutan_has_an_independent_budget(self):
        data = editor.build_data()
        for key, state in gen.STATE.items():
            with self.subTest(key=key):
                self.assertEqual(set(range(1, 8)), set(state["B"]))
                self.assertIn(7, data["boards"][state["C"]["cls"]])
                self.assertEqual(state["marchutan"], data["chars"][key]["budget"]["marchutan"])
                self.assertEqual(state["marchutan"], state["C"]["declared"]["marchutan"])
                self.assertEqual(state["n0"], state["C"]["declared"]["normal"])
                budget = sum(
                    bd.COST[node["grade"]] for node in bd.load(key, 7).values()
                    if node.get("open") and node["type"] != "Start"
                )
                self.assertEqual(budget, state["marchutan"])
                self.assertEqual(state["S0"][7], state["S1"][7])
                self.assertEqual(state["S0"][7], state["fut"]["S"][7])

    def test_current_marchutan_stats_are_in_the_damage_inputs(self):
        # 公式の効果合計と各マスの計算結果を照合する。更新で増える所持点に依存しない。
        _, _, board_stats = stats.collect("nimeiya")
        raw = json.loads((ROOT / "nimeiya_b7.json").read_text(encoding="utf-8"))
        expected = {}
        for effect in raw["openStatEffectList"]:
            key, value = stats.parse_desc(effect["desc"])
            if key:
                expected[key] = expected.get(key, 0) + value
        self.assertIn("addAtk", expected)
        without = {}
        for index in range(1, 7):
            for node in bd.load("nimeiya", index).values():
                if node.get("open") and node["type"] == "Stat":
                    for effect in node["effectList"]:
                        key, value = stats.parse_desc(effect["desc"])
                        if key:
                            without[key] = without.get(key, 0) + value
        for key, value in expected.items():
            self.assertAlmostEqual(board_stats[key] - without.get(key, 0), value)

    def test_adjustment_ui_keeps_old_saves_and_adds_a_separate_group(self):
        self.assertIn("['marchutan','マルクタン',[7]]", editor.JS)
        self.assertRegex(editor.JS, r"'marchutan'(?:,'calc')?\]\.forEach\(loadGroup\)")
        self.assertIn("b===6?'asfel':'marchutan'", editor.JS)


if __name__ == "__main__":
    unittest.main()
