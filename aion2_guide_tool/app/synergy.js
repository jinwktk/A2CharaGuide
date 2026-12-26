// 各キャラの同じ相手で観測した条件を、組み合わせと調律で共有する。
(() => {
  'use strict';
  const fields = {
    precision: ['命中とクリティカル', [
      ['unknown', 'まだ測っていない'], ['miss', 'ミス・パリィが出る'],
      ['ok', '命中は十分・クリ率に余地あり'], ['cap', '命中は十分・クリ率も上限']
    ]],
    hard: ['強打', [
      ['unknown', 'まだ測っていない'], ['resisted', '抵抗されて発動しない'],
      ['effective', '発動を確認した']
    ]]
  };
  const roots = [...document.querySelectorAll('[data-conditions]')];
  const keys = new Set(['nimeiya', ...roots.map(root => root.dataset.conditions || 'nimeiya')]);
  const states = {};
  const controls = {};
  for (const character of keys) {
    const state = {};
    let saved;
    try {
      saved = JSON.parse(localStorage.getItem(`aion2guide:v1:${character}:conditions`));
    } catch { /* 保存不可・壊れた値なら初期値 */ }
    for (const [name, [, choices]] of Object.entries(fields)) {
      state[name] = choices.some(([value]) => value === saved?.[name]) ? saved[name] : 'unknown';
    }
    states[character] = state;
    controls[character] = {inputs: [], messages: []};
  }
  window.A2ConditionsByCharacter = states;
  window.A2Conditions = states.nimeiya;

  function paint(character, stored) {
    const state = states[character];
    const {inputs, messages} = controls[character];
    for (const input of inputs) input.value = state[input.dataset.condition];
    const main = character === 'nimeiya';
    const precision = {
      unknown: 'まず通常攻撃のミスとパリィを確認。装備の命中は残す。',
      miss: main ? '命中を維持し、ペットの③⑥⑨でPvE命中を補う。' :
        '命中を維持し、命中を補ってからほかの効果を狙う。',
      ok: '余った命中を少しずつクリティカルへ。交換後に再測定。',
      cap: '命中と上限を維持し、クリティカルの追加より増幅を優先。'
    };
    const hard = {
      unknown: '強打は発動を確かめてから厳選。',
      resisted: main ? '特殊種④はダメージ増幅を優先。' : '強打を調律候補から外す。',
      effective: main ? '特殊種④は強打を候補に。' : '強打を調律候補にできる。'
    };
    for (const msg of messages) {
      msg.textContent = precision[state.precision] + hard[state.hard] +
        (stored ? '' : '（この画面内のみ。保存できません）');
    }
  }
  for (const root of roots) {
    const character = root.dataset.conditions || 'nimeiya';
    const characterName = root.dataset.conditionName || (character === 'nimeiya' ? 'にめいや' : character);
    const state = states[character];
    const {inputs, messages} = controls[character];
    const group = document.createElement('fieldset');
    group.className = 'mix-conditions';
    const legend = document.createElement('legend');
    legend.textContent = `${characterName}の対ボス実測（PvE）`;
    group.append(legend);
    for (const [name, [title, choices]] of Object.entries(fields)) {
      const label = document.createElement('label');
      label.textContent = title;
      const input = document.createElement('select');
      input.dataset.condition = name;
      for (const [value, text] of choices) input.add(new Option(text, value));
      input.addEventListener('change', () => {
        if (!choices.some(([value]) => value === input.value)) return;
        state[name] = input.value;
        let stored = true;
        try {
          localStorage.setItem(`aion2guide:v1:${character}:conditions`, JSON.stringify(state));
        } catch { stored = false; }
        paint(character, stored);
        window.dispatchEvent(new CustomEvent('a2conditions', {detail: character}));
      });
      label.append(input);
      inputs.push(input);
      group.append(label);
    }
    const msg = document.createElement('p');
    msg.setAttribute('role', 'status');
    messages.push(msg);
    group.append(msg);
    const note = document.createElement('small');
    note.textContent = character === 'nimeiya'
      ? '装備調律とペット理解度に共通。確定クリティカルを除いて判定し、相手や装備を変えたら見直す。'
      : '装備調律とペット④の対ボス比較に使用。確定クリティカルを除いて判定し、相手や装備を変えたら見直す。';
    group.append(note);
    root.append(group);
  }
  for (const character of keys) paint(character, true);

  const lab = document.getElementById('pet-fourth');
  if (!lab || !window.A2GP) return;
  const labKey = 'aion2guide:v1:fourth';
  const mode = lab.querySelector('[data-fourth-mode]');
  const note = lab.querySelector('[data-fourth-note]');
  const values = [...lab.querySelectorAll('[data-fourth]')];
  const rows = [...lab.querySelectorAll('[data-fourth-k]')];
  const average = lab.querySelector('[data-fourth-avg]');
  let prior;
  try { prior = JSON.parse(localStorage.getItem(labKey)); } catch { /* 独立した試算 */ }
  if (prior?.mode === 'pve') mode.value = prior.mode;
  for (const input of values) {
    const value = prior?.[input.dataset.fourth];
    if (Number.isFinite(value) && value >= 0 && value <= Number(input.max)) input.value = value;
  }
  function compare(saveValues = false) {
    const data = {mode: mode.value};
    let valid = true;
    for (const input of values) {
      const ok = Number.isFinite(input.valueAsNumber) && input.validity.valid;
      input.setAttribute('aria-invalid', String(!ok));
      data[input.dataset.fourth] = input.valueAsNumber;
      if (!ok) valid = false;
    }
    let ampSum = 0, hardSum = 0;
    for (const row of [...rows, average]) {
      const [amp, hard, best] = row.querySelectorAll('td');
      amp.className = hard.className = '';
      if (!valid) {
        amp.textContent = hard.textContent = best.textContent = '—';
        continue;
      }
      const who = row.dataset.fourthK;
      const resisted = row !== average && mode.value === 'boss' &&
        states[who]?.hard === 'resisted';
      const scores = row === average
        ? [ampSum / rows.length, hardSum / rows.length]
        : window.A2GP[who]().fourth(data.mode, data.normal, data.amp, resisted ? 0 : data.hard);
      if (row !== average) {
        ampSum += scores[0];
        hardSum += scores[1];
      }
      amp.textContent = scores[0].toFixed(2);
      hard.textContent = resisted ? '抵抗' : scores[1].toFixed(2);
      if (amp.textContent === hard.textContent) {
        best.textContent = '同等';
      } else if (resisted || scores[0] > scores[1]) {
        amp.className = 'mix-best';
        best.textContent = '増幅';
      } else {
        hard.className = 'mix-best';
        best.textContent = '強打';
      }
    }
    note.textContent = valid
      ? `各キャラの推奨ビルドで④を含めない場合が100です。1セットを同じ頻度で共有するなら${rows.length}人平均、メイン重視ならにめいやの行を見ます。強打は各キャラの対ボス実測を使い、「抵抗」のキャラはその追加分を0として平均します。`
      : '入力を確認してください。通常4種の合計は0〜16、特殊の各候補は0〜3まで、小数第2位まで入力できます。';
    if (valid && saveValues) {
      try { localStorage.setItem(labKey, JSON.stringify(data)); }
      catch { note.textContent += '（この画面内のみ。保存できません）'; }
    }
  }
  lab.addEventListener('input', () => compare(true));
  lab.querySelector('[data-fourth-reset]').addEventListener('click', () => {
    for (const input of values) input.value = input.defaultValue;
    mode.value = 'boss';
    compare(true);
  });
  window.addEventListener('a2conditions', () => compare());
  compare();
})();
