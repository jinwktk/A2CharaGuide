(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const views = [...document.querySelectorAll('.view')];
  const menu = document.querySelector('.switch');
  const presets = ['boss', 'pvp', 'edit'];
  const read = key => {
    try { return JSON.parse(localStorage.getItem('aion2guide:v1:' + key)); }
    catch { return null; }
  };
  const write = (key, value) => {
    try {
      localStorage.setItem('aion2guide:v1:' + key, JSON.stringify(value));
      return true;
    } catch { return false; }
  };

  function current(link, selected) {
    if (link.hasAttribute('aria-current') === selected) return;
    if (selected) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }

  // ゲームでの前後差をその場で確認する。公式スナップショットや保存した設定は書き換えない。
  for (const box of document.querySelectorAll('.cp-measure')) {
    const stage = box.querySelector('select');
    const before = box.querySelector('[data-before]');
    const after = box.querySelector('[data-after]');
    const output = box.querySelector('output');
    const signed = n => n.toLocaleString('ja-JP', {signDisplay: 'exceptZero'});
    const value = input => {
      const raw = input.value.normalize('NFKC').trim();
      if (!/^(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)$/.test(raw)) return null;
      const number = Number(raw.replaceAll(',', ''));
      return Number.isSafeInteger(number) && number > 0 ? number : null;
    };
    const compare = () => {
      const a = value(before), b = value(after);
      if (a === null || b === null) {
        output.textContent = '変更前と変更後のCPを正の整数で入力してください。';
        return;
      }
      const gap = b - a;
      const estimate = stage.value === '' ? null : Number(stage.value);
      output.textContent = '実測 ' + signed(gap) + ' CP' + (estimate === null
        ? '　比較できる推定値はありません。'
        : '　推定 ' + signed(estimate) + ' CP　実測と推定の差 ' + signed(gap - estimate) + ' CP');
    };
    box.addEventListener('input', compare);
    stage.addEventListener('change', compare);
  }

  function setTab(article, tab) {
    for (const panel of article.querySelectorAll('.preset')) {
      panel.classList.toggle('on', panel.dataset.tab === tab);
    }
    for (const link of article.querySelectorAll('.ptab')) current(link, link.dataset.tab === tab);
    write(article.id + ':tab', tab);
  }

  // 長いキャラクター詳細では、スクロール中も現在位置を示す。
  let jump, sections = [];
  function markSection() {
    if (!jump) return;
    const edge = jump.getBoundingClientRect().bottom + 42;
    let active = sections[0];
    for (const item of sections) {
      if (item.target.getBoundingClientRect().top <= edge) active = item;
    }
    for (const item of sections) current(item.link, item === active);
  }
  let frame;
  function scheduleMark() {
    if (!jump || frame) return;
    frame = requestAnimationFrame(() => { frame = null; markSection(); });
  }
  window.addEventListener('scroll', scheduleMark, {passive: true});
  window.addEventListener('resize', scheduleMark);

  // 盤面への直リンクと「戻る」でも、選択した結晶のグループを復元する。
  function showBoardGroup(panel, slug) {
    for (const item of panel.querySelectorAll('[data-board-panel]')) {
      item.hidden = item.dataset.boardPanel !== slug;
    }
    for (const link of panel.querySelectorAll('[data-sp-link]')) {
      current(link, link.dataset.spLink === slug);
    }
  }
  for (const panel of document.querySelectorAll('.bdp')) showBoardGroup(panel, 'normal');

  function route() {
    let hash = '';
    try { hash = decodeURIComponent(location.hash.slice(1)); }
    catch { /* 読み取れないリンクはホームへ */ }
    const target = byId(hash);
    const view = target?.closest('.view') || byId('top');
    for (const item of views) item.classList.toggle('on', item === view);
    const tuning = view.dataset.tuCharacter;
    const tuningLink = document.querySelector('.gnav a[data-v="tuning"]');
    const entry = view.querySelector('.tu-entry');
    tuningLink.setAttribute('href', tuning ? '#' + view.id : entry?.hash || '#tuning');
    for (const link of document.querySelectorAll('.gnav a'))
      current(link, link.dataset.v === (tuning ? 'tuning' : view.id));
    if (tuning) view.dispatchEvent(new Event('a2show'));
    menu.open = false;
    const who = menu.querySelector('a[aria-current] b')?.textContent || '';
    const label = menu.querySelector('.switch-now');
    label.textContent = who;
    label.dataset.portrait = who ? view.id : '';
    menu.querySelector('summary').setAttribute('aria-label', who ? 'キャラクターを切り替える（' + who + '）' : 'キャラクター');
    let destination = target?.closest('.view') ? target : view;
    if (view.classList.contains('char')) {
      const boardSection = target.closest('.bdp');
      if (boardSection) {
        const selected = target.closest('[data-board-panel]');
        showBoardGroup(boardSection, selected?.dataset.boardPanel || 'normal');
        destination = selected && target !== selected ? target : boardSection;
      }
      const tab = target.closest('.preset')?.dataset.tab;
      const active = view.querySelector('.preset.on')?.dataset.tab;
      const stored = active || read(view.id + ':tab');
      setTab(view, presets.includes(tab) ? tab : presets.includes(stored) ? stored : 'boss');
      view.dispatchEvent(new Event('a2show'));
      if (target.matches('.preset')) destination = byId(view.id + '-tabs');
    }
    if (view.id === 'pets') destination = view;
    if (destination.tagName === 'DETAILS') destination.open = true;
    // 特別盤の個別リンクからも、手順の入った折りたたみを開いてから移動する。
    const guide = destination.closest('details.cp-fold');
    if (guide) {
      guide.open = true;
      destination = destination.closest('.cp-isolated') || destination;
    }
    jump = view.querySelector('.jump');
    sections = jump ? [...jump.querySelectorAll('a:not(.return)')].map(link => {
      const panel = byId(link.hash.slice(1));
      link.removeAttribute('aria-current');
      if (panel.classList.contains('preset') && !panel.classList.contains('on')) return null;
      return {link, target: panel.classList.contains('preset') ? byId(view.id + '-tabs') : panel};
    }).filter(Boolean) : [];
    function position() {
      if (destination === view) window.scrollTo(0, 0);
      else destination.scrollIntoView({block: 'start'});
      markSection();
    }
    if (hash && destination !== document.activeElement) {
      destination.tabIndex = -1;
      destination.focus({preventScroll: true});
    }
    position();
    // 直接開いたとき、ブラウザ既定の移動の後にもタブなどの見出しを表示する。
    if (document.readyState === 'loading' && target && destination !== target) {
      const initial = location.hash;
      window.addEventListener('load', () => requestAnimationFrame(() => {
        if (location.hash === initial) position();
      }), {once: true});
    }
  }
  window.addEventListener('hashchange', route);
  document.addEventListener('click', event => {
    if (!menu.contains(event.target)) menu.open = false;
    const link = event.target.closest('a[href^="#"]');
    if (link && link.hash === location.hash && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
      event.preventDefault();
      route();
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.open) {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });
  menu.addEventListener('focusout', event => {
    if (event.relatedTarget && !menu.contains(event.relatedTarget)) menu.open = false;
  });

  const roster = document.querySelector('.bcs');
  const filter = byId('jobFilter');
  const layouts = document.querySelectorAll('[data-layout]');
  const narrow = window.matchMedia('(max-width: 760px)');
  let layout = read('layout');
  function setLayout() {
    const choice = ['grid', 'list'].includes(layout) ? layout : narrow.matches ? 'list' : 'grid';
    roster.classList.toggle('as-list', choice === 'list');
    for (const button of layouts) button.setAttribute('aria-pressed', String(button.dataset.layout === choice));
  }
  for (const button of layouts) {
    button.addEventListener('click', () => {
      layout = button.dataset.layout;
      write('layout', layout);
      setLayout();
    });
  }
  narrow.addEventListener('change', setLayout);
  setLayout();
  function filterCards() {
    for (const card of roster.children) card.hidden = !!filter.value && filter.value !== card.dataset.cls;
    byId('shown').textContent = roster.querySelectorAll('.bc:not([hidden])').length;
  }
  filter.addEventListener('change', filterCards);
  window.addEventListener('pageshow', filterCards);

  const copyStatus = byId('copy-status');
  let copyTimer;
  let copyRequest = 0;
  async function copyName(text) {
    const request = ++copyRequest;
    clearTimeout(copyTimer);
    copyStatus.textContent = '';
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // 連続で選んだときに、前の失敗で新しいコピーを上書きしない。
      if (request !== copyRequest) return;
      // ローカルファイルなどで Clipboard API が使えない場合は選択範囲をコピーする。
      const dialog = byId('copy-manual');
      if (!dialog.showModal) {
        window.prompt('下の文字列を選択してコピーしてください。', text);
        return;
      }
      const field = dialog.querySelector('input');
      field.value = text;
      dialog.showModal();
      field.select();
      try {
        if (!document.execCommand('copy')) return;
      } catch { return; } // 手動コピー用に選択したまま残す。
      dialog.close();
    }
    if (request !== copyRequest) return;
    copyStatus.textContent = text + ' をコピーしました';
    copyTimer = setTimeout(() => { copyStatus.textContent = ''; }, 2400);
  }
  for (const button of document.querySelectorAll('[data-copy-name]')) {
    button.addEventListener('click', () => copyName(button.dataset.copyName));
  }

  // チェックはキャラクター・プリセット別に従来のキーで読み書きする。
  for (const box of document.querySelectorAll('.skills[data-key]')) {
    const key = box.dataset.key.slice('aion2guide:v1:'.length);
    const inputs = [...box.querySelectorAll('input[data-c]')];
    const pending = box.querySelector('.pend');
    const saved = read(key);
    const selected = new Set(Array.isArray(saved) ? saved : []);
    const checkId = input => input.dataset.target ? input.dataset.c + '@' + input.dataset.target : input.dataset.c;
    function paint(save) {
      for (const input of inputs) input.checked = selected.has(checkId(input));
      for (const card of box.querySelectorAll('.sk')) {
        card.classList.toggle('done', !card.querySelector('input[data-c]:not(:checked)'));
      }
      const count = inputs.filter(input => !input.checked).length;
      pending.textContent = count ? '未適用 ' + count + '件' : '✓ すべて適用済み';
      pending.classList.toggle('ok', !count);
      if (save && !write(key, [...selected])) pending.textContent += '（この環境では保存できません）';
    }
    box.addEventListener('change', event => {
      const input = event.target.closest('input[data-c]');
      if (!input) return;
      if (input.checked) selected.add(checkId(input));
      else selected.delete(checkId(input));
      paint(true);
    });
    box.addEventListener('click', event => {
      const button = event.target.closest('button[data-x]');
      if (!button) return;
      if (button.dataset.x === 'all') inputs.forEach(input => selected.add(checkId(input)));
      else selected.clear();
      paint(true);
    });
    paint(false);
  }

  // 2列目に移る比較パネルが画面の下に隠れないようにする。
  const comparison = byId('pet-fourth');
  comparison.addEventListener('toggle', () => {
    if (comparison.open && comparison.getBoundingClientRect().top > window.innerHeight / 2) {
      comparison.scrollIntoView({block: 'start'});
    }
  });

  // 閲覧用の盤でも、ホバーできない端末から位置・効果を確認できるようにする。
  function enableInspection(board) {
    const info = document.createElement('output');
    board.after(info);
    board.tabIndex = 0;
    board.setAttribute('aria-label', board.getAttribute('aria-label') + 'の盤面。左右キーでマスの詳細を確認');
    function inspect(cell) {
      if (!cell) return;
      board.querySelector('g.inspected')?.classList.remove('inspected');
      cell.classList.add('inspected');
      info.textContent = cell.querySelector('title').textContent;
      if (!board.closest('.bv-map')) info.scrollIntoView({block: 'nearest'});
    }
    board.addEventListener('click', event => inspect(event.target.closest('g')));
    board.addEventListener('keydown', event => {
      if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
      event.preventDefault();
      const cells = [...board.querySelectorAll('g')];
      const selected = board.querySelector('g.inspected') || board.querySelector('g.bv-focus');
      const next = event.key === 'ArrowRight';
      const index = selected ? cells.indexOf(selected) + (next ? 1 : -1) : next ? 0 : cells.length - 1;
      inspect(cells[index]);
    });
  }

  for (const board of document.querySelectorAll('.boards svg.board, .bv-map svg.board')) {
    enableInspection(board);
  }

  // 各盤で「比較」を開いた時だけ、手順図と同じ座標から取得率の図を作る。
  function drawPopularity(box) {
    if (box.querySelector('svg')) return;
    const source = box.closest('.sp-panel').querySelector('svg.board');
    if (!source) return;
    const svg = source.cloneNode(true);
    const total = Number(box.dataset.users);
    const hits = box.dataset.hits.split(',').map(Number);
    const cells = [...svg.querySelectorAll('g[data-row]')].filter(cell => !cell.classList.contains('st'));
    if (!total || cells.length !== hits.length) return;
    svg.setAttribute('aria-label', '同職でこの盤を使用した人のマス別取得率');
    cells.forEach((cell, i) => {
      const raw = hits[i] / total;
      const pct = Math.round(raw * 100);
      const rect = cell.querySelector('rect');
      const title = cell.querySelector('title');
      cell.removeAttribute('class');
      cell.querySelector('use')?.remove();
      cell.querySelector('text')?.remove();
      rect.removeAttribute('class');
      rect.setAttribute('fill', '#4ad9d4');
      rect.setAttribute('fill-opacity', String(0.05 + raw * 0.91));
      const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      label.setAttribute('x', Number(rect.getAttribute('x')) + Number(rect.getAttribute('width')) / 2);
      label.setAttribute('y', Number(rect.getAttribute('y')) + Number(rect.getAttribute('height')) / 2 + 4);
      label.style.setProperty('fill', raw >= 0.5 ? '#061820' : '#f3f8ff', 'important');
      label.textContent = pct;
      title.textContent += '　取得 ' + hits[i] + ' / ' + total + '人（' + pct + '%）';
      cell.append(label);
    });
    box.querySelector('.sp-scale').before(svg);
    enableInspection(svg);
  }
  document.querySelectorAll('.sp-data').forEach(details => {
    details.addEventListener('toggle', () => {
      if (details.open) drawPopularity(details.querySelector('.sp-heat'));
    });
  });

  route();
})();
