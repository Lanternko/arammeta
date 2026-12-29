import { solvePair, bestRanks } from '/augments/archmage/archmage-math.js?v=9930d241c104';

const keys = 'QWER';
const pairs = [[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]];
const esc = value => String(value).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const normalize = text => text.toLowerCase().replace(/[\s.'’\-·]/g, '');
const number = n => Number(n.toFixed(2));
const secs = n => n > 0 && n < .005 ? '&lt;0.01s' : number(n) + 's';

const EXTRA_LANGS = new Set(['ja', 'pt-BR', 'vi', 'ko', 'es', 'fr']);

export function mount(host, data, locale = null) {
    const { champions, version } = data;
    const phrases = locale?.phrases || null;
    const gameChamps = locale?.game?.champs || null;
    const lang = locale?.id || document.documentElement.lang;
    const t = (tw, cn, en) => {
        if (phrases) return phrases['archmage.' + en] || phrases[en] || en;
        return lang === 'en' ? en : lang === 'zh-Hans' ? cn : tw;
    };
    const tf = (tw, cn, en, vars) => {
        let text = t(tw, cn, en);
        if (vars) for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, String(v));
        return text;
    };
    const displayName = id => (gameChamps && gameChamps[id]) || champions[id].name;
    if (phrases) {
        document.title = t('大法師模擬器｜海克斯大亂鬥技能急速計算', '大法师模拟器｜海克斯大乱斗技能急速计算', 'Archmage Haste Calculator for ARAM Mayhem') + ' | arammeta';
        const desc = document.querySelector('meta[name="description"]');
        if (desc) desc.setAttribute('content', t('選擇英雄、技能等級與技能急速，試算大法師每次返還幾秒冷卻，比較各組技能互刷還缺多少急速。', '选择英雄、技能等级与技能急速，计算大法师每次返还几秒冷却，比较各组技能互刷还差多少急速。', 'How much ability haste do you need to loop two spells with Archmage? Pick a champion and compare cooldown refunds and skill ranks in ARAM Mayhem.'));
    }
    const $ = selector => host.querySelector(selector);
    const list = Object.entries(champions).map(([id, c]) => {
        const name = (gameChamps && gameChamps[id]) || c.name;
        return {
            id, name, icon: c.icon, tags: c.tags, index: normalize(name + ' ' + c.name + ' ' + c.search),
        };
    }).sort((a, b) => a.name.localeCompare(b.name, lang));
    const initial = new URLSearchParams(location.search).get('champ');
    const fallback = Object.hasOwn(champions, '22') ? '22' : list[0]?.id;
    if (!fallback) {
        host.textContent = t('暫無英雄資料', '暂无英雄数据', 'Champion data unavailable');
        return;
    }
    const champion = t('英雄', '英雄', 'Champion');
    const searchLabel = t('搜尋英雄', '搜索英雄', 'Search champions');
    const roles = [
        ['', t('全部', '全部', 'All')], ['Assassin', t('刺客', '刺客', 'Assassin')],
        ['Fighter', t('戰士', '战士', 'Fighter')], ['Mage', t('法師', '法师', 'Mage')],
        ['Marksman', t('射手', '射手', 'Marksman')], ['Support', t('輔助', '辅助', 'Support')],
        ['Tank', t('坦克', '坦克', 'Tank')],
    ];
    const haste = t('技能急速', '技能急速', 'Ability haste');
    const bonusR = t('額外大絕急速', '额外大招急速', 'Bonus ultimate haste');
    const rank = t('技能等級', '技能等级', 'Spell rank');
    const base = t('基礎', '基础', 'Base');
    const actual = t('實際', '实际', 'Actual');
    const remaining = t('剩餘', '剩余', 'Left');
    const ready = t('已達標', '已达标', 'Ready');
    const threshold = t('急速門檻', '急速门槛', 'Haste needed');
    const extra = t('額外急速', '额外急速', 'Extra haste');
    const copyLabel = t('複製試算連結', '复制试算链接', 'Copy setup link');
    const input = (id, label, value = 0, max = 9999) =>
        `<input id="am-${id}" type="number" min="0" max="${max}" step="any" inputmode="decimal" aria-label="${esc(label)}" value="${value}">`;
    const textPair = ([i, j]) => `${keys[i]} ↔ ${keys[j]}`;

    host.innerHTML = `
        <div class="am-heading">
            <img src="/assets/icons/eureka_large.png" width="40" height="40" alt="">
            <h1>${t('大法師模擬器', '大法师模拟器', 'Archmage calculator')}</h1>
            <button id="am-reset">${t('重設', '重置', 'Reset')}</button>
        </div>
        <div class="am-workspace">
            <div class="am-config">
                <button id="am-choose" aria-haspopup="dialog" aria-controls="am-menu"></button>
                <dialog id="am-menu" aria-labelledby="am-picker-title">
                    <div class="am-picker-head">
                        <h2 id="am-picker-title">${t('選擇英雄', '选择英雄', 'Champions')}</h2>
                        <span id="am-count" role="status"></span>
                        <button id="am-close" aria-label="${t('關閉', '关闭', 'Close')}">×</button>
                    </div>
                    <input class="header-search-input" type="search" id="am-query" autocomplete="off"
                        spellcheck="false" aria-controls="am-list" aria-label="${searchLabel}"
                        placeholder="${t('搜尋英雄名稱、英文或別名', '搜索英雄名称、英文或别名', 'Search by name or alias')}">
                    <div class="am-roles" role="group" aria-label="${t('依職業篩選', '按职业筛选', 'Filter by role')}">
                        ${roles.map(([role, label]) => `<button data-role="${role}" aria-label="${label}" title="${label}">
                            <span class="role-seg-icon role-seg-${role.toLowerCase() || 'all'}" aria-hidden="true"></span>
                            <span>${label}</span></button>`).join('')}
                    </div>
                    <div id="am-list" role="group" aria-label="${champion}"></div>
                </dialog>
                <div class="am-haste">
                    <label for="am-haste">${haste}</label>${input('haste', haste, 220)}
                    <input id="am-slider" type="range" min="0" max="500" step="1" aria-label="${haste}" value="220">
                    <label for="am-ult">${bonusR}</label>${input('ult', bonusR)}
                </div>
            </div>
            <section class="am-skills">
                <div class="am-skill-head"><h2>${rank}</h2><span>${base} → ${actual}</span></div>
                <div id="am-spells"></div>
                <details class="am-advanced">
                    <summary>${t('單招急速與施法間隔', '单技能急速与施法间隔', 'Spell haste & cast timing')}</summary>
                    <div class="am-extras">
                        ${[...'QWE'].map(k => `<label>${k} ${extra}${input(k, k + ' ' + extra)}</label>`).join('')}
                    </div>
                    <label class="am-time">${t('同一招兩次施放間隔（秒）', '同一技能两次施放间隔（秒）', 'Seconds between casts of the same spell')}${input('time', t('間隔秒數', '间隔秒数', 'Cycle time'), 0, 3600)}</label>
                    <p>${t('A → B → A 算一輪。填 0 可查看完全靠返還的門檻。', 'A → B → A 算一轮。填 0 可查看完全靠返还的门槛。', 'One cycle is A → B → A. Set to 0 to count refunds alone.')}</p>
                </details>
            </section>
            <section class="am-result" aria-label="${t('試算結果', '试算结果', 'Result')}">
                <div id="am-answer" role="status"></div>
                <div id="am-breakdown"></div>
                <div class="am-advice"><span id="am-optimum"></span><button id="am-apply">${t('套用加點', '应用加点', 'Apply ranks')}</button></div>
                <button id="am-share" aria-live="polite">${copyLabel}</button>
                <input id="am-link" type="text" aria-label="${copyLabel}" readonly hidden>
            </section>
            <section class="am-comparison">
                <div class="am-table-head"><h2>${t('技能配對', '技能配对', 'Spell pairs')}</h2><span>${threshold}</span><span>${t('還差', '还差', 'Missing')}</span></div>
                <div id="am-pairs">${pairs.map((pair, i) => `<button data-pair="${i}"><strong>${textPair(pair)}</strong><span></span><b></b></button>`).join('')}</div>
            </section>
        </div>
        <div class="am-notes">
            <p>${t('施放技能時，隨機另一招會減少冷卻時間，減少量為剛施放技能基礎冷卻的 30%。', '施放技能时，随机另一个技能会减少冷却时间，减少量为刚施放技能基础冷却的 30%。', 'Each cast reduces the cooldown of a random other spell by 30% of the cast spell’s base cooldown.')}</p>
            <p>${t('只計冷卻，不計魔力、施放鎖定與未標示的特殊效果。', '只计算冷却，不计法力、施放锁定与未标注的特殊效果。', 'Cooldowns only. Mana, cast lockouts and unlisted special effects are excluded.')}</p>
            <small>${t('隨機單中大混戰', '海克斯大乱斗', 'ARAM Mayhem')} · ${esc(version.replace(/^16\.(\d+)\.\d+$/, '26.$1'))} · Riot Data Dragon / CommunityDragon</small>
        </div>`;

    let spells, ranks, selected, rewind, currentId;
    const fields = ['haste', 'Q', 'W', 'E', 'ult', 'time'].map(id => $('#am-' + id));
    const pairButtons = Array.from(host.querySelectorAll('[data-pair]'));
    const read = field => Math.min(Number(field.max), Math.max(0, field.valueAsNumber || 0));
    // Only the champion goes to the server. Ranks, spell pair and all six inputs stay in the fragment.
    const share = $('#am-share'), link = $('#am-link');
    const setupHash = () => '#setup=' + [selected, ...ranks, ...fields.map(read)].join(',');
    share.addEventListener('click', async () => {
        const url = new URL(location.pathname, location.origin);
        const langParam = new URLSearchParams(location.search).get('lang');
        if (langParam && EXTRA_LANGS.has(langParam)) url.searchParams.set('lang', langParam);
        url.searchParams.set('champ', currentId);
        url.hash = setupHash();
        history.replaceState(null, '', url);
        try {
            await navigator.clipboard.writeText(url.href);
            if (location.href === url.href) share.textContent = t('已複製連結', '已复制链接', 'Link copied');
        } catch {
            if (location.href !== url.href) return;
            link.value = url.href;
            link.hidden = false;
            link.focus();
            link.select();
        }
    });
    const current = () => {
        const [general, q, w, e, r, time] = fields.map(read);
        const extras = [q, w, e, r];
        const calc = ([i, j], optimize = false) => {
            const a = spells[i].cd, b = spells[j].cd;
            // Zilean W requires Q or E to be cooling down. W + R alone cannot loop.
            if (rewind && i === 1 && j === 3) return null;
            const args = [general, extras[i], extras[j], time, j === 1 ? rewind : 0, i === 1 ? rewind : 0];
            return optimize ? bestRanks(a, b, ...args) : solvePair(a[ranks[i]-1], b[ranks[j]-1], ...args);
        };
        return { results: pairs.map(pair => calc(pair)), best: calc(pairs[selected], true), general, extras, time };
    };
    function render() {
        share.textContent = copyLabel;
        link.hidden = true;
        if (location.hash.startsWith('#setup=') && location.hash !== setupHash()) {
            history.replaceState(null, '', location.pathname + location.search);
        }
        const { results, best, general, extras, time } = current();
        const answer = results[selected];
        const pair = pairs[selected];
        const [i, j] = pair;
        const label = textPair(pair);
        const slider = $('#am-slider');
        slider.max = Math.max(500, Math.ceil(general / 100) * 100);
        slider.value = general;
        spells.forEach((spell, k) => {
            const cd = spell.cd[ranks[k] - 1];
            $('#am-skill-' + k + ' output').innerHTML = cd
                ? `<span>${number(cd)} → </span>${secs(cd * 100 / (100 + general + extras[k]))}`
                : '—';
        });
        pairButtons.forEach((button, k) => {
            const result = results[k];
            button.disabled = !result;
            button.setAttribute('aria-pressed', k === selected && !!result);
            button.querySelector('span').textContent = result ? result.required : '—';
            button.querySelector('b').textContent = !result ? '—' : result.ready ? ready : '+' + result.missing;
            button.classList.toggle('am-ready', !!result?.ready);
        });

        const title = $('#am-answer');
        const breakdown = $('#am-breakdown');
        $('.am-advice').hidden = !best;
        if (!answer) {
            title.textContent = t('沒有可試算的配對', '没有可模拟的组合', 'No supported pairs');
            breakdown.textContent = '';
            return;
        }
        const status = answer.ready ? t('達到互刷門檻', '达到互刷门槛', 'Loop threshold met') :
            tf(`還差 {n} 技能急速`, `还差 {n} 技能急速`, `{n} more haste needed`, { n: answer.missing });
        title.innerHTML = `<h2>${label}</h2><strong class="${answer.ready ? 'am-ready' : ''}">${esc(status)}</strong>
            <span>${esc(threshold)} <b>${answer.required}</b></span>`;
        const hints = [t('假設每次隨機返還都給搭配的另一招。', '假设每次随机返还都给配对的另一个技能。', 'Assumes each random refund goes to the paired spell.')];
        if (pair.some(k => spells[k].kind === 'charge')) hints.push(t('充能技按每層回充時間計算。', '充能技能按每层回充时间计算。', 'Charge spells use the recharge time per charge.'));
        if (rewind && pair.includes(1)) hints.push(t('已計入極靈 W 額外減少的 10 秒冷卻。', '已计入基兰 W 额外减少的 10 秒冷却。', 'Includes 10s of additional cooldown reduction from Rewind.'));
        else if (pair.some(k => spells[k].kind === 'special')) hints.push(t('含特殊技能，只試算基礎冷卻。', '含特殊技能，只计算基础冷却。', 'Special spell mechanics excluded.'));
        if (time) hints.push(tf(`每輪另扣 {n} 秒。`, `每轮另扣 {n} 秒。`, `Includes {n}s per cycle.`, { n: time }));
        const row = (k, other, side) => {
            const covered = Math.min(100, 100 * (side.refund + time) / side.cd);
            return `<div class="am-cycle">
                <strong>${keys[k]}${ranks[k]}</strong>
                <div><b>${secs(side.cd)}</b><div class="am-meter"><i style="width:${covered}%"></i></div></div>
                <span>${keys[other]} −${secs(side.refund)}</span>
                <b class="${side.remaining ? '' : 'am-ready'}">${secs(side.remaining)}</b>
            </div>`;
        };
        breakdown.innerHTML = `<div class="am-cycle am-cycle-head">
                <span></span><span>${t('實際冷卻', '实际冷却', 'Actual CD')}</span>
                <span>${t('對方返還', '对方返还', 'Refund')}</span><span>${remaining}</span>
            </div>
            ${row(i, j, answer.a)}${row(j, i, answer.b)}
            ${hints.length ? `<p>${hints.join(' ')}</p>` : ''}`;
        $('#am-optimum').innerHTML = `${t('最低門檻', '最低门槛', 'Lowest threshold')}　<b>${keys[i]}${best.rankA} + ${keys[j]}${best.rankB}</b> · ${best.required}`;
        $('#am-apply').hidden = ranks[i] === best.rankA && ranks[j] === best.rankB;
    }

    function showRanks() {
        for (const [i, spell] of spells.entries()) {
            const row = $('#am-skill-' + i);
            for (const button of row.querySelectorAll('button')) {
                button.setAttribute('aria-pressed', Number(button.dataset.rank) === ranks[i]);
            }
        }
        render();
    }
    function choose(id, setup = '') {
        const champ = champions[id];
        currentId = id;
        spells = champ.spells;
        // 16.24 ZileanW.CooldownReduction, applied only to his other basic spells.
        rewind = id === '26' ? 10 : 0;
        ranks = spells.map(s => s.cd.length);
        const ashe = id === '22';
        if (ashe) ranks[2] = 4;
        selected = 5;
        if (!ashe) {
            // Start with the lowest available threshold at max rank.
            const { results } = current();
            const costs = results.map(r => r?.required ?? Infinity);
            selected = costs.indexOf(Math.min(...costs));
        }
        if (setup.startsWith('#setup=') && setup.length <= 200) {
            const values = setup.slice(7).split(',').map(v => v === '' ? NaN : Number(v));
            const pair = values[0], levels = values.slice(1, 5), inputs = values.slice(5);
            if (Number.isInteger(pair) && pairs[pair] && current().results[pair]
                && levels.every((n, i) => Number.isInteger(n) && (spells[i].cd.length
                    ? n >= 1 && n <= spells[i].cd.length : n === 0))
                && inputs.length === fields.length && inputs.every((n, i) =>
                    Number.isFinite(n) && n >= 0 && n <= Number(fields[i].max))) {
                selected = pair;
                ranks = levels;
                fields.forEach((field, i) => { field.value = inputs[i]; });
                $('.am-advanced').open = inputs.slice(1, 4).some(Boolean) || inputs[5] > 0;
            }
        }
        const name = displayName(id);
        $('#am-choose').innerHTML = `<img src="${esc(champ.icon)}" alt=""><span>${esc(name)}</span>
            <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="8" cy="8" r="5.8"/><path d="m12 12 5.5 5.5"/></svg>`;
        $('#am-choose').setAttribute('aria-label', champion + ' · ' + name);
        const kinds = {
            special: t('特殊', '特殊', 'Special'),
            charge: t('充能', '充能', 'Charge'),
            unsupported: t('無法試算', '无法模拟', 'Unavailable'),
        };
        $('#am-spells').innerHTML = spells.map((spell, i) => {
            const src = `https://ddragon.leagueoflegends.com/cdn/${version}/img/spell/${encodeURIComponent(spell.icon)}`;
            const buttons = spell.cd.map((cd, j) => `<button data-slot="${i}" data-rank="${j+1}"
                aria-label="${keys[i]} · ${rank} ${j+1} · ${number(cd)}s" title="${number(cd)}s">${j+1}</button>`).join('');
            return `<div class="am-skill" id="am-skill-${i}">
                <img src="${esc(src)}" alt=""><b>${keys[i]}</b>
                <div class="am-ranks">${buttons || kinds.unsupported}</div>
                <div class="am-cd"><output></output>${buttons && kinds[spell.kind] ? `<small>${kinds[spell.kind]}</small>` : ''}</div>
            </div>`;
        }).join('');
        showRanks();
    }
    $('#am-spells').addEventListener('click', event => {
        const button = event.target.closest('button[data-slot]');
        if (!button) return;
        ranks[button.dataset.slot] = Number(button.dataset.rank);
        showRanks();
    });
    $('#am-pairs').addEventListener('click', event => {
        const button = event.target.closest('button[data-pair]');
        if (!button || button.disabled) return;
        selected = Number(button.dataset.pair);
        render();
        if ($('#am-answer').getBoundingClientRect().top < 100) {
            $('#am-answer').scrollIntoView({ block: 'center' });
        }
    });
    $('#am-apply').addEventListener('click', () => {
        const { best } = current();
        const [i, j] = pairs[selected];
        ranks[i] = best.rankA;
        ranks[j] = best.rankB;
        showRanks();
        pairButtons[selected].focus({ preventScroll: true });
    });
    fields.forEach(field => {
        field.addEventListener('input', () => {
            if (field.value !== '' && !field.validity.valid) field.value = read(field);
            render();
        });
        field.addEventListener('blur', () => { field.value = read(field); });
    });
    $('#am-slider').addEventListener('input', event => {
        fields[0].value = event.target.value;
        render();
    });

    const menu = $('#am-menu');
    const query = $('#am-query');
    const options = $('#am-list');
    const filters = Array.from(menu.querySelectorAll('[data-role]'));
    let role = '';
    function search() {
        const key = normalize(query.value);
        const matches = list.filter(c => (!role || c.tags.includes(role)) && c.index.includes(key));
        if (key) matches.sort((a, b) => Number(b.index.startsWith(key)) - Number(a.index.startsWith(key)));
        $('#am-count').textContent = matches.length + ' / ' + list.length;
        options.innerHTML = matches.map((c, i) => `<button data-champ="${c.id}" title="${esc(c.name)}"
            aria-current="${c.id === currentId}" tabindex="${i ? -1 : 0}">
            <img loading="lazy" src="${esc(c.icon)}" alt=""><span>${esc(c.name)}</span></button>`).join('') ||
            `<p>${t('找不到英雄，請換個關鍵字或職業。', '找不到英雄，请换个关键词或职业。', 'No champions found. Try another name or role.')}</p>`;
        options.scrollTop = 0;
    }
    function setRole(next) {
        role = next;
        filters.forEach(button => button.setAttribute('aria-pressed', button.dataset.role === role));
        search();
    }
    function openPicker() {
        query.value = '';
        setRole('');
        // Avoid covering the roster with a virtual keyboard on touch screens.
        query.autofocus = !matchMedia('(pointer: coarse)').matches;
        menu.showModal();
    }
    $('#am-choose').addEventListener('click', openPicker);
    document.querySelector('.header-search-toggle[aria-controls="am-menu"]')?.addEventListener('click', openPicker);
    $('#am-close').addEventListener('click', () => menu.close());
    menu.addEventListener('click', event => {
        if (event.target !== menu) return;
        const rect = menu.getBoundingClientRect();
        if (event.clientX < rect.left || event.clientX > rect.right ||
            event.clientY < rect.top || event.clientY > rect.bottom) menu.close();
    });
    filters.forEach(button => button.addEventListener('click', () => setRole(button.dataset.role)));
    query.addEventListener('input', search);
    query.addEventListener('keydown', event => {
        if (event.isComposing) return;
        if (event.key === 'Enter') options.querySelector('button')?.click();
        else if (event.key === 'ArrowDown') options.querySelector('button')?.focus();
        else return;
        event.preventDefault();
    });
    options.addEventListener('keydown', event => {
        if (!event.key.startsWith('Arrow')) return;
        const buttons = Array.from(options.children);
        const index = buttons.indexOf(event.target);
        if (index < 0) return;
        const columns = getComputedStyle(options).gridTemplateColumns.split(' ').length;
        const delta = { ArrowUp: -columns, ArrowDown: columns, ArrowLeft: -1, ArrowRight: 1 };
        event.preventDefault();
        const next = index + delta[event.key];
        if (next < 0) query.focus();
        else if (buttons[next]) {
            options.querySelector('[tabindex="0"]').tabIndex = -1;
            buttons[next].tabIndex = 0;
            buttons[next].focus();
        }
    });
    options.addEventListener('click', event => {
        const row = event.target.closest('[data-champ]');
        if (!row) return;
        menu.close();
        const id = row.dataset.champ;
        if (id === currentId) return;
        choose(id);
        const url = new URL(location.href);
        url.searchParams.set('champ', id);
        url.hash = '';
        history.replaceState(null, '', url);
    });
    $('#am-reset').addEventListener('click', () => {
        fields.forEach(field => { field.value = field.defaultValue; });
        choose(fallback);
        const url = new URL(location.href);
        url.searchParams.delete('champ');
        url.hash = '';
        history.replaceState(null, '', url);
    });
    if (Object.hasOwn(champions, initial)) choose(initial, location.hash);
    else choose(fallback);
    // Opening another shared build of the same champion changes only the fragment.
    window.addEventListener('hashchange', () => {
        const id = new URLSearchParams(location.search).get('champ');
        if (location.hash.startsWith('#setup=') && Object.hasOwn(champions, id)) {
            choose(id, location.hash);
        }
    });
}
