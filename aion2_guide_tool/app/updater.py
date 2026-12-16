# -*- coding: utf-8 -*-
# ページ内の「今すぐ更新」ボタン。ローカルでは手元のサーバー、公開版ではGitHub Actionsを使う。
from guide_art import icon

REPO = 'jinwktk/A2CharaGuide'
WORKFLOW = 'update.yml'
BRANCH = 'main'

HTML = f"""<div class="actions">
<button type="button" class="btn refresh" id="updBtn">{icon("refresh")}<span>今すぐ更新</span></button>
<button type="button" class="btn settings" id="updSet" aria-haspopup="dialog" aria-label="更新設定" title="更新設定">{icon("settings")}</button>
</div>"""

PANEL = f"""<div class="update-result"><div><span id="updMsg" role="status" aria-live="polite"></span>
<button type="button" id="updDismiss" aria-label="更新のお知らせを閉じる">{icon("cross")}</button></div></div>
<dialog id="updCfg" aria-labelledby="settings-title">
<div class="dialog-heading"><h2 id="settings-title">更新設定</h2>
<button type="button" class="btn settings" id="updClose" aria-label="閉じる">{icon("cross")}</button></div>
<p>公開ページは毎朝5時ごろ（日本時間）に更新されます。「今すぐ更新」からは GitHub の実行画面を開けます。</p>
<p>ワンタップで更新するには Fine-grained token を登録してください。対象を A2CharaGuide のみに絞り、Actions に「Read and write」を指定します。</p>
<p class="note">トークンはこのブラウザに保存し、GitHub にだけ送信します。</p>
<label for="updTok">GitHub トークン</label>
<input type="password" id="updTok" placeholder="github_pat_…" autocomplete="off" aria-describedby="updError">
<p role="alert" id="updError"></p>
<div class="updr"><a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">トークンを作る {icon("external")}</a>
<button type="button" class="btn" id="updDel">削除</button><button type="button" class="btn refresh" id="updSave">保存</button></div>
</dialog>"""

JS = r'''<script>(function(){
const REPO='__REPO__',WF='__WF__',REF='__REF__',KEY='aion2guide:v1:ghtoken',API='https://api.github.com/repos/'+REPO+'/actions/workflows/'+WF;
const $=id=>document.getElementById(id),btn=$('updBtn'),msg=$('updMsg'),cfg=$('updCfg'),tok=$('updTok');
if(!btn)return;
const get=()=>{try{return localStorage.getItem(KEY)||''}catch(e){return''}};
const say=t=>{msg.textContent=t};
$('updDismiss').addEventListener('click',()=>{
  say('');
  const fallback=$('updSet').hidden?document.querySelector('.brand'):$('updSet');
  (btn.disabled?fallback:btn).focus({preventScroll:true});
});
const hdr=t=>({'Accept':'application/vnd.github+json','Authorization':'Bearer '+t,'X-GitHub-Api-Version':'2022-11-28'});
const mark=()=>{
  const label=get()?'更新設定（登録済み）':'更新設定';
  $('updSet').title=label;
  $('updSet').setAttribute('aria-label',label);
};
mark();
$('updSet').addEventListener('click',()=>cfg.showModal());
$('updClose').addEventListener('click',()=>cfg.close());
cfg.addEventListener('close',()=>{tok.value='';$('updError').textContent=''});
$('updSave').addEventListener('click',()=>{
  const v=tok.value.trim();
  if(!v){$('updError').textContent='トークンを入力してください。';tok.focus();return}
  try{localStorage.setItem(KEY,v)}catch(e){$('updError').textContent='この端末には保存できませんでした。';return}
  cfg.close();mark();say('この端末に登録しました。「今すぐ更新」を押せます。');
});
$('updDel').addEventListener('click',()=>{
  try{localStorage.removeItem(KEY)}catch(e){$('updError').textContent='この端末から削除できませんでした。';return}
  cfg.close();mark();say('この端末からトークンを削除しました。');
});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
// 手元のPC（ガイドを開く.bat → serve.py）で開いている時は、GitHub を使わずこのPCで取得と作り直しをする
if(/^(127\.0\.0\.1|localhost)$/.test(location.hostname)){
  $('updSet').hidden=true;
  btn.title='このPCで全キャラの公式データを更新';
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
    if(run.status!=='completed'){say('更新中です（1〜2分）。このページは開いたままで大丈夫です… '+Math.round((Date.now()-since)/60000)+'分経過');continue}
    if(run.conclusion==='success'){say('更新できました。30秒後に読み直します。');await sleep(30000);location.replace(location.pathname+'?t='+Date.now()+location.hash);return}
    say('更新に失敗しました（'+run.conclusion+'）。GitHub の Actions で内容を確認してください。');return}
  say('15分待っても終わりませんでした。GitHub の Actions を確認してください。')}
btn.addEventListener('click',async()=>{
  const t=get();
  if(!t){window.open('https://github.com/'+REPO+'/actions/workflows/'+WF,'_blank','noopener');
    say('GitHub の画面を開きました。「Run workflow」を押すと更新が始まります（GitHub へのログインが必要）。ワンタップにするには歯車の「更新設定」からトークンを登録します。');return}
  btn.disabled=true;say('更新を依頼しています…');const since=Date.now();
  try{
    const r=await fetch(API+'/dispatches',{method:'POST',headers:hdr(t),body:JSON.stringify({ref:REF})});
    if(r.status===204){say('更新を開始しました。');await watch(t,since)}
    else if(r.status===401)say('トークンが無効か、期限切れです。「更新設定」から登録し直してください。');
    else if(r.status===403||r.status===404)say('トークンの権限が足りません。対象リポジトリと、Actions の「Read and write」を確認してください。');
    else say('更新を開始できませんでした（'+r.status+'）。');
  }catch(e){say('GitHub に接続できませんでした。通信状態を確認してください。')}
  btn.disabled=false});
})();</script>'''.replace('__REPO__', REPO).replace('__WF__', WORKFLOW).replace('__REF__', BRANCH)
