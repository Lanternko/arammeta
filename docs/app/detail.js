(() => {
  'use strict';

  // Keep the website's confidence-ranked order, including two popular builds.
  const byPick = (a, b) => b.pick - a.pick || b.g - a.g;
  function firstTwo(rows) {
    let pool = rows.filter(row => row.pick >= .01);
    if (pool.length < 4) pool = rows.filter(row => row.pick >= .005);
    if (pool.length < 3) pool = rows;
    const selected = new Set(pool.slice().sort(byPick).slice(0, 2));
    for (const row of pool) {
      if (selected.size >= 8) break;
      selected.add(row);
    }
    return pool.filter(row => selected.has(row));
  }

  function matchups(slice, id, data) {
    if (String(slice.id) !== id || slice.detailVersion !== data.detailVersion || !slice.champs) {
      throw new Error('Mismatched augment data');
    }
    const rows = [];
    for (const [cid, tiers] of Object.entries(slice.champs)) {
      for (const row of Object.values(tiers).flat()) {
        if (!data.champs[cid] || String(row.id) !== id) throw new Error('Invalid augment match');
        rows.push({ ...row, id: cid, score: row.score ?? row.lift });
      }
    }
    return rows;
  }

  function render(root, kind, id, ui) {
    id = String(id);
    const { data, cn, lang, t, name, simplify, img, esc, pct, icon } = ui;
    const champion = kind === 'champ';
    const entry = (champion ? data.champs : data.augs)[id];
    const win = t('勝率', '胜率', 'Win rate');
    const pick = t('選用率', '选用率', 'Pick rate');
    const delta = t('勝率差', '胜率差', 'Lift');
    const rarity = {
      all: t('全部', '全部', 'All'),
      kSilver: t('銀色', '银色', 'Silver'),
      kGold: t('金色', '金色', 'Gold'),
      kPrismatic: t('稜彩', '棱彩', 'Prismatic'),
    };
    const tabs = champion ? {
      overview: t('概覽', '概览', 'Overview'),
      items: t('出裝', '出装', 'Items'),
      augments: t('增幅', '强化符文', 'Augments'),
      allies: t('隊友', '队友', 'Allies'),
    } : {
      best: t('最佳搭配', '最佳搭配', 'Best matches'),
      popular: t('最常選用', '最常选用', 'Most picked'),
    };
    const state = { tab: Object.keys(tabs)[0], rarity: 'all', sort: 'rank' };
    // An in-place edition refresh retains the open tab and its filters.
    for (const control of root.querySelectorAll('[data-control][aria-pressed="true"]')) {
      state[control.dataset.control] = control.dataset.value;
    }
    let detail;
    const itemName = item => name('item', item);
    const number = x => Number.isFinite(x) ? pct(x) : '—';
    const empty = '<p class="d-empty">' + t('暫無資料', '暂无数据', 'No data yet') + '</p>';

    function description() {
      const traditional = entry.desc_zh || entry.desc || '';
      const raw = t(traditional, entry.desc_cn || cn?.augs?.[id]?.d || simplify(traditional), entry.desc_en || traditional);
      const text = raw
        .replace(/\{\{\s*spellname\s*\}\}/gi, t('技能', '技能', 'ability'))
        .replace(/\{\{\s*item_keyword_onhit\s*\}\}/gi, t('攻擊特效', '攻击特效', 'on-hit'))
        .replace(/\[(數值|数值)\]/g, 'X')
        .replace(/\s+([。，、！？.,!?])/g, '$1');
      return lang === 'en' ? text : text
        .replace(/([\u3400-\u9fff])([A-Za-z0-9+])/g, '$1 $2')
        .replace(/([A-Za-z0-9%])([\u3400-\u9fff])/g, '$1 $2')
        .replace(/。\s+/g, '。');
    }

    function controls(key, choices, label) {
      return '<div class="d-' + key + '" role="group" aria-label="' + label + '">' +
        Object.entries(choices).map(([value, text]) =>
          '<button type="button" data-control="' + key + '" data-value="' + value +
          '" aria-pressed="' + (value === state[key]) + '">' + text + '</button>'
        ).join('') + '</div>';
    }

    // The parent keeps each detail mounted while a linked page is on top.
    const page = document.createElement('article');
    page.className = 'd-page';
    const tier = ui.tier(kind, id);
    const rank = ui.rank(kind, id);
    page.innerHTML =
      '<div class="d-lead" data-type="' + kind + '">' + img(kind, id, 64) +
        '<div><h2>' + esc(name(kind, id)) + '</h2><div class="d-meta">' +
          (tier ? '<b>' + esc(tier) + '</b>' : '') +
          (rank > 0 ? '<span>#' + rank + '</span>' : '') +
          (!champion && rarity[entry.rarity] ? '<span>' + rarity[entry.rarity] + '</span>' : '') +
        '</div></div>' +
        '<div class="d-wr">' + win + '<strong>' + number(entry.wr) + '</strong></div>' +
      '</div>' +
      (champion ? '' : '<p class="d-description">' + esc(description()) + '</p>') +
      controls('tab', tabs, t('詳情', '详情', 'Details')) +
      '<div class="d-status" role="status"></div><div class="d-panel"></div>';
    root.replaceChildren(page);
    const panel = page.querySelector('.d-panel');
    const status = page.querySelector('.d-status');

    function headings(title, value) {
      return '<div class="d-columns"><h3>' + title + '</h3><span>' + value + '</span><span>' + win + '</span></div>';
    }

    function stats(row, useLift) {
      const sign = row.lift > 0 ? '+' : '';
      const tone = row.lift > 0 ? 'positive' : row.lift < 0 ? 'negative' : '';
      return (useLift
        ? '<span class="d-change ' + tone + '">' + sign + number(row.lift) + '</span>'
        : '<span>' + number(row.pick) + '</span>') + '<strong>' + number(row.wr) + '</strong>';
    }

    function linkRow(type, row, useLift) {
      const target = String(row.id);
      let extra = '';
      if (type === 'aug' && target === '3081' && entry.destinyItem?.id) {
        const options = [entry.destinyItem.id, entry.destinyItem.alt?.id].filter(Boolean);
        extra = '<small>' + esc(options.map(itemName).join(' / ')) + '</small>';
      }
      return '<button type="button" class="d-row" data-kind="' + type + '" data-id="' + esc(target) + '">' +
        '<span class="d-identity">' + img(type, target, 40) +
          '<span>' + esc(name(type, target)) + extra + '</span></span>' +
        stats(row, useLift) + icon('chevron', 16) + '</button>';
    }

    function augmentList() {
      const groups = detail?.top || entry.top || {};
      let rows;
      if (state.rarity === 'all') {
        const unique = new Map();
        for (const row of Object.values(groups).flat()) {
          if (!unique.has(row.id)) unique.set(row.id, row);
        }
        rows = Array.from(unique.values()).sort((a, b) => b.score - a.score);
      } else {
        rows = (groups[state.rarity] || []).slice();
      }
      if (state.sort !== 'rank') rows.sort((a, b) => b[state.sort] - a[state.sort]);
      return controls('rarity', rarity, t('稀有度', '稀有度', 'Rarity')) +
        controls('sort', { rank: t('推薦', '推荐', 'Best'), pick, wr: win }, t('排序', '排序', 'Sort by')) +
        (rows.length
          ? rows.map(row => linkRow('aug', row, false)).join('') : empty);
    }

    function itemInfo(item) {
      const meta = data.itemLut[item] || {};
      const desc = t(meta.dz, cn?.itemDescs?.[item] || meta.dc || simplify(meta.dz), meta.de);
      return '<div class="d-info"><b>' + esc(itemName(item)) + '</b>' +
        (meta.p ? '<span>' + esc(String(meta.p)) + ' ' + t('金幣', '金币', 'gold') + '</span>' : '') +
        (desc ? '<p>' + esc(desc.trim()) + '</p>' : '') + '</div>';
    }

    function overviewItem(item, core = false) {
      const label = esc(itemName(item.id));
      return `<button type="button" data-item="${esc(item.id)}" aria-expanded="false"
        ${core ? `class="d-core" aria-label="${label} · ${t('核心', '核心', 'Core')}"` : ''}>
        ${img('item', item.id, 48)}<span>${label}</span></button>`;
    }

    function overviewBuild(group, core) {
      const boot = group?.routeBoot;
      const completion = group?.completion || [];
      const ids = new Set(core.items.map(item => item.id));
      // The publisher applies the support floor at each step. Only use a
      // completion that extends this exact core and includes its own boots.
      const complete = boot && group.completionGames > 0 && completion.length > ids.size + 1 &&
        core.items.every(item => completion.some(i => i.id === item.id)) &&
        completion.some(item => item.id === boot.id);
      const items = complete ? completion.filter(item => item.id !== boot.id) : core.items;
      const title = complete ? t('推薦出裝', '推荐出装', 'Recommended build') : t('推薦核心', '推荐核心', 'Recommended core');
      const count = t(`核心 ${ids.size} 件`, `核心 ${ids.size} 件`, `${ids.size}-item core`);
      const spells = (detail.spells?.top?.[0]?.items || []).map(spell =>
        `<span>${img('spell', spell.id, 26)}${esc(t(spell.name_zh, simplify(spell.name_zh), spell.name_en))}</span>`
      ).join('');
      const estimate = core.g > 0 && Number.isFinite(core.wr) ?
        `<button type="button" class="d-estimate" aria-expanded="false">
          <span>${t('預估勝率', '预估胜率', 'Est. win rate')}${icon('chevron', 15)}</span>
          <strong>${number(core.wr)}</strong></button>` : '';
      return `${items.length ? `<div class="d-kit">
          <h3>${title}<small>${count}</small></h3>
          <div class="d-pieces">${items.map(item => overviewItem(item, ids.has(item.id))).join('')}</div>
          <div class="d-note"></div></div>` : ''}
        <div class="d-kit">
          <div class="d-utilities">
            <div><h3>${t('鞋子', '鞋子', 'Boots')}</h3>${boot ? overviewItem(boot) : '—'}</div>
            <div><h3>${t('召喚師技能', '召唤师技能', 'Summoner spells')}</h3><div class="d-spells">${spells || '—'}</div></div>
            ${estimate}
          </div>
          <div class="d-note"></div>
        </div>`;
    }

    function overview() {
      const title = t('出裝方向', '出装方向', 'Build paths');
      // Mirror the website: rank on the displayed core estimate, never
      // on the much smaller sample of players who finished the full build.
      const routes = (detail.itemClusters?.groups || []).map(group => ({
        group,
        key: group.core.map(item => item.id).join('-'),
        core: group.quickCore?.items?.length ? group.quickCore : { items: group.core, g: group.g, wr: group.wr },
      })).sort((a, b) => b.core.wr - a.core.wr);
      const active = routes.find(route => route.key === state.route) || routes[0];
      state.route = active?.key;
      const choices = routes.map(({ key, group, core }) => {
        const names = group.core.map(item => itemName(item.id)).join(' + ');
        const label = esc(`${names} · ${win} ${number(core.wr)} · ${pick} ${number(group.pick)}`);
        const body = `<span>${group.core.map(item => img('item', item.id, 32)).join('')}</span>
          <b>${t('勝率', '胜率', 'WR')} ${number(core.wr)}</b>
          <small>${t('選用率', '选用率', 'Pick')} ${number(group.pick)}</small>`;
        return routes.length > 1 ?
          `<button type="button" data-control="route" data-value="${esc(key)}" aria-label="${label}" aria-pressed="${key === state.route}">${body}</button>` :
          `<div role="group" aria-label="${label}">${body}</div>`;
      }).join('');
      const augments = ['kSilver', 'kGold', 'kPrismatic'].map(key => {
        const rows = (detail.top[key] || []).slice(0, 5).map(row => {
          const label = esc(name('aug', row.id));
          return `<button type="button" data-kind="aug" data-id="${esc(row.id)}"
            aria-label="${label} · ${win} ${number(row.wr)}">
            <span class="d-aug-icon">${img('aug', row.id, 56)}<b>${number(row.wr)}</b></span>
            <span>${label}</span></button>`;
        }).join('');
        return `<h3>${rarity[key]}</h3><div class="d-pieces">${rows || '—'}</div>`;
      }).join('');
      return `<div class="d-guide">
        <h3>${title}</h3>
        ${choices ? `<div class="d-paths" role="group" aria-label="${title}">${choices}</div>` : empty}
        ${overviewBuild(active?.group, active?.core || { items: [] })}
        <div class="d-augments">${augments}</div>
      </div>`;
    }

    function toggleInfo(button) {
      const kit = button.closest('.d-kit');
      const previous = kit.querySelector('[aria-expanded="true"]');
      previous?.setAttribute('aria-expanded', 'false');
      const note = kit.querySelector('.d-note');
      if (previous === button) return note.replaceChildren();
      button.setAttribute('aria-expanded', 'true');
      note.innerHTML = button.dataset.item ? itemInfo(button.dataset.item) :
        '<div class="d-info">' + t(
          '依核心組合的歷史勝率平滑估計，不含後續裝備與鞋子。推薦搭配不代表實際購買順序。',
          '依据核心组合的历史胜率平滑估计，不含后续装备与鞋子。推荐搭配不代表实际购买顺序。',
          'Smoothed historical win rate for the core only. It excludes boots and later items. The suggested build does not show purchase order.'
        ) + '</div>';
    }

    function itemRow(row) {
      const items = row.items.map(item => item.id);
      const labels = items.map(item => '<span class="d-identity">' +
        img('item', String(item), items.length === 1 ? 40 : 32) +
        '<span>' + esc(itemName(item)) + '</span></span>').join('');
      return '<details><summary class="d-row"><span class="d-build">' + labels +
        '</span>' + stats(row, false) + icon('chevron', 16) + '</summary>' +
        items.map(itemInfo).join('') + '</details>';
    }

    function equipment() {
      const groups = [
        [t('前兩件', '前两件', 'First two'), firstTwo(detail.items?.top || [])],
        [t('鞋子', '鞋子', 'Boots'), (detail.boots?.top || []).slice(0, 4)],
        [t('單件裝備', '单件装备', 'Single items'), detail.singleItems?.top || []],
      ];
      return groups.map(([title, rows]) =>
        rows.length ? headings(title, pick) + rows.map(itemRow).join('') : ''
      ).join('') || empty;
    }

    function allies() {
      const rows = entry.pairs || [];
      if (!rows.length) return empty;
      const list = group => group.map(row => linkRow('champ', row, true)).join('');
      const top = rows.slice(0, 6);
      const bottom = rows.slice(top.length).slice(-6).reverse();
      return headings(t('默契最佳', '默契最佳', 'Best synergies'), delta) + list(top) +
        (bottom.length ? headings(t('默契較低', '默契较低', 'Weak synergies'), delta) + list(bottom) : '');
    }

    function champions() {
      const best = state.tab === 'best';
      const rows = detail.slice().sort(best ? (a, b) => b.score - a.score || b.g - a.g : byPick);
      return rows.length ? headings(t('英雄', '英雄', 'Champion'), best ? delta : pick) +
        rows.slice(0, 8).map(row => linkRow('champ', row, best)).join('') : empty;
    }

    function update() {
      if (state.tab === 'allies') panel.innerHTML = allies();
      else if (state.tab === 'augments') panel.innerHTML = augmentList();
      else if (!detail) panel.replaceChildren();
      else if (state.tab === 'overview') panel.innerHTML = overview();
      else panel.innerHTML = champion ? equipment() : champions();
    }

    page.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button) return;
      const { kind: nextKind, id: nextId, control, value } = button.dataset;
      if (nextKind) return ui.open(nextKind, nextId);
      if (button.matches('[data-item], .d-estimate')) return toggleInfo(button);
      if (button.hasAttribute('data-retry')) return load();
      if (!control || state[control] === value) return;
      if (control === 'tab') {
        const top = panel.getBoundingClientRect().top - root.getBoundingClientRect().top;
        const height = page.querySelector('.d-tab').offsetHeight;
        if (top < height) root.scrollTop += top - height;
      }
      state[control] = value;
      if (control === 'tab') {
        for (const tab of page.querySelectorAll('.d-tab button')) {
          tab.setAttribute('aria-pressed', tab === button);
        }
      }
      update();
      if (control !== 'tab' && event.detail === 0) {
        panel.querySelector('[data-control="' + control + '"][data-value="' + value + '"]')
          ?.focus({ preventScroll: true });
      }
    });

    async function load() {
      status.textContent = t('載入中…', '加载中…', 'Loading…');
      try {
        const path = champion ? id : 'by-augment/' + id;
        detail = await ui.shard('./api/champions/' + path + '.json', payload => {
          if (champion && !payload.top) throw new Error('Missing champion stats');
          return champion ? payload : matchups(payload, id, data);
        });
      } catch (error) {
        if (error instanceof ui.EditionChanged) {
          status.innerHTML = '<p>' + t('資料版本不同，請更新後再查看。', '数据版本不同，请更新后再查看。', 'This page needs updated data.') + '</p>' +
            (!ui.reloadBundled ? '<button type="button" data-do="refresh">' + t('更新資料', '更新数据', 'Refresh data') :
              '<button type="button" data-do="reload">' + t('更新並重新載入', '更新并重新加载', 'Update and reload')) + '</button>';
        } else {
          status.innerHTML = '<button type="button" data-retry>' +
            t('載入失敗，點此重試', '加载失败，点此重试', 'Couldn’t load details. Retry') + '</button>';
        }
        return;
      }
      status.textContent = '';
      if (state.tab !== 'allies') update();
    }

    update();
    if (champion || data.augmentShardIds.includes(Number(id))) load();
    else {
      detail = [];
      update();
    }
  }

  window.Detail = { render };
})();
