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
  const target = id => targets.find(t => t.id === id);
  const conditions = () => ({precision:'unknown', hard:'unknown', ...(window.A2Conditions || {})});
  function holdReason(t) {
    if (done(t)) return '';
    if (t.hold) return t.hold;
    if (!t.replace) return '交換元を公式データから特定できないため保留';
    const state = conditions();
    if (t.replace.startsWith('命中 ') && !['ok', 'cap'].includes(state.precision))
      return state.precision === 'miss' ? '命中不足のため、この命中を残す' : '命中を確認するまで、この命中を残す';
    if (t.name === 'クリティカル' && state.precision === 'cap')
      return 'クリティカル上限到達中のため保留';
    if (t.name === '強打' && state.hard !== 'effective')
      return state.hard === 'resisted' ? '対象に強打が発動しないため保留' : '対象への強打の有効性を確認するまで保留';
    if (t.id === 'Gloves/クリティカル' && target('Gloves/炎のローブ') && !done(target('Gloves/炎のローブ')))
      return '腕は炎のローブを先に取得する';
    if (t.id === 'Ring2/炎の槍' && t.replace.startsWith('冬の束縛 ') && !target('Ring1/炎爆発')?.value)
      return '指輪Aの炎爆発を公式データで確認し、冬の束縛Lv16を維持できる場合に再検討';
    return '';
  }
  const available = t => !done(t) && !holdReason(t);

  function row(t, rank, reason = '') {
    const completed = done(t);
    const part = esc(t.group.label);
    const label = esc(t.name);
    const current = completed ? (t.value || '手動で取得済み') : (t.replace || '要確認');
    const note = [reason, t.note].filter(Boolean).map(s => '<small>' + esc(s) + '</small>').join('');
    const stat = (title, value, cls = '') => '<span class="' + cls + '"><small>' + title + '</small>' + value + '</span>';
    return '<div class="tu-row"><label><input type="checkbox" data-tu-check="' + esc(t.id) +
      '" aria-label="' + part + 'の' + label + 'を取得済みにする"' + (completed ? ' checked' : '') + '>' +
      '<span><small>' + (rank ? esc(rank) + '　' + part + '　' : '') + '優先' + t.priority + '</small>' +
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
      const wanted = list.filter(available);
      const held = list.filter(t => !done(t) && !available(t));
      const probability = wanted.every(t => t.chance) ?
        Math.round(wanted.reduce((s,t) => s + t.chance, 0) * 10000) / 10000 : null;
      return {g, list, wanted, held, probability};
    });
    get('gear').innerHTML = groups.map(({g, list, wanted, held, probability}) => {
      const item = esc(g.currentItem || g.item);
      if (g.status !== 'ok') {
        const reason = g.status === 'changed' ? '装備変更のため対象外' : '装備データ不足';
        return '<div class="pn"><div class="pnb">' + esc(g.label) + '　' + item + '　' + reason + '</div></div>';
      }
      const rank = groups.filter(o => o.probability > probability).length + 1;
      const completed = list.filter(done).length;
      const odds = !wanted.length ? (held.length ? '<span class="tu-held">保留 ' + held.length + '枠</span>' : '<span class="tu-done">完成</span>') :
        '当たり確率 ' + chance(probability) + (probability ? '（' + rank + '位）' : '');
      return '<details class="pn" data-slot="' + esc(g.slot) + '"' + (opened.has(g.slot) ? ' open' : '') + '>' +
        '<summary>' + esc(g.label) + '　' + completed + ' / ' + list.length + '　' + odds +
        '<small>' + item + '</small></summary><p class="note">' + esc(g.hint) + '</p>' +
        list.map(t => row(t, '', holdReason(t))).join('') + '</details>';
    }).join('');
  }

  function render() {
    const next = targets.filter(available).sort((a,b) => score(b) - score(a) || a.priority - b.priority);
    const held = targets.filter(t => !done(t) && !available(t));
    const count = targets.filter(done).length;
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
    if (held.length) warnings.push('条件待ちの候補 ' + held.length + '枠は順位から外しています。');
    get('caution').innerHTML = warnings.length ? '<div class="tu-warn">' + warnings.map(esc).join('<br>') + '</div>' : '';
    const end = held.length ? '今は交換せず、保留中の条件を確認してください。' :
      missing.length ? '集計対象の確認が必要です。装備データを更新してください。' : 'すべての目標がそろいました。';
    const ranked = next.length ? next.map((t,i) => row(t,(i+1) + '位')).join('') : '<p>' + end + '</p>';
    const waiting = held.length ? '<h4>保留中</h4>' + held.map(t => row(t, '保留', holdReason(t))).join('') : '';
    get('list').innerHTML = ranked + waiting;
    document.querySelectorAll('[data-tu-summary]').forEach(el => {
      el.textContent = progress + (next.length && score(next[0]) >= 0 ?
        '　期待値1位　' + next[0].group.label + 'の' + next[0].name : '');
    });
    const action = next[0] ? next[0].group.label + '　' + next[0].replace + ' → ' + next[0].name :
      held.length ? '安全に交換できる候補なし（保留 ' + held.length + '枠）' :
        missing.length ? '対象外の装備あり・公式情報を確認' : '調律目標をすべて取得済み';
    document.querySelectorAll('[data-tu-next]').forEach(el => { el.textContent = action; });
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
  window.addEventListener('a2conditions', render);
  root.querySelectorAll('[data-tu-show]').forEach(button => button.addEventListener('click', () => {
    root.querySelectorAll('[data-tu-show]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
    root.querySelectorAll('[data-tu-pane]').forEach(p => p.hidden = p.dataset.tuPane !== button.dataset.tuShow);
  }));
  render();
})();
