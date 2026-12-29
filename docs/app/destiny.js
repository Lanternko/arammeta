(() => {
  'use strict';

  // Keep the offline view aligned with destiny_page.py and destiny-view.js.
  const weapon = '3081';
  const excluded = new Set([223069, 226668, 228002, 1111, 4403, 224403, 664403, 994403]);
  const finite = Number.isFinite;

  function championRow(data, id, label) {
    const champ = data.champs[id], d = champ.destinyItem;
    const row = {id, label, tags: champ.tags || [], items: [], next: []};
    const known = it => it?.id && data.itemLut?.[it.id];
    if (!d) return row;
    const alt = d.alt;
    const promote = !d.commonOnly && known(alt) && alt.pick >= .08 &&
      finite(d.wr) && finite(alt.wr) && Math.round((alt.wr - d.wr) * 10000) >= 100;
    const best = promote ? alt : d;
    if (!known(best)) return row;
    row.first = best;
    row.baseline = d.baseline;
    row.prev = d.prev;
    if (!d.commonOnly) row.rec = best;

    // Both picks can fall outside the popularity-truncated item list.
    const listed = new Map();
    for (const it of [...(d.items || []), best, promote ? null : alt]) {
      if (known(it) && finite(it.wr) && !listed.has(+it.id)) listed.set(+it.id, it);
    }
    const items = [...listed.values()];
    const top = items.filter(it => finite(it.pick)).sort((a, b) => b.pick - a.pick)[0];
    row.popular = top;
    if (row.rec && top && +top.id !== +best.id && top.lift <= -.005 &&
        finite(best.wr) && finite(best.pick)) row.trap = top;
    const keep = new Set([row.rec && listed.get(+best.id), top].filter(Boolean));
    items.sort((a, b) => b.wr - a.wr);
    for (const it of items) if (keep.size < 6 && it.pick >= .05) keep.add(it);
    row.items = items.filter(it => keep.has(it));

    // Follow-ups are conditional on the original first item. Never reuse
    // them after promotion, or fill missing slots with unrelated items.
    if (row.rec && !promote) {
      const family = iid => Number(data.itemFamilies?.[iid]?.id || iid);
      const seen = new Set([family(best.id)]);
      for (const iid of d.followups || []) {
        if (excluded.has(+iid) || !data.itemLut[iid] || seen.has(family(iid))) continue;
        seen.add(family(iid));
        row.next.push(iid);
        if (row.next.length === 2) break;
      }
    }
    return row;
  }

  function render(root, ui) {
    const {data, tr, img, name, icon, esc, pct, match, matchItem, cn, htmlLang, normalize} = ui;
    const item = id => esc(name('item', id));
    const title = row => esc(row.label);
    const search = esc(tr('destiny.search', '搜尋英雄或推薦裝備', '搜索英雄或推荐装备', 'Champion or first item'));
    const rec = esc(tr('destiny.recommended', '推薦', '推荐', 'Recommended'));
    const popular = esc(tr('destiny.mostPicked', '最熱門', '最热门', 'Most picked'));
    const prev = esc(tr('destiny.lastPatch', '上版資料', '上版数据', 'Last patch'));
    const none = esc(tr('destiny.noClearPick', '沒有特別推薦', '没有特别推荐', 'No clear pick'));
    const win = esc(tr('common.wr', '勝率', '胜率', 'Win rate'));
    const pick = esc(tr('common.pick', '選用率', '选用率', 'Pick rate'));
    const close = esc(tr('destiny.closeCompare', '收合比較', '收起比较', 'Close comparison'));
    const roles = {
      '': tr('common.all', '全部', '全部', 'All'),
      Fighter: tr('role.Fighter', '鬥士', '战士', 'Fighter'),
      Mage: tr('role.Mage', '法師', '法师', 'Mage'),
      Assassin: tr('role.Assassin', '刺客', '刺客', 'Assassin'),
      Marksman: tr('role.Marksman', '射手', '射手', 'Marksman'),
      Tank: tr('role.Tank', '坦克', '坦克', 'Tank'),
      Support: tr('role.Support', '輔助', '辅助', 'Support'),
    };
    const rows = Object.keys(data.champs).map(id => championRow(data, id, name('champ', id)));
    const byId = new Map(rows.map(row => [row.id, row]));
    const ranked = rows.filter(r => r.first).sort((a, b) =>
      (b.first.lift || 0) - (a.first.lift || 0) || a.label.localeCompare(b.label, htmlLang));
    const groups = new Map();
    for (const row of ranked) {
      const iid = row.rec ? String(row.rec.id) : '';
      if (!groups.has(iid)) groups.set(iid, []);
      groups.get(iid).push(row);
    }
    const ordered = [...groups].sort(([a, aa], [b, bb]) => !a ? 1 : !b ? -1 : bb.length - aa.length);
    const traps = ranked.filter(r => r.trap).sort((a, b) => a.trap.lift - b.trap.lift);
    let mode = 'rec', role = '', opened;

    root.innerHTML = `
      <section class="wd">
        <div class="board-head">
          <div class="board-tools">
            <div class="input-wrap">
              ${icon('search', 20)}
              <input type="search" placeholder="${search}" aria-label="${search}" autocomplete="off"
                autocapitalize="none" spellcheck="false" enterkeyhint="search">
              <button class="square" data-wd-clear hidden aria-label="${esc(tr('common.clearSearch', '清除搜尋', '清除搜索', 'Clear search'))}">${icon('close', 18)}</button>
            </div>
            ${data.augs?.[weapon] ? `<button class="wd-aug" data-wd-aug aria-label="${esc(tr('destiny.augGuide', '命定武器增幅攻略', '命定武器强化攻略', 'Weapon of Destiny guide'))}">${img('aug', weapon, 40)}</button>` : ''}
          </div>
          <div class="chips" data-no-swipe role="group" aria-label="${esc(tr('destiny.filterClass', '依職業篩選', '按职业筛选', 'Filter by class'))}">
            ${Object.entries(roles).map(([key, label]) => `<button data-wd-role="${key}">${esc(label)}</button>`).join('')}
          </div>
        </div>
        <div class="board-list">
          <div class="switcher wd-switch">
            <button data-wd-mode="rec">${esc(tr('destiny.firstItems', '推薦出裝', '推荐出装', 'First items'))}<span></span></button>
            <button data-wd-mode="trap">${esc(tr('destiny.commonTraps', '容易出錯', '容易出错', 'Common traps'))}<span></span></button>
          </div>
          <details class="wd-help">
            <summary><span></span>${icon('chevron', 15)}</summary>
            <p>${esc(tr('destiny.helpBody',
              '以結算裝備欄從左到右第一件合格傳說裝推定首件，移動裝備可能影響判定。勝率差是該首件勝率減去英雄平常勝率，以百分點表示。',
              '按结算装备栏从左到右第一件符合条件的传说装备推定首件，移动装备可能影响判断。胜率差是该首件胜率减去英雄平常胜率，以百分点表示。',
              'The first eligible Legendary in the final inventory is counted as the first item. Rearranging items can affect this estimate. The difference is measured in percentage points against the champion’s usual win rate.'))}</p>
          </details>
          <div class="wd-results"></div>
        </div>
      </section>`;
    const page = root.querySelector('.wd');
    const input = page.querySelector('input'), clear = page.querySelector('[data-wd-clear]');
    const results = page.querySelector('.wd-results'), head = page.querySelector('.board-head');
    const tabs = page.querySelector('.wd-switch'), chips = page.querySelector('.chips');
    const help = page.querySelector('.wd-help');
    const scroller = root.parentElement;

    function comparison(row, collapsible) {
      const hint = [finite(row.baseline) && esc(tr('destiny.usualWr', '平常勝率 ', '平常胜率 ', 'Usual win rate ')) + pct(row.baseline),
        row.prev && prev].filter(Boolean).join(' · ');
      const body = row.items.map(it => {
        const suggested = +it.id === +row.rec?.id;
        const labels = [suggested && rec, finite(it.pick) && it.pick === row.popular?.pick && popular,
          row.items.length > 1 && it.wr === row.items[0].wr && esc(tr('destiny.topWr', '最高勝率', '最高胜率', 'Top win rate'))].filter(Boolean);
        return `<tr${suggested ? ' class="wd-rec"' : ''}>
          <th scope="row"><span class="wd-item">${img('item', it.id, 32)}
            <span>${item(it.id)}${labels.length ? `<small>${labels.join(' · ')}</small>` : ''}</span></span></th>
          <td>${pct(it.pick)}</td><td${it.lift < 0 ? ' class="wd-down"' : ''}>${pct(it.wr)}</td></tr>`;
      }).join('');
      return `<section class="wd-compare">
        <div class="wd-heading">${img('champ', row.id, 42)}
          <div><h3>${title(row)}</h3>${hint ? `<small>${hint}</small>` : ''}</div>
          ${collapsible ? `<button class="square" data-wd-close aria-label="${close}">${icon('close', 19)}</button>` : ''}
        </div>
        ${body ? `${!row.rec ? `<p>${none}</p>` : ''}
          <table aria-label="${title(row)}">
            <thead><tr><th scope="col">${esc(tr('destiny.firstItem', '第一件', '第一件', 'First item'))}</th>
              <th scope="col">${pick}</th><th scope="col">${win}</th></tr></thead>
            <tbody>${body}</tbody>
          </table>` : `<p>${esc(tr('destiny.tooLittleData', '命定武器首件資料不足，暫不推薦。', '命定武器首件数据不足，暂不推荐。', 'Too little first-item data to make a recommendation.'))}</p>`}
        ${row.next.length ? `<div class="wd-next"><b>${esc(tr('destiny.thenBuild', '接著出', '接着出', 'Then build'))}</b>
          ${row.next.map(id => `<span class="wd-item">${img('item', id, 28)}${item(id)}</span>`).join('')}</div>` : ''}
        <button class="wd-guide" data-wd-guide="${esc(row.id)}">${esc(tr('destiny.viewGuide', '查看英雄出裝與增幅', '查看英雄出装与强化', 'Champion builds & augments'))}${icon('arrow', 18)}</button>
      </section>`;
    }

    function group([iid, members]) {
      if (!members.length) return '';
      return `<section class="wd-group">
        <div class="wd-heading">${iid ? img('item', iid, 36) : ''}
          <h2>${iid ? item(iid) : none}</h2><small>${esc(tr('destiny.champCount', '{n} 隻', '{n} 个', '{n}', {n: members.length}))}</small>
        </div>
        <div class="wd-grid">${members.map(row => {
          const lift = row.rec?.lift;
          const tone = lift < 0 ? 'wd-down' : lift >= .05 ? 'wd-up' : '';
          return `<button class="wd-champ" data-wd-champ="${esc(row.id)}" aria-expanded="false">
            <span class="wd-face">${img('champ', row.id, 42)}</span><span>${title(row)}</span>
            ${finite(lift) ? `<b class="${tone}">${lift > 0 ? '+' : ''}${pct(lift)}</b>` : ''}
            ${row.prev ? `<small>${prev}</small>` : ''}
          </button>`;
        }).join('')}</div>
      </section>`;
    }

    function trapList(list) {
      if (!list.length) return '';
      const cell = (it, label) => `<span class="wd-choice" aria-label="${label} ${item(it.id)} · ${win} ${pct(it.wr)} · ${pick} ${pct(it.pick)}">
        ${img('item', it.id, 30)}<span><b>${pct(it.wr)}</b><small>${pct(it.pick)}</small></span></span>`;
      return `<div class="wd-trap-row wd-key"><span>${win} / ${pick}</span><span>${popular}</span><span></span><span>${rec}</span></div>
        ${list.map(row => `<button class="wd-trap-row" data-wd-champ="${esc(row.id)}" aria-expanded="false">
          <span class="wd-person">${img('champ', row.id, 42)}<span>${title(row)}${row.prev ? `<small>${prev}</small>` : ''}</span></span>
          ${cell(row.trap, popular)}${icon('arrow', 14)}${cell(row.rec, rec)}
        </button>`).join('')}`;
    }

    function searchResults(q) {
      // Search across classes and both boards, including champions without a pick.
      const term = normalize(q);
      const hits = rows.filter(row => match('champ', row.id, q));
      const exact = hits.filter(({id}) => {
        const champ = data.champs[id];
        const localName = ui.gameString('champs', id);
        return [localName, champ.name_zh, champ.name_en, champ.alias, cn.champs[id]].some(s => s && normalize(s) === term);
      });
      const matches = exact.length ? exact : hits;
      if (matches.length && matches.length <= 3) return matches.map(r => comparison(r, false)).join('');
      const found = new Set(matches);
      return ordered.map(([id, members]) => {
        const itemMatch = !matches.length && id && matchItem(id, q);
        return group([id, itemMatch ? members : members.filter(row => found.has(row))]);
      }).join('') + matches.filter(row => !row.first).map(row => comparison(row, false)).join('');
    }

    function update() {
      const q = input.value.trim();
      const fits = row => !role || row.tags.includes(role);
      const commonTraps = traps.filter(fits);
      opened = null;
      clear.hidden = !input.value;
      tabs.hidden = !!q;
      for (const chip of chips.children) chip.setAttribute('aria-pressed', chip.dataset.wdRole === (q ? '' : role));
      for (const tab of tabs.children) {
        tab.setAttribute('aria-pressed', tab.dataset.wdMode === mode);
        tab.querySelector('span').textContent = tab.dataset.wdMode === 'trap' ? commonTraps.length : ranked.filter(fits).length;
      }
      const showTraps = !q && mode === 'trap';
      help.querySelector('summary span').textContent = showTraps
        ? tr('destiny.helpTrap', '最熱門首件比平常勝率低至少 0.5 個百分點', '最热门首件比平常胜率低至少 0.5 个百分点', 'Most picked, at least 0.5 points below usual')
        : tr('destiny.helpRec', '勝率差與英雄平常勝率相比', '胜率差与英雄平常胜率相比', 'Win rate vs. the champion’s usual rate');
      const html = q ? searchResults(q) : showTraps ? trapList(commonTraps)
        : ordered.map(([id, members]) => group([id, members.filter(fits)])).join('');
      results.innerHTML = html || `<p class="empty" role="status">${esc(q
        ? tr('destiny.noMatch', '找不到英雄或推薦裝備', '找不到英雄或推荐装备', 'No matching champions or items')
        : showTraps ? tr('destiny.noTraps', '這個職業沒有容易出錯的首件', '这个职业没有容易出错的首件', 'No common traps for this class')
        : tr('destiny.noFirstItem', '暫無首件資料', '暂无首件数据', 'No first-item data yet'))}</p>`;
      scroller.scrollTop = 0;
    }

    function toggle(button, keyboard) {
      const closing = opened === button;
      if (opened) {
        opened.setAttribute('aria-expanded', 'false');
        opened.nextElementSibling.remove();
        opened = null;
      }
      if (closing) {
        if (keyboard) button.focus({preventScroll: true});
        return;
      }
      opened = button;
      button.setAttribute('aria-expanded', 'true');
      button.insertAdjacentHTML('afterend', comparison(byId.get(button.dataset.wdChamp), true));
      // Anchor the selected portrait just below the sticky controls, even
      // when closing an earlier comparison changed its position.
      const top = getComputedStyle(head).position === 'sticky'
        ? head.getBoundingClientRect().bottom : scroller.getBoundingClientRect().top;
      scroller.scrollTop += button.getBoundingClientRect().top - top - 6;
    }

    input.oninput = update;
    page.onkeydown = event => {
      if (event.isComposing) return;
      if (event.key === 'Escape' && opened) toggle(opened, true);
      if (event.key === 'Enter' && event.target === input && input.value.trim()) {
        event.preventDefault();
        input.blur();
        results.querySelector('[data-wd-champ]')?.click();
      }
    };
    page.onclick = event => {
      const button = event.target.closest('button');
      if (!button) return;
      const d = button.dataset;
      if ('wdAug' in d) return ui.open('aug', weapon);
      if (d.wdGuide) return ui.open('champ', d.wdGuide);
      if (d.wdChamp) return toggle(button, event.detail === 0);
      if ('wdClose' in d) return toggle(opened, event.detail === 0);
      if ('wdRole' in d) {
        role = !input.value.trim() && role === d.wdRole ? '' : d.wdRole;
        button.scrollIntoView({block: 'nearest', inline: 'nearest'});
      } else if (d.wdMode) mode = d.wdMode;
      else if (!('wdClear' in d)) return;
      input.value = '';
      update();
      if ('wdClear' in d) input.focus();
    };
    update();
  }

  window.Destiny = {render};
})();
