"""特別盤の調査日の集計を、毎回の公式盤面に合わせて読み直す。"""

from collections import Counter
from hashlib import sha256
import heapq
import json
from pathlib import Path

from bd import COST, connected, detail, eff, grid, nb, verified_special_detail

GROUP = {5: "ariel", 6: "asfel", 7: "marchutan"}
CENTER = (8, 8)
DATA = json.loads(Path(__file__).with_name("special_boards.json").read_text("utf-8"))


def cost(nodes, pos):
    return COST[nodes[pos]["grade"]]


def spent(nodes, cells):
    return sum(cost(nodes, p) for p in cells)


def layout(nodes):
    # 位置が同じでも職によって補正値が違う（ファイターのアスフェル等）。
    data = [(p, n["type"], n["grade"], eff(n)) for p, n in sorted(nodes.items())]
    return sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest()


def effects(node):
    for effect in node["effectList"]:
        name, sep, value = effect["desc"].rpartition(" +")
        if sep:
            yield name, float(value.rstrip("%")), value.endswith("%")


def counts(nodes, cells):
    """複合マスは含まれる各効果に1マスずつ数える。"""
    return Counter(name for p in cells for name, _, _ in effects(nodes[p]))


def changes(nodes, old, new):
    result = Counter()
    for sign, cells in ((1, new - old), (-1, old - new)):
        for p in sorted(cells):
            for name, value, percent in effects(nodes[p]):
                result[name, percent] += sign * value
    return [(name, delta, percent) for (name, percent), delta in result.items() if delta]


def exchange(board, nodes, start, moves):
    """残高0で始めて0で終わる。途中に孤立・赤字があれば全体を見送る。"""
    current = set(start)
    # 追加点で元のマスを買い戻した場合も、取得目標が揃っていれば再度外さない。
    complete = all((r, c) in start for r, c, delta in moves if delta < 0)
    steps, seen = [], set()
    balance = 0
    for row, col, delta in moves:
        p = row, col
        if p == CENTER or p in seen or p not in nodes or not delta or abs(delta) != cost(nodes, p):
            return None
        seen.add(p)
        if complete or (p in start) == (delta < 0):
            continue
        balance += delta
        if delta > 0:
            current.remove(p)
            if not connected(nodes, current):
                return None
        else:
            if balance < 0 or not current.intersection(nb(p, nodes)):
                return None
            current.add(p)
        steps.append((board, p, delta, balance))
    return None if balance else (current, steps)


def path_to(nodes, opened, goal, popularity):
    """目標への最小費用の道から、同職の取得人数の合計が多い順に選ぶ。"""
    if goal in opened:
        return []
    queue = [(0, 0, (p,)) for p in opened]
    heapq.heapify(queue)
    done = set()
    while queue:
        points, rank, path = heapq.heappop(queue)
        p = path[-1]
        if p in done:
            continue
        if p == goal:
            return list(path[1:])
        done.add(p)
        for q in nb(p, nodes):
            if q not in opened and q not in done:
                heapq.heappush(queue, (points + cost(nodes, q), rank - popularity[q], path + (q,)))
    raise ValueError(f"開始点から到達できない目標 {goal}")


def growth(nodes, start, profile, popularity):
    """上位例の一連の取得マス、続いて役割別の目標。現在のマスを残した順番にする。"""
    opened = set(start)
    future, stops = [], []
    extra = 0
    for goal in profile["goals"]:
        target = tuple(goal)
        path = path_to(nodes, opened, target, popularity)
        if path:
            future.extend(path)
            extra += spent(nodes, path)
            opened.update(path)
            if target in profile["marks"] or nodes[target]["grade"] in ("Unique", "Legend"):
                stops.append((len(future), extra, target))
    if future and (not stops or stops[-1][0] != len(future)):
        stops.append((len(future), extra, future[-1]))
    return future, extra, stops


def make_plan(key, board, nodes, start, metadata, job):
    sample = DATA["classes"][job][str(board)]
    profile = DATA["plans"][key][str(board)]
    opened = bool(metadata and metadata.get("open"))
    plan = dict(current=start, now=start, used=spent(nodes, start), unlocked=opened,
                status="hold", steps=[], future=[], extra=0, stops=[], profile=profile, sample=sample)
    if (not metadata or metadata.get("open") not in (0, 1) or metadata.get("openNodeCount") != len(start) - 1
            or CENTER not in start or len(sample["hits"]) != len(nodes) - 1
            or metadata.get("totalNodeCount") != len(nodes) - 1 or not connected(nodes, start)
            or not opened and len(start) != 1 or layout(nodes) != sample["layout"]):
        return plan
    positions = sorted(set(nodes) - {CENTER})
    popularity = dict(zip(positions, sample["hits"]))
    plan["popularity"] = popularity
    # 調査時に外す全マスの点数を差し引いても届かないなら、交換途中ではない。
    minimum = profile.get("exchangeBudget", 0) - sum(max(0, d) for _, _, d in profile["moves"])
    if board == 5 and profile["moves"] and plan["used"] < minimum:
        # 初期化後は、以前外す予定だったマスの買い戻しを勧めない。
        goals = [(1, 8), (3, 2), (1, 1)]
        profile = dict(profile, title="まず北のPvEダメージ増幅へ",
                       note="中央から北に進んでPvE増幅を取り、次に左上のボス増幅を目指します。",
                       goals=goals, marks=goals, moves=[])
        plan["profile"] = profile
    elif board == 5 and profile["moves"] and plan["used"] > profile.get("exchangeBudget", plan["used"]):
        # 調査時より点数が増えた盤に古い交換順を再適用すると、追加取得した枝を途中で
        # 切り離すことがある。現在の取得を維持し、未到達の目標だけを次候補にする。
        profile = dict(profile, moves=[],
                       note="調査時より使用点が増えているため、今の取得は外さず未到達の目標へ進みます。")
        plan["profile"] = profile
    proposal = exchange(board, nodes, start, profile["moves"]) if opened and plan["used"] else (start, [])
    if proposal is None:
        return plan
    now, steps = proposal
    profile = dict(profile, marks={tuple(q) for q in profile.get("marks", ())})
    future, extra, stops = growth(nodes, now, profile, popularity)
    if not opened:
        status = "locked"
    elif not plan["used"]:
        status = "empty"
    else:
        status = "ready" if steps else "keep"
    plan.update(now=now, steps=steps, status=status, future=future, extra=extra, stops=stops)
    return plan


def plans(key, state):
    metadata = {d["id"]: d for d in state["info"].get("daevanion", {}).get("boardList", []) if "id" in d}
    result = {}
    for b in GROUP:
        nodes, current = state["B"][b], state["S0"][b]
        summary = metadata.get(nodes[CENTER]["boardId"])
        mismatch = None
        if summary and summary.get("openNodeCount") != len(current) - 1:
            raw = detail(key, b)
            if verified_special_detail(raw, summary) and grid(raw) == nodes:
                mismatch = summary.get("openNodeCount")
                summary = dict(summary, openNodeCount=len(current) - 1)
        plan = make_plan(key, b, nodes, current, summary, state["C"]["cls"])
        if mismatch is not None:
            plan["summary_count"] = mismatch
        result[b] = plan
    return result


def verify(key, board, nodes, plan, check):
    """HTML生成時にも盤ごとに現予算から全手順を検算する。"""
    label = f"{key} 盤{board}"
    now = set(plan["current"])
    balance = 0
    for i, (b, p, delta, left) in enumerate(plan["steps"], 1):
        balance += delta
        good = (b == board and p != CENTER and (p in now) == (delta > 0)
                and cost(nodes, p) == abs(delta) and balance == left >= 0)
        now ^= {p}
        check(good and connected(nodes, now), f"{label} 付け替え{i}の接続と収支")
    check(now == plan["now"] and not balance and spent(nodes, now) == plan["used"],
          f"{label} 使用点を維持")
    for i, p in enumerate(plan["future"], 1):
        check(p not in now and bool(now.intersection(nb(p, nodes))), f"{label} 追加{i}の接続")
        now.add(p)
    check(spent(nodes, now) == plan["used"] + plan["extra"] and connected(nodes, now),
          f"{label} 専用結晶と最終接続")
