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
    const { data, cn, lang, tr, name, spellName, gameString, simplify, img, esc, pct, icon } = ui;
    const champion = kind === 'champ';
    const entry = (champion ? data.champs : data.augs)[id];
    const win = tr('common.wr', '勝率', '胜率', 'Win rate');
    const pick = tr('common.pick', '選用率', '选用率', 'Pick rate');
    const delta = tr('common.lift', '勝率差', '胜率差', 'Lift');
    const rarity = {
      all: tr('common.all', '全部', '全部', 'All'),
      kSilver: tr('rarity.kSilver', '銀色', '银色', 'Silver'),
      kGold: tr('rarity.kGold', '金色', '金色', 'Gold'),
      kPrismatic: tr('rarity.kPrismatic', '稜彩', '棱彩', 'Prismatic'),
    };
    const tabs = champion ? {
      overview: tr('detail.overview', '概覽', '概览', 'Overview'),
      items: tr('detail.items', '出裝', '出装', 'Items'),
      augments: tr('detail.augments', '增幅', '强化符文', 'Augments'),
      allies: tr('detail.allies', '隊友', '队友', 'Allies'),
    } : {
      best: tr('detail.bestMatches', '最佳搭配', '最佳搭配', 'Best matches'),
      popular: tr('detail.mostPicked', '最常選用', '最常选用', 'Most picked'),
    };
    const state = { tab: Object.keys(tabs)[0], rarity: 'all', sort: 'rank' };
    // An in-place edition refresh retains the open tab and its filters.
    for (const control of root.querySelectorAll('[data-control][aria-pressed="true"]')) {
      state[control.dataset.control] = control.dataset.value;
    }
    let detail;
    const itemName = item => name('item', item);
    const number = x => Number.isFinite(x) ? pct(x) : '—';
    const empty = '<p class="d-empty">' + esc(tr('common.noData', '暫無資料', '暂无数据', 'No data yet')) + '</p>';

    function description() {
      const traditional = entry.desc_zh || entry.desc || '';
      const raw = lang === 'tw' ? traditional
        : lang === 'cn' ? (entry.desc_cn || cn?.augs?.[id]?.d || simplify(traditional))
        : lang === 'en' ? (entry.desc_en || traditional)
        : (gameString('augDescriptions', id) || entry.desc_en || traditional);
      const text = raw
        .replace(/\{\{\s*spellname\s*\}\}/gi, tr('detail.ability', '技能', '技能', 'ability'))
        .replace(/\{\{\s*item_keyword_onhit\s*\}\}/gi, tr('detail.onHit', '攻擊特效', '攻击特效', 'on-hit'))
        .replace(/\[(數值|数值)\]/g, 'X')
        .replace(/\s+([。，、！？.,!?])/g, '$1');
      return (lang === 'tw' || lang === 'cn') ? text
        .replace(/([\u3400-\u9fff])([A-Za-z0-9+])/g, '$1 $2')
        .replace(/([A-Za-z0-9%])([\u3400-\u9fff])/g, '$1 $2')
        .replace(/。\s+/g, '。') : text;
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
      controls('tab', tabs, esc(tr('detail.details', '詳情', '详情', 'Details'))) +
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
      return controls('rarity', rarity, esc(tr('detail.rarity', '稀有度', '稀有度', 'Rarity'))) +
        controls('sort', { rank: tr('detail.sortBest', '推薦', '推荐', 'Best'), pick, wr: win }, esc(tr('detail.sortBy', '排序', '排序', 'Sort by'))) +
        (rows.length
          ? rows.map(row => linkRow('aug', row, false)).join('') : empty);
    }

    function itemInfo(item) {
      const meta = data.itemLut[item] || {};
      const desc = lang === 'tw' ? meta.dz
        : lang === 'cn' ? (cn?.itemDescs?.[item] || meta.dc || simplify(meta.dz))
        : lang === 'en' ? meta.de
        : (gameString('itemDescriptions', item) || meta.de || '');
      return '<div class="d-info"><b>' + esc(itemName(item)) + '</b>' +
        (meta.p ? '<span>' + esc(String(meta.p)) + ' ' + esc(tr('common.gold', '金幣', '金币', 'gold')) + '</span>' : '') +
        (desc ? '<p>' + esc(desc.trim()) + '</p>' : '') + '</div>';
    }

    function overviewItem(item, core = false) {
      const label = esc(itemName(item.id));
      return `<button type="button" data-item="${esc(item.id)}" aria-expanded="false"
        ${core ? `aria-label="${label} · ${esc(tr('detail.core', '核心', '核心', 'Core'))}"` : ''}>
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
      const title = complete ? tr('detail.recBuild', '推薦出裝', '推荐出装', 'Recommended build') : tr('detail.recCore', '推薦核心', '推荐核心', 'Recommended core');
      const equipment = boot && !items.some(item => item.id === boot.id) ? [...items, boot] : items;
      const pair = detail.spells?.top?.[0];
      const spells = (pair?.items || []).map(spell =>
        `<span>${img('spell', spell.id, 46)}${esc(spellName(spell))}</span>`
      ).join('');
      const spellRate = pair?.g > 0 && Number.isFinite(pair.wr) ?
        `<div class="d-spell-rate"><h3>${win}</h3><strong>${number(pair.wr)}</strong></div>` : '';
      return `${equipment.length ? `<div class="d-kit">
          <h3>${title}</h3>
          <div class="d-pieces">${equipment.map(item => overviewItem(item, ids.has(item.id))).join('')}</div>
          <div class="d-note"></div></div>` : ''}
        <div class="d-kit d-utilities">
            <div><h3>${esc(tr('detail.spells', '召喚師技能', '召唤师技能', 'Summoner spells'))}</h3><div class="d-spells">${spells || '—'}</div></div>
            ${spellRate}
        </div>`;
    }

    function overview() {
      const title = tr('detail.buildPaths', '出裝方向', '出装方向', 'Build paths');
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
          <b>${esc(tr('common.wrShort', '勝率', '胜率', 'WR'))} ${number(core.wr)}</b>
          <small>${esc(tr('common.pickShort', '選用率', '选用率', 'Pick'))} ${number(group.pick)}</small>`;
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
      note.innerHTML = itemInfo(button.dataset.item);
    }

    function itemRow(row, item = row.items[0], badge = '') {
      const label = esc(itemName(item.id)) + (badge ? '<small>' + badge + '</small>' : '');
      const lift = Number.isFinite(row.lift) ? '<p class="d-item-lift">' +
        esc(tr('detail.vsChampAvg', '相較英雄平均勝率', '相比英雄平均胜率', 'Win rate vs. champion average')) + ' ' +
        (row.lift > 0 ? '+' : '') + (row.lift * 100).toFixed(1) + esc(tr('common.pp', ' 個百分點', ' 个百分点', ' pp')) + '</p>' : '';
      return '<details><summary class="d-row"><span class="d-identity">' +
        img('item', item.id, row.items ? 40 : 34) + '<span>' + label + '</span></span>' +
        stats(row, false) + icon('chevron', 16) + '</summary>' + lift + itemInfo(item.id) + '</details>';
    }

    function itemStrip(title, items) {
      return `<div class="d-kit d-extras"><h4>${title}</h4><div>
        ${items.map(item => `<button type="button" data-item="${esc(item.id)}" aria-expanded="false"
          aria-label="${esc(itemName(item.id))}">${img('item', item.id, 36)}</button>`).join('')}
        </div><div class="d-note"></div></div>`;
    }

    // An option's stats belong to precisely core + option. When the selected
    // pair contains the option, the missing core item completes that same trio.
    // Neither the lane badge nor a purchase order carries over to that item.
    function followUps(pair, groups) {
      const ids = new Set(pair.map(item => item.id));
      const chosen = item => ids.has(item.id);
      const direct = [], other = [], tail = [];
      let example;
      for (const group of groups) {
        const missing = group.core.filter(item => !chosen(item));
        // The boot is estimated separately for the quick core. Only the
        // non-boot chain is supported by completionGames as a single set.
        if (group.completionGames > 0 && (!example || !missing.length)) {
          const build = (group.completion || []).filter(item => item.id !== group.completionBoot);
          if (build.length > 2 && pair.every(i => build.some(j => j.id === i.id))) example = build;
        }
        if (missing.length === 2) continue;
        for (const option of group.options || []) {
          if (!missing.length) direct.push({ option, item: option });
          else if (chosen(option)) other.push({ option, item: missing[0] });
        }
        for (const item of group.tail || []) {
          if (!missing.length) tail.push(item);
          else if (chosen(item)) tail.push(missing[0]);
        }
      }
      const lanes = {
        popular: tr('detail.lanePopular', '最常出', '最常出', 'Most picked'),
        winrate: tr('detail.laneWinrate', '高勝率', '高胜率', 'High win rate'),
        combined: tr('detail.laneCombined', '綜合', '综合', 'Balanced'),
      };
      const options = (title, rows) => rows.length ? headings(title, pick) +
        rows.map(({ option, item }) => itemRow(option, item, item === option ? lanes[option.lane] : '')).join('') : '';
      const content = options(esc(tr('detail.followUps', '後續裝備', '后续装备', 'Follow-ups')), direct) +
        options(esc(tr('detail.trios', '三件搭配', '三件搭配', 'Item trios')), other) +
        (direct.length || other.length ? '<p>' + esc(tr('detail.followNote',
          '選用率以這名英雄的對局為分母。勝率為該路線三件搭配的平滑估計，裝備不分先後。',
          '选用率以这名英雄的对局为分母。胜率为该路线三件搭配的平滑估计，装备不分先后。',
          'Pick rate is a share of all games on this champion. Win rate is smoothed for each trio on its build path. Order may vary.'
        )) + '</p>' : tail.length || example ? '<p>' + esc(tr('detail.exampleOnly',
          '目前只有配裝範例，尚無三件搭配勝率。', '目前只有配装示例，暂无三件搭配胜率。', 'Examples only. No win rates for these trios yet.'
        )) + '</p>' : '') +
        (tail.length ? itemStrip(esc(tr('detail.alsoCommon', '其他常見搭配', '其他常见搭配', 'Also common')), tail) : '') +
        (example ? itemStrip(esc(tr('detail.exampleBuild', '配裝實例', '配装实例', 'Example build')), example) : '');
      return '<div class="d-follow">' + (content || '<p>' + esc(tr('detail.noFollowUp',
        '這兩件尚無後續搭配資料。', '这两件暂无后续搭配数据。', 'No follow-up data for this pair yet.'
      )) + '</p>') + '</div>';
    }

    function pairRow(row, groups) {
      const items = row.core || row.items;
      const labels = items.map(item => `<span class="d-identity">
        <button type="button" data-pair-item="${esc(item.id)}" aria-expanded="false"
          aria-label="${esc(itemName(item.id))}">${img('item', item.id, 36)}</button>
        <span>${esc(itemName(item.id))}</span></span>`).join('');
      return `<details class="d-pair"><summary class="d-row"><span class="d-build">${labels}</span>
        ${stats(row, false)}${icon('chevron', 16)}</summary><div class="d-pair-note"></div>
        ${followUps(items, groups)}</details>`;
    }

    function spellRow(row) {
      const labels = row.items.map(spell => `<span class="d-identity">${img('spell', spell.id, 32)}
        <span>${esc(spellName(spell))}</span></span>`).join('');
      return `<div class="d-row d-spell-pair"><span class="d-build">${labels}</span>${stats(row, false)}</div>`;
    }

    function equipment() {
      const routes = (detail.itemClusters?.groups || []).filter(group => group.core?.length === 2);
      const groups = [
        [esc(tr('detail.firstTwo', '前兩件', '前两件', 'First two')), firstTwo(detail.items?.top || []), row => pairRow(row, routes)],
        [esc(tr('detail.compare', '核心比較', '核心比较', 'Compare')), routes, group => pairRow(group, [group]), esc(tr('detail.compareNote',
          '前兩件依裝備欄順序統計，這裡按推估的起手核心分組。',
          '前两件按装备栏顺序统计，这里按推测的起手核心分组。',
          'First two uses inventory slots. Compare groups builds by their likely opening items.'
        ))],
        [esc(tr('detail.boots', '鞋子', '鞋子', 'Boots')), (detail.boots?.top || []).slice(0, 4)],
        [esc(tr('detail.spells', '召喚師技能', '召唤师技能', 'Summoner spells')), (detail.spells?.top || []).slice(0, 5), spellRow],
        [esc(tr('detail.singleItems', '單件裝備', '单件装备', 'Single items')), detail.singleItems?.top || []],
      ];
      return groups.map(([title, rows, renderRow = itemRow, note]) =>
        rows.length ? headings(title, pick) + (note ? '<p class="d-compare-note">' + note + '</p>' : '') +
          rows.map(row => renderRow(row)).join('') : ''
      ).join('') || empty;
    }

    function allies() {
      const rows = entry.pairs || [];
      if (!rows.length) return empty;
      const list = group => group.map(row => linkRow('champ', row, true)).join('');
      const top = rows.slice(0, 6);
      const bottom = rows.slice(top.length).slice(-6).reverse();
      return headings(esc(tr('detail.bestSynergies', '默契最佳', '默契最佳', 'Best synergies')), delta) + list(top) +
        (bottom.length ? headings(esc(tr('detail.weakSynergies', '默契較低', '默契较低', 'Weak synergies')), delta) + list(bottom) : '');
    }

    function champions() {
      const best = state.tab === 'best';
      const rows = detail.slice().sort(best ? (a, b) => b.score - a.score || b.g - a.g : byPick);
      return rows.length ? headings(esc(tr('detail.champion', '英雄', '英雄', 'Champion')), best ? delta : pick) +
        rows.slice(0, 8).map(row => linkRow('champ', row, best)).join('') : empty;
    }

    function update() {
      if (state.tab === 'allies') panel.innerHTML = allies();
      else if (state.tab === 'augments') panel.innerHTML = augmentList();
      else if (!detail) panel.replaceChildren();
      else if (state.tab === 'overview') panel.innerHTML = overview();
      else panel.innerHTML = champion ? equipment() : champions();
    }

    page.addEventListener('toggle', ({target}) => {
      if (target.open || !target.matches('.d-pair')) return;
      target.querySelector('[data-pair-item][aria-expanded="true"]')?.setAttribute('aria-expanded', 'false');
      target.querySelector('.d-pair-note').replaceChildren();
    }, true);

    page.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button) return;
      const { kind: nextKind, id: nextId, control, value } = button.dataset;
      if (nextKind) return ui.open(nextKind, nextId);
      if (button.hasAttribute('data-pair-item')) {
        event.preventDefault();
        const pair = button.closest('.d-pair');
        const wasOpen = pair.open;
        pair.open = true;
        const previous = pair.querySelector('[data-pair-item][aria-expanded="true"]');
        previous?.setAttribute('aria-expanded', 'false');
        const note = pair.querySelector('.d-pair-note');
        if (wasOpen && previous === button) return note.replaceChildren();
        button.setAttribute('aria-expanded', 'true');
        note.innerHTML = itemInfo(button.dataset.pairItem);
        return;
      }
      if (button.matches('[data-item]')) return toggleInfo(button);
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
      status.textContent = tr('common.loading', '載入中…', '加载中…', 'Loading…');
      try {
        const path = champion ? id : 'by-augment/' + id;
        detail = await ui.shard('./api/champions/' + path + '.json', payload => {
          if (champion && !payload.top) throw new Error('Missing champion stats');
          return champion ? payload : matchups(payload, id, data);
        });
      } catch (error) {
        if (error instanceof ui.EditionChanged) {
          status.innerHTML = '<p>' + esc(tr('detail.editionMismatch', '資料版本不同，請更新後再查看。', '数据版本不同，请更新后再查看。', 'This page needs updated data.')) + '</p>' +
            (!ui.reloadBundled ? '<button type="button" data-do="refresh">' + esc(tr('settings.refreshData', '更新資料', '更新数据', 'Refresh data')) :
              '<button type="button" data-do="reload">' + esc(tr('settings.reloadApp', '更新並重新載入', '更新并重新加载', 'Update and reload'))) + '</button>';
        } else {
          status.innerHTML = '<button type="button" data-retry>' +
            esc(tr('detail.retry', '載入失敗，點此重試', '加载失败，点此重试', 'Couldn’t load details. Retry')) + '</button>';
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
