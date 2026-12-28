// Weapon of Destiny behaviour, shared by the static page (markup already in the
// document) and the app view (markup arrives as view.layout). The comparison
// sheet is built only for the champion the reader opens.
const SHEET_ROWS = 6;
const MIN_PICK = .05;
const RESULT_CARDS = 3;
const TRAPS_MOBILE = 6, TRAPS_DESKTOP = 9;

const esc = value => String(value ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

// Python's .1f rounds exact ties to even. At one decimal the only
// binary-exact ties are .25 and .75; toFixed already rounds .75 up.
function pct(x) {
    const points = Math.abs(x * 100);
    const rounded = points % 1 === .25 ? points - .05 : points;
    return (x < 0 ? '-' : '') + rounded.toFixed(1) + '%';
}

export function mount(host, view, state, {
    searchMatchesText, searchHasExactToken, setActiveView, placeAd,
}) {
    const { labels: l, items, champs, icons, prefix } = view;
    if (view.layout) host.innerHTML = view.layout;
    const get = selector => host.querySelector(selector);
    const all = selector => [...host.querySelectorAll(selector)];
    const icon = (id, size) => {
        const name = esc(items[id]);
        return `<span class="dw-ico" style="--s:${size}px"><img width="${size}" height="${size}" src="${esc(view.itemIcons?.[id] || icons + id + '.png')}" alt="${name}" title="${name}"></span>`;
    };

    function sheet(cid, tag, close) {
        const c = champs[cid];
        const rows = c.i.filter(([, wr]) => wr != null);
        if (!rows.length) return `<div class="dw-sheet-head"><img width="52" height="52" src="${esc(c.p)}" alt=""><${tag} class="dw-sheet-name">${esc(c.n)}</${tag}></div><p>${esc(l.missing)}</p>`;
        const top = rows.reduce((a, b) => ((b[2] || 0) > (a?.[2] || 0) ? b : a), null);
        // The suggestion and the popular pick always show; the rest fill up by win rate.
        const keep = new Set([rows.find(x => x[0] === c.r), top].filter(Boolean));
        const byWr = [...rows].sort((a, b) => b[1] - a[1]);
        for (const x of byWr) if (keep.size < SHEET_ROWS && x[2] >= MIN_PICK) keep.add(x);
        const visible = byWr.filter(x => keep.has(x));
        const lines = visible.map(x => {
            const [id, wr, pick, lift] = x;
            const labels = [id === c.r && l.suggested, pick === top[2] && pick != null && l.popular,
                wr === visible[0][1] && visible.length > 1 && l.highest].filter(Boolean);
            const share = top[2] && pick ? pick / top[2] : 0;
            return `<li class="dw-it${id === c.r ? ' is-rec' : ''}">${icon(id, 32)}<div><span>${esc(items[id])}</span>
                ${labels.length ? `<small class="dw-badges">${esc(labels.join(" · "))}</small>` : ""}
                ${pick == null ? '' : `<span class="dw-pick${x === top ? ' is-top' : ''}"><i style="width:calc((100% - 52px)*${share.toFixed(4)})"></i>${pct(pick)}</span>`}</div>
                <b${lift < 0 ? ' class="is-neg"' : ''}>${pct(wr)}</b></li>`;
        }).join('');
        const next = c.r && c.f.length ? `<div class="dw-next"><span>${esc(l.next)}</span>${
            c.f.map(id => `<span>${icon(id, 32)}${esc(items[id])}</span>`).join('')}</div>` : '';
        return `<div class="dw-sheet-head"><span class="dw-champ" style="--s:52px"><img width="52" height="52" src="${esc(c.p)}" alt=""></span>
            <div><${tag} class="dw-sheet-name">${esc(c.n)}</${tag}><small>${c.b == null ? '' : `${esc(l.usual)} ${pct(c.b)}`}${c.prev ? ` · ${esc(l.prev)}` : ''}</small></div>
            ${close ? `<button type="button" class="dw-close" aria-label="${esc(l.close)}"></button>` : ''}</div>
            <div class="dw-it-head" aria-hidden="true"><span>${esc(l.first)}</span><span>${esc(l.wr)}</span></div>
            <ol class="dw-items">${lines}</ol>${next}
            <div class="dw-links">${c.s ? ['items', 'augments'].map((tab, i) =>
                `<a class="dw-go" href="${esc(prefix)}/champions/${esc(c.s)}/?tab=${tab}">${esc((i ? l.best_aug : l.full).replace('{name}', c.n))}<i class="dw-arrow" aria-hidden="true"></i></a>`).join('') : ''}
                <a class="dw-go" href="${esc(prefix)}/augments/">${esc(l.tier_link)}<i class="dw-arrow" aria-hidden="true"></i></a></div>`;
    }

    // ---- Comparison dialog: beside the portrait on desktop, a bottom sheet on phones.
    const dialog = document.createElement('dialog');
    dialog.className = 'dw-sheet';
    host.append(dialog);
    const closeDialog = () => { if (dialog.open) dialog.close(); };
    let opened = null;
    function openDialog(source) {
        closeDialog();
        const cid = source.dataset.c;
        dialog.innerHTML = sheet(cid, 'h2', true);
        dialog.setAttribute('aria-label', champs[cid].n);
        const gap = 14, edge = 12, width = document.documentElement.clientWidth;
        const fixed = getComputedStyle(dialog).position === 'fixed';
        dialog.style.left = '';
        dialog.style.top = fixed ? '' : scrollY + edge + 'px';
        opened = source;
        source.classList.add('is-on');
        dialog.showModal();
        window.addEventListener('popstate', closeDialog, { once: true });
        if (fixed) return;
        const at = (source.querySelector('.dw-champ') || source).getBoundingClientRect();
        const box = dialog.getBoundingClientRect();
        const right = at.right + gap;
        const left = right + box.width + edge <= width ? right : Math.max(edge, at.left - gap - box.width);
        const top = Math.max(edge, Math.min(at.top - 40, innerHeight - box.height - edge));
        dialog.style.left = left + scrollX + 'px';
        dialog.style.top = top + scrollY + 'px';
    }
    dialog.addEventListener('close', () => {
        opened?.classList.remove('is-on');
        window.removeEventListener('popstate', closeDialog);
    });

    // ---- Search, class filter and the two tabs.
    const search = get('.dw-search'), body = get('.dw-body'), results = get('.dw-results');
    const empty = get('.dw-empty'), more = get('.dw-trap-more');
    const tiles = all('.dw-board .dw-tile'), traps = all('.dw-trap'), tabs = all('.dw-tab');
    const fits = (cid) => !state.role || champs[cid].t.includes(state.role);
    if (!tabs.some(t => t.dataset.tab === state.tab)) state.tab = 'rec';
    search.value = state.query || '';

    function showResults(q) {
        const ids = Object.keys(champs);
        const exact = ids.filter(cid => searchHasExactToken(champs[cid].k, q));
        const hits = exact.length ? exact : ids.filter(cid => searchMatchesText(champs[cid].k, q));
        const cards = hits.length <= RESULT_CARDS;
        results.classList.toggle('is-cards', cards);
        if (cards) results.innerHTML = hits.map(cid => `<section class="dw-card">${sheet(cid, 'h2', false)}</section>`).join('');
        else results.replaceChildren(...tiles.filter(t => hits.includes(t.dataset.c)).map(t => {
            const copy = t.cloneNode(true);
            copy.hidden = false;
            return copy;
        }));
        if (!cards) for (const cid of hits) {
            if (champs[cid].i.length) continue;
            const note = document.createElement('p');
            note.textContent = champs[cid].n + ' · ' + l.missing;
            results.append(note);
        }
        return hits.length;
    }

    function update() {
        const q = (state.query || '').trim();
        let shown;
        body.hidden = Boolean(q);
        results.hidden = !q;
        if (q) {
            shown = showResults(q);
        } else {
            for (const t of tiles) t.hidden = !fits(t.dataset.c);
            for (const group of all('.dw-group')) {
                const n = group.querySelectorAll('.dw-tile:not([hidden])').length;
                group.hidden = !n;
                group.querySelector('small').textContent = l.count.replace('{n}', n);
            }
            const visible = traps.filter(t => !(t.hidden = !fits(t.dataset.c)));
            visible.forEach((t, i) => {
                t.classList.toggle('is-x6', !state.more && i >= TRAPS_MOBILE);
                t.classList.toggle('is-x9', !state.more && i >= TRAPS_DESKTOP);
            });
            if (more) {
                more.hidden = Boolean(state.more) || visible.length <= TRAPS_MOBILE;
                more.classList.toggle('is-phone', visible.length <= TRAPS_DESKTOP);
                more.firstElementChild.textContent = l.more.replace('{n}', visible.length);
                get('.dw-traps').classList.toggle('is-empty', !visible.length);
            }
            shown = state.tab === 'trap' ? visible.length : tiles.filter(t => !t.hidden).length;
        }
        for (const el of all('[data-tab]')) {
            const on = el.dataset.tab === state.tab;
            if (el.matches('.dw-tab')) {
                el.setAttribute('aria-selected', String(on));
                el.classList.toggle('is-active', on);
                el.tabIndex = on ? 0 : -1;
            } else el.hidden = Boolean(q) || !on;
        }
        help.setAttribute('aria-describedby', 'dw-tip-' + state.tab);
        get('#dw-shown-n').textContent = shown;
        empty.hidden = shown > 0;
        get('.dw-flow').hidden = !shown || Boolean(q && shown === 1 && results.querySelector('.dw-card') && !results.querySelector('.dw-items'));
        const first = get('.dw-board > .dw-group:not([hidden])');
        for (const g of all('.dw-first')) g.classList.remove('dw-first');
        if (first) first.classList.add('dw-first');
        for (const btn of all('.dw-toolbar .role-seg')) {
            const on = btn.dataset.role === (q ? '' : state.role || '');
            btn.setAttribute('aria-pressed', String(on));
            btn.classList.toggle('active', on);
        }
    }

    const help = get('.dw-help button');
    const toggleHelp = on => {
        help.setAttribute('aria-expanded', String(on));
        help.parentElement.classList.toggle('is-on', on);
    };
    help.onblur = () => toggleHelp(false);
    help.parentElement.onmouseleave = () => toggleHelp(false);

    search.oninput = () => { state.query = search.value; update(); };
    host.onkeydown = ev => {
        if (ev.key === 'Escape') toggleHelp(false);
        const tab = ev.target.closest('.dw-tab');
        const step = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
        if (!tab || !step) return;
        const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
        state.tab = next.dataset.tab;
        update();
        next.focus();
    };
    host.onclick = ev => {
        const hit = selector => ev.target.closest(selector);
        if (ev.target === dialog) {
            closeDialog();
            // The portrait under the backdrop opens in the same click.
            const under = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('[data-c]');
            if (under && under !== opened && host.contains(under)) openDialog(under);
            return;
        }
        if (hit('.dw-close')) return closeDialog();
        if (hit('.dw-help button')) return toggleHelp(help.getAttribute('aria-expanded') !== 'true');
        const role = hit('.dw-toolbar .role-seg'), tab = hit('.dw-tab');
        if (role) {
            state.role = state.role === role.dataset.role ? '' : role.dataset.role;
            state.query = search.value = '';
            return update();
        }
        if (tab) { state.tab = tab.dataset.tab; return update(); }
        if (hit('.dw-trap-more')) { state.more = true; return update(); }
        if (ev.button || ev.ctrlKey || ev.metaKey || ev.altKey || ev.shiftKey) return;
        const champ = hit('[data-c]');
        if (champ) { ev.preventDefault(); return openDialog(champ); }
        const a = hit('a[href]');
        if (!a || a.target || !setActiveView || a.search) return;
        if (a.closest('.dw-links')) closeDialog();
        const path = a.pathname.replace(/^\/(en|zh-cn)\//, '/');
        if (path === '/augments/weapon-of-destiny/') scrollTo(0, 0);
        else if (path === '/') setActiveView('home', false, 'push');
        else if (path.startsWith('/champions/')) { closeDialog(); setActiveView('champ', false, 'push', path.split('/')[2]); }
        else if (path === '/augments/') setActiveView('augments', false, 'push', '');
        else return;
        ev.preventDefault();
    };
    update();
    placeAd?.(get('.dw-ad'));
}
