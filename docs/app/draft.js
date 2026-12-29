(() => {
  'use strict';

  const key = 'arammeta.draft.v1';

  function loadPicks(champs) {
    let saved;
    try { saved = JSON.parse(localStorage.getItem(key)); } catch { /* Private browsing */ }
    const used = new Set();
    return Array.from({length: 10}, (_, i) => {
      const id = String(saved?.[i] || '');
      if (!Object.hasOwn(champs, id) || used.has(id)) return '';
      used.add(id);
      return id;
    });
  }

  function render(root, ui) {
    const {data, tr, name, img, icon, esc, pct, match} = ui;
    const model = window.createDraftModel(data);
    const heroes = Object.keys(data.champs).sort((a, b) => data.champs[b].wr - data.champs[a].wr);
    const teams = [tr('draft.allies', '我方', '我方', 'Allies'), tr('draft.enemy', '對手', '对手', 'Enemy')];
    const champion = id => esc(name('champ', id));
    let picks = loadPicks(data.champs);
    let slot = picks.indexOf('');
    let previous;

    root.innerHTML = `
      <section class="draft">
        <div class="draft-top">
          <div class="draft-board"></div>
          <div class="draft-search">
            ${icon('search', 20)}
            <input type="search" autocapitalize="none" autocomplete="off" spellcheck="false"
              enterkeyhint="search" placeholder="${esc(tr('draft.search', '搜尋英雄', '搜索英雄', 'Search champions'))}"
              aria-label="${esc(tr('draft.search', '搜尋英雄', '搜索英雄', 'Search champions'))}">
            <button type="button" data-action="clear" aria-label="${esc(tr('common.clearSearch', '清空搜尋', '清空搜索', 'Clear search'))}" hidden>${icon('close', 20)}</button>
          </div>
        </div>
        <div class="draft-pool"></div>
      </section>`;
    const page = root.querySelector('.draft');
    const board = page.querySelector('.draft-board');
    const search = page.querySelector('.draft-search');
    const input = search.querySelector('input');
    const clear = search.querySelector('button');
    const pool = page.querySelector('.draft-pool');

    function teamRow(side) {
      const start = side * 5;
      const active = slot >= start && slot < start + 5;
      return `<div class="draft-team" role="group" aria-label="${esc(teams[side])}">
        <span class="draft-side${active ? ' current' : ''}">${esc(teams[side])}</span>
        ${picks.slice(start, start + 5).map((id, i) => `
          <button type="button" class="draft-slot" data-slot="${start + i}"
            ${id ? `data-kind="champ" data-id="${id}"` : ''}
            aria-label="${esc(teams[side])} ${i + 1} · ${id ? champion(id) : esc(tr('draft.pickChamp', '選擇英雄', '选择英雄', 'Pick champion'))}"
            aria-pressed="${slot === start + i}">
            ${id ? img('champ', id, 48) : icon('plus', 20)}
          </button>`).join('')}
      </div>`;
    }

    function renderBoard() {
      const current = picks[slot];
      const prompt = current
        ? `${esc(tr('draft.replace', '替換', '替换', 'Replace'))} ${champion(current)}`
        : slot < 5 ? esc(tr('draft.pickAlly', '選擇我方英雄', '选择我方英雄', 'Pick an ally'))
          : esc(tr('draft.pickEnemy', '選擇對手英雄', '选择对手英雄', 'Pick an enemy'));
      board.innerHTML = `
        <div class="draft-controls">
          <strong aria-live="polite">${slot < 0 ? esc(tr('draft.matchup', '對戰分析', '对战分析', 'Matchup')) : prompt}</strong>
          ${current ? `<button type="button" data-action="remove">${esc(tr('draft.remove', '移除', '移除', 'Remove'))}</button>` : ''}
          ${previous ? `<button type="button" data-action="undo">${esc(tr('draft.undo', '復原', '撤销', 'Undo'))}</button>`
            : `<button type="button" data-action="reset" ${picks.some(Boolean) ? '' : 'disabled'}>${esc(tr('draft.reset', '重置', '重置', 'Reset'))}</button>`}
        </div>
        ${teamRow(0)}${teamRow(1)}`;
      search.hidden = slot < 0;
    }

    function renderResult() {
      const allies = picks.slice(0, 5);
      const enemies = picks.slice(5);
      const winRate = model.winRate(allies, enemies);
      const traits = [
        ['front', tr('draft.front', '前排', '前排', 'Frontline')],
        ['damage', tr('draft.damage', '輸出', '输出', 'Damage')],
        ['engage', tr('draft.engage', '開戰', '开团', 'Engage')],
        ['wave', tr('draft.wave', '清兵', '清线', 'Waveclear')],
        ['sustain', tr('draft.sustain', '續航', '续航', 'Sustain')],
        ['cc', tr('draft.cc', '控場', '控制', 'CC')],
        ['poke', tr('draft.poke', '消耗', '消耗', 'Poke')]
      ];
      pool.innerHTML = `
        <div class="draft-result" role="status">
          <span>${esc(tr('draft.estWr', '我方預估勝率', '我方预估胜率', 'Estimated ally win rate'))}</span>
          <strong>${Number.isFinite(winRate) ? pct(winRate) : esc(tr('draft.unavailable', '暫無預估', '暂无预估', 'Unavailable'))}</strong>
        </div>
        ${[allies, enemies].map((ids, side) => {
          const {adShare, lacks} = model.composition(ids);
          const gaps = traits.filter(([key]) => lacks[key]).map(([, label]) => esc(label));
          return `<div class="draft-profile">
            <h3>${esc(teams[side])}</h3>
            <div class="draft-split"><span>${esc(tr('draft.physical', '物理', '物理', 'Physical'))} ${pct(adShare)}</span>
              <span>${esc(tr('draft.magic', '魔法', '魔法', 'Magic'))} ${pct(1 - adShare)}</span></div>
            <div class="draft-mix"><div style="width:${pct(adShare)}"></div></div>
            <p>${gaps.length ? esc(tr('draft.needs', '較缺', '较缺', 'Needs')) + ' ' + gaps.join(tr('draft.listSep', '、', '、', ', '))
              : esc(tr('draft.balanced', '陣容均衡', '阵容均衡', 'Balanced lineup'))}</p>
          </div>`;
        }).join('')}
        <p class="draft-note">${esc(tr('draft.tapToChange', '點選頭像可替換英雄', '点击头像可替换英雄', 'Tap a portrait to change a pick.'))}</p>`;
    }

    function tile(id, fit) {
      const label = champion(id);
      return `<button type="button" data-kind="champ" data-id="${id}" data-action="pick"
          aria-label="${esc(tr('draft.pick', '選擇', '选择', 'Pick'))} ${label} · ${fit == null
            ? esc(tr('common.wr', '勝率', '胜率', 'Win rate')) + ' ' + pct(data.champs[id].wr)
            : esc(tr('draft.fit', '推薦度', '推荐度', 'Fit')) + ' +' + pct(fit)}">
          ${img('champ', id, 52)}
          <span>${label}</span>
          <small>${fit == null ? pct(data.champs[id].wr) : '+' + pct(fit)}</small>
        </button>`;
    }

    function renderPool() {
      if (slot < 0) return renderResult();
      const query = input.value.trim();
      clear.hidden = !input.value;
      const start = slot < 5 ? 0 : 5;
      const anchors = picks.slice(start, start + 5).filter(id => id && id !== picks[slot]);
      const excluded = new Set(picks);
      const best = query ? [] : model.recommend(anchors)
        .filter(row => row.fitScore >= .0005 && !excluded.has(row.id) && data.champs[row.id])
        .slice(0, 3);
      const available = heroes.filter(id => !excluded.has(id) && (!query || match('champ', id, query)));
      pool.innerHTML = `
        ${best.length ? `
          <h3>${esc(tr('draft.teamFit', '搭配推薦度', '搭配推荐度', 'Team fit'))}</h3>
          <div class="draft-grid draft-best">${best.map(row => tile(row.id, row.fitScore)).join('')}</div>` : ''}
        ${available.length ? `
          <h3>${esc(tr('draft.champWr', '英雄勝率', '英雄胜率', 'Champion win rate'))}</h3>
          <div class="draft-grid">${available.map(id => tile(id)).join('')}</div>`
          : `<p class="draft-note">${esc(tr('draft.noAvailable', '沒有符合的可選英雄', '没有符合的可选英雄', 'No available champions match.'))}</p>`}`;
    }

    function updateSearch() {
      renderPool();
      root.parentElement.scrollTop = 0;
    }

    input.addEventListener('input', updateSearch);
    page.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button) return;
      const {action, id} = button.dataset;
      if (action === 'clear') {
        input.value = '';
        updateSearch();
        input.focus();
        return;
      }
      if (button.hasAttribute('data-slot')) {
        const index = Number(button.dataset.slot);
        slot = slot === index && picks[index] ? picks.indexOf('') : index;
      } else {
        if (action === 'reset') {
          previous = picks;
          picks = Array(10).fill('');
          slot = 0;
        } else if (action === 'undo' && previous) {
          picks = previous;
          previous = null;
          slot = picks.indexOf('');
        } else if (action === 'remove') {
          picks[slot] = '';
        } else if (action === 'pick' && slot >= 0 && !picks.includes(id)) {
          previous = null;
          picks[slot] = id;
          const start = slot < 5 ? 0 : 5;
          slot = picks.findIndex((pick, i) => !pick && i >= start && i < start + 5);
          if (slot < 0) slot = picks.indexOf('');
        } else return;
        try { localStorage.setItem(key, JSON.stringify(picks)); } catch { /* Keep the in-memory draft. */ }
      }
      input.value = '';
      renderBoard();
      updateSearch();
      if (event.detail === 0) {
        board.querySelector(`[data-slot="${Math.max(0, slot)}"]`).focus({preventScroll: true});
      }
    });

    renderBoard();
    renderPool();
  }

  window.Draft = {render};
})();
