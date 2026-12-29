(() => {
  'use strict';

  const LANGUAGES = [
    { id: 'tw', label: '繁中', ariaLabel: '繁體中文', htmlLang: 'zh-Hant', prefix: '', extra: false },
    { id: 'cn', label: '简中', ariaLabel: '简体中文', htmlLang: 'zh-Hans', prefix: 'zh-cn/', extra: false },
    { id: 'en', label: 'English', htmlLang: 'en', prefix: 'en/', extra: false },
    { id: 'ja', label: '日本語', htmlLang: 'ja', prefix: 'en/', extra: true },
    { id: 'pt-BR', label: 'Português', ariaLabel: 'Português (Brasil)', htmlLang: 'pt-BR', prefix: 'en/', extra: true },
    { id: 'vi', label: 'Tiếng Việt', htmlLang: 'vi', prefix: 'en/', extra: true },
    { id: 'ko', label: '한국어', htmlLang: 'ko', prefix: 'en/', extra: true },
    { id: 'es', label: 'Español', htmlLang: 'es', prefix: 'en/', extra: true },
    { id: 'fr', label: 'Français', htmlLang: 'fr', prefix: 'en/', extra: true },
  ];

  const byId = new Map(LANGUAGES.map(item => [item.id, item]));
  const uiPacks = new Map();
  const gamePacks = new Map();
  const inflight = new Map();

  const normalizeLang = value => (byId.has(value) ? value : 'tw');
  const meta = lang => byId.get(normalizeLang(lang));
  const isExtra = lang => !!meta(lang).extra;

  function interpolate(template, vars) {
    if (!vars) return template;
    return String(template).replace(/\{(\w+)\}/g, (_, key) =>
      Object.hasOwn(vars, key) ? String(vars[key]) : '{' + key + '}');
  }

  function tr(lang, key, tw, cn, en, vars) {
    let text;
    if (lang === 'tw') text = tw;
    else if (lang === 'cn') text = cn;
    else if (lang === 'en') text = en;
    else {
      const value = uiPacks.get(lang)?.ui?.[key];
      text = typeof value === 'string' && value.length ? value : en;
    }
    return interpolate(text, vars);
  }

  function patchTerm(lang, text) {
    if (text == null || text === '') return '';
    const key = String(text);
    if (!isExtra(lang)) return key;
    const translated = uiPacks.get(lang)?.patchTerms?.[key];
    return typeof translated === 'string' && translated.length ? translated : key;
  }

  function game(lang) {
    return isExtra(lang) ? gamePacks.get(lang) || null : null;
  }

  function gameString(lang, section, id) {
    const map = game(lang)?.[section];
    if (!map) return '';
    const value = map[String(id)];
    return typeof value === 'string' && value.length ? value : '';
  }

  function hasLoaded(lang) {
    return !isExtra(lang) || uiPacks.has(lang);
  }

  async function fetchJson(relPath) {
    if (window.previewLocales) {
      if (Object.hasOwn(window.previewLocales, relPath)) return window.previewLocales[relPath];
      throw new Error('Missing preview locale: ' + relPath);
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch('./' + relPath, { signal: controller.signal });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  function hasGamePack(lang) {
    const list = window.bundled?.gameLocales;
    if (Array.isArray(list)) return list.includes(lang);
    return !!(window.previewLocales && Object.hasOwn(window.previewLocales, `locales/game/${lang}.json`));
  }

  function load(lang) {
    lang = normalizeLang(lang);
    if (!isExtra(lang)) {
      return Promise.resolve({ ok: true, gameOk: true, ui: null, game: null });
    }
    const needUi = !uiPacks.has(lang);
    const wantGame = hasGamePack(lang);
    const needGame = wantGame && !gamePacks.has(lang);
    if (!needUi && !needGame) {
      return Promise.resolve({
        ok: true,
        gameOk: !wantGame || gamePacks.has(lang),
        ui: uiPacks.get(lang),
        game: gamePacks.get(lang) || null,
      });
    }
    if (inflight.has(lang)) return inflight.get(lang);
    const task = (async () => {
      const uiPromise = needUi ? fetchJson(`locales/ui/${lang}.json`) : Promise.resolve(uiPacks.get(lang));
      const gamePromise = needGame ? fetchJson(`locales/game/${lang}.json`) : Promise.resolve(gamePacks.get(lang) || null);
      const [uiResult, gameResult] = await Promise.allSettled([uiPromise, gamePromise]);
      let ok = false;
      if (uiResult.status === 'fulfilled' && uiResult.value && typeof uiResult.value === 'object' && uiResult.value.ui) {
        uiPacks.set(lang, uiResult.value);
        ok = true;
      }
      let gameOk = !wantGame;
      if (gameResult.status === 'fulfilled' && gameResult.value && typeof gameResult.value === 'object') {
        if (needGame) gamePacks.set(lang, gameResult.value);
        gameOk = true;
      }
      return {
        ok,
        gameOk,
        ui: uiPacks.get(lang) || null,
        game: gamePacks.get(lang) || null,
      };
    })().finally(() => {
      inflight.delete(lang);
    });
    inflight.set(lang, task);
    return task;
  }

  window.mobileI18n = {
    LANGUAGES,
    normalizeLang,
    meta,
    isExtra,
    tr,
    patchTerm,
    game,
    gameString,
    hasLoaded,
    hasGamePack,
    load,
  };
})();
