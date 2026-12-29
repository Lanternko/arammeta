// The first visit needs the ranking, search and filters, not every tool.
// The renderer includes the @ranking sections of site.js at build time.
(() => {
    const config = window.__ARAM_RANKING__;
    const __BUILD = window.__ARAM_BUILD__;
    const IS_EMBED = false;
    const root = document.documentElement;
    const locale = null; // Extra locales hand off to the full app.
    const currentLang = root.lang === 'en' ? 'en' : root.lang === 'zh-Hans' ? 'zh-CN' : 'zh';
    const NAMES_ZH_CN = config.names;
    const DATA = { champs: {}, patchChanges: config.patchChanges };
    const filterState = { role: '', q: '', scope: 'champions' };
    const events = new AbortController();
    const rankingSignal = events.signal;
    const home = document.getElementById('view-home');
    const initialView = home.dataset.view;
    const cards = new Map();
    for (const card of home.querySelectorAll('.tier-grid > a.champ')) {
        const d = card.dataset;
        cards.set(d.cid, card);
        DATA.champs[d.cid] = {
            name: d.nameZh, name_en: d.nameEn, tags: d.tags.split(' '), g: Number(d.games),
            roleMeta: config.roles[d.cid], skillScaling: config.skill[d.cid],
        };
    }
    const COPY = {zh: {
            searchPlaceholderDesktop: '搜尋英雄',
            searchPlaceholderMobile: '搜尋英雄',
            searchPlaceholderAllDesktop: '搜尋英雄、裝備、增幅',
            searchPlaceholderAllMobile: '搜尋英雄、裝備、增幅',
            draftSearchPlaceholderMobile: '搜尋英雄',
            draftSearchAria: '搜尋英雄',
            searchAriaChampion: '搜尋英雄',
            searchAriaAll: '搜尋英雄、裝備、增幅',
            searchScopeLabel: '搜尋範圍',
            searchScopeChampions: '英雄',
            searchScopeAll: '全部',
            searchScopeToggle: '展開進階搜尋',
            searchScopeHint: '搜尋英雄中／英文名稱與別名',
            searchScopeChampionOption: '只搜英雄',
            searchScopeChampionHint: '中／英文名稱、別名',
            searchScopeAllOption: '全部',
            searchScopeAllHint: '英雄＋增幅＋裝備',
            themeToLightTitle: '切換淺色',
            themeToLightAria: '切換成淺色主題',
            themeToDarkTitle: '切換深色',
            themeToDarkAria: '切換成深色主題',
            secondaryRoleBadgeTitle: (style, pick, lift) => `${style} 選取率 ${pick}，勝率${lift}`,
            secondaryRoleBadgePick: pick => `選取率 ${pick}`,
            secondaryRoleBadgeLift: lift => `勝率${lift}`,
}, en: {
            searchPlaceholderDesktop: 'Search champions',
            searchPlaceholderMobile: 'Search champions',
            searchPlaceholderAllDesktop: 'Search champions, items, augments',
            searchPlaceholderAllMobile: 'Search champions, items, augments',
            draftSearchPlaceholderMobile: 'Search champions',
            draftSearchAria: 'Search champions',
            searchAriaChampion: 'Search champions',
            searchAriaAll: 'Search champions, items, augments',
            searchScopeLabel: 'Search scope',
            searchScopeChampions: 'Champions',
            searchScopeAll: 'All data',
            searchScopeToggle: 'Open advanced search',
            searchScopeHint: 'Searches champion names (Chinese / English) and aliases',
            searchScopeChampionOption: 'Champions only',
            searchScopeChampionHint: 'Chinese / English names and aliases',
            searchScopeAllOption: 'ALL',
            searchScopeAllHint: 'champions + augments + items',
            themeToLightTitle: 'Switch to light',
            themeToLightAria: 'Switch to light theme',
            themeToDarkTitle: 'Switch to dark',
            themeToDarkAria: 'Switch to dark theme',
            secondaryRoleBadgeTitle: (style, pick, lift) => `${style} pick ${pick}, WR ${lift}`,
            secondaryRoleBadgePick: pick => `pick ${pick}`,
            secondaryRoleBadgeLift: lift => `WR ${lift}`,
}};
    const pct = x => (x * 100).toFixed(1) + '%';
    const signed = x => (x >= 0 ? '+' : '') + (x * 100).toFixed(1) + '%';
    const escHtml = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

    const ROLE_LABELS = {"zh": {"Assassin": "刺客", "Fighter": "戰士", "Mage": "法師", "Marksman": "射手", "Support": "輔助", "Tank": "坦克"}, "en": {"Assassin": "Assassin", "Fighter": "Fighter", "Mage": "Mage", "Marksman": "Marksman", "Support": "Support", "Tank": "Tank"}};

    const ROLE_BADGE_ICONS = {
        Assassin: `
            <svg viewBox="0 0 16 16" aria-hidden="true">
                <path fill="currentColor" d="M8 1.7c1.1 1.72 3.46 4.16 3.46 6.62A3.46 3.46 0 1 1 4.54 8.32C4.54 5.86 6.9 3.42 8 1.7Z"/>
            </svg>
        `,
        Fighter: `
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                <rect x="10.3" y="4" width="3.4" height="16" rx="1.2" transform="rotate(-45 12 12)" fill="currentColor"/>
                <rect x="10.3" y="4" width="3.4" height="16" rx="1.2" transform="rotate(45 12 12)" fill="currentColor"/>
            </svg>
        `,
        Mage: `
            <svg viewBox="0 0 16 16" aria-hidden="true">
                <path fill="currentColor" d="M8 1.7 9.28 6.72 14.3 8l-5.02 1.28L8 14.3 6.72 9.28 1.7 8l5.02-1.28L8 1.7Z"/>
            </svg>
        `,
        Marksman: `
            <svg viewBox="0 0 16 16" aria-hidden="true">
                <path fill="currentColor" d="m4.05 11.95 1.1-3.1 2 2 4.52-4.52.95.95-4.52 4.52 1.99 1.99-3.09 1.11-3.22 1.1 1.12-3.05Z"/>
            </svg>
        `,
        Support: `
            <svg viewBox="0 0 16 16" aria-hidden="true">
                <path fill="currentColor" d="M6.75 2.75h2.5v4h4v2.5h-4v4h-2.5v-4h-4v-2.5h4v-4Z"/>
            </svg>
        `,
        Tank: `
            <svg viewBox="0 0 16 16" aria-hidden="true">
                <path fill="currentColor" d="M8 1.65 12.55 3v3.46c0 2.86-1.7 5.44-4.31 6.53L8 13.08l-.24-.09C5.15 11.9 3.45 9.32 3.45 6.46V3L8 1.65Zm0 1.52L4.95 4.08v2.38c0 2.16 1.23 4.11 3.05 5.06 1.82-.95 3.05-2.9 3.05-5.06V4.08L8 3.17Z"/>
            </svg>
        `,
    };

    const LANG_KEY = 'aram-mayhem-site-lang';
    const LANG_BANNER_DISMISSED_KEY = 'aram-mayhem-lang-banner-dismissed';
    const THEME_KEY = 'aram-mayhem-site-theme';

    const USAGE_EVENTS = new Set(['search_scope_open', 'search_scope_change', 'search_use', 'champion_search_select']);
    function trackEvent(name, params = {}) {
        if (typeof gtag === 'function') {
            gtag('event', name, params);
        }
        if (!USAGE_EVENTS.has(name)) return;
        try {
            const base = String(META_PICK_API_BASE || '').trim().replace(/\/$/, '');
            if (!base || !navigator.sendBeacon) return;
            const body = JSON.stringify({
                name,
                params,
                locale: document.documentElement.lang || '',
                viewport: window.matchMedia('(max-width: 767px)').matches ? 'mobile' : 'desktop',
            });
            navigator.sendBeacon(`${base}/api/events`, new Blob([body], { type: 'text/plain' }));
        } catch {}
    }

    const LANG_OPTIONS = [
        { id: 'zh', label: '繁體中文', short: '繁中', htmlLang: 'zh-Hant', prefix: '' },
        { id: 'zh-CN', label: '简体中文', short: '简中', htmlLang: 'zh-Hans', prefix: '/zh-cn' },
        { id: 'en', label: 'English', short: 'EN', htmlLang: 'en', prefix: '/en' },
    ];
    function normalizeLang(lang) {
        if (lang === 'en') return 'en';
        if (lang === 'zh-CN' || lang === 'zh_CN' || lang === 'zh-Hans' || lang === 'cn') return 'zh-CN';
        return 'zh';
    }

    let _trZhCN = null;

    // Product term (aramkit / CN client): 增幅(裝置) → 海克斯.
    // Protect rune names like 冰川增幅 (Glacial Augment) from the bare replace.
    function cnUiTerms(s) {
        if (s == null || s === '') return s;
        let t = String(s);
        const locks = [];
        t = t.replace(/冰川增幅/g, () => {
            const i = locks.length;
            locks.push('冰川增幅');
            return `\uE000${i}\uE001`;
        });
        t = t.replace(/增幅裝置/g, '海克斯').replace(/增幅装置/g, '海克斯');
        t = t.replace(/增幅/g, '海克斯');
        t = t.replace(/\uE000(\d+)\uE001/g, (_, i) => locks[+i] || '');
        return t;
    }
    function t2s(s) {
        if (s == null || s === '') return s;
        const map = (NAMES_ZH_CN && NAMES_ZH_CN.t2s) || null;
        let out = String(s);
        if (map) {
            let built = '';
            for (const ch of out) built += map[ch] || ch;
            out = built;
        }
        // Always apply product-term remap for zh-CN callers (safe no-op on EN).
        return cnUiTerms(out);
    }
    function localizeZhCN(value) {
        if (value == null) return value;
        if (typeof value === 'string') return t2s(value);
        if (typeof value === 'number' || typeof value === 'boolean') return value;
        if (typeof value === 'function') {
            return function localizedFn(...args) {
                return localizeZhCN(value.apply(this, args));
            };
        }
        if (Array.isArray(value)) return value.map(localizeZhCN);
        if (typeof value === 'object') {
            const out = {};
            for (const k of Object.keys(value)) out[k] = localizeZhCN(value[k]);
            return out;
        }
        return value;
    }
    // Chinese UI string: keep traditional, or convert when in simplified mode.
    function zhUi(s) {
        return currentLang === 'zh-CN' ? t2s(s) : s;
    }
    // Pick EN vs ZH (auto-converts ZH → simplified when needed).
    function phrase(source, ...values) {
        if (typeof source === 'string') {
            if (!locale) return source;
            if (Object.hasOwn(locale.phrases, source)) return locale.phrases[source];
            const dynamic = /^(Patch|Updated) (.+)$/.exec(source);
            if (dynamic) {
                const pattern = locale.phrases[dynamic[1] + ' {0}'];
                if (pattern) return pattern.replace('{0}', () => dynamic[2]);
            }
            return source;
        }
        if (!Array.isArray(source)) return source;
        const key = source.reduce((line, part, i) => line + '{' + (i - 1) + '}' + part);
        return (locale?.phrases[key] ?? key).replace(/\{(\d+)\}/g, (_, i) => values[i]);
    }
    function pickLang(zh, en) {
        return currentLang === 'en' ? phrase(en) : zhUi(zh);
    }
    function langMeta(lang) {
        const id = normalizeLang(lang || currentLang);
        return LANG_OPTIONS.find(o => o.id === id) || LANG_OPTIONS[0];
    }
    function tr() {
        if (locale) return locale.copy;
        if (currentLang === 'en') return COPY.en;
        if (currentLang === 'zh-CN') {
            if (!_trZhCN) _trZhCN = localizeZhCN(COPY.zh);
            return _trZhCN;
        }
        return COPY.zh;
    }

    function roleLabel(role) {
        const labels = ROLE_LABELS.zh || {};
        const enLabels = ROLE_LABELS.en || {};
        if (currentLang === 'en') return phrase(enLabels[role] || role);
        return zhUi(labels[role] || role);
    }

    function styleLabel(info) {
        if (!info) return '';
        return currentLang === 'en'
            ? phrase(info.styleNameEn || info.styleName || '')
            : (info.styleNameZh || info.styleName || info.styleNameEn || '');
    }

    function secondaryRoleBadgeSummary(info, role) {
        const copy = tr();
        const style = styleLabel(info) || roleLabel(role);
        const pick = pct(info.pick || 0);
        const liftValue = Number(info.lift || 0);
        const lift = signed(liftValue);
        return {
            style,
            pick,
            lift,
            title: copy.secondaryRoleBadgeTitle(style, pick, lift),
            pickLabel: copy.secondaryRoleBadgePick(pick),
            liftLabel: copy.secondaryRoleBadgeLift(lift),
            toneClass: liftValue > 0.0005 ? 'is-good' : (liftValue < -0.0005 ? 'is-bad' : 'is-even'),
        };
    }

    function secondaryRoleBadgeTooltipHtml(summary) {
        return `
            <span class="alt-role-tooltip" role="tooltip">
                <span class="alt-role-tooltip-style">${escHtml(summary.style)}</span>
                <span class="alt-role-tooltip-pick">${escHtml(summary.pickLabel)}</span>
                <span class="alt-role-tooltip-lift ${summary.toneClass}">${escHtml(summary.liftLabel)}</span>
            </span>
        `;
    }

    function secondaryRoleBadgeIconHtml(role) {
        return ROLE_BADGE_ICONS[role] || '';
    }

    function refreshSecondaryRoleBadges() {
        const role = filterState.role;
        document.querySelectorAll('.champ').forEach(champ => {
            const badge = champ.querySelector('.alt-role-badge');
            if (!badge) return;
            const cid = champ.getAttribute('data-cid');
            const info = DATA.champs[cid] || {};
            const tags = info.tags || [];
            const secondaryRole = tags[1] || '';
            const primaryRole = tags[0] || secondaryRole || '';
            const show = Boolean(role) && secondaryRole === role;
            if (!show) {
                champ.classList.remove('secondary-role-match');
                badge.setAttribute('hidden', '');
                badge.setAttribute('aria-label', '');
                badge.innerHTML = '';
                return;
            }
            const roleInfo = ((info.roleMeta || {})[secondaryRole]) || null;
            const hasDataBadge = Boolean(
                roleInfo &&
                roleInfo.source === 'data' &&
                typeof roleInfo.pick === 'number'
            );
            champ.classList.toggle('secondary-role-match', show && hasDataBadge);
            if (!hasDataBadge) {
                badge.setAttribute('hidden', '');
                badge.setAttribute('aria-label', '');
                badge.innerHTML = '';
                return;
            }
            const summary = secondaryRoleBadgeSummary(roleInfo, secondaryRole);
            badge.removeAttribute('hidden');
            badge.setAttribute('data-alt-role', primaryRole);
            badge.setAttribute('aria-label', summary.title);
            badge.innerHTML = secondaryRoleBadgeIconHtml(primaryRole) + secondaryRoleBadgeTooltipHtml(summary);
        });
    }

    function positionSecondaryRoleTooltip(badge) {
        if (!badge || badge.hasAttribute('hidden')) return;
        const tooltip = badge.querySelector('.alt-role-tooltip');
        if (!tooltip) return;
        badge.classList.remove('tip-right', 'tip-below');
        const viewportPad = 12;
        let rect = tooltip.getBoundingClientRect();
        if (rect.left < viewportPad) {
            badge.classList.add('tip-right');
            rect = tooltip.getBoundingClientRect();
        }
        if (rect.right > window.innerWidth - viewportPad) {
            badge.classList.remove('tip-right');
        }
        const champ = badge.closest('.champ');
        const champRect = champ ? champ.getBoundingClientRect() : null;
        if (champRect && champRect.top < 96) {
            badge.classList.add('tip-below');
        }
    }

    const SEARCH_HINT_INTERVAL_MS = 10000;
    let searchHintPool = [];
    let searchHintIdx = -1;
    let activeSearchHintCid = null;
    let searchHintTimer = null;

    function prefersReducedMotion() {
        return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    function shuffleCopy(items) {
        const out = items.slice();
        for (let i = out.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [out[i], out[j]] = [out[j], out[i]];
        }
        return out;
    }

    function buildSearchHintPool() {
        const champs = DATA && DATA.champs ? DATA.champs : {};
        const entries = Object.entries(champs).filter(([, info]) => info && (info.name || info.name_en || info.alias));
        if (!entries.length) return [];
        const picked = new Set();
        const takeUnique = (cids, limit) => {
            const out = [];
            for (const cid of shuffleCopy(cids)) {
                const key = String(cid);
                if (!champs[key] || picked.has(key)) continue;
                picked.add(key);
                out.push(key);
                if (out.length >= limit) break;
            }
            return out;
        };
        // Cold-start rotation pool: popular picks + high-skill/complex + recent patch movers.
        const popularCids = entries
            .slice()
            .sort((a, b) => (Number(b[1].g) || 0) - (Number(a[1].g) || 0))
            .slice(0, 24)
            .map(([cid]) => cid);
        const complexCids = entries
            .filter(([, info]) => info.skillScaling && (Number(info.skillScaling.g) || 0) >= 1000 && Number(info.skillScaling.pp) > 0)
            .sort((a, b) => (Number(b[1].skillScaling.pp) || 0) - (Number(a[1].skillScaling.pp) || 0))
            .slice(0, 24)
            .map(([cid]) => cid);
        const changes = DATA && DATA.patchChanges ? DATA.patchChanges : {};
        const moverCids = []
            .concat(Array.isArray(changes.heroRisers) ? changes.heroRisers : [])
            .concat(Array.isArray(changes.heroFallers) ? changes.heroFallers : [])
            .map(row => (row && row.id != null ? String(row.id) : ''))
            .filter(Boolean);
        return shuffleCopy([
            ...takeUnique(popularCids, 8),
            ...takeUnique(complexCids, 5),
            ...takeUnique(moverCids, 5),
        ]);
    }

    function formatSearchHintPlaceholder(cid) {
        if (!cid || !DATA || !DATA.champs || !DATA.champs[cid]) return '';
        const name = champName(DATA.champs[cid], cid);
        if (!name) return '';
        if (currentLang === 'en') return phrase`Search · ${name}`;
        if (currentLang === 'zh-CN') return `搜索 · ${name}`;
        return `搜尋 · ${name}`;
    }

    function trackChampionSearchSelect(cid, source) {
        const key = cid != null ? String(cid) : '';
        if (!/^[1-9]\d{0,3}$/.test(key)) return;
        const hintMatch = (activeSearchHintCid && key === activeSearchHintCid) ? '1' : '0';
        trackEvent('champion_search_select', { cid: key, source, hint_match: hintMatch });
    }

    function isMobileViewport() {
        return window.matchMedia('(max-width: 700px)').matches;
    }

    function searchPlaceholderFor(copy, scope = filterState.scope) {
        const all = scope === 'all';
        if (!all && activeSearchHintCid && !prefersReducedMotion()) {
            const hint = formatSearchHintPlaceholder(activeSearchHintCid);
            if (hint) return hint;
        }
        return isMobileViewport()
            ? (all ? copy.searchPlaceholderAllMobile : copy.searchPlaceholderMobile)
            : (all ? copy.searchPlaceholderAllDesktop : copy.searchPlaceholderDesktop);
    }

    function resetSearchHints() {
        const eligible = new Set();
        document.querySelectorAll('#view-home .tier-grid > .champ[data-cid]').forEach(card => {
            if (!filterState.role || (card.dataset.tags || '').split(' ').includes(filterState.role)) {
                eligible.add(card.dataset.cid);
            }
        });
        searchHintPool = buildSearchHintPool().filter(cid => eligible.has(cid));
        if (!searchHintPool.length) searchHintPool = shuffleCopy([...eligible]);
        searchHintIdx = 0;
        activeSearchHintCid = searchHintPool[0] || '';
        updateSearchPlaceholder();
    }

    function displayedSearchHint(input) {
        if (filterState.scope === 'all' || prefersReducedMotion() || !activeSearchHintCid) return '';
        const hint = formatSearchHintPlaceholder(activeSearchHintCid);
        return hint && input.placeholder === hint ? champName(DATA.champs[activeSearchHintCid], activeSearchHintCid) : '';
    }

    function startSearchHintRotation() {
        const searchEl = document.getElementById('champ-search');
        if (!searchEl || prefersReducedMotion()) return;
        if (!searchHintPool.length) resetSearchHints();
        if (searchHintTimer) return;
        searchHintTimer = setInterval(() => {
            if (document.hidden || prefersReducedMotion()) return;
            if (filterState.scope === 'all') return;
            if (searchEl.closest('.search-rail')?.matches(':focus-within, :hover') || (searchEl.value || '').trim()) return;
            if (!searchHintPool.length) return;
            searchHintIdx = (searchHintIdx + 1) % searchHintPool.length;
            activeSearchHintCid = searchHintPool[searchHintIdx];
            updateSearchPlaceholder();
        }, SEARCH_HINT_INTERVAL_MS);
    }

    function updateSearchPlaceholder() {
        const copy = tr();
        const all = filterState.scope === 'all';
        const searchEl = document.getElementById('champ-search');
        if (searchEl) {
            searchEl.placeholder = searchPlaceholderFor(copy);
            searchEl.setAttribute('aria-label', all ? copy.searchAriaAll : copy.searchAriaChampion);
            searchEl.setAttribute('data-search-scope', filterState.scope);
            searchEl.setAttribute('aria-describedby', 'search-scope-hint');
        }
        const scopeHint = document.getElementById('search-scope-hint');
        const accept = document.getElementById('accept-search-hint');
        const name = searchEl && displayedSearchHint(searchEl);
        const action = currentLang === 'en' ? phrase('When empty, press Enter to search for ') :
            currentLang === 'zh-CN' ? '留空按 Enter 搜索' : '留空按 Enter 搜尋';
        if (accept) {
            accept.hidden = !name;
            accept.title = name ? action + name : '';
            accept.setAttribute('aria-label', accept.title);
        }
        if (scopeHint) scopeHint.textContent = copy.searchScopeHint + (name ? ' · ' + action + name : '');
        const scopeValue = document.getElementById('search-scope-value');
        if (scopeValue) scopeValue.textContent = all ? copy.searchScopeAll : copy.searchScopeChampions;
        const scopeSummary = document.getElementById('search-scope-summary');
        if (scopeSummary) {
            const selectedScope = all ? copy.searchScopeAll : copy.searchScopeChampions;
            scopeSummary.title = `${copy.searchScopeToggle}: ${selectedScope}`;
            scopeSummary.setAttribute('aria-label', `${copy.searchScopeLabel}: ${selectedScope}. ${copy.searchScopeToggle}`);
        }
        const scopeMenu = document.getElementById('search-scope-menu');
        if (scopeMenu) scopeMenu.setAttribute('aria-label', copy.searchScopeLabel);
        document.querySelectorAll('.search-scope-option').forEach(option => {
            const on = (option.getAttribute('data-search-scope') || 'champions') === filterState.scope;
            option.classList.toggle('is-active', on);
            option.setAttribute('aria-pressed', String(on));
            const label = option.querySelector('span')?.textContent?.trim() || '';
            const hint = option.querySelector('small')?.textContent?.trim() || '';
            option.setAttribute('aria-label', hint ? `${label}：${hint}` : label);
        });
        // Draft pool search is a separate input (hardcoded zh in HTML shell).
        const draftSearch = document.getElementById('draft-search');
        if (draftSearch) {
            draftSearch.placeholder = copy.draftSearchPlaceholderMobile;
            draftSearch.setAttribute('aria-label', copy.draftSearchAria);
        }
        const draftModes = document.querySelector('.draft-mode-tabs');
        if (draftModes) draftModes.setAttribute('aria-label', currentLang === 'en' ? phrase('Draft views') : zhUi('選角模式'));
    }

    function champName(info, cid) {
        if (!info) return '';
        if (currentLang === 'en') return locale?.game.champs[cid ?? info.id ?? info.champion_id] || info.name_en || info.alias || info.name || '';
        if (currentLang === 'zh-CN') {
            const id = cid != null ? String(cid)
                : (info.id != null ? String(info.id)
                : (info.champion_id != null ? String(info.champion_id) : ''));
            const cn = id && NAMES_ZH_CN && NAMES_ZH_CN.champs && NAMES_ZH_CN.champs[id];
            if (cn) return cn;
            return t2s(info.name_zh || info.name || info.alias || '');
        }
        return info.name_zh || info.name || info.alias || '';
    }

    function normalizeSearchText(value) {
        let text = String(value || '');
        try { text = text.normalize('NFKC'); } catch {}
        text = text.toLocaleLowerCase();
        try { text = text.normalize('NFD'); } catch {}
        return text
            .replace(/đ/g, 'd')
            .replace(/[\u0300-\u036f]/g, '').normalize('NFC')
            .replace(/[\u200b-\u200d\ufeff]/g, '');
    }

    function searchVariants(value) {
        const base = normalizeSearchText(value);
        if (!base) return [];
        const map = (NAMES_ZH_CN && NAMES_ZH_CN.t2s) || null;
        if (!map) return [base];
        let simplified = '';
        for (const ch of base) simplified += map[ch] || ch;
        return simplified === base ? [base] : [base, simplified];
    }

    function compactSearchText(value) {
        return normalizeSearchText(value).replace(/[^\p{L}\p{N}\p{M}]+/gu, '');
    }

    function searchTokens(value) {
        return normalizeSearchText(value)
            .replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ')
            .split(/\s+/)
            .filter(Boolean);
    }

    function isSearchSubsequence(query, candidate) {
        let at = 0;
        for (const ch of candidate) {
            if (ch === query[at]) at += 1;
            if (at === query.length) return true;
        }
        return false;
    }

    function searchEditDistanceWithin(a, b, limit) {
        if (Math.abs(a.length - b.length) > limit) return limit + 1;
        let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
        let prevPrev = null;
        for (let i = 1; i <= a.length; i += 1) {
            const next = [i];
            for (let j = 1; j <= b.length; j += 1) {
                const cost = a[i - 1] === b[j - 1] ? 0 : 1;
                let value = Math.min(
                    next[j - 1] + 1,
                    prev[j] + 1,
                    prev[j - 1] + cost,
                );
                // Adjacent mistyped letters count as one edit (ireila → irelia).
                if (prevPrev && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
                    value = Math.min(value, prevPrev[j - 2] + 1);
                }
                next.push(value);
            }
            prevPrev = prev;
            prev = next;
        }
        return prev[b.length];
    }

    function searchTokenMatches(query, candidate) {
        if (!query || !candidate) return false;
        if (candidate.includes(query)) return true;
        const isHan = /[\u3400-\u9fff]/.test(query);
        // Short queries stay exact.  A one-edit match for `she` would also
        // match unrelated 3-letter windows such as `ste`, making the hero
        // picker feel noisy before the user has finished typing a name.
        const fuzzyMinLength = isHan ? 4 : 5;
        if (query.length < fuzzyMinLength) return false;

        if (isSearchSubsequence(query, candidate)) return true;

        // Keep fuzzy matching to one edit.  Two edits make a query such as
        // `sheen` match unrelated terms like `scientist` or `shrink`; the
        // exact substring path above already handles the common case.
        const maxEdits = 1;
        // Only compare same-length windows.  Comparing a 3-letter query with
        // 2-letter windows makes `she` match any token containing `he`, which
        // is far too permissive for the default hero picker.
        if (candidate.length >= Math.max(3, query.length - maxEdits)) {
            for (let start = 0; start + query.length <= candidate.length; start += 1) {
                const window = candidate.slice(start, start + query.length);
                if (searchEditDistanceWithin(query, window, maxEdits) <= maxEdits) return true;
            }
        }
        if (candidate.length >= 3
                && Math.abs(candidate.length - query.length) <= maxEdits
                && searchEditDistanceWithin(query, candidate, maxEdits) <= maxEdits) {
            return true;
        }
        return false;
    }

    function searchMatchesText(haystack, query) {
        const qVariants = searchVariants(String(query || '').trim());
        if (!qVariants.length) return false;
        const textVariants = searchVariants(haystack);
        for (const q of qVariants) {
            for (const text of textVariants) {
                if (text.includes(q)) return true;
                const compactQ = compactSearchText(q);
                if (compactQ && compactSearchText(text).includes(compactQ)) return true;
                const qTokens = searchTokens(q);
                const textTokens = searchTokens(text);
                if (qTokens.length && textTokens.length
                        && qTokens.every(token => textTokens.some(candidate => searchTokenMatches(token, candidate)))) {
                    return true;
                }
            }
        }
        return false;
    }

    function searchHasExactToken(haystack, query) {
        const queries = searchVariants(String(query || '').trim()).map(compactSearchText).filter(Boolean);
        return searchVariants(haystack).some(text => searchTokens(text).some(token => queries.includes(token)));
    }

    const META_PICK_API_BASE = "https://api.arammeta.com";

    function syncHeaderHeight() {
        const header = document.querySelector('.site-header');
        if (header) {
            document.documentElement.style.setProperty('--header-h', header.offsetHeight + 'px');
        }
        const rail = document.querySelector('.view-home .search-rail');
        let railH = 0;
        if (rail) {
            const st = getComputedStyle(rail);
            if (st.display !== 'none' && st.visibility !== 'hidden') {
                railH = Math.ceil(rail.getBoundingClientRect().height);
            }
        }
        document.documentElement.style.setProperty('--search-rail-h', railH + 'px');
    }

    function syncThemeToggleLabels() {
        const btn = document.getElementById('theme-toggle');
        if (!btn) return;
        const copy = tr();
        const isLight = document.documentElement.getAttribute('data-theme') === 'light';
        btn.title = isLight ? copy.themeToDarkTitle : copy.themeToLightTitle;
        btn.setAttribute('aria-label', isLight ? copy.themeToDarkAria : copy.themeToLightAria);
    }
    function applyTheme(theme) {
        const t = theme === 'light' ? 'light' : 'dark';
        const root = document.documentElement;
        // Kill transitions for one tick so var()-driven backgrounds snap to the
        // new palette instead of sticking mid-transition (see .no-theme-transition).
        root.classList.add('no-theme-transition');
        root.setAttribute('data-theme', t);
        setTimeout(() => root.classList.remove('no-theme-transition'), 60);
        syncThemeToggleLabels();
        try { localStorage.setItem(THEME_KEY, t); } catch {}
    }

    function syncLangMenu() {
        const meta = locale
            ? { id: locale.id, label: document.querySelector(`.lang-menu-list [data-lang="${locale.id}"]`)?.textContent }
            : langMeta(currentLang);
        const toggle = document.getElementById('lang-toggle');
        const toggleLabel = document.getElementById('lang-toggle-label');
        if (toggle) {
            toggle.title = phrase('Language');
            toggle.setAttribute('aria-label', (locale ? toggle.title : 'Language / 語言') + ': ' + meta.label);
        }
        if (toggleLabel) toggleLabel.textContent = 'Language';
        document.querySelectorAll('.lang-menu-list [data-lang]').forEach(btn => {
            const on = btn.getAttribute('data-lang') === meta.id;
            btn.classList.toggle('is-active', on);
            if (on) btn.setAttribute('aria-current', 'true');
            else btn.removeAttribute('aria-current');
        });
        const menu = document.getElementById('lang-menu');
        if (menu) menu.open = false;
    }
    function dismissLangSuggestBanner(persist) {
        const banner = document.getElementById('lang-suggest-banner');
        if (banner) banner.remove();
        if (persist) {
            try { localStorage.setItem(LANG_BANNER_DISMISSED_KEY, '1'); } catch {}
        }
    }
    function detectSuggestedLang() {
        if (IS_EMBED || currentLang !== 'zh' || hadSavedLang) return null;
        try {
            if (localStorage.getItem(LANG_BANNER_DISMISSED_KEY)) return null;
        } catch {}
        const langs = (Array.isArray(navigator.languages) && navigator.languages.length
            ? navigator.languages
            : [navigator.language]).filter(Boolean);
        const primary = String(langs[0] || '').trim().toLowerCase();
        if (!primary) return null;
        if (
            primary.startsWith('zh-tw')
            || primary.startsWith('zh-hk')
            || primary.startsWith('zh-mo')
            || primary.startsWith('zh-hant')
        ) return null;
        if (
            primary.startsWith('zh-cn')
            || primary.startsWith('zh-sg')
            || primary.startsWith('zh-hans')
        ) return 'zh-CN';
        if (primary.startsWith('zh')) return null;
        const code = primary.split('-')[0];
        const match = code === 'pt' ? 'pt-BR' : code;
        if (Object.hasOwn(__BUILD.locales || {}, match)) return match;
        return 'en';
    }
    function maybeShowLangSuggestBanner() {
        const suggested = detectSuggestedLang();
        if (!suggested || document.getElementById('lang-suggest-banner') || !document.body) return;
        const isCn = suggested === 'zh-CN';
        const offer = {
            ja: ['日本語で表示しますか？', '日本語に切り替え', '閉じる'],
            'pt-BR': ['Ver em português?', 'Usar português', 'Fechar'],
            vi: ['Xem bằng tiếng Việt?', 'Dùng tiếng Việt', 'Đóng'],
            ko: ['한국어로 보시겠어요?', '한국어로 전환', '닫기'],
            es: ['¿Ver en español?', 'Usar español', 'Cerrar'],
            fr: ['Afficher en français ?', 'Passer au français', 'Fermer'],
        }[suggested];
        const banner = document.createElement('aside');
        banner.id = 'lang-suggest-banner';
        banner.className = 'lang-suggest-banner';
        banner.setAttribute('role', 'region');
        banner.setAttribute('aria-label', 'Language suggestion');
        banner.setAttribute('lang', isCn ? 'zh-Hans' : suggested);

        const text = document.createElement('span');
        text.className = 'lang-suggest-text';
        text.textContent = offer ? offer[0] : isCn ? '切换到简体中文版？' : 'View arammeta in English?';

        const actions = document.createElement('div');
        actions.className = 'lang-suggest-actions';

        const switchBtn = document.createElement('button');
        switchBtn.type = 'button';
        switchBtn.className = 'lang-suggest-btn';
        switchBtn.textContent = offer ? offer[1] : isCn ? '切换为简体中文' : 'Switch to English';
        switchBtn.addEventListener('click', () => {
            dismissLangSuggestBanner(false);
            chooseLanguage(suggested);
            trackEvent('lang_suggest_accept', { language: suggested });
        });

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'lang-suggest-close';
        closeBtn.textContent = '×';
        closeBtn.setAttribute('aria-label', offer ? offer[2] : isCn ? '关闭' : 'Dismiss');
        closeBtn.addEventListener('click', () => {
            dismissLangSuggestBanner(true);
            trackEvent('lang_suggest_dismiss', { language: suggested });
        });

        actions.append(switchBtn, closeBtn);
        banner.append(text, actions);
        document.body.appendChild(banner);
    }

    // Both entry points paint the same row on the click, before any network
    // round trip. Use the visible card's values until the snapshot is ready.
    function inlineFocusTarget(host) {
        const active = document.activeElement;
        if (!host.contains(active)) return null;
        if (active.matches('.inline-champ-link')) return '.inline-champ-link';
        if (active.matches('[data-home-detail-close]')) return '[data-home-detail-close]';
        return null;
    }
    function placeInlineDetail(card, host) {
        const focus = inlineFocusTarget(host);
        host.style.display = 'none';
        const top = card.offsetTop;
        let anchor = card;
        card.parentElement.querySelectorAll(':scope > .champ:not(.hidden)').forEach(peer => {
            if (Math.abs(peer.offsetTop - top) < 2) anchor = peer;
        });
        if (anchor.nextElementSibling !== host) anchor.after(host);
        host.style.removeProperty('display');
        if (focus) host.querySelector(focus)?.focus({ preventScroll: true });
    }
    function mountInlineDetail(card) {
        const cid = card.dataset.cid;
        const name = card.querySelector('.name')?.textContent || card.dataset.nameEn;
        const portrait = card.querySelector('.champ-portrait img');
        const src = portrait?.getAttribute('src') || portrait?.dataset.src;
        const host = document.createElement('div');
        host.className = 'detail-host';
        host.id = `home-detail-${cid}`;
        host.setAttribute('role', 'region');
        host.setAttribute('aria-label', name);
        host.setAttribute('aria-busy', 'true');
        card.classList.add('detail-selected');
        card.setAttribute('aria-expanded', 'true');
        card.setAttribute('aria-controls', host.id);
        const actions = `<div class="inline-detail-actions"><button class="inline-detail-close" type="button" data-home-detail-close aria-label="${escHtml(pickLang('收合', 'Collapse'))}" title="${escHtml(pickLang('收合', 'Collapse'))}"><svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg></button></div>`;
        host.innerHTML = `<div class="detail detail-inline">
            <div class="detail-head">
                <a class="inline-champ-link" href="${escHtml(card.href)}" target="_blank" rel="noopener">
                    ${src ? `<span class="detail-avatar"><img src="${escHtml(src)}" alt=""></span>` : ''}
                    <div class="inline-champ-id"><h2 class="cname">${escHtml(name)}</h2>
                        <span class="inline-champ-stats"><b>${escHtml(card.dataset.wr)}</b>
                        <span role="status">${escHtml(pickLang('載入中…', 'Loading…'))}</span></span></div>
                </a>${actions}
            </div>
            <div class="inline-placeholder" aria-hidden="true"><div class="detail-skeleton"></div><div class="detail-skeleton"></div><div class="detail-skeleton"></div></div>
        </div>`;
        placeInlineDetail(card, host);
        return { host, actions };
    }
    function unmountInlineDetail(card, host) {
        host.remove();
        card.classList.remove('detail-selected');
        card.setAttribute('aria-expanded', 'false');
        card.removeAttribute('aria-controls');
    }

    var AD_INLINE = (__BUILD && __BUILD.adInline) || null;
    var champAdHost = null;
    var destinyAdHost = null;
    var augAdHost = null;
    var champAdCid = '';
    function buildInlineAd(extraClass, slotId) {
        const aside = document.createElement('aside');
        aside.className = `site-ad-slot ${extraClass == null ? 'site-ad-slot--inline' : extraClass}`.trim();
        aside.setAttribute('aria-label', pickLang('廣告', 'Advertisement'));
        aside.setAttribute('data-nosnippet', '');
        const label = document.createElement('span');
        label.className = 'site-ad-label';
        label.textContent = currentLang === 'en' ? phrase('Advertisement') : (currentLang === 'zh-CN' ? '广告' : '廣告');
        const ins = document.createElement('ins');
        ins.className = 'adsbygoogle';
        ins.style.display = 'block';
        ins.setAttribute('data-ad-client', AD_INLINE.client);
        ins.setAttribute('data-ad-slot', slotId || AD_INLINE.slot);
        ins.setAttribute('data-ad-format', 'horizontal');
        // Stay inside the framed slot: full-width mode bleeds past it on phones.
        ins.setAttribute('data-full-width-responsive', 'false');
        aside.append(label, ins);
        return aside;
    }
    function pushInlineAd(aside) {
        try { (window.adsbygoogle = window.adsbygoogle || []).push({}); }
        catch (err) { console.warn('ad push failed', err); aside.remove(); return; }
        replaceBlockedAd(aside);
    }
    // 'blocked' needs Google to be reachable apart from its ad host, so readers
    // on a failing network are not told to turn off a blocker they do not have.
    function adScriptState() {
        const tag = document.querySelector('script[src*="adsbygoogle.js"]');
        if (!tag || window.adsbygoogle?.loaded) return 'ok';
        // home.js and the full app share this element, including during handoff.
        if (tag.aramScriptCheck) return tag.aramScriptCheck;
        tag.aramScriptCheck = (async () => {
            // Older cached HTML has no early failure listener.
            const failure = window.__ARAM_AD_FAILURE__;
            if (!failure && document.readyState !== 'complete') {
                await new Promise(resolve => window.addEventListener('load', resolve, { once: true }));
            }
            const failedAfter = await failure;
            // null means the loader finished without an error. Only a legacy
            // page with no listener yields undefined and needs the old probe.
            if (window.adsbygoogle?.loaded || failedAfter === null) return 'ok';
            // Never time out the real script. Only bound diagnostic requests
            // after a failure, and skip them entirely for a slow connection.
            const budget = 2000;
            if (failedAfter >= budget || navigator.onLine === false || !window.AbortController) return 'unreachable';
            const controller = new AbortController();
            const { signal } = controller;
            const timer = setTimeout(() => controller.abort(), budget);
            const reachable = url => fetch(url, { mode: 'no-cors', signal }).then(() => true, () => false);
            try {
                // A successful probe does not execute the failed script.
                if (await reachable(tag.src)) return failedAfter === undefined ? 'ok' : 'unreachable';
                if (signal.aborted) return 'unreachable';
                return await reachable('https://www.gstatic.com/generate_204') ? 'blocked' : 'unreachable';
            } finally {
                clearTimeout(timer);
            }
        })();
        return tag.aramScriptCheck;
    }
    // Without the script the frame would stay empty: drop it, and for a blocker
    // leave one line in the page's main slot. AdSense forbids "support us" wording
    // next to live ads, so the line only ever takes the place of a unit.
    async function replaceBlockedAd(aside) {
        const state = await adScriptState();
        if (state === 'ok') {
            // Some blockers stub the script and hide the unit a moment later.
            await new Promise(resolve => setTimeout(resolve, 1500));
        }
        const ins = aside.querySelector('ins');
        if (ins?.dataset.adStatus) return;
        if (state === 'ok' && (!ins || getComputedStyle(ins).display !== 'none')) return;
        if (state !== 'ok' && window.adsbygoogle?.loaded) return;
        if (state === 'unreachable' || aside.closest('[data-ad-host^="tier-"], [data-ad-host="destiny"]')) {
            const home = aside.closest('[data-ad-host="home"]');
            if (home) home.dataset.adUnavailable = '1';
            aside.remove();
            return;
        }
        const note = document.createElement('p');
        note.className = 'support-note';
        note.setAttribute('data-nosnippet', '');
        const copy = {
            'zh': 'arammeta 靠廣告維持免費，請考慮在本站關閉 AdBlock。',
            'zh-cn': 'arammeta 靠广告维持免费，请考虑在本站关闭广告拦截。',
            'en': 'Ads keep arammeta free. Please consider turning off your ad blocker here.',
        };
        Object.keys(copy).forEach(key => note.setAttribute(`data-i18n-${key}`, copy[key]));
        note.textContent = copy[currentLang === 'en' ? 'en' : (currentLang === 'zh-CN' ? 'zh-cn' : 'zh')];
        aside.replaceWith(note);
    }
    // An empty host that requests its unit only as the reader approaches it.
    function buildLazyAdHost(name) {
        const host = document.createElement('div');
        host.dataset.adHost = name;
        host.setAttribute('data-nosnippet', '');
        const observer = new IntersectionObserver(entries => {
            if (!entries.some(entry => entry.isIntersecting) || !host.offsetWidth) return;
            observer.disconnect();
            const aside = buildInlineAd(null, AD_INLINE.slots && AD_INLINE.slots[name]);
            if (name === 'destiny') aside.querySelector('ins').dataset.adFormat = 'rectangle';
            host.append(aside);
            pushInlineAd(aside);
        }, { rootMargin: '300px 0px' });
        observer.observe(host);
        return host;
    }
    // Footer unit only on views that have no in-content unit, so the list and
    // champion pages skip the footer ad.  Once pushed it is only hidden, never
    // re-requested, when the reader moves to one of those views.
    function syncFooterAd(view) {
        const host = document.querySelector('.site-ad-footer-host');
        if (!host || !AD_INLINE || !AD_INLINE.footerSlot) return;
        const quiet = view === 'destiny' || view === 'wrapped' || view === 'home' || view === 'champions' || view === 'champ'
            || (view === 'augments' && augMode === 'tier');
        host.hidden = quiet;
        if (quiet || host.firstChild || !host.offsetWidth) return;
        const aside = buildInlineAd('', AD_INLINE.footerSlot);
        host.append(aside);
        pushInlineAd(aside);
    }
    // The banner below T3 joins the home one. Each keeps one node across
    // filtering and route changes. Every list ad hides together with the tier
    // above it, and a search keeps only the first, so none precedes the results.
    function syncTierAds() {
        if (!AD_INLINE) return;
        const tiers = [...document.querySelectorAll('#view-home .main-col > .tier-block')];
        const t3 = tiers.find(tier => tier.dataset.tier === 'T3');
        const home = document.querySelector('[data-ad-host="home"]');
        const searching = Boolean(filterState.q.trim());
        let shown = 0;
        [['home', home && home.previousElementSibling], ['tier-t3', t3]].forEach(([name, tier]) => {
            if (!tier) return;
            let host = document.querySelector(`[data-ad-host="${name}"]`);
            if (!host) {
                if (!tier.offsetWidth) return;
                host = buildLazyAdHost(name);
                tier.after(host);
            }
            host.hidden = !tier.offsetWidth || (searching && shown > 0);
            if (!host.hidden) shown++;
        });
    }
    function mountHomeAd() {
        syncTierAds();
        if (!AD_INLINE) return;
        let slot = document.querySelector('#view-home .site-ad-inline-host');
        if (!slot) {
            // Lightweight shells (e.g. champion pages) ship the list without the
            // host; put it before the third tier like the full home shell does.
            const third = document.querySelectorAll('#view-home .main-col > .tier-block')[2];
            if (!third) return;
            slot = document.createElement('div');
            slot.className = 'site-ad-inline-host';
            slot.setAttribute('data-ad-host', 'home');
            slot.setAttribute('data-nosnippet', '');
            third.before(slot);
        }
        if (!slot || slot.firstChild || !slot.offsetWidth || (slot.dataset.adUnavailable && !window.adsbygoogle?.loaded)) return;
        const aside = buildInlineAd();
        slot.append(aside);
        pushInlineAd(aside);
    }

    const prismNav = document.querySelector('.nav-tabs');
    if (prismNav) {
        const updateEdges = () => {
            prismNav.classList.toggle('more-left', prismNav.scrollLeft > 1);
            prismNav.classList.toggle('more-right',
                prismNav.scrollWidth - prismNav.clientWidth - prismNav.scrollLeft > 1);
        };
        prismNav.addEventListener('scroll', updateEdges, { passive: true, signal: rankingSignal });
        const observer = new ResizeObserver(updateEdges);
        observer.observe(prismNav);
        prismNav.querySelectorAll('.nav-tab').forEach(tab => observer.observe(tab));
        rankingSignal?.addEventListener('abort', () => observer.disconnect(), { once: true });
    }
    document.querySelector('.nav-tabs')?.addEventListener('keydown', (ev) => {
        const tabs = [...document.querySelectorAll('.nav-tab[data-nav-tab]')];
        const idx = tabs.indexOf(document.activeElement);
        if (idx === -1) return;
        let next = null;
        if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = tabs[(idx + 1) % tabs.length];
        else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = tabs[(idx - 1 + tabs.length) % tabs.length];
        else if (ev.key === 'Home') next = tabs[0];
        else if (ev.key === 'End') next = tabs[tabs.length - 1];
        if (!next) return;
        ev.preventDefault();
        next.focus();
        setActiveView(next.getAttribute('data-nav-tab'), false, 'push');
    }, { signal: rankingSignal });

    function filterRanking(relatedMatches, hasRelatedIndex) {
        const role = filterState.role;
        const q = filterState.q.trim();
        const allSearch = filterState.scope === 'all';
        // Prefer an exact nickname over partial/fuzzy hits: 刀妹 is Irelia,
        // while 剪刀妹 is Gwen. Fall back when no complete name/alias matches.
        const exactHeroes = new Set();
        if (q) document.querySelectorAll('.tier-grid > .champ').forEach(c => {
            if (searchHasExactToken(c.getAttribute('data-champion-search') || '', q)) exactHeroes.add(c);
        });
        let shown = 0;
        document.querySelectorAll('.tier-block').forEach(block => {
            let tierShown = 0;
            const champs = block.querySelectorAll(':scope > .tier-grid > .champ');
            champs.forEach(c => {
                const tags = (c.getAttribute('data-tags') || '').split(' ');
                const championBlob = c.getAttribute('data-champion-search') || [
                    c.getAttribute('data-name-zh') || '',
                    c.getAttribute('data-name-en') || '',
                ].join(' ');
                const blob = c.getAttribute('data-search') || championBlob;
                const matchRole = !role || tags.includes(role);
                const heroMatch = !q || (exactHeroes.size ? exactHeroes.has(c) : searchMatchesText(championBlob, q));
                const relatedMatch = Boolean(
                    q
                    && allSearch
                    && (hasRelatedIndex
                        ? relatedMatches.has(c.getAttribute('data-cid') || '')
                        : searchMatchesText(blob, q))
                );
                const matchQ = !q || (allSearch ? (heroMatch || relatedMatch) : heroMatch);
                const hide = !(matchRole && matchQ);
                c.classList.toggle('hidden', hide);
                c.classList.toggle('search-related-hit', Boolean(relatedMatch && !heroMatch));
                if (!hide) tierShown++;
            });
            // Update tier count number
            const tier = block.getAttribute('data-tier');
            const numEl = block.querySelector(`.tier-count-num[data-tier="${tier}"]`);
            if (numEl) numEl.textContent = tierShown;
            // Hide whole tier-block when empty
            block.classList.toggle('hidden', tierShown === 0);
            shown += tierShown;
        });
        const shownN = document.getElementById('shown-n');
        if (shownN) shownN.textContent = shown;
        const empty = document.getElementById('empty-state');
        if (empty) empty.classList.toggle('visible', shown === 0);
    }

    function setActiveChip(role) {
        document.querySelectorAll('.chip:not(#view-destiny .chip)').forEach(chip => {
            chip.classList.toggle('active', chip.getAttribute('data-role') === role);
        });
    }

    const headerSearch = document.getElementById('header-search');
    // Start each opening with the full roster. Keep name and role filters local.
    let headerRoleGridRole = '';
    function renderHeaderRoleGrid(role) {
        const grid = document.getElementById('header-role-grid');
        if (!grid) return;
        headerRoleGridRole = role;
        headerSearch.querySelectorAll('[data-role-seg]').forEach(seg => {
            const on = seg.getAttribute('data-role-seg') === role;
            seg.classList.toggle('is-active', on);
            seg.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        const q = (document.getElementById('header-champ-search')?.value || '').trim();
        const tierRank = new Map();
        const cards = [];
        document.querySelectorAll('#view-home .tier-block').forEach(block => {
            const tier = block.getAttribute('data-tier') || '';
            if (!tierRank.has(tier)) tierRank.set(tier, tierRank.size);
            const tierColor = block.style.getPropertyValue('--tier-color');
            block.querySelectorAll('.tier-grid > .champ').forEach(card => {
                const tags = (card.getAttribute('data-tags') || '').split(' ');
                if (role && !tags.includes(role)) return;
                if (q && !searchMatchesText(card.getAttribute('data-champion-search') || '', q)) return;
                cards.push({ card, tierColor, rank: tierRank.get(tier), wr: parseFloat(card.getAttribute('data-wr')) || 0 });
            });
        });
        cards.sort((a, b) => a.rank - b.rank || b.wr - a.wr);
        const nameKey = currentLang === 'en' ? 'data-name-en' : 'data-name-zh';
        grid.replaceChildren(...cards.map(({ card, tierColor }) => {
            const a = document.createElement('a');
            a.className = 'header-role-champ';
            if (tierColor) a.style.setProperty('--tier-color', tierColor);
            a.href = card.getAttribute('href') || '#';
            a.setAttribute('data-hdr-cid', card.getAttribute('data-cid'));
            a.setAttribute('data-tier', card.getAttribute('data-tier') || '');
            let name = card.getAttribute(nameKey) || '';
            if (currentLang === 'zh-CN') name = t2s(name);
            a.title = `${name} · ${card.getAttribute('data-tier') || ''} · ${card.getAttribute('data-wr') || ''}`;
            a.setAttribute('aria-label', name);
            const img = document.createElement('img');
            const portrait = card.querySelector('.champ-portrait img');
            img.src = portrait?.getAttribute('src') || portrait?.dataset.src || '';
            img.alt = '';
            img.loading = 'lazy';
            a.appendChild(img);
            return a;
        }));
        if (!cards.length) {
            const empty = document.createElement('p');
            empty.className = 'header-role-empty';
            empty.textContent = currentLang === 'en' ? phrase('No matching champions') : (currentLang === 'zh-CN' ? t2s('沒有符合的英雄') : '沒有符合的英雄');
            grid.replaceChildren(empty);
        }
        grid.hidden = false;
        grid.scrollTop = 0;
    }
    if (headerSearch) {
        const headerInput = document.getElementById('header-champ-search');
        headerSearch.addEventListener('toggle', () => {
            if (!headerSearch.open) return;
            headerInput.value = '';
            renderHeaderRoleGrid('');
            if (matchMedia('(pointer: fine)').matches) headerInput.focus({ preventScroll: true });
        }, { signal: rankingSignal });
        document.addEventListener('click', (ev) => {
            const seg = ev.target.closest('[data-role-seg]');
            if (seg) {
                const role = seg.getAttribute('data-role-seg') || '';
                if (!role) headerInput.value = '';
                renderHeaderRoleGrid(role);
                return;
            }
            const pick = ev.target.closest('[data-hdr-cid]');
            if (pick) {
                const hdrCid = pick.getAttribute('data-hdr-cid');
                if (headerInput && (headerInput.value || '').trim()) {
                    trackChampionSearchSelect(hdrCid, 'header');
                }
                if (ev.button > 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
                ev.preventDefault();
                headerSearch.open = false;
                openChampByCid(hdrCid);
                return;
            }
            if (headerSearch.open && !headerSearch.contains(ev.target)) headerSearch.open = false;
        }, { signal: rankingSignal });
        headerInput?.addEventListener('input', () => {
            renderHeaderRoleGrid(headerRoleGridRole);
        }, { signal: rankingSignal });
        headerSearch.addEventListener('keydown', (ev) => {
            if (ev.key === 'Escape') {
                headerSearch.open = false;
                headerSearch.querySelector('summary')?.focus();
            } else if (ev.key === 'Enter' && ev.target === headerInput) {
                // Enter on a name opens the top hit; on a blank box it just closes.
                const first = headerInput.value.trim() && document.querySelector('#header-role-grid [data-hdr-cid]');
                headerSearch.open = false;
                if (first) {
                    const hdrCid = first.getAttribute('data-hdr-cid');
                    trackChampionSearchSelect(hdrCid, 'header');
                    openChampByCid(hdrCid);
                }
            }
        }, { signal: rankingSignal });
    }
    // applyLanguage runs for /en and /zh-CN before this block executes; the
    // hoisted declaration is callable then but headerSearch is still in its TDZ.
    // `var` hoists as undefined, so early calls bail and the init call below syncs.
    var headerSearchReady = false;
    function syncHeaderSearchLabels() {
        if (!headerSearchReady || !headerSearch) return;
        const pick = pickLang;
        headerSearch.querySelectorAll('[data-role-seg]').forEach(seg => {
            const role = seg.getAttribute('data-role-seg');
            const zh = role ? (ROLE_LABELS.zh?.[role] || role) : '全部';
            const en = role ? (ROLE_LABELS.en?.[role] || role) : phrase('All');
            const label = pick(zh, en);
            seg.setAttribute('title', label);
            seg.setAttribute('aria-label', label);
        });
        const toggle = headerSearch.querySelector('summary');
        const toggleLabel = pick('搜尋英雄', 'Search champions');
        toggle?.setAttribute('title', toggleLabel);
        toggle?.setAttribute('aria-label', toggleLabel);
        const input = document.getElementById('header-champ-search');
        if (input) {
            input.placeholder = pick('搜尋英雄', 'Search champions');
            input.setAttribute('aria-label', pick('搜尋英雄', 'Search champions'));
        }
        headerSearch.querySelector('.role-seg-bar')
            ?.setAttribute('aria-label', pick('依職業列出英雄', 'List champions by class'));
        if (headerSearch.open) renderHeaderRoleGrid(headerRoleGridRole);
    }
    headerSearchReady = true;
    syncHeaderSearchLabels();

    const searchEl = document.getElementById('champ-search');
    if (searchEl) {
        let searchDebounceT = null;
        // One search_use per search session (until the box is cleared), with
        // the scope in effect: the denominator for search_scope_change.
        rankingSignal?.addEventListener('abort', () => clearTimeout(searchDebounceT), { once: true });
        let searchUseSent = false;
        searchEl.addEventListener('input', () => {
            filterState.q = searchEl.value || '';
            if (!filterState.q.trim()) {
                searchUseSent = false;
            } else if (!searchUseSent) {
                searchUseSent = true;
                trackEvent('search_use', { scope: filterState.scope });
            }
            clearTimeout(searchDebounceT);
            searchDebounceT = setTimeout(() => { searchDebounceT = null; applyFilters(); }, 120);
        }, { signal: rankingSignal });
        searchEl.enterKeyHint = 'search';
        const accept = document.createElement('button');
        accept.type = 'button';
        accept.id = 'accept-search-hint';
        accept.hidden = true;
        accept.textContent = '↵';
        searchEl.parentElement.after(accept);
        function submitSearch() {
            if (!searchEl.value) {
                const name = displayedSearchHint(searchEl);
                if (!name) return;
                searchEl.value = name;
                searchEl.dispatchEvent(new Event('input', { bubbles: true }));
            }
            clearTimeout(searchDebounceT);
            searchDebounceT = null;
            applyFilters();
            if (isMobileViewport()) searchEl.blur();
            // Filtering a scrolled grid can leave the first hit behind the sticky rail.
            const first = document.querySelector('#view-home .tier-grid > .champ:not(.hidden)');
            if (first && first.getClientRects().length) {
                const offset = first.getBoundingClientRect().top - searchEl.getBoundingClientRect().bottom - 16;
                if (offset < 0) window.scrollBy({ top: offset, behavior: 'instant' });
            }
        }
        accept.addEventListener('click', () => {
            searchEl.focus({ preventScroll: true });
            submitSearch();
        }, { signal: rankingSignal });
        // Esc inside the search clears the filter and unfocuses, so the
        // typical "open, search, escape back to grid" flow works.  Immediate:
        // cancel any pending debounced pass and apply the cleared state now.
        searchEl.addEventListener('keydown', (ev) => {
            if (ev.isComposing || ev.keyCode === 229) return;
            if (ev.key === 'Enter' && !ev.altKey && !ev.ctrlKey && !ev.metaKey && !ev.shiftKey) {
                ev.preventDefault();
                if (!ev.repeat) submitSearch();
                return;
            }
            if (ev.key === 'Escape') {
                clearTimeout(searchDebounceT);
                searchDebounceT = null;
                searchEl.value = '';
                filterState.q = '';
                applyFilters();
                searchEl.blur();
            }
        }, { signal: rankingSignal });
        startSearchHintRotation();
    }

    function initPortraitLighting(home) {
        if (home?.dataset.lighting) return;
        if (home) home.dataset.lighting = '1';
        if (!home) return;
        const reduce = matchMedia('(prefers-reduced-motion: reduce)');
        let active = null;
        function reset() {
            if (!active) return;
            active.classList.remove('tracking');
            active = null;
        }
        home.addEventListener('pointermove', event => {
            if (event.pointerType !== 'mouse' || reduce.matches || home.dataset.view !== 'home') return reset();
            const card = event.target.closest('.tier-grid > .champ');
            if (card !== active) reset();
            if (!card) return;
            const rect = card.getBoundingClientRect();
            const x = (event.clientX - rect.left) / rect.width;
            const y = (event.clientY - rect.top) / rect.height;
            if (x < 0 || x > 1 || y < 0 || y > 1) return reset();
            active = card;
            card.style.setProperty('--rx', (0.5 - y) * 6 + 'deg');
            card.style.setProperty('--ry', (x - 0.5) * 6 + 'deg');
            card.style.setProperty('--glare-x', x * 100 + '%');
            card.style.setProperty('--glare-y', y * 100 + '%');
            card.classList.add('tracking');
        });
        home.addEventListener('pointerleave', reset);
        home.addEventListener('click', reset);
        window.addEventListener('blur', reset);
        document.addEventListener('scroll', reset, true);
    }


    const langMenu = document.getElementById('lang-menu');
    let savedLang = '';
    let pendingRoute = false;
    try { savedLang = localStorage.getItem(LANG_KEY) || ''; } catch {}
    try { pendingRoute = Boolean(sessionStorage.getItem('aram-spa-path')); } catch {}
    const hadSavedLang = Boolean(savedLang);
    const localePath = lang => lang === 'en' ? '/en/' : lang === 'zh-CN' ? '/zh-cn/' : '/';
    const chooseLanguage = lang => applyLanguage(lang);
    function applyLanguage(lang) {
        try { localStorage.setItem(LANG_KEY, lang); } catch {}
        langMenu.open = false;
        const extra = Object.hasOwn(__BUILD.locales || {}, lang);
        const url = new URL(localePath(extra ? 'en' : lang) + (initialView === 'champions' ? 'champions/' : ''), location.origin);
        url.search = location.search;
        if (extra) url.searchParams.set('lang', lang);
        else url.searchParams.delete('lang');
        if (lang !== currentLang) location.assign(url);
    }

    // Native lazy loading often starts another 1,250–2,500px of images. Keep
    // one row ahead instead. The observer remains live across SPA navigation.
    function reveal(img) {
        img.src = img.dataset.src;
        delete img.dataset.src;
    }
    const observer = window.IntersectionObserver && new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            observer.unobserve(entry.target);
            reveal(entry.target);
        }
    }, { rootMargin: '36px 0px' });
    home.querySelectorAll('.champ img[data-src]').forEach(img => observer ? observer.observe(img) : reveal(img));

    let pending = null;
    let preview = null;
    let started = false;
    let busyTarget = null;
    let takeover = false;
    let previousScroll = 0;
    const requests = new Map();
    const origin = location.origin;
    const absolute = url => new URL(url, origin + '/').href;
    const version = new URL(absolute(__BUILD.payload)).searchParams.get('v');
    function request(url) {
        const key = absolute(url);
        if (requests.has(key)) return;
        const result = fetch(key).then(response => {
            if (!response.ok) throw new Error('Unavailable ranking data');
            return response.json();
        });
        requests.set(key, result);
        // Optional data failures must be retryable when the app consumes them.
        result.catch(() => requests.delete(key));
    }
    function busy(node) {
        busyTarget?.removeAttribute('aria-busy');
        busyTarget = node;
        busyTarget?.setAttribute('aria-busy', 'true');
        root.classList.toggle('loading-app', !!node);
    }
    function clearPreview(restoreFocus = false) {
        if (!preview) return;
        const { card, host } = preview;
        preview = null;
        unmountInlineDetail(card, host);
        if (restoreFocus) card.focus({ preventScroll: true });
    }
    function cancelPending(restoreFocus = false) {
        pending = null;
        clearPreview(restoreFocus);
        busy(null);
    }
    function takeOver() {
        previousScroll = scrollY;
        if (preview) preview.top = preview.card.getBoundingClientRect().top;
        takeover = true;
        events.abort();
        clearInterval(searchHintTimer);
        document.getElementById('accept-search-hint')?.remove();
        dismissLangSuggestBanner(false);
        return filterState;
    }
    function ready(openChampion) {
        const anchor = preview;
        const focus = preview && inlineFocusTarget(preview.host);
        clearPreview();
        busy(null);
        // Keep the speculative detail request until the selected view consumes it.
        setTimeout(() => requests.clear(), 30000);
        delete window.__ARAM_HOME__;
        delete window.__ARAM_RANKING__;
        if (!anchor && previousScroll && !pendingRoute) scrollTo(0, previousScroll);
        pending?.activate(openChampion);
        if (anchor && home.querySelector('.detail-host')) {
            // Reapply the card's viewport position after the grid and its ads
            // are mounted. Absolute scroll offsets can be clamped at the footer.
            if (previousScroll && anchor.card.isConnected) {
                const delta = anchor.card.getBoundingClientRect().top - anchor.top;
                if (Math.abs(delta) >= 1) scrollBy(0, delta);
            }
            if (focus) home.querySelector(focus)?.focus({ preventScroll: true });
        }
        pending = null;
    }
    function failed() {
        clearPreview();
        busy(null);
        if (!takeover) {
            started = false;
            delete window.__ARAM_HOME__;
        }
        if (pending?.url) return location.assign(pending.url);
        const note = document.createElement('div');
        note.setAttribute('role', 'alert');
        note.textContent = pickLang('載入失敗，請重新整理後再試。', 'Could not load this view. Reload and try again.');
        home.prepend(note);
    }
    function startApp(node, activate, url, cid, inline = false) {
        if (inline && preview?.card === node) return cancelPending(true);
        clearPreview();
        if (inline) {
            preview = { card: node, host: mountInlineDetail(node).host, width: node.parentElement.clientWidth };
        }
        pending = { activate, url };
        busy(node);
        if (cid && config.detailBase && version) {
            request(config.detailBase.replace(/\/$/, '') + '/' + cid + '.json?v=' + encodeURIComponent(version));
        }
        if (started) return;
        started = true;
        window.__ARAM_HOME__ = { requests, ready, failed, takeOver };
        request(__BUILD.payload);
        if (currentLang === 'zh-CN') request('api/names-zh-cn.json?v=' + encodeURIComponent(version));
        // The ranking uses an outlined wordmark. Load optional display faces
        // for the other tools only on entry, outside their render path.
        if (config.full.fonts && !document.getElementById('app-fonts')) {
            const fonts = document.createElement('link');
            fonts.id = 'app-fonts';
            fonts.rel = 'stylesheet';
            fonts.href = config.full.fonts;
            fonts.media = 'print';
            fonts.onload = () => { fonts.media = 'all'; };
            document.head.append(fonts);
        }
        const sheet = document.createElement('link');
        sheet.rel = 'stylesheet';
        sheet.href = origin + config.full.css;
        sheet.onerror = failed;
        const preload = document.createElement('link');
        preload.rel = 'preload';
        preload.as = 'script';
        preload.href = origin + config.full.js;
        sheet.onload = () => {
            document.getElementById('ranking-css')?.remove();
            const script = document.createElement('script');
            script.src = preload.href;
            script.onerror = failed;
            document.head.append(script);
        };
        document.head.append(sheet, preload);
    }
    function setActiveView(name) {
        const tab = document.querySelector('[data-nav-tab="' + name + '"]');
        if (tab) startApp(tab, () => tab.click(), localePath(currentLang) + (name === 'home' ? '' : name + '/'));
    }
    function openChampByCid(cid) {
        const card = cards.get(String(cid));
        if (card) startApp(card, openChampion => openChampion(cid), card.href, cid);
    }
    function applyFilters() {
        filterRanking(null, false);
        if (preview?.card.classList.contains('hidden')) cancelPending();
        else if (preview) placeInlineDetail(preview.card, preview.host);
        syncTierAds();
    }
    function clicked(event) {
        const target = event.target;
        if (target.closest('[data-home-detail-close]')) return cancelPending(true);
        if (!langMenu.contains(target)) langMenu.open = false;
        const language = target.closest('.lang-menu-list [data-lang]');
        if (language) return applyLanguage(language.dataset.lang);
        if (target.closest('[data-theme-toggle]')) return applyTheme(root.dataset.theme === 'light' ? 'dark' : 'light');
        const chip = target.closest('.chip[data-role]');
        if (chip) {
            filterState.role = chip.dataset.role;
            setActiveChip(filterState.role);
            resetSearchHints();
            refreshSecondaryRoleBadges();
            applyFilters();
            trackEvent('role_filter_click', { role: filterState.role || 'all' });
            return;
        }
        const tab = target.closest('[data-nav-tab]');
        if (tab?.dataset.navTab === initialView) {
            cancelPending();
            scrollTo(0, 0);
            return;
        }
        if (tab) return setActiveView(tab.dataset.navTab);
        if (event.button > 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        const link = target.closest('a.champ[data-cid], #nav-destiny, #nav-wrapped, a[data-href-zh="/draft/"]');
        if (!link) return;
        event.preventDefault();
        startApp(link, () => link.click(), link.href, link.dataset.cid,
            initialView === 'home' && link.matches('a.champ'));
    }
    const on = (el, type, listener) => el.addEventListener(type, listener, { signal: rankingSignal });
    on(document, 'click', clicked);
    on(document, 'pointerover', ev => positionSecondaryRoleTooltip(
        ev.target.closest('.champ.secondary-role-match')?.querySelector('.alt-role-badge')));
    on(document, 'keydown', ev => {
        if (ev.key === 'Escape') {
            if (preview && !langMenu.open) return cancelPending(true);
            if (langMenu.open) { langMenu.open = false; langMenu.querySelector('summary').focus(); }
            document.querySelector('.feedback-fab')?.classList.add('tip-dismissed');
        }
        if (ev.key === ' ' && ev.target.matches('a.champ')) {
            ev.preventDefault();
            ev.target.click();
        }
    });
    const header = document.querySelector('.site-header');
    on(window, 'scroll', () => header.classList.toggle('scrolled', scrollY > 4));
    on(window, 'resize', () => {
        syncHeaderHeight();
        if (preview && preview.width !== preview.card.parentElement.clientWidth) {
            preview.width = preview.card.parentElement.clientWidth;
            placeInlineDetail(preview.card, preview.host);
        }
    });
    const route = () => startApp(home, () => {}, null);
    on(window, 'hashchange', route);
    on(window, 'popstate', route);
    let preferred = new URLSearchParams(location.search).get('lang');
    if (!preferred && location.pathname === '/') {
        try { preferred = localStorage.getItem(LANG_KEY); } catch {}
    }
    if (pendingRoute || location.hash || Object.hasOwn(__BUILD.locales || {}, preferred)) return route();
    if (currentLang !== 'zh') {
        try { localStorage.setItem(LANG_KEY, currentLang); } catch {}
    }
    syncLangMenu();
    syncThemeToggleLabels();
    syncHeaderHeight();
    maybeShowLangSuggestBanner();
    initPortraitLighting(home);
    mountHomeAd();
    if (searchEl.value) searchEl.dispatchEvent(new Event('input'));
    root.classList.add('ui-ready');
})();
