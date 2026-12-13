// 装備の取得状況は公式データを基本にし、未反映の手動チェックだけを端末に残す。
(() => {
  const root = document.getElementById('tuning');
  if (!root) return;
  const gear = JSON.parse(document.getElementById('tu-data').textContent);
  const get = name => root.querySelector('[data-tu-' + name + ']');
  const key = 'aion2guide:v1:nimeiya:tuning';
  const esc = value => String(value).replace(/[&<>"]/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'}[c]));
  const chance = p => p ? (p * 100).toFixed(2).replace(/0$/, '') + '%' : '不明';
  const gain = g => g == null ? '対象外' : '+' + g.toFixed(2) + '%';
  const missing = gear.filter(g => g.status !== 'ok');
  const targets = gear.filter(g => g.status === 'ok').flatMap(g => {
    // 装備が変化した部位では古いチェックを引き継がない。
    const snapshot = JSON.stringify([g.currentItem, g.targets.map(t => [t.name, t.value, t.replace])]);
    return g.targets.map(t => ({...t, group:g, id:g.slot + '/' + t.name, snapshot}));
  });

  let saved = {};
  let canSave = true;
  try { saved = JSON.parse(localStorage.getItem(key) || '{}') || {}; }
  catch { canSave = false; }
  const changes = new Map();
  // 一時的に装備詳細が欠けても、その部位のチェックは次の取得まで保留する。
  const deferred = Object.entries(saved).filter(([id]) =>
    missing.some(g => g.status === 'missing' && id.startsWith(g.slot + '/')));
  for (const t of targets) {
    const entry = saved[t.id];
    if (entry?.snapshot === t.snapshot && typeof entry.checked === 'boolean' && entry.checked !== !!t.value)
      changes.set(t.id, entry);
  }
  function save() {
    try {
      if (changes.size || deferred.length)
        localStorage.setItem(key, JSON.stringify(Object.fromEntries([...deferred, ...changes])));
      else localStorage.removeItem(key);
      canSave = true;
    } catch { canSave = false; }
  }
  if (Object.keys(saved).length !== changes.size + deferred.length) save();
  const done = t => changes.get(t.id)?.checked ?? !!t.value;
  const score = t => t.chance && t.gain != null ? t.chance * t.gain : -1;
  const unowned = (slot, name) => targets.some(t => t.group.slot === slot && t.name === name && !done(t));

  function row(t, rank) {
    const completed = done(t);
    const part = esc(t.group.label);
    const label = esc(t.name);
    const current = completed ? (t.value || '手動で取得済み') : (t.replace || '要確認');
    const note = t.note ? '<small>' + esc(t.note) + '</small>' : '';
    const stat = (title, value, cls = '') => '<span class="' + cls + '"><small>' + title + '</small>' + value + '</span>';
    return '<div class="tu-row"><label><input type="checkbox" data-tu-check="' + esc(t.id) +
      '" aria-label="' + part + 'の' + label + 'を取得済みにする"' + (completed ? ' checked' : '') + '>' +
      '<span><small>' + (rank ? rank + '位　' + part + '　' : '') + '優先' + t.priority + '</small>' +
      '<b class="' + (completed ? 'tu-done' : '') + '">' + label + '</b></span></label>' +
      '<div><small>' + (completed ? '現在値' : '替える候補') + '</small>' + esc(current) + '</div>' +
      '<div class="tu-stats">' + stat('火力上昇', gain(t.gain), 'tu-gain') +
      stat('出る確率', chance(t.chance)) + stat('目安', t.chance ? Math.round(1/t.chance) + '回' : '不明') +
      '</div>' + note + '</div>';
  }

  function renderGear() {
    const opened = new Set([...root.querySelectorAll('details[open]')].map(d => d.dataset.slot));
    const groups = gear.map(g => {
      const list = targets.filter(t => t.group === g);
      const wanted = list.filter(t => !done(t));
      const probability = wanted.every(t => t.chance) ?
        Math.round(wanted.reduce((s,t) => s + t.chance, 0) * 10000) / 10000 : null;
      return {g, list, wanted, probability};
    });
    get('gear').innerHTML = groups.map(({g, list, wanted, probability}) => {
      const item = esc(g.currentItem || g.item);
      if (g.status !== 'ok') {
        const reason = g.status === 'changed' ? '装備変更のため対象外' : '装備データ不足';
        return '<div class="pn"><div class="pnb">' + esc(g.label) + '　' + item + '　' + reason + '</div></div>';
      }
      const rank = groups.filter(o => o.probability > probability).length + 1;
      const odds = !wanted.length ? '<span class="tu-done">完成</span>' :
        '当たり確率 ' + chance(probability) + (probability ? '（' + rank + '位）' : '');
      return '<details class="pn" data-slot="' + esc(g.slot) + '"' + (opened.has(g.slot) ? ' open' : '') + '>' +
        '<summary>' + esc(g.label) + '　' + (list.length - wanted.length) + ' / ' + list.length + '　' + odds +
        '<small>' + item + '</small></summary><p class="note">' + esc(g.hint) + '</p>' +
        list.map(t => row(t, 0)).join('') + '</details>';
    }).join('');
  }

  function render() {
    const next = targets.filter(t => !done(t)).sort((a,b) => score(b) - score(a) || a.priority - b.priority);
    const count = targets.length - next.length;
    const total = targets.length;
    const progress = total ? '取得済み ' + count + ' / ' + total + ' 枠（' + Math.round(100*count/total) + '%）' : '集計できる装備がありません';
    get('total').textContent = progress;
    const bar = root.querySelector('progress');
    bar.max = total || 1;
    bar.value = count;
    get('reset').disabled = !changes.size;
    get('message').textContent = !canSave ? 'このブラウザでは手動チェックを保存できません。' :
      changes.size ? '手動で変更した ' + changes.size + ' 枠をこの端末に保存しました。' :
      'ゲームで取得した枠をチェックできます。変更はこの端末だけに保存します。';
    const warnings = [];
    if (missing.length) warnings.push('装備変更・情報不足のため集計対象外　' + missing.map(g => g.label).join('、'));
    if (unowned('Gloves','炎のローブ') && unowned('Gloves','クリティカル'))
      warnings.push('腕は「炎のローブ」を先に狙い、次にクリティカルを狙います。');
    if (unowned('Torso','炎のローブ') && targets.some(t => t.group.slot === 'Torso' && t.replace.startsWith('命中 ')))
      warnings.push('ルドラで命中が足りない間は、胴の命中を残してください。');
    get('caution').innerHTML = warnings.length ? '<div class="tu-warn">' + warnings.map(esc).join('<br>') + '</div>' : '';
    const end = missing.length ? '確認できた部位に未取得の枠はありません。' : 'すべての目標がそろいました。';
    get('list').innerHTML = next.length ? next.map((t,i) => row(t,i+1)).join('') : '<p>' + end + '</p>';
    document.querySelectorAll('[data-tu-summary]').forEach(el => {
      el.textContent = progress + (next.length && score(next[0]) >= 0 ?
        '　期待値1位　' + next[0].group.label + 'の' + next[0].name : '');
    });
    renderGear();
  }

  root.addEventListener('change', event => {
    const input = event.target.closest('input[data-tu-check]');
    if (!input) return;
    const t = targets.find(target => target.id === input.dataset.tuCheck);
    if (!t) return;
    const group = input.closest('details');
    const oldIndex = [...get('list').querySelectorAll('input')].indexOf(input);
    if (input.checked === !!t.value) changes.delete(t.id);
    else changes.set(t.id, {checked:input.checked, snapshot:t.snapshot});
    save();
    render();
    const focus = group ? [...get('gear').querySelectorAll('input')].find(i => i.dataset.tuCheck === t.id) :
      get('list').querySelectorAll('input')[oldIndex] || get('reset');
    focus?.focus({preventScroll:true});
  });
  get('reset').addEventListener('click', () => { changes.clear(); save(); render(); });
  root.querySelectorAll('[data-tu-show]').forEach(button => button.addEventListener('click', () => {
    root.querySelectorAll('[data-tu-show]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
    root.querySelectorAll('[data-tu-pane]').forEach(p => p.hidden = p.dataset.tuPane !== button.dataset.tuShow);
  }));
  render();
})();
