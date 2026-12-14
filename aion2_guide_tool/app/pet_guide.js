// 種族Lvは全用途で共通。ゲーム内のプリセットに合わせ、達成した枠は用途別に記録する。
(() => {
  const root = document.getElementById('pets');
  const plans = JSON.parse(document.getElementById('pet-goals').textContent);
  const modes = [...root.querySelector('.pet-modes').querySelectorAll('button')];
  const genera = [...root.querySelector('.pet-genera').querySelectorAll('button')];
  const level = root.querySelector('select');
  const rows = document.getElementById('pet-rows');
  const checks = [...rows.querySelectorAll('input')];
  const status = root.querySelector('[data-pet-save]');
  const key = 'aion2guide:v1:pets';
  const levels = {};
  const done = new Set();
  let canSave = true;
  function load() {
    let saved;
    try {
      saved = JSON.parse(localStorage.getItem(key) || '{}') || {};
    } catch {
      canSave = false;
      return {};
    }
    const previous = new Set(Array.isArray(saved.done) ? saved.done : []);
    done.clear();
    for (const button of genera) {
      const g = button.dataset.genus;
      const lv = saved.levels?.[g];
      if (Number.isInteger(lv) && lv >= 1 && lv <= 10) levels[g] = lv;
      else delete levels[g];
      for (const m of Object.keys(plans)) {
        for (const input of checks) {
          const id = [m, g, input.dataset.slot].join('/');
          if (previous.has(id)) done.add(id);
        }
      }
    }
    return saved;
  }
  const saved = load();
  let mode = modes.find(b => b.dataset.petMode === saved.mode)?.dataset.petMode || 'both';
  let genus = genera.find(b => b.dataset.genus === saved.genus)?.dataset.genus || 'special';

  function save(change) {
    // 別タブが更新した進捗を保ち、この操作の差分だけを加える。
    if (canSave) load();
    if (change) change();
    try {
      localStorage.setItem(key, JSON.stringify({mode, genus, levels, done: [...done]}));
      canSave = true;
    } catch {
      canSave = false;
    }
    render();
  }

  const unlocked = (g, slot) => !levels[g] || Number(slot) <= levels[g];
  const completed = (g, slot) => unlocked(g, slot) && done.has([mode, g, slot].join('/'));

  function render() {
    const plan = plans[mode];
    for (const b of modes) b.setAttribute('aria-pressed', String(b.dataset.petMode === mode));
    root.querySelector('[data-pet-note]').textContent = plan.note;
    let total = 0;
    for (const b of genera) {
      const g = b.dataset.genus;
      const count = checks.filter(c => completed(g, c.dataset.slot)).length;
      total += count;
      b.setAttribute('aria-pressed', String(g === genus));
      b.querySelector('span').textContent = count + '/9';
      b.querySelector('small').textContent = plan.goals[g][plan.order[0]][0];
      if (g === genus) root.querySelector('h3').textContent = b.querySelector('b').textContent + 'の目標';
    }
    root.querySelector('progress').value = total;
    root.querySelector('.pet-total strong').textContent = '取得済み ' + total + ' / 45 枠';
    level.value = levels[genus] || '';

    let next = '';
    for (const group of plan.order) {
      const row = rows.querySelector('[data-group="' + group + '"]');
      const [goal, hint] = plan.goals[genus][group];
      row.querySelector('b').textContent = goal;
      row.querySelector('small').textContent = hint;
      for (const input of row.querySelectorAll('input')) {
        const slot = input.dataset.slot;
        input.checked = completed(genus, slot);
        input.disabled = !unlocked(genus, slot);
        input.setAttribute('aria-label', slot + '枠目　' + goal);
        if (!next && !input.checked && !input.disabled) next = slot + '枠目の「' + goal + '」';
      }
      // 操作中のチェックボックスがフォーカスを失わないよう、並べ替えは目的の変更時のみ。
      if (rows.dataset.mode !== mode) rows.append(row);
    }
    rows.dataset.mode = mode;
    const lv = levels[genus];
    let advice = next ? '次に狙うのは' + next : 'この種族は9枠すべて取得済みです。';
    if (lv && lv < 9) {
      const tip = genus !== 'special' && lv < 7
        ? '4枠目の増幅系はLv7からです。' : '育成中はロックを控えめに。';
      advice = '次は種族Lv' + (lv + 1) + 'で' + (lv + 1) + '枠目を開放。' + tip;
    }
    root.querySelector('.pet-next').textContent = advice;
    status.textContent = '種族Lvと取得済みの枠は手入力です。' + (canSave
      ? 'チェックは目的別にこのブラウザに保存します。'
      : 'この環境では保存できません。再読み込みすると入力は失われます。');
  }

  for (const b of modes) b.addEventListener('click', () => { mode = b.dataset.petMode; save(); });
  for (const b of genera) b.addEventListener('click', () => { genus = b.dataset.genus; save(); });
  level.addEventListener('change', () => save(() => {
    if (level.value) levels[genus] = Number(level.value);
    else delete levels[genus];
  }));
  for (const input of checks) input.addEventListener('change', () => save(() => {
    const id = [mode, genus, input.dataset.slot].join('/');
    if (input.checked) done.add(id);
    else done.delete(id);
  }));
  window.addEventListener('storage', event => {
    if (canSave && (event.key === key || event.key === null)) {
      load();
      render();
    }
  });
  render();
})();
