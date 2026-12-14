// 種族Lvは全用途で共通。ゲーム内のプリセットに合わせ、達成した枠は用途別に記録する。
(() => {
  const root = document.getElementById('pets');
  const plans = JSON.parse(document.getElementById('pet-goals').textContent);
  const modes = [...root.querySelector('.pet-modes').querySelectorAll('button')];
  const genera = [...root.querySelector('.pet-genera').querySelectorAll('button')];
  const level = root.querySelector('[data-pet-level]');
  const lockCount = root.querySelector('[data-pet-locks]');
  const rows = document.getElementById('pet-rows');
  const checks = [...rows.querySelectorAll('input[type="checkbox"]')];
  const rollInputs = [...rows.querySelectorAll('[data-pet-roll]')];
  const status = root.querySelector('[data-pet-save]');
  const cost = root.querySelector('[data-pet-cost]');
  const reviewBox = document.getElementById('pet-review');
  const key = 'aion2guide:v1:pets';
  const levels = {};
  const locks = {};
  const rolls = {};
  const done = new Set();
  // 旧版のチェックは枠番号だけの記録。主目標を入れ替えた枠は確認するまで集計から外す。
  const oldGoals = {
    'both/natura/4': '完璧',
    'pvp/natura/7': '鉄壁',
    'pvp/varian/7': '鉄壁',
    'pvp/special/4': 'ダメージ増幅',
  };
  const review = new Set();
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
    for (const id of previous) {
      if (typeof id === 'string' && /^(both|pve|pvp)\/(cogni|fera|natura|varian|special)\/[1-9](?:\/@[a-z-]+)?$/.test(id)) done.add(id);
    }
    for (const id of Object.keys(rolls)) delete rolls[id];
    for (const [id, value] of Object.entries(saved.rolls || {})) {
      if (/^(both|pve|pvp)\/(cogni|fera|natura|varian|special)\/[1-9](?:\/@[a-z-]+)?$/.test(id) && Number.isFinite(value) && value >= 0) rolls[id] = value;
    }
    for (const button of genera) {
      const g = button.dataset.genus;
      const lv = saved.levels?.[g];
      if (Number.isInteger(lv) && lv >= 1 && lv <= 10) levels[g] = lv;
      else delete levels[g];
      const n = saved.locks?.[g];
      if (Number.isInteger(n) && n >= 0 && n <= 8) locks[g] = n;
      else delete locks[g];
    }
    review.clear();
    for (const id of Object.keys(oldGoals)) {
      if (done.has(id) && (!Array.isArray(saved.review) || saved.review.includes(id))) review.add(id);
    }
    return saved;
  }
  const saved = load();
  const hashMode = () => (/^#pets-(both|pve|pvp)$/.exec(location.hash)?.[1]);
  let mode = hashMode() || modes.find(b => b.dataset.petMode === saved.mode)?.dataset.petMode || 'both';
  let genus = (genera.find(b => b.dataset.genus === saved.genus) || genera[0]).dataset.genus;

  function save(change) {
    // 別タブが更新した進捗を保ち、この操作の差分だけを加える。
    if (canSave) load();
    if (change) change();
    try {
      localStorage.setItem(key, JSON.stringify({mode, genus, levels, locks, rolls, done: [...done], review: [...review]}));
      canSave = true;
    } catch {
      canSave = false;
    }
    render();
  }

  const unlocked = (g, slot) => !levels[g] || Number(slot) <= levels[g];
  const conditions = () => {
    const value = window.A2Conditions || {};
    return {
      precision: ['miss', 'ok', 'cap'].includes(value.precision) ? value.precision : 'unknown',
      hard: ['resisted', 'effective'].includes(value.hard) ? value.hard : 'unknown',
    };
  };
  const groupOf = slot => Number(rows.querySelector('[data-slot="' + slot + '"]').closest('.pet-row').dataset.group);
  function variantFor(m, group, g) {
    const current = conditions();
    if (m === 'pve' && group === 3 && current.precision === 'miss') return 'precision-miss';
    if (m === 'pve' && group === 3 && current.precision === 'cap') return 'precision-cap';
    if (m === 'pve' && group === 4 && g === 'special' && current.hard === 'resisted') return 'hard-resisted';
    return '';
  }
  const slotIDFor = (m, g, slot) => {
    const base = [m, g, slot].join('/');
    const key = variantFor(m, groupOf(slot), g);
    return base + (key ? '/@' + key : '');
  };
  const slotID = (g, slot) => slotIDFor(mode, g, slot);
  const completedFor = (m, g, slot) => unlocked(g, slot) && done.has(slotIDFor(m, g, slot)) && !review.has(slotIDFor(m, g, slot));
  const completed = (g, slot) => completedFor(mode, g, slot);
  function goalFor(m, g, group) {
    if (m === 'pve' && group === 3 && conditions().precision === 'miss')
      return ['PvE命中', '攻撃を防がれる間はこちら。十分に当たるようになったらクリティカルへ切り替えます。'];
    if (m === 'pve' && group === 3 && conditions().precision === 'cap')
      return ['既存の高数値を維持', 'クリティカルは上限です。追加命中・PvE命中・封魂石ダメージの高数値を残し、再抽選を止めます。'];
    if (m === 'pve' && group === 4 && g === 'special' && conditions().hard === 'resisted')
      return ['ダメージ増幅', '強打が抵抗される相手では発動しません。方向を問わず効くダメージ増幅へ切り替えます。'];
    const value = plans[m].goals[g][group];
    if (m === 'pve' && group === 4 && g === 'special' && conditions().hard === 'unknown')
      return [value[0], value[1] + ' 相手の抵抗が未確認なら、高数値のダメージ増幅も残します。'];
    return value;
  }
  const goal = group => goalFor(mode, genus, group);
  const priority = m => m === 'pve' && conditions().precision === 'miss'
    ? [3, ...plans[m].order.filter(group => group !== 3)] : plans[m].order;
  const keepOnly = (m, group) => m === 'pve' && group === 3 && conditions().precision === 'cap';

  function renderNext(modeName) {
    let next, nextGenus;
    for (const group of priority(modeName)) {
      if (keepOnly(modeName, group)) continue;
      const specialFirst = modeName === 'pve' && group === 4 && conditions().hard === 'effective';
      const buttons = specialFirst ? [...genera].sort((a, b) =>
        Number(b.dataset.genus === 'special') - Number(a.dataset.genus === 'special')) : genera;
      for (const button of buttons) {
        const g = button.dataset.genus;
        if (levels[g] && levels[g] < 9) continue;
        for (const input of slotsInGroup(group)) {
          const slot = Number(input.dataset.slot);
          if (unlocked(g, slot) && !completedFor(modeName, g, slot)) {
            nextGenus = g;
            next = button.querySelector('b').textContent + ' ' + '①②③④⑤⑥⑦⑧⑨'[slot - 1] + ' ' + goalFor(modeName, g, group)[0];
            break;
          }
        }
        if (next) break;
      }
      if (next) break;
    }
    const growing = genera.find(b => levels[b.dataset.genus] && levels[b.dataset.genus] < 9);
    if (!next && growing) next = growing.querySelector('b').textContent + '　まず種族Lv9まで育成';
    document.querySelectorAll('[data-pet-next="' + modeName + '"]').forEach(element => {
      element.textContent = next || (keepOnly(modeName, 3) ? '再抽選不要（③⑥⑨は維持）' : '全45枠取得済み');
      element.dataset.nextGenus = nextGenus || growing?.dataset.genus || '';
    });
  }
  function slotsInGroup(group) {
    return [...rows.querySelectorAll('[data-group="' + group + '"] [data-slot]')];
  }

  function render() {
    const plan = plans[mode];
    const order = priority(mode);
    root.querySelector('[data-conditions]').hidden = mode !== 'pve';
    for (const b of modes) b.setAttribute('aria-pressed', String(b.dataset.petMode === mode));
    root.querySelector('[data-pet-note]').textContent = plan.note;
    let total = 0;
    for (const b of genera) {
      const g = b.dataset.genus;
      const count = checks.filter(c => completed(g, c.dataset.slot)).length;
      total += count;
      b.setAttribute('aria-pressed', String(g === genus));
      const pending = checks.some(c => unlocked(g, c.dataset.slot) && review.has(slotID(g, c.dataset.slot)));
      const badge = b.querySelector('span');
      badge.textContent = pending ? '要確認' : count + '/9';
      badge.classList.toggle('pet-review', pending);
      b.querySelector('small').textContent = goalFor(mode, g, order[0])[0];
      if (g === genus) root.querySelector('h3').textContent = b.querySelector('b').textContent + 'の目標';
    }
    root.querySelector('progress').value = total;
    root.querySelector('.pet-total strong').textContent = '取得済み ' + total + ' / 45 枠';
    level.value = levels[genus] || '';
    const lv = levels[genus];
    const maxLocks = lv ? Math.min(8, lv - 1) : 8;
    for (const option of lockCount.options) option.disabled = Number(option.value) > maxLocks;
    lockCount.value = Math.min(locks[genus] || 0, maxLocks);
    const lock = Number(lockCount.value);
    const price = plan.costs[String(lock)];
    const stage = !lv ? '種族Lvを入力するとロック時期を判定します。'
      : lv < 9 ? '育成中はロック0枠。良品は別プリセットに残します。'
      : lv === 9 ? '4枠目の唯一以上を狙い始めます。本格ロックはLv10から。'
      : 'Lv10。目安以上の効果からロックし、完成へ進めます。';
    cost.textContent = stage + '　現在の1回分は魂結晶' + price[0] + '・' + Number(price[1]).toLocaleString() + 'ギーナ。' +
      (genus === 'special' ? '特殊は共用魂結晶を優先します。' : '種族専用の魂結晶を優先します。');
    // 唯一以上の排出率（Lv9 11%、Lv10 20%）を④の候補数で割った試算。
    if (lv >= 9 && !completed(genus, 4)) {
      const chance = (lv === 10 ? 0.20 : 0.11) / (genus === 'special' ? 12 : 14);
      const average = Math.round(1 / chance);
      const ninety = Math.ceil(Math.log(0.1) / Math.log1p(-chance));
      cost.textContent += '　④を未ロックで「' + goal(4)[0] + '」の唯一以上を狙う目安は1回' +
        (chance * 100).toFixed(2) + '%、平均約' + average + '回（魂結晶約' +
        Math.round(price[0] / chance).toLocaleString() + '）、90%到達は' + ninety + '回。';
    }

    let next = '', reviewID = '', question = '';
    for (const group of order) {
      const row = rows.querySelector('[data-group="' + group + '"]');
      const [target, hint] = goal(group);
      const benchmark = plan.values[target];
      row.querySelector('b').textContent = target;
      row.querySelector('small').textContent = hint;
      for (const input of row.querySelectorAll('input')) {
        if (input.type !== 'checkbox') continue;
        const slot = input.dataset.slot;
        input.checked = completed(genus, slot);
        input.disabled = !unlocked(genus, slot);
        input.indeterminate = !input.disabled && review.has(slotID(genus, slot));
        if (input.indeterminate) {
          reviewID = slotID(genus, slot);
          question = slot + '枠目の目標が「' + oldGoals[reviewID] + '」から「' + target + '」に変わりました。';
        }
        input.setAttribute('aria-label', slot + '枠目　' + target);
        if (!next && !input.checked && !input.disabled && !keepOnly(mode, group))
          next = slot + '枠目の「' + target + '」';
        const valueInput = row.querySelector('[data-pet-roll="' + slot + '"]');
        const result = valueInput.closest('.pet-slot').querySelector('[data-roll-result]');
        const id = slotID(genus, slot);
        valueInput.value = rolls[id] ?? '';
        valueInput.disabled = input.disabled || !benchmark;
        valueInput.placeholder = benchmark ? String(benchmark[0]) : '保持';
        valueInput.setAttribute('aria-label', slot + '枠目の' + target + 'の現在値');
        const value = rolls[id];
        const unit = benchmark?.[2] || '';
        const grade = benchmark && Number.isFinite(value)
          ? value > benchmark[1] ? '上限超過・入力を確認'
            : value >= benchmark[0] && lv && lv < 10 ? '別プリセットに保存'
            : value === benchmark[1] ? '上限' : value >= benchmark[0] ? 'ロック候補' : '更新候補'
          : '';
        const thresholdLabel = group === 4 || group === 7 ? '唯一以上' : '目安';
        const box = valueInput.closest('.pet-slot');
        box.classList.toggle('good', grade === 'ロック候補');
        box.classList.toggle('best', grade === '上限');
        result.textContent = grade || (benchmark ? thresholdLabel + benchmark[0] + unit + '／上限' + benchmark[1] + unit : '高数値なら維持');
      }
      // 操作中のチェックボックスがフォーカスを失わないよう、並べ替えは目的の変更時のみ。
      if (rows.dataset.order !== order.join()) rows.append(row);
    }
    rows.dataset.order = order.join();
    let advice = next ? '次に狙うのは' + next :
      (keepOnly(mode, 3) ? '③⑥⑨は現状維持。他の枠は取得済みです。' : 'この種族は9枠すべて取得済みです。');
    if (lv && lv < 9) {
      const tip = genus !== 'special' && lv < 7
        ? '4枠目の増幅系はLv7からです。' : '育成中はロックを控えめに。';
      advice = '次は種族Lv' + (lv + 1) + 'で' + (lv + 1) + '枠目を開放。' + tip;
    }
    root.querySelector('.pet-next span').textContent = question || advice;
    reviewBox.hidden = !reviewID;
    reviewBox.dataset.reviewId = reviewID;
    status.textContent = '種族Lvと取得済みの枠は手入力です。' + (canSave
      ? 'チェックは目的別にこのブラウザに保存します。'
      : 'この環境では保存できません。再読み込みすると入力は失われます。');
    renderNext('pve');
    renderNext('pvp');
  }

  for (const hint of document.querySelectorAll('[data-pet-next]')) {
    hint.closest('a')?.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
      mode = hint.dataset.petNext;
      genus = hint.dataset.nextGenus || genus;
      save();
    });
  }
  for (const b of modes) b.addEventListener('click', () => {
    mode = b.dataset.petMode;
    history.replaceState(null, '', '#' + b.id);
    save();
  });
  for (const b of genera) b.addEventListener('click', () => { genus = b.dataset.genus; save(); });
  level.addEventListener('change', () => save(() => {
    if (level.value) levels[genus] = Number(level.value);
    else delete levels[genus];
  }));
  lockCount.addEventListener('change', () => save(() => { locks[genus] = Number(lockCount.value); }));
  function record(id, checked) {
    save(() => {
      review.delete(id);
      if (checked) done.add(id);
      else done.delete(id);
    });
  }
  for (const input of checks) {
    input.addEventListener('change', () => record(slotID(genus, input.dataset.slot), input.checked));
  }
  for (const input of rollInputs) {
    input.addEventListener('change', () => save(() => {
      const id = slotID(genus, input.dataset.petRoll);
      const value = input.value === '' ? null : Number(input.value);
      if (value == null || !Number.isFinite(value) || value < 0) delete rolls[id];
      else rolls[id] = value;
    }));
  }
  for (const button of reviewBox.querySelectorAll('button')) {
    button.addEventListener('click', () => record(reviewBox.dataset.reviewId, button.value === 'yes'));
  }
  window.addEventListener('storage', event => {
    if (canSave && (event.key === key || event.key === null)) {
      load();
      render();
    }
  });
  window.addEventListener('a2conditions', render);
  window.addEventListener('hashchange', () => {
    const requested = hashMode();
    if (requested && requested !== mode) {
      mode = requested;
      save();
    }
  });
  render();
})();
