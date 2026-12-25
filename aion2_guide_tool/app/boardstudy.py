"""職別の上位調査と本人の通常盤を照合する。比較対象は調査日固定、本人は毎回更新。"""

from collections import Counter
from html import escape
import json
from pathlib import Path

from bd import COST, connected, eff, nb

STUDY = json.loads(Path(__file__).with_name('board_study.json').read_text('utf-8'))
PROFILES = STUDY['profiles']
RANKS = STUDY['classes']
NORMAL = (1, 2, 3, 4)
RANK_URL = 'https://metabot.gg/en/aion-2/leaderboards/as/'
FEE_URL = 'https://aion2pedia.com/ja/guides/daevanion-board-templar/'
REASONS = {
    'locked': '通常4盤の解放後に、現在の取得状況と照合します。',
    'layout': 'マスの効果か必要点が調査時と異なるため、付け替えを保留しています。',
    'changed': ('取得状況が変わり、残りの手順では接続か結晶の収支を保てないため、自動案を保留します。'
                '直前にマスを外しただけの場合、対になる「開ける」操作まで完了し、残り0点で更新してください。'
                '未配分の通常結晶は公式情報から取得できません。'),
    'levels': '今の装備と素Lvでは解放済みの特化を失うため、付け替えを保留しています。',
    'done': '調査で提案した付け替えは反映済みです。',
}


def counts(boards, opened):
    return Counter(
        eff(boards[b][q]).split(' +')[0]
        for b in NORMAL for q in opened[b] if boards[b][q]['type'] != 'Start'
    )


def exchange(profile, boards, current, unlocked, skbase):
    """実行済みのマスを除き、余り0から全手順を再生。途中で失敗すれば全体を見送る。"""
    if not set(NORMAL).issubset(unlocked):
        return 'locked', []
    simulation = {b: set(current[b]) for b in NORMAL}
    seen = set()
    steps = []
    balance = 0
    active = set()
    moves = profile['moves']
    # 追加結晶で目標をすべて取った場合は、資金にする予定のマスを外す必要がない。
    complete = all((r, c) in current.get(b, ()) for b, r, c, d, _ in moves if d < 0)
    exact = all(((r, c) in current.get(b, ())) == (d < 0) for b, r, c, d, _ in moves)
    finish = profile.get('finish', ())
    if exact and any((r, c) not in current.get(b, ()) for b, r, c, d, _ in finish if d < 0):
        # 本体を完了した人だけに出す短い仕上げ。取得先が未取得のときだけ資金元も外す。
        moves = finish
        complete = False
    for b, r, c, delta, expected in moves:
        pos = (r, c)
        node = boards[b].get(pos) if b in NORMAL else None
        if (not node or not delta or (b, pos) in seen or eff(node) != expected
                or COST[node['grade']] != abs(delta) or node['type'] == 'Start'):
            return 'layout', []
        seen.add((b, pos))
        if complete or (pos in current[b]) == (delta < 0):
            continue
        if node['type'] == 'SkillLevel' and node['grade'] == 'Legend' and delta > 0:
            active.add(expected.split(' +')[0])
        balance += delta
        if delta > 0:
            simulation[b].remove(pos)
            if not connected(boards[b], simulation[b]):
                return 'changed', []
        else:
            if balance < 0 or not any(p in simulation[b] for p in nb(pos, boards[b])):
                return 'changed', []
            simulation[b].add(pos)
        steps.append((b, pos, delta, balance))
    if balance:
        return 'changed', []
    if not steps:
        return 'done', []
    before = counts(boards, current)
    after = counts(boards, simulation)
    for name in active:
        if name not in skbase:
            return 'levels', []
        base = skbase[name]
        if any(base + after[name] < lv <= base + before[name] for lv in (8, 12, 16, 20)):
            return 'levels', []
    return 'ready', steps


def exclusions(profile, boards):
    """自動追加で低優先の技や付け替えで外した希少マスをすぐに買い戻さない。"""
    avoid = set(profile.get('avoid', ()))
    return {
        (b, pos) for b in NORMAL for pos, node in boards[b].items()
        if eff(node).split(' +')[0] in avoid
    } | {
        (b, (r, c)) for b, r, c, delta, expected in profile['moves']
        if delta > 1 and b in NORMAL and (r, c) in boards[b] and eff(boards[b][r, c]) == expected
    }


def is_finish(profile, steps):
    """表示中の手順が、通常案の残りではなく仕上げ交換そのものかを判定する。"""
    finish = profile.get('finish', ())
    return bool(finish) and [
        (b, (r, c), delta) for b, r, c, delta, _expected in finish
    ] == [
        (b, tuple(pos), delta) for b, pos, delta, _balance in steps
    ]


def short_label(st):
    steps = (st['pnow'] or {}).get('steps')
    return f'盤面 {len(steps)}手' if steps else '盤面を見る'


def _link(slug, label):
    return f'<a href="{RANK_URL}{escape(slug)}" target="_blank" rel="noopener">{escape(label)} ↗</a>'


def _stat_changes(st):
    """通常盤の直接補正のみ。パッシブや装備由来の効果とは合算しない。"""
    total = Counter()
    for b, pos, delta, _ in st['pnow']['steps']:
        node = st['B'][b][pos]
        if node['type'] == 'SkillLevel':
            continue
        for effect in node['effectList']:
            name, sep, value = effect['desc'].rpartition(' +')
            if sep and value.rstrip('%').replace('.', '', 1).isdigit():
                total[name, value.endswith('%')] += (1 if delta < 0 else -1) * float(value.rstrip('%'))
    return [(val, f'{name} {val:+g}{"pt" if percent else ""}')
            for (name, percent), val in total.items() if val]


def _summary(st):
    changes = [(s['d1'] - s['d0'], f'{s["name"]} Lv{s["d0"]}→{s["d1"]}')
               for s in st['skills'] if s['b1'] != s['b0']]
    return changes + _stat_changes(st)


def _comparison(profile, sample, st):
    current = counts(st['B'], st['S0'])
    target = counts(st['B'], st['S1'])
    examples = profile['examples']
    rows = []
    for i, name in enumerate(profile['focus']):
        cap, full, zero, local, local_zero = sample['effects'][name]
        freq = f'{local} / {local_zero}' if sample['yus'] else '—'
        klass = ' class="bs-change"' if current[name] != target[name] else ''
        observed = ''.join(f'<td>{player["counts"][i]}</td>' for player in examples)
        rows.append(
            f'<tr{klass}><th scope="row">{escape(name)} <small>最大{cap}</small></th>'
            f'<td>{current[name]} → <b>{target[name]}</b></td>'
            f'<td>{full} / {zero}</td><td>{freq}</td>{observed}</tr>'
        )
    heads = ''.join(f'<th>AS {e["rank"]}位<br><small>{e["points"]}点</small></th>' for e in examples)
    return (
        '<details class="bs-data"><summary>上位者の取り方と比べる</summary>'
        '<p>「全 / 0」はその効果を全マス取った人数と、1マスも取らなかった人数です。'
        '右端の個人例は取得マス数です。表は横にスクロールできます。</p>'
        '<div class="tw" tabindex="0" role="region" aria-label="通常盤の上位比較"><table><thead><tr>'
        '<th>効果</th><th>本人のマス数<br>現在 → 案</th>'
        f'<th>AS {sample["asia"]}人<br>全 / 0</th><th>ユスティエル {sample["yus"]}人<br>全 / 0</th>'
        f'{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        '<p>個人例は職別1位と、調査時の提案に表中の取得数が最も近い人です。'
        '各項目のマス数の差を絶対値で合計し、同点なら順位が上の人を選びました。'
        '戦闘力順で、実測DPSや特化の採用率は分かりません。</p>'
        f'<p>{_link(sample["source"], "職別ランキング")}　{_link("servers/yustiel", "サーバーランキング")}'
        '　<a href="#rank">調査方法と6職の一覧</a></p></details>'
    )


def _checkpoint(st, profile):
    steps = st['pnow']['steps']
    if len(steps) != len(profile['moves']):
        suffix = profile.get('resume', '')
        return '反映済みのマスを除いて、残りの手順に番号を振り直しました。' + suffix
    n = profile['pause']
    if steps[n - 1][-1]:
        return ''
    gain = Counter()
    for b, pos, delta, _ in steps[:n]:
        name = eff(st['B'][b][pos]).split(' +')[0]
        gain[name] += 1 if delta < 0 else -1
    levels = {s['name']: s['d0'] for s in st['skills']}
    targets = []
    for name, amount in gain.items():
        if amount <= 0:
            continue
        if name in levels:
            targets.append(f'{name} Lv{levels[name] + amount}')
        elif name in profile['focus'] or name == '追加攻撃力':
            targets.append(f'{name} ＋{amount}マス')
    prefix = ''
    if '氷鎖' in gain:
        first = sum(1 for b, pos, cost, _ in steps[:5] if cost < 0 and eff(st['B'][b][pos]) == '氷鎖 +1')
        prefix = f'5手で氷鎖 Lv{levels["氷鎖"] + first}、'
    return f'{prefix or "まず"}{n}手で{"・".join(targets)}。ここで残りは0点です。' if targets else ''


def panel(k, st):
    profile = PROFILES.get(k)
    if not profile:
        return ''
    sample = RANKS[st['C']['cls']]
    status = st['C']['study_status']
    title = profile['title'] if status in ('ready', 'done') else '現在の盤面を確認'
    revision = f'　{escape(profile["revision"])}' if profile.get('revision') else ''
    parts = [
        '<div class="bs-panel">',
        f'<div class="bs-meta">{escape(STUDY["date"])} 調査　AS職別 {sample["asia"]}人'
        f'　通常結晶の中央値 {sample["median"]:g}点{revision}</div>',
        f'<h4>{escape(title)}</h4>',
    ]
    if status == 'ready':
        if len(st['pnow']['steps']) == len(profile['moves']):
            parts.append(f'<p>{escape(profile["note"])}</p>')
        elif is_finish(profile, st['pnow']['steps']):
            parts.append(f'<p>{escape(profile["finish_note"])}</p>')
        gains, drops = [], []
        for difference, item in _summary(st):
            grouped = f'<span class="bs-item">{escape(item)}</span>'
            (drops if difference < 0 else gains).append(grouped)
        for label, style, values in [('伸ばす', 'up', gains), ('下がる', 'down', drops)]:
            if values:
                parts.append(f'<div class="bs-diff {style}"><b>{label}</b><span>{"".join(values)}</span></div>')
        parts.append('<small>表示Lvと通常盤の直接補正の差です。ptはパーセントポイント。パッシブの効果は別です。</small>')
        parts.append(f'<p class="bs-pause">{escape(_checkpoint(st, profile))}</p>')
    elif status in REASONS:
        parts.append(f'<p>{escape(REASONS[status])}</p>')
    if status != 'layout':
        parts.append(_comparison(profile, sample, st))
    parts.append('</div>')
    return ''.join(parts)


def overview(states):
    rows = []
    total = sum(r['unique'] for r in RANKS.values())
    asia = sum(r['asia'] for r in RANKS.values())
    local = sum(r['yus'] for r in RANKS.values())
    for cls, rank in RANKS.items():
        group = [(k, st['C']) for k, st in states.items() if st['C']['cls'] == cls]
        links = '・'.join(f'<a href="#{k}-board">{escape(c["name"])}</a>' for k, c in group)
        rows.append(
            f'<tr><th scope="row">{_link(rank["source"], group[0][1]["clsj"])}</th>'
            f'<td>{rank["asia"]}人</td><td>{rank["yus"]}人</td><td>{rank["median"]:g}点</td>'
            f'<td>{links}</td></tr>'
        )
    start, end = (stamp[11:16] for stamp in STUDY['time'])
    return (
        f'<p><b>{escape(STUDY["date"])} {start}〜{end}（日本時間）</b>　'
        f'MetaBotのアジア職別戦闘力ランキングから{asia}人、'
        f'{_link("servers/yustiel", "ユスティエル全職上位100人")}から対象6職の{local}人を抽出しました。'
        f'重複を除く{total}人の通常4盤を、AION 2公式のキャラクター情報で確認しました。</p>'
        '<div class="tw"><table><thead><tr><th>職別ランキング</th><th>AS</th><th>ユスティエル</th>'
        '<th>AS通常結晶の中央値</th><th>本人の盤面へ</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        '<p>各職の掲載上位100人までを対象にしました。ファイターは掲載19人だけで、'
        'サーバー上位100人にはいません。両方に入る人はそれぞれの集計に含みます。'
        '上位者の装備と予算は本人と異なります。盤面の解放数や戦闘力から実戦のDPS、選択特化、マクロは判定できません。</p>'
        '<p>同名・同サーバー・同職を照合し、マスの位置・等級・効果、取得数と中央への接続を確認。'
        '中央は0点、白1・緑2・青3・橙4点で合計しました。'
        '通常4盤の間だけで点を移し、アリエル・アスフェル・マルクタンは別扱いです。'
        f'解除費は<a href="{FEE_URL}" target="_blank" rel="noopener">1マス500ギーナの参考値</a>で、ゲームの確認画面を優先してください。</p>'
        '<p>本人の情報は更新のたびに照合し直します。上位調査はこの日の記録です。'
        '再取得時に全手順の収支や接続が合わない場合、付け替えは保留します。</p>'
    )


CSS = '''
.card-foot{display:flex;align-items:stretch;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
.board-jump{display:flex;align-items:center;justify-content:center;white-space:nowrap;color:var(--job);font-weight:650;font-size:.83rem;flex:1}
.board-jump:hover{background:var(--op)}
.card-foot .card-action{border-top:none;border-radius:0 0 15px 0;border-left:1px solid var(--line);padding:0 12px;gap:10px;flex:1}
.as-list .card-foot{border-top:0;align-self:stretch}
.as-list .board-jump{min-width:100px}
.bs-panel{border:1px solid var(--line);background:var(--hd);border-radius:14px;padding:18px 20px;margin:14px 0;color:var(--fg);font-size:.93rem}
.bs-panel h4{font-size:1.16rem;margin:5px 0 10px;color:var(--fg)}
.bs-panel .bs-meta,.bs-panel small{font-size:.8rem;color:var(--mut)}
.bs-panel p{line-height:1.75;margin:.5em 0}
.bs-diff{display:flex;align-items:baseline;gap:14px;margin-top:8px;font-variant-numeric:tabular-nums;line-height:1.8}
.bs-item{display:inline-block;margin-right:1em}.bs-diff b{flex:none;font-size:.86rem}
.bs-diff.up b{color:var(--add)}.bs-diff.down b{color:var(--rm)}
.bs-panel .bs-pause{font-weight:650;color:var(--job,var(--acc));margin:12px 0 2px}
.bs-data{padding-top:12px;margin-top:14px;border-top:1px solid var(--line);font-size:.88rem}
.bs-data summary{color:var(--blu);cursor:pointer;font-weight:650}
.bs-data th,.bs-data td{text-align:center;white-space:nowrap}
.bs-data th:first-child{text-align:left}
.bs-data th small{font-weight:400}
.bs-data .bs-change td:nth-child(2) b{color:var(--job,var(--acc))}
.bs-data table{font-variant-numeric:tabular-nums}
.bs-data p{color:var(--mut)}
@media(max-width:880px){
  .as-list .card-foot{flex-direction:column;min-width:108px;border-left:1px solid var(--line)}
  .as-list .card-foot .card-action,.as-list .board-jump{min-height:38px;border:0;align-self:stretch;width:auto;min-width:0;justify-content:center}
  .as-list .card-foot .card-action{border-top:1px solid var(--line)}
}
@media(max-width:620px){
  .bs-panel{padding:13px 12px;font-size:.88rem}
  .bs-panel h4{font-size:1.04rem;line-height:1.5}
  .bs-diff{display:block}.bs-diff b{display:block}
  .bs-data th:first-child{position:sticky;left:0;background:var(--hd);z-index:1;max-width:37vw;white-space:normal}
  .bs-data th small{display:block}
  .board-jump,.card-foot .pdn{font-size:.76rem}
  .card-foot .card-action{padding:0 8px;gap:5px}
  .card-foot .pdn:before{display:none}
}
'''
