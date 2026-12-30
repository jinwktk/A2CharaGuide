# -*- coding: utf-8 -*-
# 育成プラン（次にやること）: キャラページの先頭に出す欄。
# 「更新」で公式データを取り直し、ゲーム内の未割り当てポイント（公式データに出ない）を入力すると、
# その分で開けるマス・上げるスキル・スティグマの配分を、調整タブと同じ火力計算で出す。
import html
import json
from pathlib import Path

FT = '2026-11-28 20:31'   # planner.py が書き出し時に実際の取得日時へ置き換える


def panel(k: str, name: str) -> str:
    e = html.escape
    fetched = Path('fetched.json')
    times = json.loads(fetched.read_text(encoding='utf-8')) if fetched.exists() else {}
    fetched_at = e(times.get(k) or FT)
    return (
        f'<section class="pn gp" id="{e(k)}-grow" data-k="{e(k)}" data-ft="{fetched_at}"><h3 class="pnh">育成プラン</h3><div class="pnb">'
        f'<div class="gph"><span>データ取得 <b data-gp="ago">—</b> <span class="mut">（{fetched_at} 日本時間）</span></span>'
        f'<button type="button" class="btn" data-gp="upd" aria-label="{e(name)}の公式データを更新">更新</button></div>'
        '<p class="note gpm" data-gp="umsg" role="status" aria-live="polite"></p>'
        f'<p class="note">ここは実戦用の育成プランです。<a href="#{e(k)}-pending">戦闘力案とPvE案の差を確認</a></p>'
        '<p class="note">ゲーム内の未割り当てポイントを入力すると、次に上げるスキルや開けるマスが分かります。入力した総所持点はキャラ別に保存し、公式更新後も使用点を引き直します。選んだ特化は「スキル」欄でチェックしてください。</p>'
        '<div class="gpi">'
        '<label>ディーヴァニオン<span class="mut">通常盤の結晶</span><input type="number" min="0" max="999" inputmode="numeric" data-gp="dv"></label>'
        '<label>スキル<span class="mut">スキル結晶</span><input type="number" min="0" max="999" inputmode="numeric" data-gp="sk"></label>'
        f'<label for="{e(k)}-grow-st">スティグマ<span class="mut">スティグマポイント</span><span class="gp-step"><button type="button" data-gp-step="-1" aria-label="余りスティグマポイントを1減らす">−</button><input type="number" min="0" max="999" inputmode="numeric" id="{e(k)}-grow-st" data-gp="st" aria-label="余りスティグマポイント"><button type="button" data-gp-step="1" aria-label="余りスティグマポイントを1増やす">＋</button></span></label>'
        '</div><div class="gpo" data-gp="out"><p class="note">計算しています…</p></div></div></section>')


CSS = ('<style>.gph{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;font-size:.9rem}'
       '.gpm:empty{display:none}'
       '.gpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin:10px 0}'
       '.gpi label{display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--hd);font-size:.86rem;font-weight:700;min-width:0}'
       '.gpi label .mut{font-size:.72rem;font-weight:400}'
       '.gpi input{margin-top:6px;width:100%;box-sizing:border-box;background:var(--card);color:inherit;border:1px solid #434c64;border-radius:8px;padding:8px 10px;font-size:1rem}'
       '.gp-step{display:flex;gap:4px;align-items:center;grid-row:1/3;grid-column:2}.gp-step button{min-width:36px;min-height:36px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:inherit;font:inherit;cursor:pointer}.gp-step input{min-width:0;flex:1;margin:0}.gpc .gp-next{font-weight:700;color:var(--text)}'
       '.gpo{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:10px}'
       '.gpc{border:1px solid var(--line);border-radius:12px;padding:14px;background:var(--hd);min-width:0}'
       '.gpc h5{margin:0 0 6px;font-size:.9rem;display:flex;flex-wrap:wrap;gap:6px;align-items:baseline;justify-content:space-between}'
       '.gpc h5 .g{font-size:.76rem;font-weight:800;color:var(--add)}.gpc h5 .z{font-size:.76rem;font-weight:400;color:var(--mut)}'
       '.gpc ol,.gpc ul{margin:0;padding-left:1.3em;display:grid;gap:3px;font-size:.86rem}.gpc p{margin:6px 0 0;font-size:.86rem;color:var(--mut)}'
       '.gpc li small{color:var(--mut)}.gpc a{font-weight:700}.gpc .gps-now{color:var(--text);font-weight:700}.gpc .gps-ref{font-size:.8rem}'
       '@media(max-width:640px){.gph .mut{display:block;font-size:.75rem}'
       '.gpi{grid-template-columns:1fr}.gpi label{display:grid;grid-template-columns:minmax(0,1fr) 5.5rem;align-items:center;padding:9px 12px}'
       '.gpi label .mut{grid-row:2}.gpi input{grid-row:1/3;grid-column:2;margin:0}}</style>')

JS = r'''<script>
(function(){
const A=window.A2GP||{},D=JSON.parse(document.getElementById('aion-data').textContent),SC=D.skillCost;
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pct=g=>(g>=0?'+':'')+g.toFixed(2)+'%';
function nextStigmaRecommendation(route,budget,rows,current){
  for(let more=1;more<=8;more++){
    const target=route(budget+more),changes=rows.map(x=>[x.n,current[x.n]||0,target[x.n]||0]).filter(x=>x[1]!==x[2]);
    if(changes.length)return {more,changes};
  }
  return null;
}
function ago(ft){const m=/^(\d{4}-\d\d-\d\d) (\d\d:\d\d)$/.exec(ft||'');if(!m)return '不明';
  const d=Math.max(0,Date.now()-new Date(m[1]+'T'+m[2]+':00+09:00').getTime()),mi=Math.floor(d/60000);
  return mi<1?'たった今':mi<60?mi+' 分前':mi<1440?Math.floor(mi/60)+' 時間前':Math.floor(mi/1440)+' 日前'}
document.querySelectorAll('.gp[data-k]').forEach(root=>{
  const k=root.dataset.k,api=A[k],q=n=>root.querySelector('[data-gp="'+n+'"]'),out=q('out');
  q('ago').textContent=ago(root.dataset.ft);
  // 更新: ホームの「今すぐ更新」と同じ処理を呼び、進行状況をここにも写す
  const ub=document.getElementById('updBtn'),um=document.getElementById('updMsg');
  if(ub&&um){q('upd').addEventListener('click',()=>window.A2Update?window.A2Update(k):ub.click());   // 手元ではこのキャラだけ、公開ページでは全キャラ
    const sync=()=>{q('umsg').textContent=um.textContent;q('upd').disabled=ub.disabled};
    const observer=new MutationObserver(sync);
    observer.observe(um,{childList:true,characterData:true,subtree:true});
    observer.observe(ub,{attributes:true,attributeFilter:['disabled']});sync()}
  else q('upd').hidden=true;
  if(!api){out.innerHTML='<p class="note">このキャラクターは計算の準備ができていません。</p>';return}
  const a=api(),C=a.C,BD=a.BD,bl=a.gBoards('normal').filter(b=>C.openBoards.includes(b)),KEY='aion2guide:v1:'+k+':grow';
  let sv={};try{sv=JSON.parse(localStorage.getItem(KEY))||{}}catch(e){}
  const V={dv:Math.max(0,C.budget.normal-a.curUsed(bl)),sk:0,st:Math.max(0,C.budget.stig-a.stigUsed0())};
  for(const f in V){if(Number.isFinite(sv[f])&&sv.ft===root.dataset.ft)V[f]=sv[f];
    else if(f==='st'&&Number.isFinite(sv.stTotal))V.st=Math.max(0,sv.stTotal-a.stigUsed0());
    else if(f==='dv'&&Number.isFinite(sv.dvTotal))V.dv=Math.max(0,sv.dvTotal-a.curUsed(bl));
    V[f]=Math.max(0,Math.min(999,Math.floor(V[f])));q(f).value=V[f]}   // 更新時には保存した総所持点から最新の使用点を引く
  const cur=b=>new Set(C.plans.cur[b]);
  function skills(pts,bs,sb,stg,eq){ // 素Lvを上げる順（1点あたりの伸びが大きい順。特化が増えるLvまでまとめて上げる案も比べる）
    const up={},val=x=>{const s2=Object.assign({},sb);for(const n in x)s2[n]=(s2[n]||0)+x[n];return a.calc(bs,s2,stg,eq).dps};
    let left=pts,base=val(up);const b0=base;
    for(let g=0;g<60&&left>0;g++){let best=null;
      for(const n in C.skRaw){const r=C.skRaw[n]+(up[n]||0);if(C.skRaw[n]<1||r>=10)continue;
        for(let t=r+1;t<=10;t++){const c=SC[t]-SC[r];if(c>left)break;const x=Object.assign({},up);x[n]=t-C.skRaw[n];const d=val(x),kk=(d-base)/c;
          if(kk>1e-9&&(!best||kk>best.kk))best={kk,n,t,c,d}}}
      if(!best)break;up[best.n]=best.t-C.skRaw[best.n];left-=best.c;base=best.d}
    return {up,left,gain:(base/b0-1)*100}}
  function compute(){return a.official(()=>{
    const stg=C.stig_plan,eq=a.eqOf(stg),u0=a.curUsed(bl),R=(V.dv>0||C.study)&&bl.length?a.recOpen(bl,u0+V.dv):{O:{},add:[],rm:[],u:u0};
    const of=O=>b=>O[b]||cur(b),dps=O=>a.calc(a.boardStats(of(O)),a.skillSum(of(O)),stg,eq).dps,b0=dps({});
    const budget=a.stigUsed0()+V.st,sT=a.stigRoute(a.stigUsed0()+V.st),sU=C.stigs.reduce((t,x)=>t+D.stigCost[sT[x.n]||0],0);
    const next=nextStigmaRecommendation(a.stigRoute,budget,C.stigs,sT);
    const sb=a.skillSum(of(R.O)),sk=skills(V.sk,a.boardStats(of(R.O)),sb,stg,eq);
    return {R,u0,dvGain:(dps(R.O)/b0-1)*100,sT,sU,sk,sb,next}})}
  function chk(){const box=document.querySelector('.skills[data-key="aion2guide:v1:'+k+':chk:boss"]');if(!box)return null;
    const ins=[...box.querySelectorAll('input[data-c]')];return {n:ins.filter(i=>!i.checked).length,all:ins.length}}
  function render(){
    let r;try{r=compute()}catch(e){out.innerHTML='<p class="note">計算に失敗しました: '+esc(e.message)+'</p>';return}
    const card=(t,tag,body)=>'<div class="gpc"><h5><span>'+t+'</span>'+tag+'</h5>'+body+'</div>';
    // ディーヴァニオン
    const use=r.R.u-r.u0;let h='';
    if(r.R.add.length){const x=r.R.add[0],n=BD[x[0]][x[1]];
      h='<p class="gp-next">一括案の最初の1マス：'+esc(D.bn[x[0]])+' '+n[0]+'行'+n[1]+'列 '+esc(n[5]||'通り道')+'（'+a.cost(x[0],x[1])+'結晶）</p>'
        +'<p>この予算で追加 '+r.R.add.length+' マス・'+use+' 個使用・余り '+(V.dv-use)+' 個。</p>';
      const step=x=>{const n=BD[x[0]][x[1]];return '<li>'+esc(D.bn[x[0]])+' '+n[0]+'行'+n[1]+'列 <b>'+esc(n[5]||'通り道')+'</b> <small>'+a.cost(x[0],x[1])+'結晶</small></li>'};
      h+='<details><summary>全手順（参考）</summary><ol>'+r.R.add.slice(0,12).map(step).join('')+'</ol>'
        +(r.R.add.length>12?'<details><summary>残り '+(r.R.add.length-12)+' マスを表示</summary><ol start="13">'+r.R.add.slice(12).map(step).join('')+'</ol></details>':'')+'</details>'}
    else if(!bl.length)h='<p>通常盤は未解放です。解放後に更新すると、開けるマスが表示されます。</p>';
    else h='<p>今の予算で追加するマスはありません。次の候補は盤面で確認できます。</p>';
    if(r.R.swap)h='<p><a data-gp-open-board href="#'+k+'-board">先に現予算の付け替え（'+r.R.swap+'手）</a></p>'+h;
    h+='<p><a class="btn" data-gp-editor="board" data-gp-b="'+(r.R.add[0]?.[0]||'')+'" href="#'+k+'-edit">1マスずつ育成（盤面タブ） →</a></p>';
    let o=card('ディーヴァニオン',r.R.add.length||r.R.swap?'<span class="g">火力指数 '+pct(r.dvGain)+'</span>':'<span class="z">追加なし</span>',h);
    // アリエル以降は通常盤と結晶が別。C.special がない古い出力では、従来どおり何も足さない。
    const specialCard=b=>{
      const s=C.special&&C.special[b];if(!s)return '';
      const current=C.plans.cur[b]||[],used=current.reduce((points,i)=>points+a.cost(b,i),0);
      const link='<a data-gp-editor="special" data-gp-b="'+b+'" href="#'+k+'-edit">'+esc(D.bn[b])+' →</a>';
      const status={keep:'維持',ready:s.steps+'手で付け替え',empty:'未配分',locked:'未解放',hold:'要確認'}[s.status]||'要確認';
      const lead={keep:'現在の'+used+'点を維持します。',ready:'現在の'+used+'点で付け替えられます。',
        empty:'専用結晶の使用は0点です。',locked:'解放後の参考ルートです。',hold:'現在の盤面を確認してください。'};
      let body='<p class="gps-now">'+lead[s.status]+'</p>';
      if(s.status!=='hold'&&s.future.length){
        const [extra,i]=s.goal||[a.cost(b,s.future[0]),s.future[0]],n=BD[b][i];
        const stage=s.status==='ready'?'付け替え後、追加':s.status==='locked'?'解放後、追加':'追加';
        body+='<p>'+stage+extra+'点で '+n[0]+'行'+n[1]+'列 <b>'+esc((n[5]||'通り道').replace(/;/g,'・'))+'</b></p>';
        if(used+extra>s.high)body+='<p>調査時の同職の最高使用点を超える試算です。</p>';
      }
      return card(link,'<span class="z">'+status+'</span>',body);
    };
    o+=specialCard(5);
    o+=specialCard(6);
    o+=specialCard(7);
    // スキル
    const sn=Object.keys(r.sk.up);
    if(sn.length){h='<ul>'+sn.map(n=>{const f=C.skRaw[n],t=f+r.sk.up[n],dl=(C.skBase[n]||0)+(r.sb[n]||0);return '<li><b>'+esc(n)+'</b> 素Lv '+f+'→'+t+' <small>表示Lv '+dl+'→'+(dl+t-f)+'・'+(SC[t]-SC[f])+'点</small></li>'}).join('')+'</ul>'
      +'<p>'+(V.sk-r.sk.left)+' 点使用・余り '+r.sk.left+' 点。'+(r.sk.left>0?'余りは火力に効く上げ先がありません（回復・防御のスキルへ）。':'')+'</p>'}
    else h='<p>'+(V.sk>0?'この点数で火力が伸びるスキルはありません（回復・防御のスキルへ回してください）。':'余りが 0 なので、上げるスキルはありません。')+'</p>';
    if(D.fx[C.cls].leveling)h+='<p>育成中の火力指数は、暴走していない状態で、防御力・ダメージ耐性が0の相手に対する試算です。</p>';
    o+=card('スキル',sn.length?'<span class="g">火力指数 '+pct(r.sk.gain)+'</span>':'<span class="z">変更なし</span>',h);
    // スティグマ
    const sd=C.stigs.map(x=>[x.n,C.stig_cur[x.n]||0,r.sT[x.n]||0]).filter(x=>x[1]!==x[2]).sort((x,y)=>y[2]-x[2]);
    if(sd.length)h='<ul>'+sd.map(x=>'<li><b>'+esc(x[0])+'</b> Lv '+x[1]+'→'+x[2]+(x[2]===0?' <small>外す</small>':x[1]===0?' <small>新しく装着</small>':'')+'</li>').join('')+'</ul><p>合計 '+r.sU+' 点（今使っている '+a.stigUsed0()+' ＋ 余り '+V.st+' のうち）。</p>';
    else if(!C.stigSlots)h='<p>装着枠は未解放です。Lv22が最初の枠の目安です。</p>';
    else if(!C.stigs.some(x=>x.a))h='<p>スティグマを取得したら、プロフィールを更新してください。</p>';
    else h='<p>今の配分のままがおすすめです。</p>';
    if(r.next)h+='<p class="gp-next">次の推奨変更まであと '+r.next.more+' 点：'+r.next.changes.map(x=>esc(x[0])+' Lv'+x[1]+'→'+x[2]).join(' / ')+'</p>';
    else if(C.stigSlots)h+='<p>8点以内におすすめ配分の変更はありません。</p>';
    h+='<p><a data-gp-editor="stig" href="#'+k+'-edit">用途別の構成・特化を試す →</a></p>';
    o+=card('スティグマ',sd.length?'<span class="g">'+sd.length+' 件</span>':'<span class="z">変更なし</span>',h);
    // 特化
    const c=chk();
    if(c)o+=card('特化とスキルLv',c.n?'<span class="g">未チェック '+c.n+' 件</span>':'<span class="z">すべてチェック済み</span>',
      '<p>今の表示Lvで選べる特化を、スキルごとに出しています。ゲームで選んだものにチェックを入れてください。</p><p><a href="#'+k+'-boss-skills">スキル欄を開く</a></p>');
    out.innerHTML=o}
  let t=null,seen=false;const kick=()=>{clearTimeout(t);t=setTimeout(render,120)};
  root.addEventListener('click',e=>{
    const guide=e.target.closest('[data-gp-editor]');
    if(guide){if(guide.dataset.gpEditor==='board')a.useGrowthBudget('normal',a.curUsed(bl)+V.dv,Number(guide.dataset.gpB)||null);
      else if(guide.dataset.gpEditor==='special')a.useGrowthBudget('special',null,Number(guide.dataset.gpB));
      else a.useGrowthBudget('stig',a.stigUsed0()+V.st);return}
    if(e.target.closest('[data-gp-open-board]')){const detail=document.getElementById(k+'-board-details');if(detail)detail.open=true;return}
    const bt=e.target.closest('[data-gp-step]');if(!bt)return;
    q('st').value=Math.max(0,Math.min(999,V.st+Number(bt.dataset.gpStep)));
    q('st').dispatchEvent(new Event('input',{bubbles:true}));});
  root.addEventListener('input',e=>{const f=e.target.dataset.gp;if(!(f in V))return;V[f]=Math.max(0,Math.min(999,Math.floor(+e.target.value||0)));
    try{localStorage.setItem(KEY,JSON.stringify(Object.assign({ft:root.dataset.ft,stTotal:a.stigUsed0()+V.st,dvTotal:a.curUsed(bl)+V.dv},V)))}catch(x){}kick()});
  root.addEventListener('change',e=>{const f=e.target.dataset.gp;if(f in V)e.target.value=V[f]});
  document.addEventListener('change',e=>{if(seen&&e.target.matches&&e.target.matches('.skills input[data-c]'))kick()});
  document.addEventListener('click',e=>{if(seen&&e.target.closest&&e.target.closest('.skills button[data-x]'))kick()});
  // 初めて開いたキャラだけ計算し、ページ内リンクの移動前に欄の高さを確定する。
  root.closest('.char').addEventListener('a2show',()=>{seen=true;render()},{once:true});
});
})();
</script>'''
