# -*- coding: utf-8 -*-
# 調整タブの作り直し: 線でつながった盤面（クリックで開閉・自動で道をつなぐ）＋スティグマのスライダー＋火力計算
import importlib.util
import json
import os
import re
import sys
sys.path.insert(0, '.')
import gdata
import research_patch as RP
import stats as ST
from gen import STATE, chk, CHECKS

_spec = importlib.util.spec_from_file_location('guide_site', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site.py'))
if _spec is None or _spec.loader is None:
    raise ImportError('ガイドの site.py を読み込めません')
SITE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SITE)
ED = SITE.ED

FORMULA = json.load(open('formula.json', encoding='utf-8')) if os.path.exists('formula.json') else {}

_orig_build = ED.build_data

_SPECIAL_STATUS = {'ready', 'keep', 'empty', 'locked', 'hold'}


def _special_plan(raw, board, nodes, current):
    """特殊盤の座標計画をエディタ用indexへ変換する。不整合時は従来計算へ戻す。"""
    if not isinstance(raw, dict) or raw.get('status') not in _SPECIAL_STATUS:
        return None
    if type(raw.get('unlocked')) is not bool:
        return None
    if any(type(raw.get(key)) is not int or raw[key] < 0 for key in ('used', 'extra')):
        return None
    index = {(node[0], node[1]): i for i, node in enumerate(nodes)}

    def indexes(value, ordered=False):
        if not isinstance(value, (list, tuple, set, frozenset)):
            raise ValueError
        result = []
        for pos in value:
            if not isinstance(pos, (list, tuple)) or len(pos) != 2 or any(type(x) is not int for x in pos):
                raise ValueError
            pos = tuple(pos)
            if pos not in index or index[pos] in result:
                raise ValueError
            result.append(index[pos])
        return result if ordered else sorted(result)

    try:
        current_ix = indexes(raw.get('current'))
        now = indexes(raw.get('now'))
        future = indexes(raw.get('future'), ordered=True)
        if raw['status'] == 'hold':
            # 調査と異なる配置では座標別の人気順と固定手順を利用しない。
            return dict(now=sorted(current), future=[], popularity={}, extra=0, steps=0,
                        unlocked=raw['unlocked'], status='hold')
        raw_popularity = raw.get('popularity')
        if not isinstance(raw_popularity, dict):
            return None
        popularity = {}
        for pos, count in raw_popularity.items():
            if (not isinstance(pos, (list, tuple)) or len(pos) != 2 or
                    any(type(x) is not int for x in pos) or tuple(pos) not in index or
                    type(count) is not int or count < 0):
                return None
            popularity[index[tuple(pos)]] = count
        steps = raw.get('steps')
        if not isinstance(steps, (list, tuple)):
            return None
        for step in steps:
            if (not isinstance(step, (list, tuple)) or len(step) != 4 or step[0] != board or
                    not isinstance(step[1], (list, tuple)) or len(step[1]) != 2 or
                    any(type(x) is not int for x in step[1]) or tuple(step[1]) not in index or
                    type(step[2]) is not int or type(step[3]) is not int):
                return None
    except (TypeError, ValueError):
        return None

    if current_ix != sorted(current) or any(i in now for i in future):
        return None
    expected_popularity = {i for i, node in enumerate(nodes) if node[4] != 2}
    if set(popularity) != expected_popularity:
        return None

    def cost(indexes_):
        return sum(0 if nodes[i][4] == 2 else nodes[i][3] for i in indexes_)

    if cost(current_ix) != raw['used'] or cost(now) != raw['used'] or cost(future) != raw['extra']:
        return None

    def neighbors(i, opened):
        return any(abs(nodes[i][0] - nodes[j][0]) + abs(nodes[i][1] - nodes[j][1]) == 1 for j in opened)

    starts = {i for i, node in enumerate(nodes) if node[4] == 2}

    def connected(opened):
        opened = set(opened)
        if not opened:
            return raw['used'] == 0
        start = next(iter(starts & opened), None)
        if start is None:
            return False
        seen = {start}
        pending = [start]
        while pending:
            i = pending.pop()
            for j in opened - seen:
                if abs(nodes[i][0] - nodes[j][0]) + abs(nodes[i][1] - nodes[j][1]) == 1:
                    seen.add(j)
                    pending.append(j)
        return seen == opened
    if not connected(current_ix) or not connected(now):
        return None
    opened = set(now)
    for i in future:
        if opened and not neighbors(i, opened):
            return None
        opened.add(i)
    if not connected(opened):
        return None
    result = dict(now=now, future=future, popularity=popularity, extra=raw['extra'], steps=len(steps),
                  unlocked=raw['unlocked'], status=raw['status'])
    stops = raw.get('stops')
    if isinstance(stops, (list, tuple)) and stops:
        first = stops[0]
        if (isinstance(first, (list, tuple)) and len(first) == 3 and
                type(first[1]) is int and first[1] >= 0 and
                isinstance(first[2], (list, tuple)) and tuple(first[2]) in index):
            result['goal'] = [first[1], index[tuple(first[2])]]
    sample = raw.get('sample')
    if (isinstance(sample, dict) and isinstance(sample.get('asia'), dict) and
            type(sample['asia'].get('high')) is int and sample['asia']['high'] >= 0):
        result['high'] = sample['asia']['high']
    return result


def build_data():
    D = _orig_build()
    # マスごとに: アイコン（スキルLvマス）と、火力計算に効くステータス（キー・値）を足す
    for cls, bs in D['boards'].items():
        for b, nodes in bs.items():
            for n in nodes:
                ic = ''; key = ''; val = 0
                if n[4] == 1 and n[5]:
                    m = re.match(r'^(.+) \+(\d+)$', n[5])
                    if m and '%' not in n[5]: ic = SITE.ICON.get((cls, m.group(1)), '')
                st = {}
                if not ic and n[5]:
                    for part in re.split(r'[;；/／、,]\s*', n[5]):
                        key, val = ST.parse_desc(part)
                        if key: st[key] = st.get(key, 0) + val
                n += [ic, st or 0]
    for k, C in D['chars'].items():
        S, src, board = ST.collect(k)
        C['base'] = {a: round(v, 2) for a, v in S.items()}          # 盤面以外（装備・称号・基本/神ステータス）
        C['boardCur'] = {a: round(v, 2) for a, v in board.items()}  # 公式の現在の盤面ぶん（検算用）
        C['budget']['stig'] = max(STATE[k]['C']['declared']['stig'], STATE[k]['st0'])
        C['skBase'] = RP._opt(k)[2].skbase
        char = STATE[k]['C']
        C['skRaw'] = {s['name']: s['base0'] for s in STATE[k]['skills']}
        C['openBoards'] = char.get('open_boards', list(range(1, 8)))
        C['stigSlots'] = char['stig_slots']
        C['special'] = {}
        raw_special = STATE[k].get('special')
        if isinstance(raw_special, dict):
            for b in (5, 6, 7):
                plan = _special_plan(raw_special.get(b), b, D['boards'][C['cls']][b], C['plans']['cur'][b])
                if plan is not None:
                    C['special'][b] = plan
        model = RP._opt(k)[2]
        C['boardAvoid'] = {
            b: [i for i, n in enumerate(nodes) if (int(b), (n[0], n[1])) in model.avoid]
            for b, nodes in D['boards'][C['cls']].items()
        }
        if char['study_status'] in ('ready', 'done'):
            indexes = {b: {(n[0], n[1]): i for i, n in enumerate(nodes)}
                       for b, nodes in D['boards'][C['cls']].items() if b <= 4}
            C['study'] = {
                'steps': len((STATE[k]['pnow'] or {}).get('steps', [])),
                'future': [[b, indexes[b][pos]] for _, b, pos in STATE[k]['fut']['added']],
                'extra': STATE[k]['fut']['addcost'],
            }
        C['critRes0'] = model.crit_res
        if C['cls'] == 'FIGHTER':
            C['enemy'] = model.enemy
        C['nowGain'] = round(RP._opt(k)[0]['gain'], 4) if RP._opt(k)[0] else 0
        for s in C['stigs']: s['ic'] = SITE.ICON.get((C['cls'], s['n']), '')
        # 検算: データの盤面集計と、マス単位の集計が一致すること
        cur = {}
        for b, idxs in C['plans']['cur'].items():
            for i in idxs:
                n = D['boards'][C['cls']][b][i]
                for a, v in (n[7] or {}).items(): cur[a] = round(cur.get(a, 0) + v, 2)
        chk(cur == C['boardCur'], f'{k} 盤面ステータスの集計一致（{len(cur)}種）')
    D['fx'] = {cls: {k_: v for k_, v in X.items() if k_ != 'unmapped'} for cls, X in RP.FX.items()}
    for k, C in D['chars'].items():
        # 序盤でまだ点を振っていない場合も、余りの入力後に取得済みの技を選べるようにする。
        steps = RP.RB.steps_for(C['cls'], RP.ACQUIRED[k])
        C['refSteps'] = steps
        Cb = STATE[k]['C']; C['equipCur'] = list(Cb['stig_equip_now']); C['equipM'] = dict(boss=Cb['equip']['boss'], pve=Cb['equip']['mob'], pvp=Cb['equip']['pvp'])
    D['skillCost'] = [0] + [gdata.SKILL_COST[i] for i in range(1, 11)]
    D['sdesc'] = {}
    for cls in D['fx']:
        D['sdesc'][cls] = {}
        for n in {x['n'] for C in D['chars'].values() if C['cls'] == cls for x in C['stigs']}:
            rows = SITE.stig_desc_rows(cls, n)
            if not rows: continue
            toks = [re.findall(r'\d+(?:\.\d+)?', r) for r in rows]
            if all(len(t) == len(toks[0]) for t in toks):
                v = {str(j): [float(t[j]) if '.' in t[j] else int(t[j]) for t in toks] for j in range(len(toks[0])) if any(t[j] != toks[0][j] for t in toks)}
                D['sdesc'][cls][n] = dict(t=rows[0], v=v)
            else: D['sdesc'][cls][n] = dict(t=rows[min(9, len(rows) - 1)], v={})
    D['formula'] = FORMULA
    return D
ED.build_data = build_data

CSS = r'''
/* ===== 調整タブ（作り直し） ===== */
.pl{display:grid;gap:16px;min-width:0;color:var(--fg)}
.pl .card{min-width:0;background:color-mix(in srgb,var(--card) 96%,#fff 4%);border:1px solid var(--line);border-radius:16px;overflow:clip;box-shadow:0 16px 36px rgba(0,0,0,.15)}
.pl .card>h4{margin:0;padding:13px 16px;background:var(--hd);border-bottom:1px solid var(--line);font-size:1rem;color:var(--fg);display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;line-height:1.45}
.pl .card>div.bd{min-width:0;padding:16px}
.pl button{min-height:40px;font:inherit;font-size:.84rem;font-weight:800;line-height:1.2;cursor:pointer;border:1px solid var(--line);background:var(--op);color:var(--fg);border-radius:10px;padding:8px 12px;transition:background .16s ease,border-color .16s ease,color .16s ease}
.pl button:hover:not(:disabled){background:#30384d;border-color:#59647e}.pl button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}.pl button:disabled{opacity:.38;cursor:not-allowed}
.pl .sp{margin-left:auto}.pl .mut{color:var(--mut)}.pl .saved{font-size:.75rem;color:var(--mut);font-weight:600}
/* 火力 */
.pl .dps{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:10px}
.pl .dps .kp{min-width:0;background:var(--hd);border:1px solid var(--line);border-radius:12px;padding:11px 13px}.pl .dps .kp small{display:block;color:var(--mut);font-size:.74rem;line-height:1.45}
.pl .dps .kp b{font-size:1.3rem;color:var(--fg);font-variant-numeric:tabular-nums}.pl .dps .kp.main{border-color:color-mix(in srgb,var(--acc) 52%,var(--line))}.pl .dps .kp.main b{font-size:1.7rem;color:#d8d3ff}.pl .up{color:var(--add)!important}.pl .dn{color:var(--rm)!important}
.pl .seg2{display:inline-flex;flex-wrap:wrap;border:1px solid var(--line);border-radius:10px;overflow:hidden}.pl .seg2 button{min-height:36px;border:0;border-radius:0;background:var(--hd);padding:7px 10px}.pl .seg2 button.on{background:#302d4b;color:#dedaff;box-shadow:inset 0 0 0 1px #696293}
.pl .inp{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:9px 12px;margin-top:12px}
.pl .inp label{display:flex;min-width:0;flex-direction:column;font-size:.76rem;color:var(--mut);gap:5px}
.pl .inp input{box-sizing:border-box;width:100%;min-width:0;font:inherit;font-size:.92rem;background:var(--bg);border:1px solid var(--line);border-radius:9px;color:var(--fg);padding:8px 10px}
.pl .inp input:focus{border-color:var(--acc);outline:1px solid var(--acc)}.pl .inp label.est input{border-color:#9a6a37}.pl details>summary{cursor:pointer;font-weight:800;margin-top:12px;color:var(--fg)}
.pl .skt{min-width:0}.skt .compact{display:none}.pl .sbar{display:inline-block;width:90px;height:8px;border-radius:99px;background:var(--op);margin-right:8px;vertical-align:middle;overflow:hidden}.pl .sbar i{display:block;height:100%;background:var(--amb)}.pl .brk{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:6px 16px;font-size:.84rem;margin-top:10px}.pl .brk span b{color:var(--fg)}
/* 盤面 */
.pl .btab{display:flex;gap:7px;overflow-x:auto;overscroll-behavior-inline:contain;padding:2px 0 7px;scrollbar-width:thin}
.pl .btab button{flex:0 0 auto;text-align:left;background:var(--hd);padding:8px 13px;line-height:1.25}.pl .btab button small{display:block;font-weight:700;color:var(--mut);font-size:.71rem}
.pl .btab button.on{background:#302d4b;border-color:#696293;color:#dedaff;box-shadow:inset 0 -2px 0 var(--acc)}.pl .btab .gsep{flex:0 0 1px;background:var(--line);margin:0 2px}
.pl .adv{background:var(--hd);border:1px solid #785b36;border-radius:12px;padding:11px 13px;margin:10px 0}.pl .adv h5{margin:0 0 5px;font-size:.92rem;color:var(--fg)}.pl .adv h5 span{font-weight:700;margin-left:6px}.pl .advl{margin:5px 0;padding-left:1.4em;font-size:.85rem;display:grid;gap:4px}.pl .advl b{color:var(--fg)}.pl .adv .note{margin:5px 0}.pl .adv button{margin-top:5px}.pl .numb input[data-rest]{width:56px}
.pl .slb{background:var(--hd);border:1px solid var(--line);border-radius:12px;padding:10px 13px;margin:10px 0}.pl .slr{display:flex;align-items:center;gap:9px;margin:6px 0;flex-wrap:wrap}.pl .slr>b{min-width:125px;font-size:.85rem;color:var(--fg)}.pl .slr input[type=range]{flex:1 1 170px;min-width:120px;accent-color:var(--acc)}.pl .slr button{width:40px;height:40px;padding:0;font-size:1.1rem}.pl .slv{min-width:90px;text-align:right;font-size:.86rem}.pl .slv b{color:var(--amb);font-size:1rem}.pl .slb .note{margin:5px 0 0}
.pl .bud{display:flex;flex-wrap:wrap;gap:9px 14px;align-items:center;margin:12px 0;font-size:.86rem}.pl .bud .bar{flex:1 1 180px;height:8px;border-radius:99px;background:var(--op);overflow:hidden;min-width:120px}.pl .bud .bar i{display:block;height:100%;background:var(--amb)}.pl .bud .bar.over i{background:var(--rm)}
.pl .numb{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--hd)}.pl .numb button{border:0;border-radius:0;width:40px;height:40px;padding:0;font-size:1.1rem;background:var(--hd)}.pl .numb input{width:64px;text-align:center;border:0;background:transparent;color:var(--fg);font:inherit;font-weight:800}
.pl .bgrid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(260px,1fr);gap:14px;align-items:start;min-width:0}.pl .bgrid>div{min-width:0}
.pl .gb{position:relative;width:100%;background:radial-gradient(circle at 50% 50%,#19223a 0,var(--bg) 72%);border:1px solid var(--line);border-radius:14px;overflow:hidden;touch-action:manipulation}
.pl .gb svg.ln{position:absolute;inset:0;width:100%;height:100%}.pl .gb svg.ln line{stroke:#35405a;stroke-width:.9}.pl .gb svg.ln line.on{stroke:#f5c56b;stroke-width:2.4;stroke-linecap:round}.pl .gb svg.ln line.add{stroke:#60a5fa;stroke-width:2.4;stroke-linecap:round}
.pl .nd{position:absolute;transform:translate(-50%,-50%);min-height:0;padding:0!important;border:0!important;background:none!important;border-radius:6px;line-height:0;width:var(--s);height:var(--s);--s:5.2%;box-shadow:none}
.pl .nd svg{width:100%;height:100%;display:block;border-radius:5px}.pl .nd.cl svg,.pl .nd.cl .ico{filter:brightness(.62) saturate(.7)}.pl .nd:hover svg,.pl .nd:hover .ico{filter:brightness(1.25)}
.pl .nd.sk{--s:7.4%;opacity:1}.pl .nd .ico.img{width:100%;height:100%;border-radius:6px;box-shadow:0 0 0 2px #475569;display:block}.pl .nd.sk.gR .ico.img{box-shadow:0 0 0 2px #22c55e}.pl .nd.sk.gL .ico.img{box-shadow:0 0 0 2px #3b82f6}
.pl .nd.op svg,.pl .nd.op .ico.img{box-shadow:0 0 0 2px var(--amb),0 0 8px rgba(244,194,124,.46)}.pl .nd.ad svg,.pl .nd.ad .ico.img{box-shadow:0 0 0 2.5px #60a5fa,0 0 10px rgba(96,165,250,.7)}.pl .nd.rm svg,.pl .nd.rm .ico.img{box-shadow:0 0 0 2px var(--rm);filter:brightness(.5)}.pl .nd.st{--s:8.5%;pointer-events:none}.pl .nd.hl svg,.pl .nd.hl .ico.img{outline:2px solid #fff;outline-offset:2px}.pl .nd.path svg,.pl .nd.path .ico.img{box-shadow:0 0 0 2px #93c5fd}
.pl .tip{min-height:72px;background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:10px 13px;font-size:.86rem}.pl .tip b{color:var(--fg)}.pl .tip .g{font-weight:800}.pl .tip .gN{color:#f1f5f9}.pl .tip .gR{color:#34d399}.pl .tip .gL{color:#60a5fa}.pl .tip .gU{color:#fb923c}
.pl .msg{font-size:.82rem;margin:7px 0;min-height:1.2em}.pl .msg.err{color:var(--rm)}.pl .msg.ok{color:var(--add)}
.pl .sug{list-style:none;margin:7px 0 0;padding:0;display:grid;gap:5px}.pl .sug li{display:flex;min-width:0;gap:8px;align-items:center;background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:.81rem;cursor:pointer}.pl .sug li:hover{border-color:var(--amb)}.pl .sug li b{color:var(--add);white-space:nowrap}.pl .sug li span{flex:1;min-width:0}.pl .sug li small{color:var(--mut);white-space:nowrap}
.pl .chips{display:flex;flex-wrap:wrap;gap:7px;margin-top:7px}.pl .chp{display:inline-flex;max-width:100%;align-items:center;gap:6px;background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:3px 10px 3px 3px;font-size:.79rem}.pl .chp .ico.img{width:24px;height:24px;border-radius:50%;flex:none}.pl .chp.chg{border-color:#60a5fa}.pl .chp b{color:var(--fg)}
.pl .diff{list-style:none;margin:7px 0 0;padding:0;font-size:.81rem;display:grid;gap:4px;max-height:240px;overflow:auto}.pl .diff li{padding:5px 9px;border-radius:8px;background:var(--bg);border:1px solid var(--line)}.pl .lgd{display:flex;flex-wrap:wrap;gap:6px 15px;font-size:.77rem;color:var(--mut);margin-top:9px}
/* スティグマ */
.pl .sgs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:11px;min-width:0}.pl .sg{min-width:0;border:1px solid var(--line);border-radius:13px;background:var(--hd);padding:12px}.pl .sg.chg{border-color:#8c693d}.pl .sg.off .sgh,.pl .sg.off .sgd,.pl .sg.off .sgsp{opacity:.6}
.pl .sg .row{display:flex;align-items:center;gap:8px;margin-top:11px}.pl .sg input[type=range]{flex:1;accent-color:var(--acc);min-width:0}.pl .sg .row button{width:40px;height:40px;padding:0;font-size:1.1rem}.pl .sg .ticks{display:flex;justify-content:space-between;font-size:.68rem;color:var(--mut);margin:0 46px}.pl .sg .nx{font-size:.75rem;color:var(--mut);margin-top:5px}
@media(max-width:820px){.pl .bgrid{grid-template-columns:1fr}.pl .card>h4 .seg2{order:3;flex:1 1 100%}}
@media(max-width:640px){.pl{gap:12px}.pl .card{border-radius:14px}.pl .card>h4{padding:11px 12px}.pl .card>div.bd{padding:12px}.pl .sp{margin-left:0}.pl .seg2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%}.pl .seg2 button{white-space:normal}.pl .slr>b{flex:1 1 100%;min-width:0}.pl .slr input[type=range]{flex:1 1 0;min-width:0}.pl .slv{flex:1 1 100%;text-align:left;min-width:0}.pl .sug li{align-items:flex-start;flex-wrap:wrap}.pl .sug li span{flex-basis:calc(100% - 70px)}.pl .sug li small{white-space:normal}.pl .sg .ticks{margin:0 43px}.pl .inp input{font-size:16px}}
@media(max-width:640px){
  .pl .skt{table-layout:fixed;font-size:.8rem}
  .pl .skt :is(td,th){padding:8px 5px;white-space:normal;vertical-align:middle}
  .pl .skt th{font-size:.77rem}.pl .skt th:first-child{width:37%}.pl .skt th:nth-child(2){width:14%}
  .pl .skt th:nth-child(3){width:27%}.pl .skt th:nth-child(2){text-align:center}
  .pl .skt tr>:nth-child(n+3){text-align:right}
  .pl .skt .long{display:none}.pl .skt .compact{display:inline}
  .pl .skt .sbar{display:block;width:100%;height:5px;margin:0 0 4px}
  .pl .skt .mut{display:block}
}
@media(max-width:360px){.pl .card>div.bd{padding:10px}.pl .seg2{grid-template-columns:1fr}.pl .numb input{width:54px}.pl .sg{padding:10px}.pl .sg .row{gap:5px}.pl .sg .ticks{margin:0 41px}}
'''

JS = r'''
(function(){
const D=JSON.parse(document.getElementById('aion-data').textContent);
const NUM='①②③④⑤',TH=[5,10,15,20],F=D.formula||{};
const GROUPS=[['normal','通常',[1,2,3,4]],['ariel','アリエル',[5]],['asfel','アスフェル',[6]],['marchutan','マルクタン',[7]]];
const GN={N:'白',R:'緑',L:'青',U:'橙'};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function store(key,val){try{if(val===undefined){const v=localStorage.getItem(key);return v?JSON.parse(v):null}localStorage.setItem(key,JSON.stringify(val));return true}catch(e){return false}}
function del(key){try{localStorage.removeItem(key)}catch(e){}}
const KEYS=[['wMin','武器攻撃力（最小）'],['wMax','武器攻撃力（最大）'],['baseAtk','武器以外の攻撃力（装備の主効果）'],['addAtk','追加攻撃力（盤面以外）'],['atkPct','攻撃力増加 %'],['wAmp','武器ダメージ増幅 %'],['seal','封魂石ダメージ増幅 %'],
 ['amp','ダメージ増幅 %（盤面以外）'],['pveAmp','PvEダメージ増幅 %'],['bossAmp','ボス ダメージ増幅 %'],['pvpAmp','PvPダメージ増幅 %'],['pveAtk','PvE攻撃力'],['bossAtk','ボス攻撃力'],['pvpAtk','PvP攻撃力'],
 ['crit','クリティカル（盤面以外）'],['critPct','クリティカル増加 %'],['critAmp','クリティカル ダメージ増幅 %'],['hard','強打 %'],['perfect','完璧 %'],['multi','多段ヒット的中 %'],['speed','戦闘速度 %'],['cdr','再使用時間減少 %'],
 ['critAtk','クリティカル攻撃力'],['defense','防御力（装備の合計。戦場の旗の計算用）'],['sealAdd','封魂石追加ダメージ'],['pierce','貫通']];
const EKEYS=[['def','相手の防御力'],['res','相手のダメージ耐性 %'],['critRes','相手のクリティカル抵抗']];
document.querySelectorAll('.ed').forEach(root=>{
  const k=root.dataset.k,C=D.chars[k],BD=D.boards[C.cls],stigMax=C.stigSlots*D.stigCost[20];
  const KEY=g=>'aion2guide:v1:'+k+':'+g;
  const grpOf=b=>b<=4?'normal':b===5?'ariel':b===6?'asfel':'marchutan',gBoards=g=>GROUPS.find(x=>x[0]===g)[2];
  const stigSig=()=>JSON.stringify([C.stigSlots,C.stigs.map(x=>[x.n,x.a?1:0,C.stig_cur[x.n]||0])]);
  const stigTrial=()=>S.stigBudget!==C.budget.stig||C.stigs.some(x=>x.a&&(S.stig[x.n]||0)!==(C.stig_cur[x.n]||0));
  const hashBoard=()=>({ariel:5,asfel:6,marchutan:7})[(window.location.hash.match(new RegExp('^#'+k+'-(ariel|asfel|marchutan)$'))||[])[1]];
  const savedView=store(KEY('view')),savedBoard=Number.isInteger(savedView?.b)&&BD[savedView.b]?savedView.b:1;
  const S={b:hashBoard()||savedBoard,hover:null,msg:'',mcls:'',undo:{},mode:'boss',hl:null};
  // ---------- 保存（スティグマ／通常／アリエル／アスフェル／マルクタン／計算の前提 を別々に） ----------
  function loadGroup(g){
    // 「初期化」「公式の現在に戻す」でも直前の用途・配分の候補を使い回さない。
    if(g==='calc'||g==='stig')S.seq={};
    const sv=store(KEY(g));
    if(g==='stig'){
      const compatible=sv?.v===2&&sv.base===stigSig();
      const budget=compatible&&Number.isSafeInteger(sv?.budget)&&sv.budget>=0?sv.budget:C.budget[g];
      S.stig={...C.stig_cur};
      if(compatible)for(const x of C.stigs){const level=sv?.lv?.[x.n];if(x.a&&Number.isInteger(level)&&level>=0&&level<=20)S.stig[x.n]=level}
      S.stigBudget=budget;S.stigSaved=compatible;S.stigStale=!!sv&&!compatible;return
    }
    const budget=Number.isSafeInteger(sv?.budget)&&sv.budget>=0?sv.budget:C.budget[g];
    if(g==='calc'){
      S.inp=defaults();
      for(const [name] of KEYS)if(Number.isFinite(sv?.inp?.[name]))S.inp[name]=sv.inp[name];
      for(const m of Object.keys(S.inp.enemy))for(const [name] of EKEYS){
        const value=sv?.inp?.enemy?.[m]?.[name];if(Number.isFinite(value))S.inp.enemy[m][name]=value
      }
      S.mode=['hyb','boss','pve','pvp'].includes(sv?.mode)?sv.mode:'hyb';
      S.legacyCalc=!!sv&&!sv.unitsFixed;S.b0=null;S.calcSaved=!!sv;return
    }
    S.open=S.open||{};gBoards(g).forEach(b=>{
      const data=sv?.open?.[b];
      S.open[b]=new Set(Array.isArray(data)&&data.every(i=>Number.isInteger(i)&&BD[b][i])?data:C.plans.cur[b])
    });
    S.budget=S.budget||{};S.budget[g]=budget;S.saved=S.saved||{};S.saved[g]=!!sv;
  }
  function save(g){
    let ok;
    if(g==='stig'){
      const lv={};for(const x of C.stigs)if(x.a)lv[x.n]=S.stig[x.n]||0;
      ok=store(KEY(g),{v:2,base:stigSig(),lv,budget:S.stigBudget})
    }
    else if(g==='calc')ok=store(KEY(g),{inp:S.inp,mode:S.mode,unitsFixed:!S.legacyCalc});
    else{const o={};gBoards(g).forEach(b=>o[b]=[...S.open[b]].sort((a,b)=>a-b));ok=store(KEY(g),{open:o,budget:S.budget[g]})}
    if(g==='stig'||g==='calc')S.seq={};if(g==='calc')S.b0=null;
    if(g==='stig'){S.stigSaved=ok;if(ok)S.stigStale=false}else if(g==='calc')S.calcSaved=ok;else S.saved[g]=ok;
    if(!ok){S.msg='この環境ではブラウザ保存が使えません（ページを閉じると消えます）';S.mcls='err'}
    return ok
  }
  function defaults(){const b=C.base,d=F.defaults||{};return {wMin:b.wMin||0,wMax:b.wMax||0,baseAtk:b.baseAtk||0,addAtk:b.addAtk||0,atkPct:b.atkPct||0,wAmp:b.wAmp||0,seal:d.seal!=null?d.seal:10,
    amp:b.amp||0,pveAmp:b.pveAmp||0,bossAmp:b.bossAmp||0,pvpAmp:b.pvpAmp||0,pveAtk:b.pveAtk||0,bossAtk:b.bossAtk||0,pvpAtk:b.pvpAtk||0,crit:b.crit||0,critPct:b.critPct||0,critAmp:b.critAmp||0,
    hard:b.hard||0,perfect:b.perfect||0,multi:b.multi||0,speed:b.speed||0,cdr:b.cdr||0,pierce:b.pierce||0,critAtk:b.critAtk||0,sealAdd:b.sealAdd||0,defense:b.defense||0,addDef:b.addDef||0,enemy:(e=>{e.boss.critRes=C.critRes0;e.pve.critRes=C.critRes0;return e})(JSON.parse(JSON.stringify(C.enemy||F.enemy)))}}
  // ---------- 盤面の計算 ----------
  const idxMap={};for(const b in BD){idxMap[b]={};BD[b].forEach((n,i)=>idxMap[b][n[0]+','+n[1]]=i)}
  const nbs=(b,i)=>{const n=BD[b][i];return[[n[0]-1,n[1]],[n[0]+1,n[1]],[n[0],n[1]-1],[n[0],n[1]+1]].map(q=>idxMap[b][q[0]+','+q[1]]).filter(x=>x!==undefined)};
  const cost=(b,i)=>BD[b][i][4]===2?0:BD[b][i][3];
  const usedB=b=>[...S.open[b]].reduce((t,i)=>t+cost(b,i),0),used=g=>gBoards(g).reduce((s,b)=>s+usedB(b),0);
  function pathTo(b,t){return pathsAll(b,S.open[b],null,true)(t)}
  function pathsAll(b,O,score,manual=false){ // 手動では任意スキルも開けられる
    const dist={},prev={},done=new Set(),q=[];O.forEach(i=>{dist[i]=0;q.push(i)});
    while(q.length){let bi=0;for(let j=1;j<q.length;j++)if(dist[q[j]]<dist[q[bi]])bi=j;const u=q.splice(bi,1)[0];if(done.has(u))continue;done.add(u);
      for(const v of nbs(b,u)){if(O.has(v))continue;const nd=dist[u]+cost(b,v);if(dist[v]===undefined||nd<dist[v]){dist[v]=nd;prev[v]=u;q.push(v)}}}
    // マルクタンは最少結晶の経路をすべて比べる。行き先が同じでも途中で付く効果が違う。
    function* minimumPaths(t){
      if(O.has(t)){yield [];return}
      const before=dist[t]-cost(b,t);
      for(const i of nbs(b,t))if(before<dist[t]&&dist[i]===before){
        for(const prefix of minimumPaths(i))yield [...prefix,t]
      }
    }
    return t=>{
      if(dist[t]===undefined)return null;
      if(+b===7){
        const paths=[...minimumPaths(t)];
        if(paths.length<2)return paths[0]||null;
        const value=score||(path=>{
          const trial=new Set([...O,...path]);
          return calcOf(bb=>+bb===+b?trial:S.open[bb]).dps
        });
        let best=null,top=-Infinity;
        for(const path of paths){const d=value(path);if(d>top+1e-12){top=d;best=path}}
        return best
      }
      const p=[];
      for(let x=t;x!==undefined&&!O.has(x);x=prev[x]){
        if(!manual&&skipAutoNode(b,x))return null;
        p.push(x);
      }
      return p.reverse();
    }
  }
  function cascade(b,i){ // i を外すと中央から切れるマスも一緒に外す
    const O=new Set(S.open[b]);O.delete(i);const st=[...O].find(x=>BD[b][x][4]===2);if(st===undefined)return[i];
    const seen=new Set([st]),s=[st];while(s.length){const u=s.pop();for(const v of nbs(b,u))if(O.has(v)&&!seen.has(v)){seen.add(v);s.push(v)}}
    return[i,...[...O].filter(x=>!seen.has(x))];
  }
  function boardStats(openOf){const m={};for(const b in BD){openOf(b).forEach(i=>{const s=BD[b][i][7];if(s)for(const a in s)m[a]=(m[a]||0)+s[a]})}return m}
  function skillSum(openOf){const m={};for(const b in BD){openOf(b).forEach(i=>{const n=BD[b][i];if(n[4]===1&&n[5]&&!/%/.test(n[5])){const x=n[5].match(/^(.+) \+(\d+)$/);if(x)m[x[1]]=(m[x[1]]||0)+ +x[2]}})}return m}
  const curOf=b=>new Set(C.plans.cur[b]),nowOf=b=>S.open[b];
  // ---------- 火力計算 ----------
  const X=D.fx[C.cls],TH4=[5,10,15,20];
  // PvEの自動配分だけで除外する。手動の盤面編集やPvPの試算は制限しない。
  const optionalPve=new Set(X.optional_pve||[]);
  function skipAutoNode(b,i){
    const node=BD[b][i];
    return S.mode!=='pvp' && (C.boardAvoid[b]?.includes(i) ||
      (node[4]===1 && optionalPve.has(node[5].split(' +')[0])));
  }
  function picks(pref,lv){if(lv<8)return[];const slots=lv<12?1:lv<20?2:3;return pref.filter(x=>x<=3||(x===4&&lv>=12)||(x===5&&lv>=16)).slice(0,slots)}
  const EM=()=>S.mode==='hyb'?'boss':S.mode;
  function calc(bs0,sb,stg,eqp){ // 兼用＝対ボスと雑魚狩りを、それぞれ公式の現在を100として平均
    if(S.mode!=='hyb')return calc1(bs0,sb,stg,eqp);
    if(!S.b0){S.b0={};for(const m of ['boss','pve']){S.mode=m;S.b0[m]=calc1(boardStats(curOf),skillSum(curOf),C.stig_cur,C.equipCur).dps}}
    S.mode='boss';const rb=calc1(bs0,sb,stg,eqp);S.mode='pve';const rp=calc1(bs0,sb,stg,eqp);S.mode='hyb';
    return Object.assign({},rb,{dps:(rb.dps/S.b0.boss+rp.dps/S.b0.pve)/2*100,det:rb.det.map(o=>{const q=rp.det.find(z=>z.n===o.n);return Object.assign({},o,{v:(o.v/rb.hit+(q?q.v/rp.hit:0))/2*rb.hit})})})}
  function calc1(bs0,sb,stg,eqp,I=S.inp,m=S.mode){ // スキルLv＋特化＋スティグマ込みの期待火力（fx.py の evaluate と同じ手順）
    const P=F.params,En=I.enemy[m],G=Object.assign({},bs0),add=(k,v)=>{G[k]=(G[k]||0)+v};
    const lv=n=>Math.max(0,Math.min(26,(C.skBase[n]||0)+(sb[n]||0))),ok=e=>!e.m||e.m.includes(m);
    const side=m==='pvp'?'pvp':'pve';
    const pmul={},rst=[],sdm=[],suse={},GT=X.gate||{},gsrc=new Set();let pet=null;if(X.gate_lv1)for(const tg in GT)if(X.rot[m].includes(tg))for(const s_ in GT[tg])gsrc.add(s_);
    for(const n of (eqp||C.equipM[m])){let L=Math.floor(+stg[n]||0);const s=X.stig[n];if(!s||L<=0)continue;L=Math.min(L,20);
      const sp=s.spec.filter((e,i)=>L>=TH4[i]),cd=Math.max(1,s.cd+sp.reduce((t,e)=>t+(e.cda||0),0));
      const up=s.tog?1:s.dur?Math.min(1,s.dur[L-1]/cd):0;
      for(const k in s.st)add(k,s.st[k][L-1]*up);
      const upadd=sp.reduce((t,e)=>t+(e.upadd||0),0);
      for(const e of sp){const u=e.up!=null?Math.min(1,(e.up+upadd)/cd):up;
        for(const k in (e.st||{}))add(k,e.st[k]*u);for(const k in (e.pmul||{}))pmul[k]=(pmul[k]||1)*(1+(e.pmul[k]-1)*u);
        if(e.rst)rst.push([e.rst,1/cd])}
      for(const k in s.stc)add(k,s.stc[k]*Math.min(1,s.up/cd));
      if(s.defatk){let dm=1;for(const e of sp)dm*=e.defmul||1;add('addAtk',((+I.defense||0)+(+I.addDef||0)+(G.addDef||0))*s.defatk*dm*up)}
      let mul=1;for(const e of sp)if(e.mul&&ok(e))mul*=e.mul+(side==='pve'?(e.pveExtra||0):0);
      let dotm=1;for(const e of sp)dotm*=e.dotm||1;mul*=1+(s.dot||0)*dotm;
      if(s.dmg&&(L>=2||gsrc.has(n))){suse[n]=1/cd;sdm.push({n,L,r:1/cd,F:s.F[L-1],c:s.c[L-1],mul,crit:sp.some(e=>e.crit)})}
      if(s.pet)pet={n,L,r:1/Math.max(1,s.pet+sp.reduce((t,e)=>t+(e.petcd||0),0)),F:s.F[L-1],c:s.c[L-1],mul}}
    for(const n in X.pas){const L=lv(n);if(L)for(const k in X.pas[n])add(k,X.pas[n][k][L-1]*(pmul[n]||1))}
    const names=X.rot[m].filter(n=>lv(n)>0),eff={},bursts={};
    for(const n of names){const a=X.act[n],es=picks(X.pref[m][n],lv(n)).map(i=>a.sp[i-1]);eff[n]=es;
      if(a.burst)bursts[n]=Object.keys(GT[n]).reduce((total,src)=>
        total+(names.includes(src)?1/X.act[src].cd:(suse[src]||0)),0);
      if(a.st)for(const k in a.st)add(k,a.st[k]);
      for(const e of es){
        if(e.power){
          const uptime=Math.min(1,bursts[n]*e.power)*e.uptime;
          add('atkPct',20*uptime);add('dirAmp',10*uptime);
        }
        let scale=e.buff_cd?e.buff_cd/Math.max(1,e.buff_cd+es.reduce((t,x)=>t+(x.cda||0),0)):1;
        if(e.gale_extend&&es.some(x=>x.cda===-10))scale=0.05/0.25;
        for(const k in (e.st||{}))add(k,e.st[k]*scale)
      }}
    const g=k=>(+I[k]||0)+(G[k]||0);
    const wAvg=(+I.wMin+ +I.wMax)/2,wMax=+I.wMax,eq=+I.baseAtk||0,wa=1+g('wAmp')/100,se=1+(+I.seal||0)/100,ap=1+g('atkPct')/100;
    const sit=m==='pvp'?g('pvpAtk'):g('pveAtk')+(m==='boss'?g('bossAtk'):0);
    const A=w=>((w+eq)*wa*se+g('addAtk'))*ap+sit+(+I.sealAdd||0);
    const defv=Math.max(0,(+En.def||0)*(1-Math.min(60,g('defDown'))/100)-g('pierce'))*P.defK[m];
    const amp=g('amp')+(m==='pvp'?g('pvpAmp'):g('pveAmp')+(m==='boss'?g('bossAmp'):0));
    const general=Math.max(0.05,1+(amp-(+En.res||0))/100);
    const M=general*(1+g('dirAmp')/100);
    const water=Math.max(0.05,1+(amp+g('waterAmp')-(+En.res||0))/100)/general;
    const factor=skill=>(skill[side]??1)*(skill.water?water:1);
    const critVal=(g('crit')+(m==='pvp'?(G.pvpCrit||0):0))*(1+g('critPct')/100);
    const rawCrit=(critVal-(+En.critRes||0))/P.critDiv;
    const cr=Math.max(0,Math.min(P.critCap,rawCrit)),cm=P.critBase[m]+g('critAmp')/100;
    const pd=Math.min(1,Math.max(0,g('hard')/100)),pp=Math.min(1,Math.max(0,g('perfect')/100)),mh=g('multi')/100,catk=+I.critAtk||0;
    const hit=(Fl,c,crp,mpa)=>{c=c/100;const q=crp==null?cr:crp;const body=w=>(1-q)*Math.max(1,A(w)*c+Fl-defv)+q*Math.max(1,A(w)*c+Fl+catk-defv)*cm;
      const p1=Math.min(1,0.2+mh+(mpa||0)),p2=Math.min(1,0.5+mh),N=p1*(1+p2+p2*p2+p2*p2*p2);
      return M*(1+pd*(P.hardMult[m]-1))*((1-pp)*body(wAvg)+pp*body(wMax))+N*0.10*(wAvg+eq)*ap*c*M};
    const H={},CDE={},TC={};
    for(const n of names){const a=X.act[n],L=lv(n),es=eff[n];let mul=1,ex=0,mpa=0,tm=1,ta=0,cd=a.cd,dotm=1,tc=a.tc||1,chx=0;
      for(const e of es){if(e.mul&&ok(e))mul*=e.mul;ex+=e.ex||0;mpa+=e.mp||0;tm*=e.tm||1;ta+=e.ta||0;cd+=e.cda||0;dotm*=e.dotm||1;tc*=e.tcm||1;chx+=e.chx||0}
      ex+=(a.dot||0)*dotm;TC[n]=tc;
      const bonus=es.reduce((t,e)=>t+(e.skillCrit||0)/P.critDiv+(e.skillCritPct||0)/100,0);
      const crp=es.some(e=>e.crit)?1:Math.max(0,Math.min(P.critCap,rawCrit+bonus));
      const hs=[hit(a.F[L-1],a.c[L-1],crp,mpa)].concat(a.ch.map(c_=>hit(c_.F[L-1],c_.c[L-1],crp,mpa)*factor(c_)));
      const nact=hs.length;if(chx&&a.ch.length)for(let q=0;q<chx;q++)hs.push(hs[nact-1]);
      if(a.burst)ex+=es.reduce((t,e)=>t+(e.chainExtra||0),0)*(a.burst-1)/a.burst;
      H[n]=hs.reduce((t,x)=>t+x,0)/nact*mul*(1+ex)*(a.t*tm+ta)*factor(a);
      if(a.cd){cd=Math.max(1,cd);for(const e of es)if(e.cdnone)cd=e.cdnone;CDE[n]=cd}}
    const rt={};for(const n in CDE)rt[n]=1/CDE[n];const fl=names.filter(n=>!(n in CDE));
    for(const n in CDE)if(X.act[n].availability==='crit')rt[n]*=cr;
    const sS=sdm.reduce((t,s)=>t+s.r,0);let busy=sS;for(const n in CDE)busy+=rt[n]*TC[n];const rest0=Math.max(0.25,1-busy);fl.forEach(n=>rt[n]=rest0/fl.length);
    for(const n of names)for(const e of eff[n])if(e.cdo&&(e.cdo[0] in CDE))rt[e.cdo[0]]=rt[e.cdo[0]]*(1+e.cdo[1]*e.cdo[2]*rt[n]);
    for(const [tgt,r] of rst)if(tgt in CDE)rt[tgt]+=r;
    for(const n in CDE)rt[n]=Math.min(rt[n],1/1.5);
    for(const tg in GT)if(tg in CDE){
      if(tg in bursts){rt[tg]=Math.min(1/1.5,bursts[tg]*X.act[tg].burst);continue}
      let cap=0;
      for(const src in GT[tg]){
        const r=src in CDE?rt[src]:suse[src];
        if(r)cap+=r*Math.max(1,GT[tg][src]/CDE[tg]);
      }
      rt[tg]=Math.min(rt[tg],cap);
    }
    let bc=0;for(const n in CDE)bc+=rt[n]*TC[n];
    const rest=Math.max(0.25,1-bc-sS);fl.forEach(n=>rt[n]=rest/fl.length);
    let tot=0;const det=[];
    const rate=Math.max(0.01,(1+g('speed')/100)/(1-Math.min(60,g('cdr'))/100*P.cdrShare));
    for(const n of names){const v=rt[n]*H[n]/(X.act[n].fixed?rate:1);tot+=v;det.push({n,L:lv(n),h:H[n],v,sp:picks(X.pref[m][n],lv(n))})}
    for(const s of sdm){
      const skill=X.stig[s.n],h=hit(s.F,s.c,s.crit?1:null,0)*s.mul*factor(skill),v=s.r*h/(skill.fixed?rate:1);
      tot+=v;det.push({n:s.n+'（スティグマ）',L:s.L,h,v});
    }
    if(pet){const h=hit(pet.F,pet.c,null,0)*pet.mul*factor(X.stig[pet.n]),v=pet.r*h;tot+=v;det.push({n:pet.n+'（スティグマ）',L:pet.L,h,v})}
    for(const n in X.proc){const L=lv(n);if(!L)continue;const pr=X.proc[n],r=pr.rate==='crit'?cr*0.5*0.8:pr.rate,h=hit(pr.F[L-1],pr.c[L-1],null,0)*factor(pr)*(pmul[n]||1),v=r*h;tot+=v;det.push({n:n+'（追加）',L,h,v})}
    return {atk:A(wAvg),cr,cm,hit:tot,rate,dps:tot*rate,det,bs:G};
  }
  function sameStigmaLevels(stg){return C.stigs.every(x=>(+stg[x.n]||0)===(+C.stig_cur[x.n]||0))}
  function eqOf(stg){
    if(sameStigmaLevels(stg))return [...C.equipCur];
    return C.stigs.filter(x=>(+stg[x.n]||0)>0).sort((a,b)=>stg[b.n]-stg[a.n]).slice(0,C.stigSlots).map(x=>x.n)
  }
  const calcOf=openOf=>calc(boardStats(openOf),skillSum(openOf),S.stig,eqOf(S.stig));
  // ---------- おすすめ順（スライダー用）。公式の現在を起点に、外す順と開ける順を火力計算で決める ----------
  S.seq={};
  const nodeAdd=(bs,sb,b,i,sg)=>{const n=BD[b][i];if(n[7])for(const a in n[7])bs[a]=(bs[a]||0)+sg*n[7][a];if(n[4]===1&&n[5]&&!/%/.test(n[5])){const x=n[5].match(/^(.+) \+(\d+)$/);if(x)sb[x[1]]=(sb[x[1]]||0)+sg*(+x[2])}};
  const specialPlan=bl=>bl.length===1&&bl[0]>=5&&bl[0]<=7?C.special?.[bl[0]]||null:null;
  const sameSet=(a,b)=>a.size===b.size&&[...a].every(i=>b.has(i));
  const specialSeq=new Map();
  const specialChoices=(plan,b,O)=>BD[b].map((n,i)=>({i,n})).filter(o=>!O.has(o.i)&&o.n[4]!==2&&nbs(b,o.i).some(j=>O.has(j))).sort((a,z)=>
    (+plan.popularity?.[z.i]||0)-(+plan.popularity?.[a.i]||0)||cost(b,a.i)-cost(b,z.i)||a.n[0]-z.n[0]||a.n[1]-z.n[1]);
  function specialSteps(plan,b){
    if(plan.status==='hold')return [];
    if(specialSeq.has(plan))return specialSeq.get(plan);
    const O=new Set(plan.now),steps=[];
    for(const i of plan.future)if(!O.has(i)){steps.push([b,[i],cost(b,i),true]);O.add(i)}
    while(true){const next=specialChoices(plan,b,O)[0];if(!next)break;steps.push([b,[next.i],cost(b,next.i),false]);O.add(next.i)}
    specialSeq.set(plan,steps);return steps
  }
  function specialNext(plan,b,O){
    if(plan.status==='hold')return null;
    const steps=specialSteps(plan,b),prefix=new Set(plan.now);
    if(sameSet(O,prefix))return steps[0]||null;
    for(let x=0;x<steps.length;x++){prefix.add(steps[x][1][0]);if(sameSet(O,prefix))return steps[x+1]||null}
    const next=specialChoices(plan,b,O)[0];return next?[b,[next.i],cost(b,next.i),false]:null
  }
  function specialRemove(plan,b,O){
    const steps=specialSteps(plan,b),prefix=new Set(plan.now);let previous=null;
    for(const step of steps){if(sameSet(O,prefix)){if(previous)return previous;break}prefix.add(step[1][0]);previous=step}
    if(previous&&sameSet(O,prefix))return previous;
    const connectedWithout=i=>{const left=new Set(O);left.delete(i);const start=[...left].find(x=>BD[b][x][4]===2);if(start===undefined)return false;const seen=new Set([start]),q=[start];while(q.length){const u=q.pop();for(const v of nbs(b,u))if(left.has(v)&&!seen.has(v)){seen.add(v);q.push(v)}}return seen.size===left.size};
    const choices=[...O].filter(i=>BD[b][i][4]!==2&&connectedWithout(i)).sort((a,z)=>(+plan.popularity?.[a]||0)-(+plan.popularity?.[z]||0)||cost(b,z)-cost(b,a)||BD[b][z][0]-BD[b][a][0]||BD[b][z][1]-BD[b][a][1]);
    return choices.length?[b,[choices[0]],cost(b,choices[0]),false]:null
  }
  // 兼用の通常4盤では現予算案と同じ盤を起点にし、将来案まで共通の順序を使う。
  const useStudy=bl=>C.study && S.mode==='hyb' && bl.length===4 && bl.every(b=>b<=4);
  const studySteps=()=>C.study.future.map(([b,i])=>[b,[i],cost(b,i)]);
  function route(bl){ // bl = 盤の番号の配列
    const key=bl.join(',');
    // 同じ盤のスライダー操作中は経路を再利用し、他の盤が変わった時だけ計算し直す。
    const otherBoards=Object.keys(BD).filter(b=>!bl.includes(+b)).map(b=>[...S.open[b]].join(',')).join('|');
    if(S.seq[key]?.otherBoards===otherBoards)return S.seq[key];
    const eq=eqOf(S.stig),mk=()=>{const O={};bl.forEach(b=>O[b]=new Set(C.plans.cur[b]));return O};
    const others=b=>bl.includes(+b)?null:S.open[b];
    const tot=O=>{const bs={},sb={};for(const b in BD){const X_=others(b)||O[b];X_.forEach(i=>nodeAdd(bs,sb,b,i,1))}return [bs,sb]};
    const dpsOf=(bs,sb)=>calc(bs,sb,S.stig,eq).dps;
    const conn=(b,O,rm)=>{const st=[...O].find(x=>BD[b][x][4]===2);const seen=new Set([st]),q=[st];while(q.length){const u=q.pop();for(const v of nbs(b,u))if(v!==rm&&O.has(v)&&!seen.has(v)){seen.add(v);q.push(v)}}return seen.size===O.size-1};
    // 外す順: 末端のうち、1結晶あたりの損が一番小さいマスから
    let O=mk(),[bs,sb]=tot(O),cur=dpsOf(bs,sb);const down=[];
    for(let g=0;g<600;g++){let best=null;
      for(const b of bl)for(const i of O[b]){if(BD[b][i][4]===2||!conn(b,O[b],i))continue;const b2=Object.assign({},bs),s2=Object.assign({},sb);nodeAdd(b2,s2,b,i,-1);const d=dpsOf(b2,s2),k=(cur-d)/cost(b,i);
        if(!best||k<best.k-1e-12)best={k,b,i,d,b2,s2}}
      if(!best)break;O[best.b].delete(best.i);bs=best.b2;sb=best.s2;cur=best.d;down.push([best.b,best.i])}
    // 開ける順: 道のりの結晶も含めて、1結晶あたりの伸びが一番大きいマスから（伸びが無くなったら安い順）
    O=mk();
    const special=specialPlan(bl),up=special?specialSteps(special,bl[0]):useStudy(bl)?studySteps():[];
    if(special){O[bl[0]]=new Set(special.now);for(const [b,path] of up)for(const i of path)O[b].add(i);return S.seq[key]={down,up,otherBoards}}
    if(useStudy(bl)){
      if(C.plans.now)bl.forEach(b=>O[b]=new Set(C.plans.now[b]));
      for(const [b,path] of up)for(const i of path)O[b].add(i);
    }
    [bs,sb]=tot(O);cur=dpsOf(bs,sb);
    for(let g=0;g<600;g++){let best=null;
      for(const b of bl){const PA=pathsAll(b,O[b],path=>{
        const nextStats={...bs},nextSkills={...sb};
        for(const x of path)nodeAdd(nextStats,nextSkills,b,x,1);
        return dpsOf(nextStats,nextSkills)
      });BD[b].forEach((n,i)=>{if(O[b].has(i)||n[4]===2)return;const p=PA(i);if(!p)return;const c=p.reduce((t,x)=>t+cost(b,x),0);
        const b2=Object.assign({},bs),s2=Object.assign({},sb);p.forEach(x=>nodeAdd(b2,s2,b,x,1));const d=dpsOf(b2,s2),k=(d-cur)/c;
        if(!best||k>best.k+1e-12||(Math.abs(k-best.k)<=1e-12&&c<best.c))best={k,b,p,c,d,b2,s2}})}
      if(!best)break;best.p.forEach(x=>O[best.b].add(x));bs=best.b2;sb=best.s2;cur=best.d;up.push([best.b,best.p,best.c])}
    return S.seq[key]={down,up,otherBoards};
  }
  const curUsed=bl=>bl.reduce((t,b)=>t+C.plans.cur[b].reduce((u,i)=>u+cost(b,i),0),0);
  const maxUsed=bl=>bl.reduce((t,b)=>t+BD[b].reduce((u,n,i)=>u+cost(b,i),0),0);
  function setUsed(bl,v){
    const special=specialPlan(bl);
    if(special){const b=bl[0],O=new Set(S.open[b]);let u=[...O].reduce((t,i)=>t+cost(b,i),0);
      for(let guard=0;guard<BD[b].length&&u<v;guard++){const step=specialNext(special,b,O);if(!step||u+step[2]>v)break;O.add(step[1][0]);u+=step[2]}
      for(let guard=0;guard<BD[b].length&&u>v;guard++){const step=specialRemove(special,b,O);if(!step)break;O.delete(step[1][0]);u-=step[2]}
      S.open[b]=O;return u}
    const R=recOpen(bl,v);
    bl.forEach(b=>S.open[b]=R.O[b]);
    return R.u
  }
  function saveSlider(g){
    if(!save(g))return;
    const value=used(g),over=value-S.budget[g];
    S.msg=over>0?`所持を${over}点超える試算です（使用${value}点）`:`使用点を${value}点に調整しました`;
    S.mcls=over>0?'err':'ok'
  }
  function stepUsed(bl,d){ // おすすめ順に1つ進める／戻す
    const special=specialPlan(bl);
    if(special){const b=bl[0],O=new Set(S.open[b]),u=[...O].reduce((t,i)=>t+cost(b,i),0),step=d>0?specialNext(special,b,O):specialRemove(special,b,O);
      if(!step||d>0&&u+step[2]>S.budget[grpOf(b)])return u;
      if(d>0)O.add(step[1][0]);else O.delete(step[1][0]);S.open[b]=O;return u+(d>0?step[2]:-step[2])}
    const R=route(bl),u0=bl.reduce((t,b)=>t+usedB(b),0),c0=curUsed(bl);let target=u0;
    if(d>0){let u=c0;if(u0<c0){let x=c0;const st=[];for(const [b,i] of R.down){if(x<=u0)break;x-=cost(b,i);st.push(x)}target=st.length>1?st[st.length-2]:c0}
      else{for(const [b,p,c] of R.up){u+=c;if(u>u0){target=u;break}}}}
    else{if(u0>c0){let u=c0,prev=c0;for(const [b,p,c] of R.up){if(u+c>=u0){target=u;break}u+=c}}
      else{let u=c0;for(const [b,i] of R.down){u-=cost(b,i);if(u<u0){target=u;break}}}}
    return setUsed(bl,target)}
  // ---------- 点数に合わせたおすすめ配分 ----------
  const stigUsed0=()=>C.stigs.reduce((t,x)=>t+D.stigCost[C.stig_cur[x.n]||0],0);
  function recOpen(bl,v){ // その結晶数でのおすすめ（盤面は変えずに求める）
    let u=curUsed(bl);
    const special=specialPlan(bl),guided=(!!special||useStudy(bl))&&v>=u;
    const plan=special&&guided?{[bl[0]]:special.now}:guided&&C.plans.now?C.plans.now:C.plans.cur;
    const O={},add=[],rm=[];
    bl.forEach(b=>O[b]=new Set(plan[b]));
    if(v>=u){
      const up=special?specialSteps(special,bl[0]):guided&&v-u<=C.study.extra?studySteps():route(bl).up;
      for(const [b,path,c] of up){
        if(u+c>v)break;
        for(const i of path){O[b].add(i);add.push([b,i])}
        u+=c
      }
    }else{
      for(const [b,i] of route(bl).down){
        if(u<=v)break;
        O[b].delete(i);rm.push([b,i]);u-=cost(b,i)
      }
    }
    return {O,add,rm,u,swap:special&&guided?special.steps:guided?C.study.steps:0,
      trial:!!special&&guided&&v>curUsed(bl)+special.extra}
  }
  function refRoute(points){
    const levels=Object.fromEntries(C.stigs.map(x=>[x.n,0]));
    const names=[...new Set(C.refSteps.map(([n])=>n))].slice(0,C.stigSlots);
    for(const n of names)if(points>=D.stigCost[1]){levels[n]=1;points-=D.stigCost[1]}
    for(const [n,goal] of C.refSteps){
      if(!levels[n])continue;
      while(levels[n]<goal){
        const need=D.stigCost[levels[n]+1]-D.stigCost[levels[n]];
        if(need>points)break;
        levels[n]++;points-=need
      }
    }
    return levels
  }
  function stigRoute(v){
    if(S.mode==='hyb'||v<C.stigSlots)return refRoute(v);
    const names=C.stigs.filter(x=>x.a).map(x=>x.n),seed=refRoute(v);
    const bsN=boardStats(nowOf),sbN=skillSum(nowOf);
    const value=levels=>calc(bsN,sbN,levels,eqOf(levels)).dps;
    // 兼用と同じ装着枠を確保してから用途別の振り方を試す。
    const stg=Object.fromEntries(C.stigs.map(({n})=>[n,seed[n]>0?1:0]));
    if(k==='nyr'&&seed['破滅のシールド']>=15)stg['破滅のシールド']=15;
    let cur=value(stg),used=names.reduce((t,n)=>t+D.stigCost[stg[n]],0);
    while(used<v){
      let best=null;
      for(const n of names){
        const lv=stg[n];
        if(!lv||lv>=20)continue;
        for(const target of new Set([lv+1,TH.find(t=>t>lv)])){
          if(!target)continue;
          const cost=D.stigCost[target]-D.stigCost[lv];
          if(used+cost>v)continue;
          const dps=value({...stg,[n]:target}),gain=(dps-cur)/cost;
          if(gain>0&&(!best||gain>best.gain))best={n,target,cost,dps,gain};
        }
      }
      if(!best)break;
      stg[best.n]=best.target;used+=best.cost;cur=best.dps
    }
    // 特化の節目まで伸びない効果もあるため、同予算の兼用案を必ず比較に残す。
    return cur>value(seed)*(1+1e-9)?stg:seed
  }
  ['stig','normal','ariel','asfel','marchutan','calc'].forEach(loadGroup);
  // 育成プラン（growplan.py）から同じ計算を使うための窓口。official(fn) の間だけ、調整タブの編集を外して公式の現在＋推奨スティグマで計算する
  // 比較画面の入力は調整タブや育成プランに書き込まない。
  function fourth(mode,normal,amp,hard){
    const board=b=>new Set((C.plans.now||C.plans.cur)[b]||C.plans.cur[b]);
    const stats=boardStats(board),skills=skillSum(board),base=defaults(),levels=C.stig_plan;
    const score=inp=>calc1(stats,skills,levels,eqOf(levels),inp,mode).dps;
    const initial=score(base);
    const shared={...base,pveAmp:base.pveAmp+normal};
    return [score({...shared,amp:base.amp+amp})*100/initial,score({...shared,hard:base.hard+hard})*100/initial]
  }
  (window.A2GP=window.A2GP||{})[k]=()=>{let Q={};return{C,BD,cost,gBoards,curUsed,stigUsed0,recOpen,stigRoute,calc,boardStats,skillSum,eqOf,fourth,
    useGrowthBudget(group,total,board){
      if(group==='stig'){S.stigBudget=Math.max(0,Math.round(total));S.stig=stigRoute(S.stigBudget);save('stig')}
      else if(group==='normal'){if(board&&gBoards(group).includes(board))S.b=board;else if(!gBoards(group).includes(S.b))S.b=gBoards(group)[0];
        S.hover=null;S.hl=null;S.budget[group]=Math.max(0,Math.round(total));save(group);store(KEY('view'),{b:S.b})}
      else if(group==='special'&&[5,6,7].includes(board)){S.b=board;S.hover=null;S.hl=null;store(KEY('view'),{b:S.b})}
      render()
    },
    official(fn){const o=S.open,s=S.stig,m=S.mode,q=S.seq,b0=S.b0,inp=S.inp;S.inp=defaults();S.open={};for(const b in BD)S.open[b]=new Set(C.plans.cur[b]);S.stig=Object.assign({},C.stig_plan);S.mode='hyb';S.seq=Q;S.b0=null;
      try{return fn()}finally{Q=S.seq;S.open=o;S.stig=s;S.mode=m;S.seq=q;S.b0=b0;S.inp=inp}}}};
  // ---------- 操作 ----------
  function pushUndo(){
    const g=grpOf(S.b),stack=S.undo[g]??=[],open={};
    for(const b of gBoards(g))open[b]=[...S.open[b]];
    stack.push({open,budget:S.budget[g],saved:S.saved[g]});
    if(stack.length>30)stack.shift()
  }
  function undoBoard(g){
    const last=S.undo[g]?.pop();if(!last)return;
    for(const b of gBoards(g))S.open[b]=new Set(last.open[b]);
    S.budget[g]=last.budget;S.hl=null;S.msg='1つ戻しました';S.mcls='ok';
    if(last.saved)save(g);
    else{del(KEY(g));S.saved[g]=false}
  }
  function clickNode(b,i,orderedPath){
    const g=grpOf(b),n=BD[b][i];if(n[4]===2)return;
    if(S.open[b].has(i)){const rm=cascade(b,i);pushUndo();rm.forEach(x=>S.open[b].delete(x));const back=rm.reduce((t,x)=>t+cost(b,x),0);
      S.msg=`外しました：${rm.length}マス（結晶 +${back} 戻る）`+(rm.length>1?' ※その先でつながらなくなるマスも一緒に外しました':'');S.mcls='ok';save(g)}
    else{const p=orderedPath||pathTo(b,i);if(!p){S.msg='このマスへは道がつながりません';S.mcls='err';return}
      const c=p.reduce((t,x)=>t+cost(b,x),0),left=S.budget[g]-used(g);
      if(c>left){S.msg=`結晶が足りません（必要 ${c}／残り ${left}）。所持数を増やすか、他のマスを外してください`;S.mcls='err';S.hl={b,p};return}
      pushUndo();p.forEach(x=>S.open[b].add(x));S.msg=`開けました：${p.length}マス（結晶 −${c}）`+(p.length>1?' ※途中の道も自動で開けました':'');S.mcls='ok';save(g)}
    S.hl=null;
  }
  function firstSuggestedStep(sug,opened,neighbors,price,left){
    for(const next of sug){const i=next?.p?.[0];
      if(i==null||opened.has(i)||!neighbors(i).some(j=>opened.has(j)))continue;
      const amount=price(i);
      return {i,amount,need:Math.max(0,amount-left),goal:next.i,total:next.c};
    }
    return null;
  }
  function suggestions(b){ // 火力指数が伸びる順（道のりの結晶も含めた 1結晶あたりの伸び）
    const special=specialPlan([b]);
    if(special?.status==='hold')return [];
    if(special){
      const open=new Set(S.open[b]),out=[],path=[],left=S.budget[grpOf(b)]-used(grpOf(b));
      let points=0;
      for(let x=0;x<6;x++){
        const step=specialNext(special,b,open);
        if(!step)break;
        const i=step[1][0];
        open.add(i);path.push(i);points+=step[2];
        out.push({i,p:[...path],c:points,ok:points<=left,planned:step[3]})
      }
      return out
    }
    const g=grpOf(b),left=S.budget[g]-used(g),base=calcOf(nowOf).dps,out=[];
    const PA=pathsAll(b,S.open[b]);BD[b].forEach((n,i)=>{if(S.open[b].has(i)||n[4]===2)return;const p=PA(i);if(!p)return;const c=p.reduce((t,x)=>t+cost(b,x),0);
      const O2=new Set(S.open[b]);p.forEach(x=>O2.add(x));const d=calcOf(bb=>+bb===+b?O2:S.open[bb]).dps;const gain=(d/base-1)*100;
      if(gain>0.0005)out.push({i,p,c,gain,per:gain/c,ok:c<=left})});
    out.sort((a,b)=>b.per-a.per);const seen=new Set(),res=[];
    for(const o of out){const key=o.p.join(',');if(seen.has(key))continue;seen.add(key);res.push(o);if(res.length>=6)break}return res;
  }
  // ---------- 描画 ----------
  const pct=(a,b)=>{const d=(a/b-1)*100;return `<span class="${d>0.004?'up':d<-0.004?'dn':''}">${d>=0?'+':''}${d.toFixed(2)}%</span>`};
  function dpsHTML(){
    const c0=calc(boardStats(curOf),skillSum(curOf),C.stig_cur,C.equipCur),c1=calcOf(nowOf);
    const fire=k==='nimeiya' && S.mode!=='pvp';
    const specText=sp=>(fire?sp.slice().sort((a,b)=>a-b):sp).map(i=>NUM[i-1]).join('');
    const arrow=fire && c1.det.find(o=>o.n==='炎の矢');
    const rotation=arrow?`<p class="note" data-fire-preview>調整中の炎の矢 Lv${arrow.L} ${specText(arrow.sp)}。${arrow.sp.includes(5)?'烈火が命中したら炎爆発を再使用します。':'炎爆発は再使用が明けたら撃ちます。'}火力指数には烈火から祈願までの再使用短縮の連鎖と火気の増加分を含みません。<a href="#nimeiya-boss-rotation">Lv別の回しを見る</a></p>`:'';
    const modes=[['hyb','PvE兼用'],['boss','対ボスだけ'],['pve','雑魚狩りだけ'],['pvp','通常PvP（装備反映）']].map(([m,l])=>`<button data-a="mode" data-m="${m}" aria-pressed="${S.mode===m}" class="${S.mode===m?'on':''}">${l}</button>`).join('');
    const inputs=KEYS.map(([key,lab])=>`<label class="${C.base[key]==null&&!['seal','coef'].includes(key)?'est':''}">${lab}<input type="number" step="any" data-in="${key}" value="${S.inp[key]}"></label>`).join('')+EKEYS.map(([key,lab])=>`<label>${lab}（${({boss:'対ボス',pve:'雑魚狩り',pvp:'PvP'})[EM()]}）<input type="number" step="any" data-en="${key}" value="${S.inp.enemy[EM()][key]}"></label>`).join('');
    const bs=boardStats(nowOf),bl={addAtk:'追加攻撃力',addDef:'追加防御力',wAmp:'武器ダメージ増幅%',crit:'クリティカル',amp:'ダメージ増幅%',critAmp:'クリダメ増幅%',speed:'戦闘速度%',cdr:'再使用時間減少%',multi:'多段ヒット%',pveAtk:'PvE攻撃力',bossAtk:'ボス攻撃力',pveAmp:'PvE増幅%',bossAmp:'ボス増幅%',pvpAtk:'PvP攻撃力',pvpAmp:'PvP増幅%',pvpCrit:'PvPクリティカル'};
    const b0=boardStats(curOf),brd=Object.keys(bl).filter(x=>bs[x]||b0[x]).map(x=>`<span>${bl[x]} <b>${+(bs[x]||0).toFixed(1)}</b>${(bs[x]||0)!==(b0[x]||0)?` <span class="${(bs[x]||0)>(b0[x]||0)?'up':'dn'}">(${(bs[x]||0)>(b0[x]||0)?'+':''}${+((bs[x]||0)-(b0[x]||0)).toFixed(1)})</span>`:''}</span>`).join('');
    return `<div class="card"><h4>火力計算 <span class="seg2">${modes}</span><span class="saved sp">${S.calcSaved?'✓ 前提を記憶中':''}</span></h4><div class="bd">
      ${S.legacyCalc?'<p class="msg">補正前に保存した前提を使用中です。最新の装備・魔石の増幅値を使うには「計算の前提」で「前提を初期値に戻す」を選びます。手入力した数値も初期化されます。</p>':''}
      <div class="dps"><div class="kp main"><small>火力指数（公式の現在＝100）</small><b>${(c1.dps/c0.dps*100).toFixed(2)}</b> ${pct(c1.dps,c0.dps)}</div>
      <div class="kp"><small>攻撃力（計算値）</small><b>${Math.round(c1.atk).toLocaleString()}</b> ${pct(c1.atk,c0.atk)}</div>
      <div class="kp"><small>クリティカル率／倍率</small><b>${(c1.cr*100).toFixed(1)}%</b> ×${c1.cm.toFixed(2)}</div>

      <div class="kp"><small>速さ（戦闘速度・再使用）</small><b>×${c1.rate.toFixed(3)}</b> ${pct(c1.rate,c0.rate)}</div></div>
      ${c1.cr<=0?'<p class="msg err">クリティカル率が0%です（相手のクリティカル抵抗のほうが高い設定）。この状態ではクリティカルのマスは火力に数えません。下の「計算の前提」に、キャラクター画面のクリティカル値を入れてください。</p>':c1.cr>=F.params.critCap?'<p class="msg">クリティカル率が上限の50%に届いています。これ以上のクリティカルは火力に数えません。</p>':''}
      ${rotation}
      <div class="tw" style="margin-top:8px"><table class="skt"><thead><tr><th>スキル</th><th>Lv</th><th><span class="long">1回の期待ダメージ</span><span class="compact">期待値/回</span>${S.mode==='hyb'?'（対ボス）':''}</th><th><span class="long">火力に占める</span>割合</th></tr></thead><tbody>${c1.det.slice().sort((x,y)=>y.v-x.v).map(o=>{const o0=c0.det.find(z=>z.n===o.n);return `<tr><td>${esc(o.n)}${o.sp&&o.sp.length?` <span class="mut">${specText(o.sp)}</span>`:''}</td><td class="c">${o.L}${o0&&o0.L!==o.L?` <span class="${o.L>o0.L?'up':'dn'}">(${o.L>o0.L?'+':''}${o.L-o0.L})</span>`:''}</td><td>${Math.round(o.h).toLocaleString()}</td><td><span class="sbar"><i style="width:${(o.v/c1.hit*100).toFixed(1)}%"></i></span>${(o.v/c1.hit*100).toFixed(1)}%</td></tr>`}).join('')}</tbody></table></div>
      <div class="brk">${brd||'<span class="mut">盤面のステータスなし</span>'}</div>
      <details><summary>計算の前提（キャラクター画面の数値に直せます）</summary>
      <p class="note">初期値は公式データの装備・魔石・称号・基本/神ステータスから集計した値です。コレクション・ペット・翼・衣装などは公式データに無いので含みません（黄色の枠＝集計に無い項目）。ゲーム内の数値を入れるとより正確になります。盤面ぶんは自動で足します。</p>
      <div class="inp">${inputs}</div><div style="margin-top:8px"><button data-a="calc-reset">前提を初期値に戻す</button></div>
      <p class="note">${esc(F.note||'')}</p></details></div></div>`;
  }
  function tipHTML(b,i){
    if(i==null)return '<div class="tip"><b>マスをクリック（タップ）</b>で開ける／外す。離れたマスは、そこまでの一番安い道を自動で開けます。開いているマスを外すと、その先でつながらなくなるマスも一緒に外れます。</div>';
    const n=BD[b][i];if(n[4]===2)return '<div class="tip"><b>中央（開始）</b></div>';
    const open=S.open[b].has(i);let ex='';
    if(!open){const p=pathTo(b,i);if(p){const c=p.reduce((t,x)=>t+cost(b,x),0);ex=`開けるのに必要：<b>${c}結晶</b>（${p.length}マス）`;
      {const O2=new Set(S.open[b]);p.forEach(x=>O2.add(x));const g=(calcOf(bb=>+bb===+b?O2:S.open[bb]).dps/calcOf(nowOf).dps-1)*100;ex+=`　火力指数 <b class="up">+${g.toFixed(2)}%</b>`}}}
    else{const rm=cascade(b,i);ex=`外すと <b>${rm.reduce((t,x)=>t+cost(b,x),0)}結晶</b> 戻る（${rm.length}マス）`}
    return `<div class="tip"><div><b>${D.bn[b]} ${n[0]}行${n[1]}列</b>　<span class="g g${n[2]}">${GN[n[2]]}・${n[3]}結晶</span>　${open?'<span class="up">取得中</span>':'<span class="mut">未取得</span>'}</div><div>${esc(n[5])}</div><div class="mut">${ex}</div></div>`;
  }
  function boardAdvice(g){ // 所持の結晶数に合わせた「こう変えるとよい」
    const bl=gBoards(g),key=bl.join(',');
    // 特別盤の固定経路は用意済み。裏計算で操作中のDOMを差し替えない。
    if(!specialPlan(bl)&&!S.seq[key])return '<div class="adv"><h5>所持数でのおすすめ</h5><p class="note">計算中です…（数秒で表示されます）</p></div>';
    if(specialPlan(bl)?.status==='hold')return '<p class="note">調査時と盤面が異なるため、おすすめを保留しています。</p>';
    const special=specialPlan(bl),v=S.budget[g],R=recOpen(bl,v),base=calcOf(b=>bl.includes(+b)?curOf(b):S.open[b]).dps,d=calc(boardStats(b=>R.O[b]||S.open[b]),skillSum(b=>R.O[b]||S.open[b]),S.stig,eqOf(S.stig)).dps,gn=(d/base-1)*100;
    const li=([b,i],k,t)=>{const n=BD[b][i];return `<li><span class="${t>0?'up':'dn'}">${t>0?'開ける':'外す'}</span> ${D.bn[b]} ${n[0]}行${n[1]}列 <b>${esc(n[5].replace(/;/g,'・'))}</b>（${t>0?'−':'+'}${n[3]}）</li>`};
    const list=(R.rm.length?R.rm.map((x,k)=>li(x,k,-1)):R.add.map((x,k)=>li(x,k,1)));
    const same=bl.every(b=>S.open[b].size===R.O[b].size&&[...S.open[b]].every(i=>R.O[b].has(i)));
    const metric=special?`<span class="mut">（${g==='asfel'?'PvP用途':'役割別'}の固定計画・計算モード共通${R.trial?'＋同職採用人数による追加試算':''}）</span>`:`<span class="${gn>0.004?'up':gn<-0.004?'dn':''}">火力指数 ${gn>=0?'+':''}${gn.toFixed(2)}%</span>`;
    return `<div class="adv"><h5>所持 ${v} 個でのおすすめ ${metric} <span class="mut">（公式の現在から。${R.u}個使用・余り${v-R.u}個）</span></h5>
      ${R.swap?`<p class="note">先に<a href="#${k}-${special?g:'board'}">現予算案の付け替え（${R.swap}手）</a>を行います。</p>`:''}
      ${R.trial?'<p class="note">将来案で指定した追加分を超えるため、以降は同職上位プレイヤーの採用人数が多い隣接マスから開ける試算です。ゲームへの反映済み・固定推奨ではありません。</p>':''}
      ${list.length?`<ol class="advl">${list.slice(0,10).join('')}</ol>${list.length>10?`<p class="note">ほか ${list.length-10} マス（「このおすすめにする」で盤面に表示されます）。</p>`:''}<p class="note">${R.rm.length?'所持数が今の使用数より少ないので、損が小さい順に外します。':'上から順に開けます（道のりのマスも含みます）。'}</p>`:R.swap?'':'<p class="note">現在の盤を維持します。次の候補には追加結晶が必要です。</p>'}
      <button data-a="bd-rec" ${same?'disabled':''}>${same?'✓ このおすすめを表示中':'このおすすめにする'}</button></div>`}
  function boardHTML(){
    const b=S.b,g=grpOf(b),u=used(g),bud=S.budget[g],left=bud-u,N=BD[b],cur=curOf(b),O=S.open[b];
    const r0=Math.min(...N.map(n=>n[0])),r1=Math.max(...N.map(n=>n[0])),c0=Math.min(...N.map(n=>n[1])),c1=Math.max(...N.map(n=>n[1]));
    const W=c1-c0+2,H=r1-r0+2,X=c=>(c-c0+1)/W*100,Y=r=>(r-r0+1)/H*100;
    let ln='';N.forEach((n,i)=>{[[n[0],n[1]+1],[n[0]+1,n[1]]].forEach(q=>{const j=idxMap[b][q[0]+','+q[1]];if(j===undefined)return;const m=N[j];
      const on=O.has(i)&&O.has(j),add=on&&(!cur.has(i)||!cur.has(j));ln+=`<line x1="${X(n[1])}" y1="${Y(n[0])}" x2="${X(m[1])}" y2="${Y(m[0])}" class="${add?'add':on?'on':''}"/>`})});
    const hl=S.hl&&S.hl.b===b?new Set(S.hl.p):new Set();
    const nodes=N.map((n,i)=>{let cl,sym='nd-'+n[2];
      if(n[4]===2){cl='st';sym='nd-'+C.cls}else if(O.has(i))cl=cur.has(i)?'op':'ad';else{cl=cur.has(i)?'rm':'cl';sym+='d'}
      const inner=n[6]?`<span class="ico img ${n[6]}"></span>`:`<svg viewBox="0 0 10 10"><use href="#${sym}" width="10" height="10"/></svg>`;
      return `<button class="nd ${cl}${n[6]?' sk':''} g${n[2]}${hl.has(i)?' path':''}" data-i="${i}" style="left:${X(n[1])}%;top:${Y(n[0])}%" aria-label="${n[0]}行${n[1]}列 ${esc(n[5]||'開始')}">${inner}</button>`}).join('');
    const tabs=GROUPS.map(([gg,lab,bs],gi)=>(gi?'<span class="gsep"></span>':'')+bs.map(x=>`<button data-a="tab" data-b="${x}" aria-pressed="${x===b}" class="${x===b?'on':''}">${D.bn[x]}<small>${usedB(x)} 結晶</small></button>`).join('')).join('');
    const gl=GROUPS.find(x=>x[0]===g)[1]+(g==='normal'?'（ネザカン〜トリニエル共通）':'');
    const special=specialPlan([b]),sug=suggestions(b),s0=skillSum(curOf),s1=skillSum(nowOf);
    const next=firstSuggestedStep(sug,O,i=>nbs(b,i),i=>cost(b,i),left),first=next?.i,firstCost=next?.amount||0;
    const nextHTML=first==null?'<p class="note">現在の条件では追加候補がありません。</p>':(()=>{
      const n=BD[b][first],goal=BD[b][next.goal],need=next.need;
      return '<div class="adv"><h5>次の1マス</h5><p><b>'+n[0]+'行'+n[1]+'列 '+esc(n[5]||'通り道')+'</b> ・ '+firstCost+'結晶</p>'
        +(first!==next.goal?'<p class="note">目標：'+esc(goal[5]||'通り道')+'（経路全体 '+next.total+'結晶）</p>':'')
        +'<p class="note">'+(need?'あと '+need+' 結晶必要':'残り結晶で取得できます')+'</p><button data-a="bd-next" '+(need?'disabled':'')+'>この1マスを開ける</button></div>'
    })();
    const sk=[...new Set([...Object.keys(s0),...Object.keys(s1)])].sort((a,b2)=>(s1[b2]||0)-(s1[a]||0)).map(x=>{const ic=(BD[b].concat(...Object.values(BD)).find(n=>n[6]&&n[5].startsWith(x+' +'))||[])[6]||'';
      return `<span class="chp${(s0[x]||0)!==(s1[x]||0)?' chg':''}">${ic?`<span class="ico img ${ic}"></span>`:''}${esc(x)} <b>+${s1[x]||0}</b>${(s0[x]||0)!==(s1[x]||0)?`<span class="${(s1[x]||0)>(s0[x]||0)?'up':'dn'}">(${(s1[x]||0)>(s0[x]||0)?'+':''}${(s1[x]||0)-(s0[x]||0)})</span>`:''}</span>`}).join('');
    const items=[];gBoards(g).forEach(bb=>{const cc=curOf(bb);BD[bb].forEach((n,i)=>{const a=S.open[bb].has(i),c=cc.has(i);if(a!==c)items.push(`<li><span class="${a?'up':'dn'}">${a?'開ける':'外す'}</span> ${D.bn[bb]} ${n[0]}行${n[1]}列 ${esc(n[5])}（${a?'−':'+'}${n[3]}）</li>`)})});
    const pl=g==='normal'?`${C.plans.now?'<button data-a="bd-now">現予算案</button>':''}<button data-a="bd-fut">将来案</button>`:special&&special.status!=='hold'?'<button data-a="bd-now">現予算案</button><button data-a="bd-fut">将来案</button>':'';
    const specialNextStep=special?specialNext(special,b,O):null,plusLimit=Math.min(bud,maxUsed(gBoards(g)));
    const plusDisabled=special?(special.status==='hold'||!specialNextStep||u+specialNextStep[2]>plusLimit):u>=plusLimit;
    return `<div class="card"><h4>ディーヴァニオン<span class="saved sp">${S.saved[g]?'✓ '+GROUPS.find(x=>x[0]===g)[1]+'を記憶中':gBoards(g).every(bb=>sameSet(S.open[bb],curOf(bb)))&&S.budget[g]===C.budget[g]?'未保存（公式の現在）':'この画面のみ・未保存'}</span></h4><div class="bd">
      <div class="btab">${tabs}</div>
      ${(special?!special.unlocked:!C.openBoards.includes(b))?'<p class="note"><b>この盤は未解放です。</b> 以下の現予算案・将来案は解放後の試算で、ゲームへ反映済みではありません。</p>':''}
      <div class="bud"><b>${gl}</b><span>所持 <span class="numb"><button data-a="bb" data-d="-1" aria-label="所持結晶を減らす">−</button><input type="number" data-bud="${g}" value="${bud}" aria-label="所持結晶"><button data-a="bb" data-d="1" aria-label="所持結晶を増やす">＋</button></span></span>
        <span><b class="${left<0?'dn':''}">使用 ${u}</b> ／ 残り <b class="${left<0?'dn':left>0?'up':''}">${left}</b></span><span class="bar ${left<0?'over':''}"><i style="width:${Math.min(100,bud?u/bud*100:0)}%"></i></span>
        <span>ゲーム内の余り <span class="numb"><input type="number" min="0" data-rest="${g}" value="${Math.max(0,bud-curUsed(gBoards(g)))}" aria-label="結晶の余り"></span> 個 <span class="mut">（今使っている ${curUsed(gBoards(g))} ＋ 余り ＝ 所持）</span></span>
        <button data-a="undo" ${S.undo[g]?.length?'':'disabled'}>↩ 1つ戻す</button><button data-a="bd-cur">公式の現在に戻す</button>${pl}</div>
      ${left<0?`<p class="note dn">所持を${-left}点超える試算です。実際に開けるには追加の結晶が必要です。</p>`:''}
      <div class="slb"><div class="slr"><b>結晶の合計（${GROUPS.find(x=>x[0]===g)[1]}）</b><button data-a="sl" data-t="g" data-d="-1" aria-label="合計点を減らして再配分" ${u<=0?'disabled':''}>−</button><input type="range" min="0" max="${maxUsed(gBoards(g))}" value="${u}" data-sl="g" aria-label="結晶の合計"><button data-a="sl" data-t="g" data-d="1" aria-label="合計点を増やして再配分" ${plusDisabled?'disabled':''}>＋</button><span class="slv"><b data-slv="g">${u}</b> / ${maxUsed(gBoards(g))}</span></div>
      ${gBoards(g).length>1?`<div class="slr"><b>${D.bn[b]}だけ</b><button data-a="sl" data-t="b" data-d="-1" aria-label="この盤の点数を減らして再配分">−</button><input type="range" min="0" max="${maxUsed([b])}" value="${usedB(b)}" data-sl="b" aria-label="${D.bn[b]}の結晶"><button data-a="sl" data-t="b" data-d="1" aria-label="この盤の点数を増やして再配分">＋</button><span class="slv"><b data-slv="b">${usedB(b)}</b> / ${maxUsed([b])}</span></div>`:''}
      <p class="note">スライダーと −／＋ の結果はこの端末に保存します。所持数は変わりません。スライダーでは所持数を超えて試算できます。${special?`${g==='asfel'?'PvP用途':'役割別'}の現予算案と将来案を優先し、その先は同職上位プレイヤーの採用人数が多い隣接マスから開ける試算です。火力計算のモードを切り替えても順序は変わりません。`:useStudy(gBoards(g))?'合計が現在の使用点以上なら、現予算案の付け替えを含みます。単独の盤は公式の現在から再計算します。':'公式の現在から、指定した範囲のマスを再計算します。'} 1マスずつ変えるには盤を直接タップしてください。</p></div>
      ${g==='ariel'&&!S.saved.ariel?'<p class="note">アリエルは公式の使用点を初期値にしています。余りがあれば入力してください。</p>':''}
      <div class="bd-next">${nextHTML}</div><details class="bd-all-advice"><summary>まとめて配分する（詳細）</summary>${boardAdvice(g)}</details>
      <div class="msg ${S.mcls}">${esc(S.msg)}</div>
      <div class="bgrid"><div><div class="gb" style="aspect-ratio:${W}/${H}"><svg class="ln" viewBox="0 0 100 100" preserveAspectRatio="none">${ln}</svg>${nodes}</div>
        <div class="lgd"><span>金の線＝取得中</span><span>青い光＝公式の現在から追加</span><span>赤枠＝公式の現在から外した</span><span>スキルの絵＝そのスキルLv+1（緑2結晶・青3結晶）</span><span>マス：白1／緑2／青3／橙4 結晶</span></div></div>
      <div><div data-tip>${tipHTML(b,S.hover)}</div>
        <h5 style="margin:12px 0 0">${special?(sug[0]?.planned?'選んだ手まで順に開ける':'同職の取得人数から試算した順番'):'次に開けると火力が伸びるマス'}（${D.bn[b]}）</h5><ul class="sug">${sug.map(o=>{const n=BD[b][o.i];return `<li data-sug="${o.i}" role="button" tabindex="0"><b>${special?`${o.p.length}手目${o.planned?'':'・試算'}`:`+${o.gain.toFixed(2)}%`}</b><span>${n[0]}行${n[1]}列 ${esc(n[5].replace(/;/g,'・'))}${!special&&o.p.length>1?`（道のり${o.p.length}マス）`:''}</span><small>${special?'累計':''}${o.c}結晶${o.ok?'':'・不足'}</small></li>`}).join('')||`<li class="mut" style="cursor:default">${special?.status==='hold'?'手順を保留しています':special?'全マス取得済みです':'火力に効く未取得のマスはありません'}</li>`}</ul>
        <p class="note">${special?(sug[0]?.planned?`${g==='asfel'?'PvP用途':'役割別'}で調査した追加順です。指定分の先は同職上位プレイヤーの採用人数で試算します。`:'表示中の配分に隣接するマスを、同職上位の取得人数が多い順に追加します。現予算案・将来案は上のボタンで確認できます。'):'スキルLvのマスも、そのスキルのLv別の威力と使う回数の目安で伸びを計算しています（特化が開くLv8・12・16・20をまたぐと大きく伸びます。回復・補助スキルのマスは伸び0）。'}</p>
        <h5 style="margin:12px 0 0">盤面でもらえるスキルLv（全盤面の合計）</h5><div class="chips">${sk||'<span class="mut">なし</span>'}</div>
        <h5 style="margin:12px 0 0">${GROUPS.find(x=>x[0]===g)[1]}：公式の現在との差</h5>${items.length?`<ul class="diff">${items.join('')}</ul>`:'<p class="note">変更なし</p>'}</div></div></div></div>`;
  }
  function stigAdvice(){ // 所持点数に合わせた「こう変えるとよい」
    if(!C.stigSlots||!C.stigs.some(x=>x.a))return '<div class="adv"><p>装着枠とスティグマがそろうと、自動配分を利用できます。</p></div>';
    const rec=stigRoute(S.stigBudget),items=[];let use=0;
    C.stigs.forEach(x=>{const a=C.stig_cur[x.n]||0,b=rec[x.n]||0;if(a===b)return;const d=D.stigCost[b]-D.stigCost[a];use+=d;
      const op=x.sp.slice(0,4).map((t,i)=>b>=TH[i]&&a<TH[i]?t:null).filter(Boolean),cl=x.sp.slice(0,4).map((t,i)=>a>=TH[i]&&b<TH[i]?t:null).filter(Boolean);
      items.push({d,h:`<li><span class="${b>a?'up':'dn'}">${b>a?'上げる':'下げる'}</span> <b>${esc(x.n)}</b> Lv${a} → <b>Lv${b}</b>（${d>0?'−'+d+'点 使う':'+'+(-d)+'点 戻る'}）${op.length?`<span class="mut">　開く特化: ${esc(op.join('、'))}</span>`:''}${cl.length?`<span class="mut">　閉じる特化: ${esc(cl.join('、'))}</span>`:''}</li>`})});
    items.sort((p,q)=>p.d-q.d);
    const keep=S.mode,modes=keep==='hyb'?['boss','pve']:[keep],bsN=boardStats(nowOf),sbN=skillSum(nowOf);let g=0;
    for(const m of modes){S.mode=m;g+=calc(bsN,sbN,rec,eqOf(rec)).dps/calc(bsN,sbN,C.stig_cur,eqOf(C.stig_cur)).dps}S.mode=keep;g=(g/modes.length-1)*100;
    const tot=C.stigs.reduce((t,x)=>t+D.stigCost[rec[x.n]||0],0),same=C.stigs.every(x=>(rec[x.n]||0)===(S.stig[x.n]||0)),rest=S.stigBudget-tot;
    return `<div class="adv"><h5>所持 ${S.stigBudget} 点でのおすすめ <span class="${g>0.004?'up':g<-0.004?'dn':''}">火力指数 ${g>=0?'+':''}${g.toFixed(2)}%</span> <span class="mut">（今のLvから。${tot}点使用・${rest>=0?'余り'+rest+'点':'追加'+(-rest)+'点必要'}）</span></h5>
      <p class="note">取得済みの技から最大${C.stigSlots}枠を使います。${keep==='hyb'?'組み合わせ欄と同じ育成順で配分します。':'この用途の火力指数を優先して点数を調整します。'}</p>
      ${items.length?`<ol class="advl">${items.map(x=>x.h).join('')}</ol><p class="note">下げるもの（点が戻る）を先に、上げるものを後に行います。</p>`:'<p class="note">今のLvのままがおすすめです。</p>'}
      <button data-a="st-rec" ${same?'disabled':''}>${same?'✓ このおすすめを表示中':'このおすすめにする'}</button></div>`}
  function stigHTML(){
    const tot=Object.values(S.stig).reduce((s,lv)=>s+D.stigCost[lv],0),left=S.stigBudget-tot;
    const sdesc=(n,lv)=>{const d=(D.sdesc[C.cls]||{})[n];if(!d)return'';let i=-1;return d.t.replace(/\d+(?:\.\d+)?/g,m=>{i++;const q=d.v[i];return q?String(q[Math.min(q.length,Math.max(1,lv))-1]):m})};
    const ord=C.stigs.map((s,ix)=>ix).sort((a,b)=>{const k=i=>(C.stig_cur[C.stigs[i].n]>0?0:(C.stig_plan[C.stigs[i].n]>0?1:(C.stigs[i].a?2:3)));return k(a)-k(b)||a-b});
    const cards=ord.map(ix=>{const s=C.stigs[ix],lv=S.stig[s.n],cur=C.stig_cur[s.n],next=TH.find(t=>t>lv&&t<=20);
      const sp=s.sp.slice(0,4).map((t,i)=>`<li class="${lv>=TH[i]?'on':'off'}"><i>${TH[i]}</i><span>${esc(t)}</span></li>`).join('');
      const pill=lv!==cur?`<span class="lvp chg">${cur} → ${lv}</span>`:`<span class="lvp ${lv===0?'zero':''}">Lv ${lv}</span>`;
      return `<div class="sg sgc ${lv!==cur?'chg':''} ${lv===0?'off':''}"><div class="sgh">${s.ic?`<span class="ico img ${s.ic}"></span>`:'<span class="ico s fb">'+esc(s.n[0])+'</span>'}<div class="sgt"><b>${esc(s.n)}</b>${pill}${s.a?'':'<span class="tg">未取得</span>'}</div></div>
        <p class="sgd">${esc(sdesc(s.n,lv))}</p><ul class="sgsp">${sp}</ul>
        <div class="row"><button data-a="st" data-ix="${ix}" data-d="-1" aria-label="${esc(s.n)}のLvを下げる" ${lv<=0?'disabled':''}>−</button><input type="range" min="0" max="20" step="1" value="${lv}" data-st="${ix}" aria-label="${esc(s.n)}のLv"><button data-a="st" data-ix="${ix}" data-d="1" aria-label="${esc(s.n)}のLvを上げる" ${lv>=20?'disabled':''}>＋</button></div>
        <div class="ticks"><span>0</span><span>5</span><span>10</span><span>15</span><span>20</span></div>
        <div class="nx">${D.stigCost[lv]}点${lv!==cur?`（公式の現在 Lv${cur}・${D.stigCost[lv]-D.stigCost[cur]>=0?'+':''}${D.stigCost[lv]-D.stigCost[cur]}点）`:''}${next?`　次：Lv${next}の特化まで あと${D.stigCost[next]-D.stigCost[lv]}点`:''}</div></div>`}).join('');
    const preview=C.stigs.some(x=>!x.a&&S.stig[x.n]>0),trial=stigTrial(),used0=stigUsed0(),belowCurrent=S.stigBudget<used0,gameRest=Math.max(0,C.budget.stig-used0);
    const savedLabel=preview?'未取得分は一時試算':S.stigSaved?(trial?'✓ 試算を記憶中':'✓ 記憶中'):S.stigStale?'以前の保存は保留（公式の現在）':'未保存（公式の現在）';
    return `<div class="card"><h4>スティグマ<span class="saved sp">${savedLabel}</span></h4><div class="bd">
      <div class="bud"><span>${belowCurrent?'試算予算':'所持'} <span class="numb"><button data-a="stb" data-d="-1" aria-label="所持スティグマポイントを減らす">−</button><input type="number" data-bud="stig" value="${S.stigBudget}" aria-label="所持スティグマポイント"><button data-a="stb" data-d="1" aria-label="所持スティグマポイントを増やす">＋</button></span></span>
      <span><b class="${left<0?'dn':''}">使用 ${tot}</b> ／ 残り <b class="${left<0?'dn':left>0?'up':''}">${left}</b></span><span class="bar ${left<0?'over':''}"><i style="width:${Math.min(100,S.stigBudget?tot/S.stigBudget*100:0)}%"></i></span>
      <span>ゲーム内の余り <span class="numb"><input type="number" min="0" data-rest="stig" value="${belowCurrent?gameRest:Math.max(0,S.stigBudget-used0)}" aria-label="スティグマの余りポイント"></span> 点 <span class="mut">（今使っている ${used0} ＋ 余り ＝ ゲーム内の所持${belowCurrent?'。表示中は試算予算':''}）</span></span>
      <button data-a="st-cur">公式の現在に戻す</button><button data-a="st-plan">推奨にする</button></div>
      ${stigAdvice()}
      <div class="slb"><div class="slr"><b>スティグマの点数</b><button data-a="ssl" data-d="-1" aria-label="点数を1減らしておすすめ配分">−</button><input type="range" min="0" max="${stigMax}" value="${Math.min(stigMax,S.stigBudget)}" data-sl="s" aria-label="スティグマの点数"><button data-a="ssl" data-d="1" aria-label="点数を1増やしておすすめ配分" ${S.stigBudget>=stigMax?'disabled':''}>＋</button><span class="slv"><b data-slv="s">${S.stigBudget}</b> 点</span></div>
      <p class="note">自動配分は解放済みの枠と取得済みの技が対象です。「所持」や「ゲーム内の余り」でも配分をすぐ再計算します。個別のLvは将来の装着も試せます。未取得の技の変更は再読み込みで解除されます。</p></div>
      <p class="note">スライダーか −／＋ でLvを変えます。Lv5・10・15・20で特化が1つずつ開きます（番号の付いた行が明るくなります）（点数：Lv1〜5は1点、6〜10は2点、11〜15は4点、16〜20は8点）。Lvを変えていない間は公式情報室の装着中スティグマ、変更後はLv1以上の技（解放済みの${C.stigSlots}枠を超える場合はLvの高い順）を火力指数に反映します。指数100の基準は「公式の現在Lvと装着状態」です。</p>
      <div class="sgs">${cards}</div></div></div>`;
  }
  function render(keep){
    const y=window.scrollY,ae=document.activeElement,fk=ae&&root.contains(ae)?(ae.dataset.in?'[data-in="'+ae.dataset.in+'"]':ae.dataset.en?'[data-en="'+ae.dataset.en+'"]':ae.dataset.st?'[data-st="'+ae.dataset.st+'"]':ae.dataset.bud?'[data-bud="'+ae.dataset.bud+'"]':null):null;
    root.innerHTML=`<div class="pl">${dpsHTML()}${boardHTML()}${stigHTML()}<p class="note">調整はこの端末のブラウザに保存します（スティグマ／通常盤／アリエル／アスフェル／マルクタン／計算の前提を別々に記憶）。おすすめのページは変わりません。</p></div>`;
    const det=root.querySelector('details');if(det&&S.detOpen)det.open=true;if(det)det.addEventListener('toggle',()=>S.detOpen=det.open);
    kick();
    window.scrollTo(0,y);if(fk){const el=root.querySelector(fk);if(el){el.focus();if(el.type==='number'){try{el.select()}catch(e){}}}}
  }
  function live(k,act){ // 画面の一部だけ書き換える（操作中のスライダーは残す）
    const tmp=document.createElement('div');tmp.innerHTML=`<div class="pl">${dpsHTML()}${boardHTML()}${stigHTML()}</div>`;
    const cs=root.querySelectorAll('.pl > .card'),ns=tmp.querySelectorAll('.pl > .card');if(cs.length<3)return render();
    const d0=cs[0].querySelector('details'),op=d0&&d0.open;cs[0].innerHTML=ns[0].innerHTML;const d1=cs[0].querySelector('details');if(d1){d1.open=!!op;d1.addEventListener('toggle',()=>S.detOpen=d1.open)}
    const sw=(ci,sel)=>{const a=cs[ci].querySelector(sel),b=ns[ci].querySelector(sel);if(a&&b){a.innerHTML=b.innerHTML;a.className=b.className}};
    const ci=(k==='s'||k==='st')?2:1;(k==='s'?['h4','.bud','.adv','.sgs']:k==='st'?['h4','.bud','.adv']:['h4','.btab','.bud','.bd-next','.bd-all-advice','.msg','.gb','.bgrid > div:last-child']).forEach(x=>sw(ci,x));
    if(k==='st'){const oc=cs[2].querySelectorAll('.sg'),nc=ns[2].querySelectorAll('.sg');oc.forEach((o,i)=>{const n=nc[i];if(!n)return;o.className=n.className;['.sgh','.sgd','.sgsp','.nx'].forEach(x=>{const a=o.querySelector(x),b=n.querySelector(x);if(a&&b)a.innerHTML=b.innerHTML});
      const r0=o.querySelector('input[type=range]'),r1=n.querySelector('input[type=range]');if(r0&&r1&&r0!==act)r0.value=r1.value;o.querySelectorAll('.row button').forEach((bt,j)=>{bt.disabled=n.querySelectorAll('.row button')[j].disabled})})}
    cs[ci].querySelectorAll('[data-sl]').forEach(el=>{const n=ns[ci].querySelector('[data-sl="'+el.dataset.sl+'"]');if(n&&el!==act){el.max=n.max;el.value=n.value}});
    cs[ci].querySelectorAll('[data-slv]').forEach(el=>{const n=ns[ci].querySelector('[data-slv="'+el.dataset.slv+'"]');if(n)el.textContent=n.textContent});
  }
  function kick(){ // 調整タブが見えている時に、おすすめ順を裏で計算して提案を表示する
    if(S.pre||specialPlan([S.b]))return;
    S.pre=1;
    setTimeout(()=>{
      S.pre=0;
      if(!root.offsetParent||S.drag||specialPlan([S.b]))return;
      const bl=gBoards(grpOf(S.b));
      if(!S.seq[bl.join(',')]){
        route(bl);
        if(!root.contains(document.activeElement)||document.activeElement.tagName!=='INPUT')render()
      }
    },400)
  }
  window.addEventListener('hashchange',()=>{const b=hashBoard();if(b){S.b=b;S.hover=null;S.hl=null;render()}else setTimeout(kick,200)});
  document.getElementById(k).querySelectorAll('[data-show-board]').forEach(link=>{
    link.addEventListener('click',()=>{
      S.b=Number(link.dataset.showBoard);S.hover=null;S.hl=null;S.msg='';store(KEY('view'),{b:S.b});render()
    })
  });
  root.addEventListener('keydown',e=>{
    const row=e.target.closest('[data-sug]');
    if(row&&(e.key==='Enter'||e.key===' ')){e.preventDefault();row.click()}
  });
  root.addEventListener('click',e=>{
    const nd=e.target.closest('.nd');if(nd&&root.contains(nd)){S.hover=+nd.dataset.i;clickNode(S.b,+nd.dataset.i);render();return}
    const sg=e.target.closest('[data-sug]');
    if(sg){
      const i=+sg.dataset.sug;
      // 特別盤では、選んだ手までの累計費用と実際に開けるマスを一致させる。
      const ordered=specialPlan([S.b])?suggestions(S.b).find(x=>x.i===i)?.p:null;
      if(ordered===undefined)return;
      S.hover=i;clickNode(S.b,i,ordered);render();return
    }
    const bt=e.target.closest('button');if(!bt||bt.disabled)return;const a=bt.dataset.a,d=+bt.dataset.d||0,g=grpOf(S.b);
    if(a==='tab'){S.b=+bt.dataset.b;S.hover=null;S.hl=null;S.msg='';store(KEY('view'),{b:S.b})}
    else if(a==='mode'){S.mode=bt.dataset.m;save('calc')}
    else if(a==='calc-reset'){del(KEY('calc'));loadGroup('calc')}
    else if(a==='bd-next'){
      const next=firstSuggestedStep(suggestions(S.b),S.open[S.b],i=>nbs(S.b,i),i=>cost(S.b,i),S.budget[g]-used(g));
      if(next&&!next.need){S.hover=next.i;clickNode(S.b,next.i,[next.i])}
    }
    else if(a==='bb'){pushUndo();S.budget[g]=Math.max(0,S.budget[g]+d);save(g)}
    else if(a==='sl'){
      pushUndo();
      const group=bt.dataset.t==='g',bl=group?gBoards(g):[S.b];
      const before=bl.map(b=>S.open[b]);
      stepUsed(bl,d);
      const added=bl.reduce((n,b,i)=>n+[...S.open[b]].filter(q=>!before[i].has(q)).length,0);
      const removed=bl.reduce((n,b,i)=>n+[...before[i]].filter(q=>!S.open[b].has(q)).length,0);
      if(save(g)){S.msg=added+removed?'再配分しました（追加 '+added+'マス・解除 '+removed+'マス／使用 '+used(g)+'点）':'使用点と盤面に変更はありません';S.mcls='ok'}
    }
    else if(a==='st-rec'){S.stig=stigRoute(S.stigBudget);save('stig')}
    else if(a==='bd-rec'){pushUndo();const R=recOpen(gBoards(g),S.budget[g]);gBoards(g).forEach(b=>S.open[b]=R.O[b]);if(save(g)){S.msg='所持 '+S.budget[g]+' 個でのおすすめにしました';S.mcls='ok'}}
    else if(a==='ssl'){S.stigBudget=Math.max(0,S.stigBudget+d);S.stig=stigRoute(S.stigBudget);save('stig')}
    else if(a==='undo'){undoBoard(g)}
    else if(a==='bd-cur'){pushUndo();del(KEY(g));loadGroup(g);S.msg='公式の現在に戻しました';S.mcls='ok'}
    else if(a==='bd-now'||a==='bd-fut'){pushUndo();const special=specialPlan(gBoards(g));if(special){const o=new Set(special.now);if(a==='bd-fut')special.future.forEach(i=>o.add(i));S.open[S.b]=o}else{const p=C.plans[a==='bd-now'?'now':'fut'];gBoards(g).forEach(x=>S.open[x]=new Set(p[x]))}if(save(g)){S.msg=(a==='bd-now'?'現予算案':'将来案')+'を読み込みました';S.mcls='ok'}}
    else if(a==='st'){const n=C.stigs[+bt.dataset.ix].n;S.stig[n]=Math.max(0,Math.min(20,S.stig[n]+d));save('stig')}
    else if(a==='stb'){S.stigBudget=Math.max(0,Math.min(stigMax,S.stigBudget+d));S.stig=stigRoute(S.stigBudget);save('stig')}
    else if(a==='st-cur'){del(KEY('stig'));loadGroup('stig')}
    else if(a==='st-plan'){S.stig=Object.assign({},C.stig_plan);save('stig')}
    else return;
    render();
  });
  root.addEventListener('input',e=>{const t=e.target;
    if(t.dataset.sl){const k=t.dataset.sl; // 動かしている間も反映（スライダー自体は作り直さない）
      if(k==='s'){S.stigBudget=+t.value;S.stig=stigRoute(S.stigBudget);save('stig')}
      else{const g=grpOf(S.b),bl=k==='g'?gBoards(g):[S.b];if(!S.drag){S.drag=1;pushUndo()}setUsed(bl,+t.value);saveSlider(g);S.hl=null;S.hover=null}
      live(k,t);return}
    if(t.dataset.st!=null){const n=C.stigs[+t.dataset.st].n;S.stig[n]=+t.value;save('stig');live('st',t)}
  });
  root.addEventListener('change',e=>{const t=e.target;
    if(t.dataset.st!=null){render();return}
    if(t.dataset.rest){const v=Math.max(0,Math.round(+t.value||0));if(t.dataset.rest==='stig'){S.stigBudget=stigUsed0()+v;S.stig=stigRoute(S.stigBudget);save('stig')}else{const g=t.dataset.rest;pushUndo();S.budget[g]=curUsed(gBoards(g))+v;save(g)}render();return}
    if(t.dataset.sl==='g'||t.dataset.sl==='b'){const g=grpOf(S.b),bl=t.dataset.sl==='g'?gBoards(g):[S.b];if(!S.drag)pushUndo();S.drag=0;setUsed(bl,+t.value);saveSlider(g);S.hl=null;render();return}
    if(t.dataset.sl==='s'){S.stigBudget=+t.value;S.stig=stigRoute(S.stigBudget);save('stig');render();return}
    if(t.dataset.in){S.inp[t.dataset.in]=t.value===''?0:+t.value;save('calc');render()}
    else if(t.dataset.en){S.inp.enemy[EM()][t.dataset.en]=t.value===''?0:+t.value;save('calc');render()}
    else if(t.dataset.bud){const v=Math.max(0,Math.round(+t.value||0));if(t.dataset.bud==='stig'){S.stigBudget=v;S.stig=stigRoute(S.stigBudget);save('stig')}else{pushUndo();S.budget[t.dataset.bud]=v;save(t.dataset.bud)}render()}
  });
  root.addEventListener('mouseover',e=>{const nd=e.target.closest('.nd');if(!nd||!root.contains(nd))return;const i=+nd.dataset.i;if(S.hover===i)return;S.hover=i;const t=root.querySelector('[data-tip]');if(t)t.innerHTML=tipHTML(S.b,i)});
  render();
});
})();
'''
ED.JS = JS

def main(path):
    SITE.NODE_CSS = SITE.NODE_CSS + CSS
    out = SITE.post(SITE.page())
    out = out.replace('<section class="pn" id="rules">', RP.RESEARCH_HTML + '<section class="pn" id="rules">', 1)
    chk('id="research"' in out, '再リサーチの節を追加')
    chk('id="season2"' in out and out.count('class="season-note"') == len(STATE), 'シーズン2の根拠とキャラ別の変更点を表示')
    for key in ('nime', 'nimeya'):
        st = STATE[key]
        for label, total in [('現在', st['n0']), ('現予算案', st['n1']),
                             ('将来案', st['n1'] + st['fut']['addcost'])]:
            chk(f'<th>{st["C"]["name"]}<br>{label} {total}点</th>' in out,
                f'{key} 比較表の{label}と使用点が一致')
    for k in STATE:
        for pu, _ in SITE.PURP2: chk(f'data-key="aion2guide:v1:{k}:chk:{pu}"' in out, f'{k} {pu} スキルカード')
        chk(f'id="{k}-mob"' not in out and f'#{k}-mob' not in out, f'{k} 雑魚狩りの単独プリセットは無し')
    chk(out.count('<article class="char view"') == len(STATE), f'キャラ詳細 {len(STATE)}件')
    chk(len(re.findall(r'<span class="ico( p| s)?">', out)) == 0, 'スキルアイコンはすべて画像')
    chk(0 < STATE['nimeya']['fut']['addcost'] <= RP.EXTRA['nimeya'], f"にめーや将来案の追加 {STATE['nimeya']['fut']['addcost']}（{RP.EXTRA['nimeya']}以内）")
    a_ = '未取得のスティグマ（下表の※）は入手が必要です。'
    chk(a_ in out, '表層PvPの注記を差し替え'); out = out.replace(a_, '装着は取得済みのスティグマだけで組んでいます。')
    for k in STATE:
        acq = {x['name'] for x in STATE[k]['eq']['skill']['skillList'] if x['category'] == 'Dp' and x.get('acquired')}
        chk(set(STATE[k]['C']['equip']['pvp']) <= acq, f'{k} 表層PvPの装着はすべて取得済み')
    out = out.replace('取得済みマスの合計は申告（366／356／366／324、アスフェル36）と一致。', '取得済みマスの合計（通常盤）は ' + '／'.join(str(STATE[k]['n0']) for k in STATE) + '。')
    FIX = [
     ('Nyrneia・あーぜまのスティグマ点数の申告値と表示Lvの差の理由。', '未使用のスティグマ点は公式プロフィールでは分からないため、育成プランで入力する。'),
     ('このページの特化とマクロは、現行の日本版スキル効果と用途からの提案。', 'このページの特化とマクロは、現行の日本版スキル効果と用途、各職ガイド（再リサーチ）からの提案。'),
     ('上位者 2026-11-28 23:4x〜23:58（日本時間）。', '上位者 2026-11-28 23:4x〜23:58（日本時間）、再リサーチ（各職ガイド・計算式・スキルのLv別データ） 2026-11-29。'),
     ('攻略の傾向: Inven', '各職ガイド（再リサーチ）: aion2-guides.info（2026-11-27更新）、aion2.gaming.tools のエンドゲームビルド<br>スキル・スティグマのLv別の威力と再使用時間、スキルアイコン・盤面の画像: aion2.gaming.tools のスキル詳細ページ、公式の配信画像<br>ダメージ計算式: kanonxo「Aion 2 PVE Guide」、aion2maps「How damage works」、Xの紹介投稿（2026-11-28）<br>攻略の傾向: Inven'),
    ]
    for a, b in FIX:
        chk(a in out, f'共通の資料の更新: {a[:18]}…'); out = out.replace(a, b)
    _ft = open('fetched.txt', encoding='utf-8').read().strip() if os.path.exists('fetched.txt') else ''
    if _ft:
        out = out.replace('2026-11-28 20:31', _ft); chk('2026-11-28 20:31' not in out, f'公式データの取得日時を {_ft} に更新')
    out = out.replace('ビルドガイド（2026-11-28）</title>', f'ビルドガイド（{(_ft or "2026-11-29")[:10]}更新）</title>')
    chk(out.count('id="updBtn"') == 1 and 'id="updCfg"' in out, '更新ボタンと設定を表示')
    chk(out.count('class="pn gp"') == len(STATE), '育成プランの欄が全キャラにある')
    # JS内の動的なリンク文字列と、配信する静的なHTMLのリンクを区別する。
    markup = re.sub(r'<script\b[^>]*>.*?</script>', '', out, flags=re.S)
    ids = re.findall(r'\sid="([^"]+)"', markup)
    hrefs = set(re.findall(r'\shref="#([^"]+)"', markup))
    chk(len(ids) == len(set(ids)), f'id重複なし（{len(ids)}件）')
    chk(hrefs <= set(ids), f'ページ内リンク {len(hrefs)}件（欠け {sorted(hrefs - set(ids))}）')
    chk(SITE.offline_assets(out), '外部読み込みなし（オフライン可）')
    chk(out.count('<div data-conditions>') == 3, '組み合わせ・装備・ペットの実測条件を共有')
    for k in STATE:
        chk(f'id="{k}-combo"' in out and f'href="#{k}-combo"' in out, f'{k} 組み合わせ欄へのリンク')
        sel = RP.SEL[k]
        slots = STATE[k]['C']['stig_slots']
        expected = min(slots, len(RP.ACQUIRED[k]), sel['budget'])
        chk(len(sel['stg']) == expected and sel['used'] <= sel['budget'], f'{k} 所持点内で{expected}枠を装着')
    open(path, 'w', encoding='utf-8').write(out)
    chk('未取得のスティグマ（下表の※）' not in out, '書き出し後に古い文言が残っていない')
    open('checks.txt', 'w', encoding='utf-8').write('\n'.join(CHECKS))
    ng = [c for c in CHECKS if c.startswith('NG')]
    sys.stdout.reconfigure(encoding='utf-8')
    print('NG', len(ng), 'of', len(CHECKS), 'size', len(out)); [print(c) for c in ng]

if __name__ == '__main__':
    main(sys.argv[1])
