// 公式装備を基本にし、未反映の手動チェックだけをキャラ別に端末へ残す。
(() => {
  'use strict';
  const main = 'nimeiya';
  const esc = value => String(value).replace(/[&<>"]/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'}[c]));
  const chance = p => Number.isFinite(p) && p > 0
    ? (p * 100).toFixed(2).replace(/0$/, '') + '%' : '未推定';
  const gain = (g, digits = 2) => Number.isFinite(g)
    ? (g >= 0 ? '+' : '') + g.toFixed(digits) + '%' : '未推定';
  const sharedSelectors = {next:'[data-tu-next]', summary:'[data-tu-summary]'};
  const matches = (name, character) => [...document.querySelectorAll(sharedSelectors[name])]
    .filter(el => {
      const value = el.dataset['tu' + name[0].toUpperCase() + name.slice(1)];
      return value === character || (character === main && value === '');
    });

  function create(root) {
    const character = root.dataset.tuCharacter || main;
    const storageKey = 'aion2guide:v1:' + character + ':tuning';
    const get = name => root.querySelector('[data-tu-' + name + ']');
    const json = root.querySelector('script[data-tu-data]') ||
      (character === main ? document.getElementById('tu-data') : null);
    if (!json) return;
    let gear;
    try { gear = JSON.parse(json.textContent); } catch { return; }
    if (!Array.isArray(gear)) return;

    const excluded = gear.filter(group => group.status !== 'ok');
    const missing = excluded.filter(group => ['missing', 'changed'].includes(group.status));
    const targets = gear.filter(group => group.status === 'ok').flatMap(group => {
      // 旧にめいや版と同じ形式。装備・目標・値が同じ保存だけ引き継ぐ。
      const legacySnapshot = JSON.stringify([group.currentItem, group.targets.map(target =>
        [target.name, target.value, target.replace]), ...(group.keep ? [group.keep] : [])]);
      const snapshot = JSON.stringify([
        group.itemId, group.currentItem, group.currentOptions || [],
        group.targets.map(target => [target.name, target.value, target.replace]),
        ...(group.keep ? [group.keep] : [])
      ]);
      return group.targets.map(target => ({
        ...target, group, id:group.slot + '/' + target.name, snapshot, legacySnapshot
      }));
    });

    let saved = {}, canSave = true, storageBroken = false;
    try {
      const raw = localStorage.getItem(storageKey);
      saved = raw === null ? {} : JSON.parse(raw);
      if (saved === null) { saved = {}; storageBroken = true; }
    }
    catch { canSave = false; storageBroken = true; }
    if (typeof saved !== 'object' || Array.isArray(saved)) {
      saved = {};
      storageBroken = true;
    }
    const changes = new Map();
    let migrated = false;
    const done = target => changes.get(target.id)?.checked ?? !!target.value;
    const slotUsed = target => target.replace && targets.some(other =>
      other !== target && other.group === target.group &&
      other.replace === target.replace && done(other));
    const deferred = Object.entries(saved).filter(([id]) =>
      missing.some(group => group.status === 'missing' && id.startsWith(group.slot + '/')));
    for (const target of targets) {
      const entry = saved[target.id];
      if ([target.snapshot, target.legacySnapshot].includes(entry?.snapshot) &&
          typeof entry.checked === 'boolean' && entry.checked !== !!target.value &&
          !slotUsed(target)) {
        changes.set(target.id, {...entry, snapshot:target.snapshot});
        if (entry.snapshot === target.legacySnapshot) migrated = true;
      }
    }
    function save() {
      try {
        const entries = [...deferred, ...changes];
        if (entries.length) localStorage.setItem(storageKey, JSON.stringify(Object.fromEntries(entries)));
        else localStorage.removeItem(storageKey);
        canSave = true;
      } catch { canSave = false; }
    }
    if (storageBroken || migrated ||
        Object.keys(saved).length !== changes.size + deferred.length) save();

    const score = target => Number.isFinite(target.chance) && target.chance > 0 &&
      Number.isFinite(target.gain) ? target.chance * target.gain : -1;
    const byId = id => targets.find(target => target.id === id);
    const unowned = (slot, name) => targets.some(target =>
      target.group.slot === slot && target.name === name && !done(target));
    const conditions = () => ({
      precision:'unknown', hard:'unknown',
      ...(window.A2ConditionsByCharacter?.[character] ||
        (character === main ? window.A2Conditions : null) || {})
    });
    const manuallyUnchecked = target =>
      !!target.value && changes.get(target.id)?.checked === false;
    function holdReason(target) {
      if (done(target)) return '';
      if (manuallyUnchecked(target))
        return '公式データでは取得済み。ゲーム内で未取得なら、交換元を確認して更新';
      if (target.hold) return target.hold;
      if (!target.replace) return '交換元を公式データから特定できないため保留';
      if (slotUsed(target))
        return '同じ枠の別候補を取得済み。公式データを更新して次の交換元を確認';
      if (score(target) <= 0) return '火力の伸びを確認できないため保留';
      const state = conditions();
      if (/^(?:命中|正確)\s/.test(target.replace) &&
          !['ok', 'cap'].includes(state.precision)) {
        return state.precision === 'miss' ? '命中不足のため、この命中系オプションを残す'
          : '命中を確認するまで、この命中系オプションを残す';
      }
      if (['クリティカル', '正確', '死[トリニエル]', '大地のローブ'].includes(target.name) &&
          state.precision === 'cap') return 'クリティカル上限到達中のため保留';
      if (['強打', '衝撃的中', '知恵[ルミエル]'].includes(target.name) && state.hard !== 'effective')
        return state.hard === 'resisted' ? '対象に強打が発動しないため保留'
          : '対象への強打の有効性を確認するまで保留';
      if (character === main && target.id === 'Gloves/クリティカル' &&
          byId('Gloves/炎のローブ') && !done(byId('Gloves/炎のローブ')))
        return '腕は炎のローブを先に取得する';
      if (character === main && target.id === 'Ring2/炎の槍' &&
          target.replace.startsWith('冬の束縛 ') && !byId('Ring1/炎爆発')?.value)
        return '指輪Aの炎爆発を公式データで確認し、冬の束縛Lv16を維持できる場合に再検討';
      return '';
    }
    const available = target => !done(target) && !holdReason(target);

    function row(target, rank, reason = '', inGear = false) {
      const completed = done(target);
      const part = esc(target.group.label), label = esc(target.name);
      const current = completed ? (target.value || '手動で取得済み')
        : manuallyUnchecked(target) ? '公式値 ' + target.value + '（手動で未取得）'
        : slotUsed(target) ? '要更新' : target.replace || '要確認';
      const status = completed ? '取得済み' : reason ? '保留'
        : (inGear ? '調律 ' : '') + rank + '位';
      const expected = rank ? '1回あたり ' + gain(score(target), 3) : '';
      const keep = rank && target.group.keep ? target.group.keep + 'を維持。' +
        (conditions().precision === 'cap' ? '炎のローブを取得後に更新。'
          : 'クリティカルか炎のローブが付いたら更新。') : '';
      const note = [expected, reason, rank ? target.note : '', rank ? target.group.costNote : '', keep]
        .filter(Boolean).map(esc).join('　');
      const stat = (title, value, cls = '') =>
        '<span class="' + cls + '"><small>' + title + '</small>' + value + '</span>';
      return '<div class="tu-row"><label><input type="checkbox" data-tu-check="' +
        esc(target.id) + '" aria-label="' + part + 'の' + label + 'を取得済みにする"' +
        (completed ? ' checked' : slotUsed(target) ? ' disabled' : '') +
        '><span><small>' + status + (inGear ? '' : '　' + part) + '</small><b class="' +
        (completed ? 'tu-done' : '') + '">' + label + '</b></span></label>' +
        '<div><small>' + (completed ? '現在値' : reason ? '現在の枠' : '外す効果') +
        '</small>' + esc(current) + '</div>' + (completed || reason ? ''
          : '<div class="tu-stats">' + stat('火力差', gain(target.gain), 'tu-gain') +
            stat('出る確率', chance(target.chance)) +
            stat('目安', target.chance ? Math.round(1 / target.chance) + '回' : '未推定') +
            '</div>') + (note ? '<small>' + note + '</small>' : '') + '</div>';
    }

    const reasons = {
      fixed:'調律枠なし', later:'買い替えを優先', unequipped:'未装着',
      missing:'装備データ不足', changed:'装備詳細が一致しないため対象外'
    };
    function reference(group) {
      if (!Number.isSafeInteger(group.reference) || group.reference <= 0) return '';
      const locale = group.reference === 210220011 ? '' : 'ja/';
      return '　<a href="https://aion2.gaming.tools/' + locale + 'items/' + group.reference +
        '" target="_blank" rel="noopener noreferrer">同部位・同Lvの数値表 ↗</a>';
    }
    function options(group) {
      const values = Array.isArray(group.currentOptions)
        ? group.currentOptions.filter(Boolean) : [];
      return values.length ? '<p class="note tu-current-options"><b>現在の追加枠</b>　' +
        values.map(esc).join(' ／ ') + '</p>' : '';
    }
    function renderGear(next) {
      const container = get('gear');
      if (!container) return;
      const opened = new Set([...container.querySelectorAll('details[open]')]
        .map(detail => detail.dataset.slot));
      const groups = gear.map(group => {
        const list = targets.filter(target => target.group === group);
        const wanted = list.filter(available);
        const held = list.filter(target => !done(target) && !available(target));
        const probability = wanted.length && wanted.every(target => target.chance)
          ? Math.round(wanted.reduce((sum, target) => sum + target.chance, 0) * 10000) / 10000
          : null;
        return {group, list, wanted, held, probability};
      });
      container.innerHTML = groups.map(({group, list, wanted, held, probability}) => {
        const item = esc(group.currentItem || group.item || '装備なし');
        const meta = [group.grade, group.level ? 'Lv' + group.level : '']
          .filter(Boolean).map(esc).join('・');
        const hint = group.hint
          ? '<p class="note">' + esc(group.hint) + reference(group) + '</p>'
          : reference(group) ? '<p class="note">' + reference(group).trim() + '</p>' : '';
        if (group.status !== 'ok')
          return '<div class="pn tu-excluded"><div class="pnb"><b>' + esc(group.label) +
            '</b>　' + item + (meta ? ' <small>' + meta + '</small>' : '') +
            '<strong class="tu-held">' + esc(reasons[group.status] || '対象外') +
            '</strong>' + options(group) + hint + '</div></div>';
        const rank = probability === null ? 0
          : groups.filter(entry => entry.probability !== null &&
              entry.probability > probability).length + 1;
        const completed = list.filter(done).length;
        const odds = !wanted.length ? (held.length
          ? '<span class="tu-held">保留 ' + held.length + '枠</span>'
          : '<span class="tu-done">完成</span>')
          : '当たり確率 ' + chance(probability) +
            (rank ? '（確率順 ' + rank + '位）' : '');
        return '<details class="pn" data-slot="' + esc(group.slot) + '"' +
          (opened.has(group.slot) ? ' open' : '') + '><summary>' + esc(group.label) +
          '　' + completed + ' / ' + list.length + '　' + odds + '<small>' + item +
          (meta ? '　' + meta : '') + '</small></summary>' + options(group) + hint +
          list.map(target => row(target, next.indexOf(target) + 1,
            holdReason(target), true)).join('') + '</details>';
      }).join('');
    }

    let bodyRendered = false, gearRendered = false;
    function currentState() {
      const next = targets.filter(available).sort((a, b) =>
        score(b) - score(a) || (a.priority ?? 99) - (b.priority ?? 99));
      return {
        next,
        held:targets.filter(target => !done(target) && !available(target)),
        count:targets.filter(done).length,
        total:targets.length
      };
    }
    function updateExternal({next, held, count, total}) {
      const progress = total ? '取得済み ' + count + ' / ' + total + ' 枠（' +
        Math.round(100 * count / total) + '%）' : '調律できる装備がありません';
      for (const el of matches('summary', character))
        el.textContent = progress + (next.length && score(next[0]) >= 0
          ? '　期待値1位　' + next[0].group.label + 'の' + next[0].name : '');
      const action = next[0] ? next[0].group.label + '　' + next[0].replace +
        ' → ' + next[0].name : held.length
          ? '安全に交換できる候補なし（保留 ' + held.length + '枠）'
          : missing.length ? '対象外の装備あり・公式情報を確認'
          : total ? '調律目標をすべて取得済み' : '調律できる装備なし';
      for (const el of matches('next', character)) el.textContent = action;
    }
    function renderBody(state, includeGear = gearRendered) {
      const {next, held, count, total} = state;
      const heldOpen = !!get('list')?.querySelector('.tu-held-list[open]');
      const progress = total ? '取得済み ' + count + ' / ' + total + ' 枠（' +
        Math.round(100 * count / total) + '%）' : '集計できる装備がありません';
      if (get('total')) get('total').textContent = progress;
      const bar = root.querySelector('progress');
      if (bar) { bar.max = total || 1; bar.value = count; }
      if (get('reset')) get('reset').disabled = !changes.size;
      if (get('message')) get('message').textContent = !canSave
        ? 'このブラウザでは手動チェックを保存できません。'
        : changes.size ? '手動で変更した ' + changes.size + ' 枠をこの端末に保存しました。'
        : 'ゲームで取得した枠をチェックできます。変更はこの端末だけに保存します。';
      const warnings = [];
      const countStatus = status => excluded.filter(group => group.status === status).length;
      if (missing.length) warnings.push('装備変更・情報不足 ' + missing.length + '部位は集計対象外');
      if (countStatus('fixed')) warnings.push('調律枠なし ' + countStatus('fixed') + '部位');
      if (countStatus('later')) warnings.push('買い替え優先 ' + countStatus('later') + '部位');
      if (countStatus('unequipped')) warnings.push('未装着 ' + countStatus('unequipped') + '部位');
      if (character === main && conditions().precision !== 'cap' &&
          unowned('Gloves', '炎のローブ') && unowned('Gloves', 'クリティカル'))
        warnings.push('腕は「炎のローブ」を先に狙い、次にクリティカルを狙います。');
      if (held.length) warnings.push('条件待ちの候補 ' + held.length + '枠は順位から外しています。');
      if (get('caution')) get('caution').innerHTML = warnings.length
        ? '<div class="tu-warn">' + warnings.map(esc).join('<br>') + '</div>' : '';
      const end = held.length ? '今は交換せず、保留中の条件を確認してください。'
        : missing.length ? '集計対象の確認が必要です。装備データを更新してください。'
        : total ? 'すべての目標がそろいました。' : '調律できる装備はありません。';
      const ranked = next.length
        ? next.map((target, index) => row(target, index + 1)).join('')
        : '<p>' + end + '</p>';
      const waiting = held.length ? '<details class="tu-held-list"' +
        (heldOpen ? ' open' : '') + '><summary>保留中 ' +
        held.length + '枠</summary>' +
        held.map(target => row(target, 0, holdReason(target))).join('') + '</details>' : '';
      if (get('list')) get('list').innerHTML = ranked + waiting;
      if (includeGear) { renderGear(next); gearRendered = true; }
      bodyRendered = true;
    }
    function render(includeGear = false) {
      const state = currentState();
      updateExternal(state);
      if (bodyRendered || includeGear) renderBody(state, includeGear || gearRendered);
    }
    function focusAfterRender(targetId, inGear, oldIndex) {
      const container = inGear ? get('gear') : get('list');
      const inputs = [...(container?.querySelectorAll('input[data-tu-check]') || [])];
      const usable = input => !input.disabled && !input.closest('[hidden]') &&
        !input.closest('details:not([open])');
      const exact = inputs.find(input => input.dataset.tuCheck === targetId && usable(input));
      const fallback = inputs[oldIndex] && usable(inputs[oldIndex]) ? inputs[oldIndex]
        : inputs.find(usable);
      const reset = get('reset');
      const control = reset && !reset.disabled ? reset
        : root.querySelector('[data-tu-show][aria-pressed="true"]');
      (exact || fallback || control)?.focus({preventScroll:true});
    }

    root.addEventListener('a2show', () => {
      const pane = root.querySelector('[data-tu-pane="gear"]');
      renderBody(currentState(), gearRendered || (pane && !pane.hidden));
    });
    root.addEventListener('change', event => {
      const input = event.target.closest('input[data-tu-check]');
      if (!input) return;
      const target = targets.find(candidate => candidate.id === input.dataset.tuCheck);
      if (!target) return;
      if (input.checked && slotUsed(target)) { input.checked = false; return; }
      const inGear = input.closest('details[data-slot]');
      const list = get('list');
      const oldIndex = list ? [...list.querySelectorAll('input')].indexOf(input) : -1;
      if (input.checked === !!target.value) changes.delete(target.id);
      else changes.set(target.id, {checked:input.checked, snapshot:target.snapshot});
      save();
      render();
      focusAfterRender(target.id, !!inGear, oldIndex);
    });
    get('reset')?.addEventListener('click', () => {
      changes.clear(); save(); render();
    });
    window.addEventListener('a2conditions', event => {
      if (event.detail && event.detail !== character) return;
      render();
    });
    for (const button of root.querySelectorAll('[data-tu-show]')) {
      button.addEventListener('click', () => {
        for (const candidate of root.querySelectorAll('[data-tu-show]'))
          candidate.setAttribute('aria-pressed', String(candidate === button));
        for (const pane of root.querySelectorAll('[data-tu-pane]'))
          pane.hidden = pane.dataset.tuPane !== button.dataset.tuShow;
        if (button.dataset.tuShow === 'gear' && !gearRendered)
          renderBody(currentState(), true);
      });
    }
    updateExternal(currentState());
  }
  for (const root of document.querySelectorAll('.tu-view[data-tu-character]')) create(root);
})();
