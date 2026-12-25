# -*- coding: utf-8 -*-
"""通常ディーヴァニオン盤の付け替え手順を、既存の盤面SVGと一緒に表示する。"""

from html import escape
import re

from bd import BN, COST, eff


CSS = r'''<style>
.bv-exchange{margin:14px 0 4px;padding:14px;border:1px solid var(--line);border-radius:14px;background:var(--card)}
.bv-head{display:flex;align-items:center;justify-content:space-between;gap:10px}.bv-head h4{margin:0;font-size:1rem}
.bv-count,.bv-stat{display:inline-flex;align-items:center;min-height:26px;padding:2px 9px;border:1px solid var(--line);border-radius:999px;background:var(--hd);font-size:.78rem;font-weight:700;white-space:nowrap}
.bv-intro,.bv-note{margin:.45em 0;color:var(--mut);font-size:.82rem}.bv-note{padding:7px 9px;border-left:3px solid var(--c,var(--acc));background:color-mix(in srgb,var(--c,var(--acc)) 7%,transparent)}
.bv-stats{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0}.bv-stat b{margin-left:4px;color:var(--fg)}
.bv-tabs{display:none}.bv-ready .bv-tabs{display:flex}
.bv-nav{position:sticky;top:calc(var(--bar,0px) + var(--jump,0px) + 4px);z-index:5;display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:stretch;gap:7px;margin:10px 0;padding:6px;border:1px solid var(--line);border-radius:12px;background:color-mix(in srgb,var(--card) 94%,transparent);box-shadow:var(--sh);backdrop-filter:blur(8px)}
.bv-nav button{display:none;min-width:88px;padding:5px 11px;font:inherit;color:var(--fg);background:var(--hd);border:1px solid var(--line);border-radius:9px;cursor:pointer}.bv-ready .bv-nav button{display:block}.bv-nav button:disabled{opacity:.45;cursor:default}
.bv-now{min-width:0;padding:2px 8px;font-size:.82rem}.bv-now-main{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 7px;min-width:0}.bv-now-pos,.bv-now-action{flex:0 0 auto;white-space:nowrap}.bv-now-pos{color:var(--mut)}.bv-now-pos b{color:var(--fg)}.bv-now-action{font-weight:900}.bv-now-action.out,.bv-action.out{color:var(--rm,#dc2626)}.bv-now-action.open,.bv-action.open{color:var(--blu,#2563eb)}.bv-now-place{min-width:0;font-weight:700;line-height:1.35}.bv-now-sub{display:flex;flex-wrap:wrap;gap:1px 7px;min-width:0;color:var(--mut);font-size:.76rem;line-height:1.35}.bv-now-effect{min-width:0;overflow-wrap:anywhere}.bv-now-points{margin-left:auto;white-space:nowrap;color:var(--fg);font-weight:700}
.bv-tabs button{font:inherit;color:var(--fg);background:var(--hd);border:1px solid var(--line);border-radius:9px;cursor:pointer}
.bv-tabs{gap:6px;overflow-x:auto;padding:1px 0 7px}.bv-tabs button{flex:0 0 auto;padding:5px 10px;font-size:.8rem;font-weight:700}.bv-tabs button[aria-selected="true"]{border-color:var(--c,var(--acc));background:color-mix(in srgb,var(--c,var(--acc)) 13%,var(--card));color:var(--c,var(--acc))}
.bv-work{min-width:0}.bv-maps{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px;margin:2px 0 12px}.bv-map{margin:0;padding:8px;border:1px solid var(--line);border-radius:12px;background:var(--hd)}.bv-map figcaption{display:flex;justify-content:space-between;gap:8px}.bv-map figcaption small{color:var(--mut)}
.bv-ready .bv-map[hidden]{display:none}.bv-map svg.board{display:block;margin:auto;max-height:490px}
.bv-map svg.board g.bv-focus use{filter:brightness(1.3)}.bv-map svg.board g.bv-focus rect.fr{stroke:#fff!important;stroke-width:3.4!important;stroke-dasharray:none!important;filter:drop-shadow(0 0 3px var(--c,var(--acc)))}
.bv-wrap{max-height:440px;border:1px solid var(--line);border-radius:12px;overflow:auto}.bv-table{min-width:620px}.bv-table thead{position:sticky;top:0;z-index:1}.bv-table tbody tr.bv-current th,.bv-table tbody tr.bv-current td{background:color-mix(in srgb,var(--c,var(--acc)) 11%,var(--card))!important}.bv-pick{display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--line);border-radius:50%;background:var(--card);color:var(--fg);font-weight:800;cursor:pointer}.bv-current .bv-pick{border-color:var(--c,var(--acc));background:var(--c,var(--acc));color:#fff}.bv-action{display:inline-block;min-width:48px;margin-right:6px;font-weight:800;white-space:nowrap}.bv-coord{white-space:nowrap;color:var(--mut);font-size:.76rem}.bv-effect{font-weight:600}.bv-points{white-space:nowrap;font-variant-numeric:tabular-nums}.bv-points b{display:block;color:var(--fg)}
@media(min-width:1100px){.bv-work{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(380px,.65fr);align-items:start;gap:12px}.bv-maps{display:block;margin:0}.bv-wrap{max-height:min(72vh,720px)}.bv-map svg.board{max-height:min(68vh,680px)}.bv-table{min-width:0}.bv-table thead{display:none}.bv-table tbody tr{display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:2px 8px;padding:8px;border-bottom:1px solid var(--line)}.bv-table tbody tr:last-child{border-bottom:0}.bv-table tbody th,.bv-table tbody td{border:0;padding:0;background:none!important}.bv-table tbody th{grid-row:1/3}.bv-effect{grid-column:2/4;color:var(--mut);font-size:.78rem;font-weight:500}.bv-points{grid-column:3;grid-row:1;text-align:right;font-size:.75rem}.bv-points b{display:inline;margin-left:5px}.bv-action{min-width:auto}.bv-coord{font-size:.72rem}}
@media(max-width:900px){.bv-exchange{margin-left:-6px;margin-right:-6px;padding:11px 9px}.bv-head{align-items:flex-start}.bv-nav{bottom:auto;grid-template-columns:52px minmax(0,1fr) 52px}.bv-nav button{min-width:0;padding:4px;font-size:0}.bv-nav button:first-child::after{content:'← 前'}.bv-nav button:last-child::after{content:'次 →'}.bv-nav button::after{font-size:.78rem}.bv-now{padding:1px 3px}.bv-now-main{gap:2px 5px}.bv-now-place{font-size:.76rem}.bv-now-sub{gap:1px 5px}.bv-maps{display:block}.bv-map{padding:5px}.bv-map svg.board{max-height:none}.bv-wrap{max-height:58vh}.bv-table{min-width:0}.bv-table thead{display:none}.bv-table tbody tr{display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:2px 8px;padding:8px;border-bottom:1px solid var(--line)}.bv-table tbody tr:last-child{border-bottom:0}.bv-table tbody th,.bv-table tbody td{border:0;padding:0;background:none!important}.bv-table tbody th{grid-row:1/3}.bv-effect{grid-column:2/4;color:var(--mut);font-size:.78rem;font-weight:500}.bv-points{grid-column:3;grid-row:1;text-align:right;font-size:.75rem}.bv-points b{display:inline;margin-left:5px}.bv-action{min-width:auto}.bv-coord{font-size:.72rem}}
@media(prefers-reduced-motion:reduce){.bv-exchange *{scroll-behavior:auto!important}}
</style>'''


JS = r'''<script>
(() => {
  function init(root) {
    if (root.dataset.bvInit) return;
    root.dataset.bvInit = '1';
    root.classList.add('bv-ready');
    const rows = [...root.querySelectorAll('[data-bv-step]')],
      maps = [...root.querySelectorAll('[data-bv-map]')],
      tabs = [...root.querySelectorAll('[data-bv-tab]')];
    const wrap = root.querySelector('.bv-wrap'),
      pos = root.querySelector('[data-bv-pos]'),
      action = root.querySelector('[data-bv-now-action]'),
      place = root.querySelector('[data-bv-now-place]'),
      effect = root.querySelector('[data-bv-now-effect]'),
      delta = root.querySelector('[data-bv-now-delta]'),
      balance = root.querySelector('[data-bv-now-balance]'),
      prev = root.querySelector('[data-bv-prev]'),
      next = root.querySelector('[data-bv-next]');
    let index = 0,
      board = rows[0]?.dataset.board || maps[0]?.dataset.board;
    function showBoard(value) {
      board = String(value);
      maps.forEach((m) => (m.hidden = m.dataset.board !== board));
      tabs.forEach((t) => {
        const on = t.dataset.bvTab === board;
        t.setAttribute('aria-selected', String(on));
        t.tabIndex = on ? 0 : -1;
      });
    }
    function markNode(row) {
      root.querySelectorAll('svg.board g.bv-focus').forEach((n) => n.classList.remove('bv-focus'));
      const map = maps.find((m) => m.dataset.board === row?.dataset.board);
      const node =
        map &&
        [...map.querySelectorAll('g[data-row][data-col]')].find(
          (n) => n.dataset.row === row.dataset.row && n.dataset.col === row.dataset.col
        );
      // 盤をタップした直後はその説明を保ち、別の手へ移ったら古い選択を消す。
      for (const cell of root.querySelectorAll('svg.board g.inspected')) {
        if (cell === node) continue;
        cell.classList.remove('inspected');
        const output = cell.closest('[data-bv-map]').querySelector('output');
        if (output) output.textContent = '';
      }
      if (node) node.classList.add('bv-focus');
    }
    function revealRow(row) {
      if (!wrap || !row) return;
      const head = wrap.querySelector('thead'),
        inset = head?.offsetHeight || 0,
        top = row.offsetTop,
        bottom = top + row.offsetHeight,
        viewTop = wrap.scrollTop + inset,
        viewBottom = wrap.scrollTop + wrap.clientHeight;
      if (top < viewTop) wrap.scrollTop = Math.max(0, top - inset);
      else if (bottom > viewBottom) wrap.scrollTop = bottom - wrap.clientHeight;
    }
    function select(value, reveal = true) {
      index = Math.max(0, Math.min(rows.length - 1, Number(value) || 0));
      const row = rows[index];
      rows.forEach((r, i) => {
        r.classList.toggle('bv-current', i === index);
        const pick = r.querySelector('[data-bv-pick]');
        if (pick) pick.setAttribute('aria-current', i === index ? 'step' : 'false');
      });
      if (row) {
        showBoard(row.dataset.board);
        if (action) {
          action.textContent = row.querySelector('.bv-action')?.textContent || '';
          action.className =
            'bv-now-action ' +
            (row.querySelector('.bv-action')?.classList.contains('out') ? 'out' : 'open');
        }
        if (place) place.textContent = row.querySelector('.bv-place')?.textContent || '';
        if (effect) effect.textContent = row.querySelector('.bv-effect')?.textContent || '';
        if (delta) delta.textContent = row.querySelector('.bv-delta')?.textContent || '';
        if (balance) balance.textContent = row.querySelector('.bv-balance')?.textContent || '';
        if (reveal) revealRow(row);
      }
      markNode(row);
      if (pos) pos.textContent = String(index + 1);
      if (prev) prev.disabled = index === 0;
      if (next) next.disabled = index === rows.length - 1;
    }
    root.addEventListener('click', (event) => {
      const pick = event.target.closest('[data-bv-pick]');
      if (pick && root.contains(pick)) {
        select(pick.dataset.bvPick);
        return;
      }
      const tab = event.target.closest('[data-bv-tab]');
      if (tab && root.contains(tab)) {
        showBoard(tab.dataset.bvTab);
        return;
      }
      const node = event.target.closest('[data-bv-map] g[data-row][data-col]');
      if (node && root.contains(node)) {
        const map = node.closest('[data-bv-map]');
        const matches = rows.filter(
          (r) =>
            r.dataset.board === map.dataset.board &&
            r.dataset.row === node.dataset.row &&
            r.dataset.col === node.dataset.col
        );
        if (!matches.length) return;
        const current = matches.findIndex((r) => Number(r.dataset.bvStep) === index);
        const row = matches[(current + 1) % matches.length];
        select(row.dataset.bvStep);
      }
    });
    root.addEventListener('keydown', (event) => {
      const pick = event.target.closest('[data-bv-pick]');
      if (!pick) return;
      let n;
      if (event.key === 'ArrowDown') n = Number(pick.dataset.bvPick) + 1;
      else if (event.key === 'ArrowUp') n = Number(pick.dataset.bvPick) - 1;
      else if (event.key === 'Home') n = 0;
      else if (event.key === 'End') n = rows.length - 1;
      else return;
      event.preventDefault();
      select(n);
      const active = rows[index].querySelector('[data-bv-pick]');
      if (!active) return;
      active.focus({preventScroll: true});
      const box = active.getBoundingClientRect();
      const edge = root.querySelector('.bv-nav').getBoundingClientRect().bottom + 8;
      if (box.top < edge) window.scrollBy(0, box.top - edge);
      else if (box.bottom > innerHeight - 8) window.scrollBy(0, box.bottom - innerHeight + 8);
    });
    if (prev) prev.addEventListener('click', () => select(index - 1));
    if (next) next.addEventListener('click', () => select(index + 1));
    tabs.forEach((tab, i) =>
      tab.addEventListener('keydown', (event) => {
        if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
        event.preventDefault();
        const n = (i + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
        tabs[n].focus({preventScroll: true});
        showBoard(tabs[n].dataset.bvTab);
      })
    );
    if (rows.length) select(0, false);
    else if (board) showBoard(board);
  }
  function all() {
    document.querySelectorAll('.bv-exchange').forEach(init);
  }
  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', all, {once: true});
  else all();
})();
</script>'''


def _safe_id(value):
    """内部キーをHTML idに使える短いASCIIへ寄せる。"""
    return re.sub(r'[^a-zA-Z0-9_-]+', '-', str(value)).strip('-') or 'char'


def _node_effect(node):
    try:
        return eff(node).replace(';', '・') or '効果なし'
    except (KeyError, TypeError):
        return '効果不明'


def _steps(st, raw_steps):
    """表示に必要な効果を付け、座標と数値を一定の型へそろえる。"""
    boards_data = st.get('B') or {}
    out = []
    for board, pos, delta, balance in raw_steps:
        board = int(board)
        row, col = map(int, pos)
        node = boards_data.get(board, {}).get((row, col), {})
        out.append((board, (row, col), int(delta), int(balance), _node_effect(node)))
    return out


def _point_text(delta, balance, future):
    if future:
        return f'費用 {abs(delta)}点', f'必要{balance}点'
    sign = f'+{delta}' if delta > 0 else str(delta).replace('-', '−', 1)
    return f'{sign}結晶', f'残り {balance}'


def _render(k, st, svg_board, *, root_id, steps, boards, base, heading, intro,
            stats, note, attrs='', tabs=True, future=False, map_title='現在盤とおすすめとの差分',
            points_heading='結晶／残り'):
    """通常盤と特別盤で共通の、盤図・現在手・静的一覧を組み立てる。"""
    added = [(i, board, pos) for i, (board, pos, delta, _balance, _effect)
             in enumerate(steps, 1) if delta < 0]
    removed = [(board, pos) for board, pos, delta, _balance, _effect in steps if delta > 0]
    operations = {}
    for i, (board, pos, delta, _balance, _effect) in enumerate(steps, 1):
        operations.setdefault((board, pos), []).append((i, delta))
    restored = set()
    for key, values in operations.items():
        removed_at = next((i for i, delta in values if delta > 0), None)
        if removed_at is not None and any(i > removed_at and delta < 0 for i, delta in values):
            restored.add(key)
    if restored:
        note += ' 上下2番号のマスは、赤の手順で一時解除して結晶を確保し、青の手順で必ず戻します。同じマスをタップすると、両方の手順を切り替えられます。'
    maps, tab_buttons = [], []
    for board in boards:
        name = BN.get(board, f'盤{board}')
        map_id = f'{root_id}-map-{board}'
        title = f'{name} {map_title}'
        svg = svg_board(k, board, base.get(board, set()), added, removed, title)
        if tabs:
            tab_buttons.append(f'<button type="button" role="tab" aria-controls="{map_id}" aria-selected="false" data-bv-tab="{board}">{escape(name)}</button>')
        legend = '青番号＝追加順' if future else '青番号＝開ける／赤番号＝外す'
        if restored:
            legend += '／上下2番号＝一時解除→戻す'
        maps.append(f'<figure class="bv-map" id="{map_id}" role="tabpanel" data-bv-map data-board="{board}"><figcaption>{escape(name)}<small>{legend}</small></figcaption>{svg}</figure>')

    rows = []
    for i, (board, (row, col), delta, balance, effect) in enumerate(steps, 1):
        action = '外す' if delta > 0 else ('追加' if future else '開ける')
        action_class = 'out' if delta > 0 else 'open'
        delta_text, balance_text = _point_text(delta, balance, future)
        rows.append(
            f'<tr data-bv-step="{i - 1}" data-board="{board}" data-row="{row}" data-col="{col}">'
            f'<th scope="row"><button type="button" class="bv-pick" data-bv-pick="{i - 1}" aria-label="{i}手目を盤面で表示">{i}</button></th>'
            f'<td class="bv-where"><span class="bv-action {action_class}">{action}</span><span class="bv-place">{escape(BN.get(board, f"盤{board}"))} '
            f'<span class="bv-coord">{row}行{col}列</span></span></td>'
            f'<td class="bv-effect">{escape(effect)}</td><td class="bv-points"><span class="bv-delta">{delta_text}</span><b class="bv-balance">{balance_text}</b></td></tr>'
        )

    first_board, (first_row, first_col), first_delta, first_balance, first_effect = steps[0]
    first_action = '外す' if first_delta > 0 else ('追加' if future else '開ける')
    first_action_class = 'out' if first_delta > 0 else 'open'
    first_delta_text, first_balance_text = _point_text(first_delta, first_balance, future)
    first_place = f'{BN.get(first_board, f"盤{first_board}")} {first_row}行{first_col}列'
    tabs_html = (f'<div class="bv-tabs" role="tablist" aria-label="表示する盤">{"".join(tab_buttons)}</div>'
                 if tabs else '')

    return (
        f'<section class="bv-exchange" id="{root_id}" data-k="{escape(str(k), quote=True)}"{attrs}>'
        f'<div class="bv-head"><h4>{escape(heading)}</h4><span class="bv-count">全{len(steps)}手</span></div>'
        f'<p class="bv-intro">{escape(intro)}</p><div class="bv-stats">{stats}</div>'
        f'<p class="bv-note">{escape(note)}</p>'
        f'<div class="bv-nav" aria-label="表示する手順"><button type="button" data-bv-prev>← 前の手</button>'
        f'<div class="bv-now" aria-live="polite"><div class="bv-now-main"><span class="bv-now-pos"><b data-bv-pos>1</b> / {len(steps)}</span>'
        f'<strong class="bv-now-action {first_action_class}" data-bv-now-action>{first_action}</strong><span class="bv-now-place" data-bv-now-place>{escape(first_place)}</span></div>'
        f'<div class="bv-now-sub"><span class="bv-now-effect" data-bv-now-effect>{escape(first_effect)}</span><span class="bv-now-points"><span data-bv-now-delta>{first_delta_text}</span>・<span data-bv-now-balance>{first_balance_text}</span></span></div></div>'
        '<button type="button" data-bv-next>次の手 →</button></div>'
        f'{tabs_html}<div class="bv-work"><div class="bv-maps">{"".join(maps)}</div>'
        f'<div class="bv-wrap"><table class="bv-table"><thead><tr><th>手</th><th>場所と操作</th><th>効果</th><th>{escape(points_heading)}</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div></div></section>'
    )


def cp_exchange(k, st, svg_board, group, plan, *, special_only=False):
    """CP計算の費用をこのビューの残高増減へ変換し、実際の順番で地図に番号を振る。"""
    moves = plan['swaps']
    if not moves:
        return ''
    boards = sorted({board for board, _, _ in moves})
    raw_steps = []
    balance = 0
    for board, pos, cost in moves:
        balance -= cost
        raw_steps.append((board, pos, -cost, balance))
        if balance < 0:
            raise ValueError('CP案の途中で結晶が足りません')
    if balance:
        raise ValueError('CP案の交換で使用点が変わっています')

    def draw(*args):
        return svg_board(*args, step_order=moves)

    variant = 'special' if special_only else 'swap'
    stats = f'<span>使用 {plan["spent"]}点</span><span>推定 {round(plan["gain"]):+,} CP</span>'
    if special_only:
        transferred = sum(cost for _, _, cost in moves if cost > 0)
        stats += f'<span>振り替える結晶 {transferred}点</span>'
    return _render(
        k, st, draw, root_id=f'{_safe_id(k)}-cp-{variant}-{boards[0]}',
        steps=_steps(st, raw_steps), boards=boards, base=st['S0'],
        heading=f'{group}の付け替え', intro='公式の現在盤から、外す手と開ける手を番号順に進めます。',
        stats=stats,
        note='残り0から始めます。＋は外して戻る結晶、−は開ける費用です。',
        tabs=len(boards) > 1, map_title='戦闘力優先の交換順')


def exchange(k, st, svg_board):
    """現盤からおすすめ盤へ移す順番と、4盤の差分図を返す。"""
    plan = st.get('pnow') or {}
    raw_steps = plan.get('steps') or ()
    if not raw_steps:
        return ''
    steps = _steps(st, raw_steps)
    boards_data = st.get('B') or {}
    changed = {board for board, _pos, _delta, _balance, _effect in steps}
    boards = [board for board in (1, 2, 3, 4) if board in boards_data]
    boards.extend(sorted(changed - set(boards)))
    removed = [step for step in steps if step[2] > 0]
    exchange_points = plan.get('addcost')
    if exchange_points is None:
        exchange_points = sum(-delta for _board, _pos, delta, _balance, _effect in steps if delta < 0)
    stats = (f'<span class="bv-stat">交換する結晶<b>{escape(str(exchange_points))}点</b></span>'
             f'<span class="bv-stat">外すマス<b>{len(removed)}個</b></span>'
             f'<span class="bv-stat">費用目安<b>{len(removed) * 500:,}ギーナ</b></span>')
    return _render(
        k, st, svg_board, root_id='bv-' + _safe_id(k), steps=steps, boards=boards,
        base=st.get('S0') or {}, heading='おすすめ盤への付け替え手順',
        intro='上から順に、1マスずつ「外す／開ける」を繰り返します。開始時の残り結晶は0です。',
        stats=stats, note='閲覧用です。ゲーム操作や進捗保存はしません。')


def special(k, st, svg_board, board, plan, phase):
    """アリエル・アスフェル・マルクタン盤の現予算／将来手順を表示する。"""
    board = int(board)
    if board not in (5, 6, 7):
        raise ValueError(f'特別盤は5〜7です: {board}')
    if phase not in ('now', 'future'):
        raise ValueError(f'phaseはnowまたはfutureです: {phase}')

    boards_data = st.get('B') or {}
    if phase == 'now':
        raw_steps = plan.get('steps') or ()
        if not raw_steps:
            return ''
        if any(int(step_board) != board for step_board, _pos, _delta, _balance in raw_steps):
            raise ValueError('特別盤の手順に別の盤が含まれています')
        steps = _steps(st, raw_steps)
        base_set = set(plan.get('current') or ())
        removed = sum(delta > 0 for _b, _p, delta, _balance, _effect in steps)
        exchange_points = sum(-delta for _b, _p, delta, _balance, _effect in steps if delta < 0)
        stats = (f'<span class="bv-stat">交換する結晶<b>{exchange_points}点</b></span>'
                 f'<span class="bv-stat">外すマス<b>{removed}個</b></span>'
                 '<span class="bv-stat">解除費用<b>ゲーム内で確認</b></span>')
        heading = f'{BN[board]} 現予算の付け替え手順'
        intro = '現在の盤面から、残り結晶0で上から順に1マスずつ付け替えます。'
        map_title = '現在盤と現予算案との差分'
        future = False
    else:
        positions = plan.get('future') or ()
        if not positions:
            return ''
        raw_steps, needed = [], 0
        for pos in positions:
            row, col = map(int, pos)
            node = boards_data.get(board, {}).get((row, col), {})
            grade = node.get('grade')
            if grade not in COST or COST[grade] <= 0:
                raise ValueError(f'{BN[board]} {row}行{col}列の必要結晶を取得できません')
            cost = int(COST[grade])
            needed += cost
            raw_steps.append((board, (row, col), -cost, needed))
        steps = _steps(st, raw_steps)
        base_set = set(plan.get('now') or ())
        stats = (f'<span class="bv-stat">追加に必要<b>累計{needed}点</b></span>'
                 '<span class="bv-stat">外すマス<b>0個</b></span>')
        heading = f'{BN[board]} 将来の追加手順'
        intro = '現予算案の盤面から、必要な結晶を集めながら上から順に追加します。'
        map_title = '現予算案と将来案との差分'
        future = True

    return _render(
        k, st, svg_board, root_id=f'bv-{_safe_id(k)}-{board}-{phase}', steps=steps,
        boards=[board], base={board: base_set}, heading=heading, intro=intro, stats=stats,
        note='特別盤の解除費用はゲーム内で確認してください。閲覧用で、進捗は保存しません。',
        attrs=f' data-special-phase="{phase}" data-special-board="{board}"', tabs=False,
        future=future, map_title=map_title, points_heading='費用／累計' if future else '結晶／残り')
