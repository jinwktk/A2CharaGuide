# -*- coding: utf-8 -*-
# 調整タブ: スティグマLvとディーヴァニオンを −＋ で増減し、localStorage に記憶する
import json, re, sys
sys.path.insert(0, '.')
import design as D
from gen import STATE, E, chk, CHECKS
from bd import COST, eff, BN
from gdata import STIG, STIG_COST

GL = {'Common': 'N', 'Rare': 'R', 'Legend': 'L', 'Unique': 'U', 'None': ''}

def build_data():
    boards, chars = {}, {}
    for k, st in STATE.items():
        C = st['C']; cls = C['cls']; B = st['B']
        if cls not in boards:
            boards[cls] = {}
            for b in range(1, 8):
                nodes = sorted(B[b].items())
                boards[cls][b] = [[r, c, GL[n['grade']], COST[n['grade']],
                                   2 if n['type'] == 'Start' else 1 if (n['type'] == 'SkillLevel' or n['grade'] == 'Unique') else 0,
                                   eff(n)] for (r, c), n in nodes]
        idx = {b: {(x[0], x[1]): i for i, x in enumerate(boards[cls][b])} for b in range(1, 8)}
        # 同じ職の盤は同一であることを確認
        for b in range(1, 8):
            chk(all((r, c) in idx[b] and boards[cls][b][idx[b][(r, c)]][5] == eff(n) for (r, c), n in B[b].items()), f'{k} 盤{b} 職共通データと一致')
        ix = lambda S: {b: sorted(idx[b][p] for p in S[b]) for b in range(1, 8)}
        plans = {'cur': ix(st['S0'])}
        if st['pnow']: plans['now'] = ix(st['S1'])
        plans['fut'] = ix(st['fut']['S'])
        dp = [s for s in st['eq']['skill']['skillList'] if s['category'] == 'Dp']
        stigs = [dict(n=s['name'], a=1 if s.get('acquired') else 0, sp=STIG.get(cls, {}).get(s['name'], [])) for s in dp]
        chars[k] = dict(name=C['name'], cls=cls, plans=plans,
                        budget=dict(normal=C['declared']['normal'], asfel=C['declared']['asfel'], ariel=st['ariel'],
                                    marchutan=st['marchutan'], stig=st['st0']),
                        stigs=stigs, stig_cur={s['name']: s['skillLevel'] for s in dp},
                        stig_plan={s['name']: C['stig_plan'].get(s['name'], s['skillLevel']) for s in dp})
    return dict(boards=boards, chars=chars, bn=BN, stigCost=[STIG_COST[i] for i in range(21)])

def edit_section(k):
    C = STATE[k]['C']
    return (f'<section class="preset p-edit" id="{k}-edit"><header class="ph"><span class="pic">✎</span><div><small>{E(C["name"])}</small><h3>調整（−＋で増減・自動で記憶）</h3></div></header>'
            f'<div class="ed" data-k="{k}"><p class="note">この端末のブラウザに保存します（スティグマ／通常盤／アリエル／アスフェル／マルクタンを別々に記憶）。上のおすすめ表は変わりません。</p></div></section>')

_orig_char_page = D.char_page
def char_page(k):
    html_ = _orig_char_page(k)
    html_ = html_.replace('<span>▦</span>盤面</a>', f'<span>▦</span>盤面</a><a class="seg" href="#{k}-edit"><span>✎</span>調整</a>', 1)
    return html_.replace('\n</article>', edit_section(k) + '\n</article>')
D.char_page = char_page
D.G.char_page = char_page

CSS = r'''
.ed{padding:6px 16px 16px}.ed h5{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:16px 0 8px}
.ed .grp{border:1px solid var(--line);border-radius:12px;padding:8px 12px 12px;margin:10px 0;background:var(--hd)}
.ed .bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;font-size:.86rem}
.ed .meter{font-weight:800}.ed .over{color:var(--rm)}.ed .left{color:var(--add)}
.ed button{font:inherit;cursor:pointer;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:8px;padding:4px 10px}
.ed button:hover:not(:disabled){border-color:var(--c)}.ed button:disabled{opacity:.35;cursor:not-allowed}
.ed .pm{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--card)}
.ed .pm button{border:0;border-radius:0;width:38px;height:34px;padding:0;font-size:1.15rem;font-weight:800}
.ed .pm button.m{color:var(--rm)}.ed .pm button.p{color:var(--add)}
.ed .pm b{min-width:40px;text-align:center;font-size:.95rem}
.ed table.stg{min-width:520px}.ed table.stg td{vertical-align:middle}
.ed tr.chd td{background:color-mix(in srgb,var(--c) 12%,transparent)!important}
.ed .was{color:var(--mut);font-size:.76rem;margin-left:4px}
.ed .btabs{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.ed .btabs button.on{background:var(--c);color:#fff;border-color:var(--c)}
.ed .btabs .sep{width:1px;background:var(--line);margin:0 4px}
.ed .bwrap{display:grid;grid-template-columns:minmax(280px,520px) 1fr;gap:12px;align-items:start}
@media(max-width:760px){.ed .bwrap{grid-template-columns:1fr}}
.ed svg.board g{cursor:pointer}.ed svg.board .sel rect{stroke:var(--c);stroke-width:3}
.ed svg.board .ad2 rect{fill:var(--add)}.ed svg.board .ad2 text{fill:#fff}
.ed svg.board .rm2 rect{fill:var(--cl);stroke:var(--rm);stroke-width:2;stroke-dasharray:3 2}.ed svg.board .rm2 text{fill:var(--rm)}
.ed .info{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--card);font-size:.86rem}
.ed .info .act{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}.ed .info .act button{padding:8px 14px;font-weight:800}
.ed .info .why{color:var(--rm);font-size:.78rem;margin-top:6px}
.ed ul.diff{list-style:none;padding:0;margin:8px 0 0;font-size:.82rem;display:grid;gap:4px}
.ed ul.diff li{padding:4px 8px;border-radius:8px;background:var(--card);border:1px solid var(--line)}
@media(max-width:640px){.ed table.stg{min-width:0}.ed table.stg th:nth-child(5),.ed table.stg td:nth-child(5){display:none}.ed table.stg tbody th{white-space:normal}.ed{padding:4px 10px 12px}}
.ed .saved{font-size:.76rem;color:var(--mut)}.ed .saved.err{color:var(--rm)}
'''

JS = r'''
(function(){
const D=JSON.parse(document.getElementById('aion-data').textContent);
const NUM='①②③④⑤',TH=[5,10,15,20,25];
const GROUPS=[['normal','通常（ネザカン〜トリニエル）',[1,2,3,4]],['ariel','アリエル',[5]],['asfel','アスフェル',[6]],['marchutan','マルクタン',[7]]];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function store(key,val){try{if(val===undefined){const v=localStorage.getItem(key);return v?JSON.parse(v):null}localStorage.setItem(key,JSON.stringify(val));return true}catch(e){return false}}
function del(key){try{localStorage.removeItem(key)}catch(e){}}
document.querySelectorAll('.ed').forEach(root=>{
  const k=root.dataset.k,C=D.chars[k],BD=D.boards[C.cls];
  const KEY=g=>'aion2guide:v1:'+k+':'+g;
  const S={sel:{b:1,i:-1},msg:''};
  // ---- 状態の読み込み（グループ別） ----
  function loadGroup(g){
    const sv=store(KEY(g));
    if(g==='stig'){S.stig=Object.assign({},C.stig_cur,sv&&sv.lv||{});S.stigBudget=sv&&sv.budget!=null?sv.budget:C.budget.stig;S.stigSaved=!!sv;return}
    const bs=GROUPS.find(x=>x[0]===g)[2];
    S.open=S.open||{};
    bs.forEach(b=>{S.open[b]=new Set(sv&&sv.open&&sv.open[b]?sv.open[b]:C.plans.cur[b])});
    S.budget=S.budget||{};S.budget[g]=sv&&sv.budget!=null?sv.budget:C.budget[g];
    S.saved=S.saved||{};S.saved[g]=!!sv;
  }
  ['stig','normal','ariel','asfel','marchutan'].forEach(loadGroup);
  function save(g){
    let ok;
    if(g==='stig')ok=store(KEY(g),{lv:S.stig,budget:S.stigBudget});
    else{const o={};GROUPS.find(x=>x[0]===g)[2].forEach(b=>o[b]=[...S.open[b]].sort((a,b)=>a-b));ok=store(KEY(g),{open:o,budget:S.budget[g]})}
    if(g==='stig')S.stigSaved=ok;else S.saved[g]=ok;
    S.msg=ok?'':'この環境ではブラウザ保存が使えません（ページを閉じると消えます）';
  }
  const grpOf=b=>b<=4?'normal':b===5?'ariel':b===6?'asfel':'marchutan';
  const gBoards=g=>GROUPS.find(x=>x[0]===g)[2];
  // ---- 盤面の計算 ----
  const pos=(b,i)=>[BD[b][i][0],BD[b][i][1]];
  const idxMap={};for(const b in BD){idxMap[b]={};BD[b].forEach((n,i)=>idxMap[b][n[0]+','+n[1]]=i)}
  const nbs=(b,i)=>{const[r,c]=pos(b,i);return[[r-1,c],[r+1,c],[r,c-1],[r,c+1]].map(q=>idxMap[b][q[0]+','+q[1]]).filter(x=>x!==undefined)};
  const used=g=>gBoards(g).reduce((s,b)=>s+[...S.open[b]].reduce((t,i)=>t+(BD[b][i][4]===2?0:BD[b][i][3]),0),0);
  function connectedWithout(b,rm){
    const O=S.open[b],start=[...O].find(i=>BD[b][i][4]===2);if(start===undefined)return true;
    const seen=new Set([start]),st=[start];
    while(st.length){const i=st.pop();for(const j of nbs(b,i))if(j!==rm&&O.has(j)&&!seen.has(j)){seen.add(j);st.push(j)}}
    return seen.size===O.size-(O.has(rm)?1:0);
  }
  function canAdd(b,i){if(S.open[b].has(i))return'取得済み';if(!nbs(b,i).some(j=>S.open[b].has(j)))return'取得済みのマスと上下左右でつながっていません';return''}
  function canRm(b,i){if(!S.open[b].has(i))return'未取得';if(BD[b][i][4]===2)return'中央（開始）は外せません';if(!connectedWithout(b,i))return'外すとその先のマスが中央からつながらなくなります（先に末端から外す）';return''}
  function skillSum(g,which){const m={};gBoards(g).forEach(b=>{const O=which==='cur'?new Set(C.plans.cur[b]):S.open[b];O.forEach(i=>{const n=BD[b][i];if(n[4]===1){(n[5]||'').split(';').forEach(e=>{const x=e.match(/^(.+) \+(\d+)$/);if(x&&!/%/.test(e))m[x[1]]=(m[x[1]]||0)+ +x[2]})}})});return m}
  // ---- 描画 ----
  function pm(act,val,dm,dp){return `<span class="pm"><button class="m" data-a="${act}" data-d="-1" ${dm?'disabled':''} aria-label="減らす">−</button><b>${val}</b><button class="p" data-a="${act}" data-d="1" ${dp?'disabled':''} aria-label="増やす">＋</button></span>`}
  function stigHTML(){
    const tot=Object.values(S.stig).reduce((s,lv)=>s+D.stigCost[lv],0),left=S.stigBudget-tot;
    const rows=C.stigs.map((s,ix)=>{const lv=S.stig[s.n],cur=C.stig_cur[s.n],pl=C.stig_plan[s.n];
      const sp=s.sp.map((t,i)=>lv>=TH[i]?`<span class="chip n${i+1}"><i>${NUM[i]}</i>${esc(t)}</span>`:'').join('');
      const next=TH.find(t=>t>lv);
      return `<tr class="${lv!==cur?'chd':''}"><th scope="row">${esc(s.n)}${s.a?'':'<small class="tag-off">未取得</small>'}</th>
      <td>${pm('st:'+ix,lv,lv<=0,lv>=20)}${lv!==cur?`<span class="was">現在${cur}</span>`:''}</td>
      <td class="c">${D.stigCost[lv]}</td><td class="sm">${sp||'<span class="mut">—</span>'}${next&&next<=20?`<div class="mut">次: Lv${next}で${NUM[TH.indexOf(next)]}（あと${D.stigCost[next]-D.stigCost[lv]}点）</div>`:''}</td>
      <td class="c mut">${pl}</td></tr>`}).join('');
    return `<div class="grp"><h5>スティグマ</h5><div class="bar"><span>所持 ${pm('stb',S.stigBudget,S.stigBudget<=0,false)}</span>
      <span class="meter ${left<0?'over':''}">使用 ${tot} ／ 残り ${left}${left<0?'（超過）':''}</span>
      <button data-a="st-cur">公式の現在に戻す</button><button data-a="st-plan">推奨にする</button>
      <span class="saved">${S.stigSaved?'✓ 記憶中':'未保存（公式の現在値）'}</span></div>
      <div class="tw" style="margin-top:8px"><table class="stg"><thead><tr><th>スティグマ</th><th>Lv</th><th>累計点</th><th>開いている特化</th><th>推奨Lv</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
  }
  function svg(b){
    const cs=22,pad=18,W=pad+15*cs+4,cur=new Set(C.plans.cur[b]),O=S.open[b];let o=`<svg viewBox="0 0 ${W} ${W}" class="board">`;
    for(let i=0;i<15;i++)o+=`<text x="${pad+i*cs+cs/2}" y="12" class="ax">${i+1}</text><text x="8" y="${pad+i*cs+cs/2+4}" class="ax">${i+1}</text>`;
    BD[b].forEach((n,i)=>{const x=pad+(n[1]-1)*cs,y=pad+(n[0]-1)*cs;let cl,lab=n[2];
      if(n[4]===2){cl='st';lab='★'}else if(O.has(i)&&!cur.has(i))cl='ad2';else if(!O.has(i)&&cur.has(i)){cl='rm2';lab='×'}else cl=O.has(i)?'op':'cl';
      if(n[4]===1)cl+=' sk';if(S.sel.b===b&&S.sel.i===i)cl+=' sel';
      o+=`<g class="${cl}" data-i="${i}"><rect x="${x+1}" y="${y+1}" width="${cs-2}" height="${cs-2}" rx="3"/><text x="${x+cs/2}" y="${y+cs/2+4}">${lab}</text><title>${n[0]}行${n[1]}列 ${esc(n[5]||'開始')}</title></g>`});
    return o+'</svg>';
  }
  function infoHTML(b){
    const i=S.sel.b===b?S.sel.i:-1;
    if(i<0)return '<div class="info"><b>マスをタップ</b>すると効果が表示され、ここの −／＋ で外す・開けるができます。</div>';
    const n=BD[b][i],ra=canAdd(b,i),rr=canRm(b,i),g=grpOf(b),left=S.budget[g]-used(g);
    const over=!ra&&n[3]>left?`結晶が足りません（残り${left}、必要${n[3]}）。所持数を増やすか他を外してください`:'';
    return `<div class="info"><div><b>${D.bn[b]} ${n[0]}行${n[1]}列</b>　${n[4]===2?'中央（開始）':`${n[2]}・${n[3]}結晶`}　${S.open[b].has(i)?'<span class="ok">取得中</span>':'<span class="mut">未取得</span>'}</div>
      <div style="margin-top:4px">${esc(n[5]||'—')}</div>
      <div class="act"><button data-a="node" data-d="-1" ${rr?'disabled':''} style="color:var(--rm)">− 外す（+${n[3]}戻る）</button><button data-a="node" data-d="1" ${ra||over?'disabled':''} style="color:var(--add)">＋ 開ける（−${n[3]}）</button></div>
      ${(S.open[b].has(i)?rr:(ra||over))?`<div class="why">${esc(S.open[b].has(i)?rr:(ra||over))}</div>`:''}</div>`;
  }
  function diffHTML(g){
    const items=[];gBoards(g).forEach(b=>{const cur=new Set(C.plans.cur[b]);
      BD[b].forEach((n,i)=>{const a=S.open[b].has(i),c=cur.has(i);if(a!==c)items.push(`<li><span class="${a?'ok':'use'}">${a?'開ける':'外す'}</span> ${D.bn[b]} ${n[0]}行${n[1]}列 ${esc(n[5])}（${a?'−':'+'}${n[3]}）</li>`)})});
    const s0=skillSum(g,'cur'),s1=skillSum(g,'now'),sk=[...new Set([...Object.keys(s0),...Object.keys(s1)])].filter(x=>(s0[x]||0)!==(s1[x]||0)).map(x=>`<li>スキルLv ${esc(x)} 盤面+${s0[x]||0}→<b>+${s1[x]||0}</b></li>`);
    return items.length?`<ul class="diff">${items.join('')}${sk.join('')}</ul>`:'<p class="note">公式の現在から変更なし。</p>';
  }
  function boardHTML(){
    const b=S.sel.b,g=grpOf(b),u=used(g),left=S.budget[g]-u;
    const tabs=GROUPS.map(([gg,lab,bs],gi)=>(gi?'<span class="sep"></span>':'')+bs.map(x=>`<button data-a="tab" data-b="${x}" class="${x===b?'on':''}">${D.bn[x]}</button>`).join('')).join('');
    const pl=g==='normal'?`${C.plans.now?'<button data-a="bd-now">現予算案を読み込む</button>':''}<button data-a="bd-fut">将来案を読み込む</button>`:'';
    const gl=GROUPS.find(x=>x[0]===g)[1];
    return `<div class="grp"><h5>ディーヴァニオン</h5><div class="btabs">${tabs}</div>
      <div class="bar"><b>${gl}</b><span>所持 ${pm('bb',S.budget[g],S.budget[g]<=0,false)}</span>
      <span class="meter ${left<0?'over':left>0?'left':''}">使用 ${u} ／ 残り ${left}${left<0?'（超過）':''}</span>
      <button data-a="bd-cur">公式の現在に戻す</button>${pl}<span class="saved">${S.saved[g]?'✓ 記憶中':'未保存（公式の現在値）'}</span></div>
      ${g==='ariel'&&!S.saved.ariel?'<p class="note">アリエルは公式の使用点を初期値にしています。余りがあれば入力してください。</p>':''}
      <div class="bwrap" style="margin-top:8px"><div>${svg(b)}</div><div>${infoHTML(b)}<h5 style="margin-top:12px">${gl}：公式の現在との差</h5>${diffHTML(g)}</div></div>
      <p class="legend"><span class="lg st">★</span>中央<span class="lg op">N</span>取得中<span class="lg ad">N</span>公式から追加<span class="lg rm">×</span>公式から外した<span class="lg cl">N</span>未取得</p></div>`;
  }
  function render(){
    const y=window.scrollY;
    root.innerHTML=`<p class="note">この端末のブラウザに保存します。スティグマ／通常盤／アリエル／アスフェル／マルクタンを別々に記憶し、「公式の現在に戻す」でそのグループだけ消えます。上のおすすめ表は変わりません。</p>${S.msg?`<p class="saved err">${esc(S.msg)}</p>`:''}${stigHTML()}${boardHTML()}`;
    window.scrollTo(0,y);
  }
  root.addEventListener('click',e=>{
    const g0=e.target.closest('g[data-i]');
    if(g0&&root.contains(g0)){S.sel.i=+g0.dataset.i;render();return}
    const bt=e.target.closest('button');if(!bt||bt.disabled)return;
    const a=bt.dataset.a,d=+bt.dataset.d||0,b=S.sel.b,g=grpOf(b);
    if(a.startsWith('st:')){const n=C.stigs[+a.slice(3)].n;S.stig[n]=Math.max(0,Math.min(20,S.stig[n]+d));save('stig')}
    else if(a==='stb'){S.stigBudget=Math.max(0,S.stigBudget+d);save('stig')}
    else if(a==='st-cur'){del(KEY('stig'));loadGroup('stig')}
    else if(a==='st-plan'){S.stig=Object.assign({},C.stig_plan);save('stig')}
    else if(a==='tab'){S.sel={b:+bt.dataset.b,i:-1}}
    else if(a==='bb'){S.budget[g]=Math.max(0,S.budget[g]+d);save(g)}
    else if(a==='node'){const i=S.sel.i;if(d>0&&!canAdd(b,i))S.open[b].add(i);if(d<0&&!canRm(b,i))S.open[b].delete(i);save(g)}
    else if(a==='bd-cur'){del(KEY(g));loadGroup(g)}
    else if(a==='bd-now'||a==='bd-fut'){const p=C.plans[a==='bd-now'?'now':'fut'];gBoards(g).forEach(x=>S.open[x]=new Set(p[x]));
      if(a==='bd-fut'){const need=used(g);if(need>S.budget[g])S.budget[g]=need}save(g)}
    render();
  });
  render();
});
})();
'''

_orig_page = D.page
def page():
    html_ = _orig_page()
    data = json.dumps(build_data(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html_ = html_.replace('</style>', CSS + '</style>', 1)
    html_ = html_.replace('<a href="#' , '<a href="#', 0)
    # ヒーローのカードにも「調整」
    html_ = re.sub(r'<a href="#(\w+)-board">▦ 盤面</a>', r'<a href="#\1-board">▦ 盤面</a><a href="#\1-edit">✎ 調整</a>', html_)
    return html_.replace('</main></body>', f'</main><script type="application/json" id="aion-data">{data}</script><script>{JS}</script></body>')

if __name__ == '__main__':
    out = D.post(page())
    ids = re.findall(r'id="([^"]+)"', out); hrefs = set(re.findall(r'href="#([^"]+)"', out))
    chk(len(ids) == len(set(ids)), f'id重複なし（{len(ids)}件）')
    chk(hrefs <= set(ids), f'ページ内リンク {len(hrefs)}件（欠け {sorted(hrefs - set(ids))}）')
    chk(not re.search(r'<(script|link|img)\b[^>]*\b(src|href)=', out), '外部読み込みなし（オフライン可）')
    open(sys.argv[1], 'w', encoding='utf-8').write(out)
    open('checks.txt', 'w', encoding='utf-8').write('\n'.join(CHECKS))
    print('NG', sum(c.startswith('NG') for c in CHECKS), 'of', len(CHECKS), 'size', len(out))
