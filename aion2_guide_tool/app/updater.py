# -*- coding: utf-8 -*-
# ページ内の「今すぐ更新」ボタン。GitHub Actions のワークフローを起動し、終わったらページを読み直す。
# トークンはこの端末のブラウザ（localStorage）にだけ保存する。未登録の時は GitHub の実行画面を開く。
REPO = 'jinwktk/A2CharaGuide'
WORKFLOW = 'update.yml'
BRANCH = 'main'
HTML = ('<section class="pn hint upd"><div class="pnb"><div><b>データの更新</b>'
        '<p>公式プロフィールの値（装備・スキルLv・スティグマLv・盤面）は、1日1回（日本時間の朝5時ごろ）自動で取り直して、このページを作り直しています。'
        '今すぐ取り直したい時は下のボタンです（約6分）。</p><p id="updLocal" hidden>手元のPCで開いています。このボタンは全キャラを取り直します（約2分半）。各キャラのページの「更新」は、そのキャラだけを取り直します（20〜30秒）。GitHub の操作は要りません。</p>'
        '<div class="updr"><button type="button" class="btn" id="updBtn">今すぐ更新</button>'
        '<button type="button" class="btn" id="updSet">設定</button><span id="updMsg" role="status" aria-live="polite"></span></div>'
        '<div id="updCfg" hidden><p>ワンタップで更新するには、GitHub のトークンをこの端末に登録します。'
        '作る時は「Fine-grained token」を選び、対象リポジトリを A2CharaGuide だけにして、Repository permissions の Actions を「Read and write」にします。'
        'トークンはこの端末のブラウザにだけ保存され、GitHub 以外には送りません。未登録の時は、ボタンで GitHub の実行画面を開きます。</p>'
        '<div class="updr"><input type="password" id="updTok" placeholder="github_pat_…" autocomplete="off" aria-label="GitHubのトークン">'
        '<button type="button" class="btn" id="updSave">保存</button><button type="button" class="btn" id="updDel">削除</button>'
        '<a class="btn" href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">トークンを作る</a></div></div>'
        '</div></div></section>')
CSS = ('<style>.updr{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}'
       '.updr input{font:inherit;font-size:.84rem;flex:1 1 180px;min-width:0;padding:7px 10px;border:1px solid #334155;border-radius:8px;background:#0b1220;color:#e5e7eb}'
       '#updMsg{font-size:.84rem;flex:1 1 200px;min-width:0}#updBtn[disabled]{opacity:.55;cursor:default}</style>')
JS = r'''<script>(function(){
const REPO='__REPO__',WF='__WF__',REF='__REF__',KEY='aion2guide:v1:ghtoken',API='https://api.github.com/repos/'+REPO+'/actions/workflows/'+WF;
const $=id=>document.getElementById(id),btn=$('updBtn'),msg=$('updMsg'),cfg=$('updCfg'),tok=$('updTok');
if(!btn)return;
const get=()=>{try{return localStorage.getItem(KEY)||''}catch(e){return''}};
const say=t=>{msg.textContent=t};
const hdr=t=>({'Accept':'application/vnd.github+json','Authorization':'Bearer '+t,'X-GitHub-Api-Version':'2022-11-28'});
const mark=()=>{$('updSet').textContent=get()?'設定（登録済み）':'設定'};
mark();
$('updSet').addEventListener('click',()=>{cfg.hidden=!cfg.hidden});
$('updSave').addEventListener('click',()=>{const v=tok.value.trim();if(!v){say('トークンを入力してください。');return}
  try{localStorage.setItem(KEY,v);tok.value='';cfg.hidden=true;mark();say('この端末に登録しました。「今すぐ更新」を押せます。')}catch(e){say('この端末には保存できませんでした。')}});
$('updDel').addEventListener('click',()=>{try{localStorage.removeItem(KEY)}catch(e){}tok.value='';mark();say('この端末からトークンを削除しました。')});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
// 手元のPC（ガイドを開く.bat → serve.py）で開いている時は、GitHub を使わずこのPCで取得と作り直しをする
if(/^(127\.0\.0\.1|localhost)$/.test(location.hostname)){
  $('updSet').hidden=true;cfg.hidden=true;const lp=$('updLocal');if(lp){lp.hidden=false;lp.previousElementSibling.hidden=true}
  const lost='手元のサーバーに接続できません。「ガイドを開く.bat」の窓が開いているか確認してください。';
  const st=async()=>(await fetch('/api/status',{cache:'no-store'})).json();
  async function poll(){
    for(;;){let x;try{x=await st()}catch(e){say(lost);btn.disabled=false;return}
      if(x.state==='running'){say(x.step+'… '+Math.round(Date.now()/1000-x.started)+'秒経過'+(x.line?'（'+x.line+'）':''));await sleep(2000);continue}
      if(x.state==='done'){say('更新できました。読み直します。');await sleep(800);location.replace('/?t='+Date.now()+location.hash);return}
      if(x.state==='error')say(x.error);
      btn.disabled=false;return}}
  const start=async k=>{btn.disabled=true;say('更新を開始しています…');
    try{const r=await fetch('/api/update'+(k?'?k='+encodeURIComponent(k):''),{method:'POST',headers:{'X-A2Guide':'1'}});
      if(r.status!==202&&r.status!==409){say('更新を開始できませんでした（'+r.status+'）。');btn.disabled=false;return}}
    catch(e){say(lost);btn.disabled=false;return}
    poll()};
  btn.addEventListener('click',()=>start(''));
  window.A2Update=k=>{if(!btn.disabled)start(k)};   // キャラページの「更新」: そのキャラだけ
  st().then(x=>{if(x.state==='running'){btn.disabled=true;poll()}}).catch(()=>{});
  return}
async function watch(t,since){
  const end=Date.now()+15*60*1000;let n=0;
  while(Date.now()<end){
    await sleep(n++<2?8000:20000);
    let r;try{r=await fetch(API+'/runs?per_page=5&event=workflow_dispatch',{headers:hdr(t),cache:'no-store'})}catch(e){continue}
    if(!r.ok)continue;
    const run=((await r.json()).workflow_runs||[]).find(x=>Date.parse(x.created_at)>=since-60000);
    if(!run){say('開始を待っています…');continue}
    if(run.status!=='completed'){say('更新中です（約6分）。このページは開いたままで大丈夫です… '+Math.round((Date.now()-since)/60000)+'分経過');continue}
    if(run.conclusion==='success'){say('更新できました。30秒後に読み直します。');await sleep(30000);location.replace(location.pathname+'?t='+Date.now()+location.hash);return}
    say('更新に失敗しました（'+run.conclusion+'）。GitHub の Actions で内容を確認してください。');return}
  say('15分待っても終わりませんでした。GitHub の Actions を確認してください。')}
btn.addEventListener('click',async()=>{
  const t=get();
  if(!t){window.open('https://github.com/'+REPO+'/actions/workflows/'+WF,'_blank','noopener');
    say('GitHub の画面を開きました。「Run workflow」を押すと更新が始まります（GitHub へのログインが必要）。ワンタップにするには「設定」からトークンを登録します。');return}
  btn.disabled=true;say('更新を依頼しています…');const since=Date.now();
  try{
    const r=await fetch(API+'/dispatches',{method:'POST',headers:hdr(t),body:JSON.stringify({ref:REF})});
    if(r.status===204){say('更新を開始しました。');await watch(t,since)}
    else if(r.status===401)say('トークンが無効か、期限切れです。「設定」から登録し直してください。');
    else if(r.status===403||r.status===404)say('トークンの権限が足りません。対象リポジトリと、Actions の「Read and write」を確認してください。');
    else say('更新を開始できませんでした（'+r.status+'）。');
  }catch(e){say('GitHub に接続できませんでした。通信状態を確認してください。')}
  btn.disabled=false});
})();</script>'''.replace('__REPO__', REPO).replace('__WF__', WORKFLOW).replace('__REF__', BRANCH)
