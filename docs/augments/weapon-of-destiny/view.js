// Native Weapon of Destiny. Keep the initial DOM small: build comparison
// tables only for champions whose disclosure the reader opens.
export function mount(host, { layout, rows, labels: l, heat }, state, {
    DATA, champName, itemCatalogEntry, itemDisplayName, liftToneClass, escHtml: esc,
    searchMatchesText, searchHasExactToken, setActiveView, pathForRoute,
}) {
    host.innerHTML = layout;
    const get = selector => host.querySelector(selector);
    const list = get('.dw-list');
    // Python's .1f rounds exact ties to even. At one decimal the only
    // binary-exact ties are .25 and .75; toFixed already rounds .75 up.
    function pct(x) {
        const points = Math.abs(x * 100);
        const rounded = points % 1 === .25 ? points - .05 : points;
        return (x < 0 ? '-' : '') + rounded.toFixed(1) + '%';
    }
    const signed = x => liftToneClass(x) === 'is-flat' ? '0.0%' : (x > 0 ? '+' : '') + pct(x);
    const lang = document.documentElement.lang;
    function icon(id, size) {
        const item = itemCatalogEntry(id);
        const name = esc(itemDisplayName(item));
        return `<span class="dw-ico" style="width:${size}px;height:${size}px"><img loading="lazy" width="${size}" height="${size}" src="${esc(item.icon)}" alt="${name}" title="${name}"></span>`;
    }

    function comparison(d, build, name, slug) {
        const picks = [d, d.alt].filter(x => x && itemCatalogEntry(x.id));
        const items = (d.items || []).filter(x => itemCatalogEntry(x.id));
        for (const pick of picks) if (!items.some(x => x.id === pick.id)) items.push(pick);
        const peak = Math.max(0, ...items.map(x => x.pick || 0));
        const lines = items.map(x => {
            const recommended = !d.commonOnly && picks.some(p => p.id === x.id);
            const strong = x.wr >= .55 && x.lift >= 0;
            const width = peak ? 100 * (x.pick || 0) / peak : 0;
            return `<li class="dw-it${recommended ? ' is-rec' : ''}">${icon(x.id, 28)}
                <span class="dw-it-name"><span class="dw-it-n">${esc(itemDisplayName(itemCatalogEntry(x.id)))}</span>
                ${recommended ? `<span class="dw-tag">${l.m_rec}</span>` : ''}</span>
                <span class="dw-c-wr${strong ? ' is-strong' : ''}">${x.wr == null ? '' : `<b>${pct(x.wr)}</b>`}
                <span class="dw-lift ${liftToneClass(x.lift)}">(${signed(x.lift)})</span></span>
                <span class="dw-c-pick">${x.pick == null ? '' : `<span class="dw-bar" aria-hidden="true"><i style="width:${width.toFixed(1)}%"></i></span><span>${pct(x.pick)}</span>`}</span></li>`;
        }).join('');
        const common = lang === 'en' ? 'Common pick' : lang === 'zh-Hans' ? '常见首件' : '常見首件';
        const scale = lang === 'en' ? 'Full bar = this champion’s highest pick rate'
            : lang === 'zh-Hans' ? '满格为该英雄最高选用率' : '滿格為該英雄最高選用率';
        const title = slug ? `<a class="dw-more-champ" href="${esc(pathForRoute('champ', slug))}" aria-label="${name} · ${l.m_page}">${name}</a>`
            : `<span class="dw-more-champ">${name}</span>`;
        const steps = build.map((id, i) => `<li>${icon(id, 36)}${i + 1 < build.length ? '<span aria-hidden="true">&gt;</span>' : ''}</li>`).join('');
        return `<div class="dw-more"><div class="dw-more-head">${title}
            ${d.baseline == null ? '' : `<span>${l.h_wr} ${pct(d.baseline)}</span>`}
            ${d.commonOnly ? `<span>${common}</span>` : ''}${d.prev ? `<span class="dw-prev">${l.prev}</span>` : ''}</div>
            <div class="dw-it dw-it-head" aria-hidden="true"><span></span><span>${l.m_item}</span>
            <span title="${esc(l.t_wr)}">${l.h_wr}</span><span title="${esc(l.t_pick)} · ${scale}">${l.h_pick}</span></div>
            <ol class="dw-items">${lines}</ol>
            ${steps ? `<div class="dw-sec">${d.commonOnly ? l.h_build : l.m_build}</div><ol class="dw-build">${steps}</ol>` : ''}</div>`;
    }

    const entries = rows.map(([cid, keys, slug, build]) => {
        const champ = DATA.champs[cid], d = champ.destinyItem;
        const name = esc(champName(champ, cid));
        const alt = d.alt && itemCatalogEntry(d.alt.id)
            ? `<span class="dw-or" aria-hidden="true">/</span><span class="sr-only">${lang === 'en' ? 'or' : '或'}</span>${icon(d.alt.id, 40)}` : '';
        const level = d.pick < heat[0] ? 1 : d.pick < heat[1] ? 2 : 3;
        const label = l.h_pick + ' ' + pct(d.pick);
        const row = document.createElement('li');
        row.className = 'dw-row';
        row.innerHTML = `<details><summary class="dw-sum" title="${name}">
            <span class="dw-champ"><img loading="lazy" width="40" height="40" src="${esc(champ.image)}" alt="${name}"></span>
            <span class="dw-best">${icon(d.id, 40)}</span><span class="dw-alt">${alt}</span>
            <span class="dw-gain ${liftToneClass(d.lift)}">${signed(d.lift)}</span>
            ${d.pick == null ? '<span class="dw-heat" aria-hidden="true"></span>' :
                `<span class="dw-heat" data-lv="${level}" title="${label}" role="img" aria-label="${label}"><i></i><i></i><i></i></span>`}
            <span class="dw-chev" aria-hidden="true"></span></summary></details>`;
        const details = row.firstChild;
        details.addEventListener('toggle', () => {
            if (details.open && !details.querySelector('.dw-more')) {
                details.insertAdjacentHTML('beforeend', comparison(d, build, name, slug));
            }
        });
        return { row, keys, tags: champ.tags || [], item: String(d.id) };
    });
    list.replaceChildren(...entries.map(e => e.row));
    const search = get('.dw-search');
    search.value = state.query || '';
    function filter() {
        const q = search.value.trim();
        const exact = q && entries.some(e => searchHasExactToken(e.keys, q));
        let n = 0;
        for (const e of entries) {
            e.row.hidden = !!((state.item && e.item !== state.item) || (state.role && !e.tags.includes(state.role))
                || (q && !(exact ? searchHasExactToken : searchMatchesText)(e.keys, q)));
            if (!e.row.hidden) n++;
        }
        get('#dw-shown-n').textContent = n;
        get('.dw-empty').hidden = n > 0;
        for (const btn of host.querySelectorAll('.dw-common-btn, .dw-toolbar .role-seg')) {
            const on = btn.dataset.item ? btn.dataset.item === state.item : btn.dataset.role === (state.role || '');
            btn.setAttribute('aria-pressed', String(on));
            if (!btn.dataset.item) btn.classList.toggle('active', on);
        }
    }
    search.oninput = () => { state.query = search.value; filter(); };
    host.onclick = ev => {
        const btn = ev.target.closest('.dw-common-btn, .dw-toolbar .role-seg');
        if (btn) {
            const key = btn.dataset.item ? 'item' : 'role';
            state[key] = state[key] === btn.dataset[key] ? '' : btn.dataset[key];
            filter();
            return;
        }
        const a = ev.target.closest('a[href]');
        if (!a || a.target || ev.button || ev.ctrlKey || ev.metaKey || ev.altKey || ev.shiftKey) return;
        const path = a.pathname.replace(/^\/(en|zh-cn)\//, '/');
        if (path === '/') setActiveView('home', false, 'push');
        else if (path.startsWith('/champions/')) setActiveView('champ', false, 'push', path.split('/')[2]);
        else if (path.startsWith('/augments/')) setActiveView('augments', false, 'push', path.includes('/pools/') ? 'pools' : '');
        else return;
        ev.preventDefault();
    };
    filter();
}
