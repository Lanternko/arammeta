(() => {
  'use strict';
  const $ = (selector, parent = document) => parent.querySelector(selector);
  const phone = $('#phone'), main = $('#main'), toolbar = $('#toolbar'), pages = $('#pages');
  const stack = $('#stack'), nav = $('#nav'), panel = $('#panel');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const android = location.hostname === 'appassets.androidplatform.net';
  const hosted = location.origin === 'https://arammeta.com' && location.pathname.startsWith('/app/');
  const ios = hosted && window.webkit?.messageHandlers?.arammeta;
  const live = hosted || android;
  const initialController = location.protocol==='https:' && navigator.serviceWorker?.controller;
  const {cn} = window.bundled;
  const i18n = window.mobileI18n;
  let data = window.bundled.data;
  let lists, positions, tiers, index, active = 0, feature = 0, segment = 0;
  const filters = {champ:'', aug:''}, queries = {champ:'', aug:''};
  const sorts = {champ:'wr', aug:'wr'};
  const historyKey = 'arammeta.mobile.v1';
  const read = (key, fallback) => {
    try { return JSON.parse(localStorage.getItem(historyKey + key)) ?? fallback; }
    catch { return fallback; }
  };
  function save(key, value) {
    try { localStorage.setItem(historyKey + key, JSON.stringify(value)); }
    catch { toast(tr('common.storageUnavailable','無法在此裝置儲存','无法在此设备保存','Storage unavailable')); }
  }
  const saved = new Set(read('saved', []));
  const sharedLanguage = new URLSearchParams(location.search).get('lang');
  const initialLang = i18n.isExtra(sharedLanguage) ? sharedLanguage : read('lang','tw');
  let recent = read('recent', []), lang = i18n.normalizeLang(initialLang), theme = read('theme','dark');
  let wantedLang = lang, langSeq = 0;
  const t = (tw,zh,en) => lang === 'en' ? en : lang === 'cn' ? zh : tw;
  const tr = (key,tw,zh,en,vars) => i18n.tr(lang,key,tw,zh,en,vars);
  const htmlLang = () => i18n.meta(lang).htmlLang;
  function webUrl(path) {
    const url = new URL((path === 'wrapped/' ? '' : i18n.meta(lang).prefix) + path, 'https://arammeta.com/');
    if (i18n.isExtra(lang)) url.searchParams.set('lang', lang);
    return url.href;
  }
  const gameString = (section,id) => i18n.gameString(lang,section,id);
  const patchTerm = text => i18n.patchTerm(lang,text);
  const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c]);
  const pct = value => Number.isFinite(value) ? (value * 100).toFixed(1) + '%' : '—';
  const paths = {
    home:'M3 10 12 2.8 21 10v10a1 1 0 0 1-1 1h-5.5v-7h-5v7H4a1 1 0 0 1-1-1Z',
    champ:'M12 2 3.5 6v5c0 5 4 9 8.5 11 4.5-2 8.5-6 8.5-11V6Z M8 9h8m-6 4h4',
    aug:'m12 2 9.5 10L12 22 2.5 12Z M12 8v8m-4-4h8',
    destiny:'M20.8 3.2 19.5 9 9 18l-3-3L15 4.5Z M4.5 12.5l7 7 M3 21l4.5-4.5 M5 5V2m-1.5 1.5h3M19 18v4m-2-2h4',
    draft:'M15.5 21v-2.2a4.5 4.5 0 0 0-4.5-4.5H7a4.5 4.5 0 0 0-4.5 4.5V21M9 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8M16 3.5a4 4 0 0 1 0 7.2M18 14.5q3.5 1 3.5 5V21',
    star:'m12 2 3.1 6.5 7.1 1-5.1 5 1.2 7L12 18l-6.3 3.5 1.2-7-5.1-5 7.1-1Z',
    search:'M10.5 3a7.5 7.5 0 1 0 0 15 7.5 7.5 0 1 0 0-15M16 16l5 5',
    settings:'M3 6h11m5 0h2M3 18h2m5 0h11M3 12h4m5 0h9M14 6a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M7 12a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M5 18a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0',
    chevron:'m9 5 7 7-7 7', back:'m15 4-8 8 8 8', close:'m6 6 12 12M6 18 18 6',
    arrow:'M3 12h17m-7-7 7 7-7 7', plus:'M12 4v16M4 12h16', check:'m4 12 5 5L20 6',
    external:'M7 17 18 6M7 6h11v11', sort:'M7 4v16m-4-4 4 4 4-4M17 20V4l-4 4m4-4 4 4',
  };
  const icon = (key, size = 22) => `<svg width="${size}" height="${size}" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]}"/></svg>`;
  const title = () => [
    tr('nav.home','首頁','首页','Home'),
    tr('nav.champions','英雄','英雄','Champions'),
    tr('nav.augments','增幅','强化','Augments'),
    tr('nav.destiny','命定武器','命定武器','Destiny'),
    tr('nav.saved','收藏','收藏','Saved')
  ];
  const headerTitle = n => n===3 ? tr('nav.destinyTitle','命定武器','命定武器','Weapon of Destiny')
    : n===2 ? tr('nav.augmentsTitle','增幅','强化','Augments') : title()[n];
  const searchText = () => tr('common.search','搜尋英雄、增幅','搜索英雄、强化','Search');
  const closeText = () => tr('common.close','關閉','关闭','Close');
  const patchLabel=()=>tr('common.patchNotes','版本更新','版本更新','Patch notes');
  const patchNumber=()=>window.mobilePatch.displayPatch(data.patch_prefix);
  const wr = () => tr('common.wr','勝率','胜率','Win rate');
  const roles = () => ({
    Fighter:tr('role.Fighter','鬥士','战士','Fighter'), Mage:tr('role.Mage','法師','法师','Mage'), Assassin:tr('role.Assassin','刺客','刺客','Assassin'),
    Marksman:tr('role.Marksman','射手','射手','Marksman'), Tank:tr('role.Tank','坦克','坦克','Tank'), Support:tr('role.Support','輔助','辅助','Support'),
    kPrismatic:tr('rarity.kPrismatic','稜彩','棱彩','Prismatic'), kGold:tr('rarity.kGold','金色','金色','Gold'), kSilver:tr('rarity.kSilver','銀色','银色','Silver')
  });
  const entry = (kind,id) => (kind === 'champ' ? data.champs : data.augs)[id];
  const simplify = text => Array.from(text || '', ch => cn.t2s?.[ch] || ch).join('');
  function name(kind,id) {
    if (kind === 'item') {
      const item = data.itemLut[id] || {};
      if (lang === 'tw') return item.z || '#' + id;
      if (lang === 'cn') return cn.items[id] || item.c || simplify(item.z) || '#' + id;
      if (lang === 'en') return item.e || item.z || '#' + id;
      return gameString('items', id) || item.e || item.z || '#' + id;
    }
    const a = entry(kind,id);
    if (!a) return '';
    if (lang === 'tw') return a.name_zh || a.name;
    if (lang === 'cn') return (kind === 'champ' ? cn.champs[id] : cn.augs[id]?.n) || simplify(a.name_zh) || a.name;
    if (lang === 'en') return a.name_en || a.name;
    return gameString(kind === 'champ' ? 'champs' : 'augs', id) || a.name_en || a.name;
  }
  function spellName(spell) {
    if (!spell) return '';
    if (lang === 'tw') return spell.name_zh || spell.name_en || '';
    if (lang === 'cn') return simplify(spell.name_zh) || spell.name_en || '';
    if (lang === 'en') return spell.name_en || spell.name_zh || '';
    return gameString('spells', spell.id) || spell.name_en || spell.name_zh || '';
  }
  const urls = new Map();
  function asset(path) {
    if (!window.previewAssets) return path;
    if (!urls.has(path)) {
      const uri = window.previewAssets[path];
      if (!uri) return '';
      const [type, raw] = uri.split(',');
      const bytes = Uint8Array.from(atob(raw), c => c.charCodeAt(0));
      urls.set(path, URL.createObjectURL(new Blob([bytes],{type:type.slice(5,-7)})));
    }
    return urls.get(path);
  }
  // Bust the former splash crops in both the browser and the native image cache.
  const portrait = id => `assets/champ-icons/${id}.webp` + (hosted ? '?v=classic' : '');
  function img(kind,id,size) {
    // A newer live champion shard can introduce a spell missing from this install.
    if (kind === 'spell' && !window.bundled.spellIds.includes(Number(id))) return '';
    const path = kind === 'champ' ? portrait(id) :
      kind === 'spell' ? `assets/icons/spells/${id}.png` :
      kind === 'item' ? `assets/icons/items/${id}.png` : data.augs[id]?.icon;
    return `<img class="portrait ${kind}" src="${esc(asset(path))}" width="${size}" height="${size}" alt="" decoding="async" loading="lazy" draggable="false">`;
  }
  const normalize = s => simplify(String(s ?? '').normalize('NFKC').normalize('NFD').replace(/[\u0300-\u036f]/g,'').normalize('NFC'))
    .toLowerCase().replace(/đ/g,'d').replace(/[\s.·'’:-]/g,'');
  const match = (kind,id,q) => !q || index[kind][id]?.includes(normalize(q));
  function matchItem(id,q) {
    const item = data.itemLut?.[id];
    if (!item) return false;
    const needle = normalize(q);
    if (!needle) return true;
    return [gameString('items',id), item.z, item.e, item.c, cn.items[id]]
      .filter(Boolean).some(term => normalize(term).includes(needle));
  }
  function matches(input) {
    const q=normalize(input);
    if (!q) return [];
    const hits=[];
    for (const kind of ['champ','aug']) {
      for (const id of lists[kind]) {
        if (!index[kind][id].includes(q)) continue;
        const terms=index[kind][id].split('|');
        const order=terms.includes(q)?0:terms.some(term=>term.startsWith(q))?1:2;
        hits.push({kind,id,order});
      }
    }
    return hits.sort((a,b)=>a.order-b.order);
  }
  const tier = (kind,id) => tiers[kind][id] || '—';
  const rank = (kind,id) => positions[kind][id];
  function setupData() {
    const model = siteRanks(data);
    const sorted = (kind, ids) => ids.sort((a,b) => entry(kind,b).wr - entry(kind,a).wr);
    lists = {champ:sorted('champ',Object.keys(data.champs)), aug:sorted('aug',model.aug.map(a=>a.id))};
    tiers = {champ:{}, aug:Object.fromEntries(model.aug.map(a=>[a.id,a.tier]))};
    positions = {champ:{},aug:{}};
    index = {champ:{},aug:{}};
    for (const kind of ['champ','aug']) {
      lists[kind].forEach((id,i) => {
        const a = entry(kind,id);
        if (kind === 'champ') tiers.champ[id] = model.champ(a.wr);
        positions[kind][id] = i + 1;
        index[kind][id] = [gameString(kind === 'champ' ? 'champs' : 'augs',id),a.name_zh,a.name_en,a.alias,kind === 'champ' ? cn.champs[id] : cn.augs[id]?.n]
          .filter(Boolean).map(normalize).join('|');
      });
    }
  }
  const net = async path => {
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 12000);
    try {
      const response = await fetch(path,{cache:'no-store',signal:controller.signal});
      if (!response.ok) throw Error(response.status);
      return await response.json();
    } finally { clearTimeout(timer); }
  };
  class EditionChanged extends Error {}
  const livePath = path => (android ? './live/' : '/') + path;
  const fetchIndex = () => net(livePath('api/tier-list.json'));
  // Each live snapshot owns its own small cache. Never reuse promises after a
  // refresh or keep rejected requests that would make "retry" ineffective.
  function onlineSession() {
    return {files:new Map(), checked:Date.now(), pending:null};
  }
  let session=onlineSession();
  async function checkEdition(snapshot,source) {
    if (Date.now()-source.checked < 300000) return;
    source.pending ??= fetchIndex().then(index=>{
      if (index.detailVersion!==snapshot.detailVersion) throw new EditionChanged();
      source.checked=Date.now();
    }).finally(()=>{source.pending=null;});
    await source.pending;
  }
  async function loadShard(path,snapshot,source) {
    const local = snapshot === window.bundled.data;
    const detail = window.previewShards ? window.previewShards[path.slice(2)]
      : await net(local ? path : livePath(path.slice(2)));
    // The public champion files have no revision. Check their rows against the
    // index too, since a CDN can still serve an older file during publication.
    if (!local && !detail.detailVersion) {
      const cid = /^\.\/api\/champions\/(\d+)\.json$/.exec(path)?.[1];
      const top = snapshot.champs[cid]?.top;
      if (!top || !Object.values(top).some(rows=>rows.length) || !Object.entries(top).every(([rarity, rows]) =>
          rows.every((row,i) => Object.entries(row).every(([key,value]) =>
            detail.top?.[rarity]?.[i]?.[key] === value)))) throw new EditionChanged();
      await checkEdition(snapshot,source);
    } else if (detail.detailVersion !== snapshot.detailVersion) throw new EditionChanged();
    return detail;
  }
  function shard(path,parse) {
    if (data===window.bundled.data) return loadShard(path,data,session).then(parse);
    const {files}=session;
    if (files.has(path)) return files.get(path);
    const request=loadShard(path,data,session).then(parse).catch(error=>{
      if (files.get(path)===request) files.delete(path);
      throw error;
    });
    if (files.size>=24) files.delete(files.keys().next().value);
    files.set(path,request);
    return request;
  }
  const ui = () => ({data,cn,lang,t,tr,name,spellName,gameString,webUrl,patchTerm,htmlLang:htmlLang(),normalize,matchItem,simplify,img,icon,esc,pct,open:openDetail,tier,rank,toast,match,shard,EditionChanged,
    reloadBundled:!android && data===window.bundled.data});
  let toastTimer;
  function toast(message) {
    const toast = $('#toast');
    toast.textContent = message;
    toast.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(()=>toast.classList.remove('on'),1800);
  }
  const attrs = (kind,id) => `data-kind="${kind}" data-id="${id}"`;
  function nativeRow(key) {
    const [kind,id]=key.split(':'), a=entry(kind,id);
    const path=kind==='champ' ? portrait(id) : a.icon;
    return {key,name:name(kind,id),wr:pct(a.wr),saved:saved.has(key),
      icon:new URL(path,location.href).href,
      terms:[gameString(kind === 'champ' ? 'champs' : 'augs',id),a.name_zh,a.name_en,a.alias,index[kind][id]].filter(Boolean).join('|')};
  }
  function nativeSheet(mode,key) {
    if (!ios || mode==='settings') return false;
    try {
      const body = mode==='quick' ? {row:nativeRow(key)} :
        {recent,rows:['champ','aug'].flatMap(k=>lists[k].map(id=>nativeRow(k+':'+id)))};
      ios.postMessage({action:mode,theme,lang,...body});
      return true;
    } catch { return false; }
  }
  if (ios) window.arammetaAction=(action,key)=>{
    if (busy || panel.open || !/^(champ|aug):\d+$/.test(key)) return;
    const [kind,id]=key.split(':');
    if (!entry(kind,id)) return;
    if (action==='open') openDetail(kind,id);
    if (action==='star') toggle(key);
  };
  function row(kind,id,num = null,stat = null,sub = '') {
    const a = entry(kind,id);
    const meta = sub || (kind === 'champ' ? a.tags.map(r=>roles()[r]).filter(Boolean).join(' · ') : roles()[a.rarity]);
    return `<button class="record" data-do="open" ${attrs(kind,id)}>
      ${num != null ? `<span class="number">${num}</span>` : ''}
      ${img(kind,id,42)}
      <span class="row-info"><strong>${esc(name(kind,id))}</strong><small>${esc(meta)}</small></span>
      ${stat ?? `<span class="level">${tier(kind,id)}</span><b>${pct(a.wr)}</b>`}
    </button>`;
  }
  function topBar() {
    const text = title();
    toolbar.innerHTML = (active === 0 ? `<button data-tab="0" class="logo" aria-label="arammeta"></button>` :
      `<h1>${esc(headerTitle(active))}</h1>`) +
      (active>0 && active<4 ? `<button class="patch" data-do="notes" aria-label="${esc(patchLabel())} ${esc(patchNumber())}">${esc(patchNumber())} ${icon('chevron',14)}</button>` :
       `<button class="find" data-do="search" aria-label="${esc(searchText())}">${icon('search',19)}<span>${esc(searchText())}</span></button>`) + `
       <button class="square" data-do="settings" aria-label="${esc(tr('common.settings','設定','设置','Settings'))}">${icon('settings')}</button>`;
    nav.setAttribute('aria-label',tr('nav.main','主導覽','主导航','Main'));
    nav.innerHTML = text.map((label,i) => `<button data-tab="${i}" ${i===active?'aria-current="page"':''}>
      ${icon(['home','champ','aug','destiny','star'][i],24)}<span>${esc(label)}</span></button>`).join('');
  }
  function home(root) {
    const shifts = data.patchChanges;
    const groups = [lists.champ.slice(0,5), ...[shifts.heroRisers, shifts.heroFallers]
      .map(group=>(group || []).map(a=>String(a.id)).filter(id=>data.champs[id]).slice(0,5))];
    const choices = groups[segment];
    const id = choices[feature] || choices[0], hero = data.champs[id];
    const labels = [tr('home.topFive','勝率前五','胜率前五','Top five'), tr('home.risers','漲幅','涨幅','Risers'), tr('home.fallers','跌幅','跌幅','Fallers')];
    const art = `assets/home/${id==='10'?'kayle':id}.webp`;
    const delta = key => (segment === 1 ? shifts.heroRisers : shifts.heroFallers).find(e=>String(e.id)===key).delta;
    const change = key => (delta(key)>0?'+':'') + (delta(key)*100).toFixed(1);
    const changeText = key => change(key) + tr('common.pp',' 個百分點',' 个百分点',' pp');
    const label = [wr(),labels[1],labels[2]][segment];
    const top = ['kPrismatic','kGold','kSilver'].flatMap(rarity=>hero.top[rarity]?.slice(0,1) || []);
    const heroName = esc(name('champ',id));
    root.innerHTML = `<div class="home">
      <section class="spotlight">
        <div class="hero-top">
        <button class="cover" data-do="open" ${attrs('champ',id)}>
          <img class="art" src="${asset(art)}" alt="" draggable="false">
          <span class="eyebrow">${esc(tr('home.rankEyebrow','{label}第 {rank} 名','{label}第 {rank} 名','{label} #{rank}',{label,rank:feature+1}))}${segment?' · '+esc(window.mobilePatch.displayPatch(shifts.baselinePatch))+' → '+esc(patchNumber()):''}</span>
          <span class="hero-name">${heroName}</span>
          <span class="hero-rate">${pct(hero.wr)}${segment ? `<small>${esc(changeText(id))}</small>` : ''}</span>
          <span class="go">${esc(tr('common.champGuide','英雄攻略','英雄攻略','Champion guide'))} ${icon('arrow',18)}</span>
        </button>
        <button class="patch-link" data-do="notes">${esc(patchLabel())} ${esc(patchNumber())} ${icon('chevron',14)}</button>
        </div>
        <div class="leaders">
          <div class="switcher">${labels.map((text,i)=>`<button data-segment="${i}" aria-pressed="${segment===i}" ${groups[i].length?'':'disabled'}>${esc(text)}</button>`).join('')}
            <button data-tab="1">${esc(tr('home.allChampions','英雄榜','英雄榜','All'))} ${icon('chevron',15)}</button></div>
          <div class="picks">${choices.map((key,i)=>`<button data-feature="${i}" ${attrs('champ',key)} aria-pressed="${key===id}" aria-label="${esc(name('champ',key))} ${esc(segment ? changeText(key) : pct(data.champs[key].wr))}">
            <span class="pick-face">${img('champ',key,48)}</span><b>${segment ? change(key) : pct(data.champs[key].wr)}</b></button>`).join('')}</div>
        </div>
      </section>
      <div class="section-title"><h2>${esc(tr('home.bestAugments','推薦增幅','推荐强化','Best augments'))}</h2>
        <button data-do="open" ${attrs('champ',id)}>${heroName} ${icon('chevron',17)}</button></div>
      ${top.map(a=>row('aug',a.id,null,`<b>${pct(a.wr)}</b>`)).join('')}
      <div class="section-title"><h2>${esc(tr('home.popularAugments','熱門增幅','热门强化','Popular augments'))}</h2>
        <button data-tab="2">${esc(tr('common.all','全部','全部','All'))} ${icon('chevron',17)}</button></div>
      ${lists.aug.slice().sort((a,b)=>data.augs[b].pick-data.augs[a].pick).slice(0,5)
        .map((key,i)=>row('aug',key,i+1,`<b>${pct(data.augs[key].pick)}</b>`,tr('common.pick','選用率','选用率','Pick rate'))).join('')}
    </div>`;
  }

  const empty = () => `<p class="empty">${esc(tr('common.noMatches','找不到符合的結果','没有符合的结果','No matches'))}</p>`;
  function field(label,value='') {
    return `<div class="input-wrap">${icon('search',20)}<input type="search" autocomplete="off" autocapitalize="none" enterkeyhint="search"
      spellcheck="false" aria-label="${esc(label)}" placeholder="${esc(label)}" value="${esc(value)}">
      <button class="square" data-do="clear" aria-label="${esc(tr('common.clear','清除','清除','Clear'))}" ${value?'':'hidden'}>${icon('close',18)}</button></div>`;
  }
  function board(root,kind) {
    const champion = kind === 'champ', labels = roles();
    const keys = champion ? ['','Fighter','Mage','Assassin','Marksman','Tank','Support'] : ['','kPrismatic','kGold','kSilver'];
    const placeholder = champion ? tr('common.findChampion','搜尋英雄','搜索英雄','Find champion') : tr('common.findAugment','搜尋增幅','搜索强化','Find augment');
    root.innerHTML = `<div class="board-head">
      <div class="board-tools">${field(placeholder,queries[kind])}
        <button data-do="sort">${icon('sort',18)} ${esc(sorts[kind]==='wr'?wr():tr('common.pick','選用率','选用率','Pick rate'))}</button>
      </div>
      <div class="chips" data-no-swipe>${keys.map(key=>`<button data-filter="${key}" aria-pressed="${filters[kind]===key}">${esc(labels[key] || tr('common.all','全部','全部','All'))}</button>`).join('')}</div>
      </div><div class="board-list"></div>`;
    const input = $('input',root);
    input.onkeydown=e=>{
      if (e.key==='Enter' && !e.isComposing && input.value.trim()) {
        e.preventDefault();
        $('.board-list .record',root)?.click();
      }
    };
    input.oninput = () => {
      queries[kind] = input.value;
      $('[data-do="clear"]',root).hidden = !input.value;
      renderRows();
    };
    function renderRows() {
      const list = lists[kind].filter(id=>{
        const a = entry(kind,id);
        const ok = !filters[kind] || (champion ? a.tags.includes(filters[kind]) : a.rarity === filters[kind]);
        return ok && match(kind,id,queries[kind]);
      });
      const pick = sorts[kind] === 'pick';
      if (pick) list.sort((a,b)=>data.augs[b].pick-data.augs[a].pick);
      $('.board-list',root).innerHTML = list.map((id,i)=>row(kind,id,i+1,
        pick ? `<b>${pct(data.augs[id].pick)}</b>` : null)).join('') || empty();
      root.parentElement.scrollTop=0;
    }
    if (champion) $('[data-do="sort"]',root).replaceWith(Object.assign(document.createElement('b'),{textContent:wr()}));
    $('.chips',root).onclick = e => {
      const button = e.target.closest('button');
      if (!button) return;
      filters[kind] = button.dataset.filter;
      for (const chip of button.parentNode.children) chip.setAttribute('aria-pressed',chip===button);
      button.scrollIntoView({block:'nearest',inline:'nearest'});
      renderRows();
    };
    renderRows();
    $('.chips [aria-pressed="true"]',root).scrollIntoView({block:'nearest',inline:'nearest'});
  }
  function records(keys) {
    return keys.map(key=>key.split(':')).filter(([k,id])=>entry(k,id)).map(([k,id])=>row(k,id)).join('');
  }
  function collection(root) {
    root.innerHTML = `<div class="collection">
      <button class="draft-link" data-do="draft">${icon('draft')}${esc(tr('common.draftTeam','組隊試算','组队试算','Draft team'))}${icon('chevron',17)}</button>
      <h2>${esc(tr('common.favorites','我的收藏','我的收藏','Favorites'))}</h2>
      ${records([...saved]) || `<div class="empty">${icon('star',32)}${esc(tr('saved.empty','長按英雄或增幅，加入收藏','长按英雄或强化，加入收藏','Hold a champion or augment to save it'))}<button data-tab="1">${esc(tr('saved.browseChamps','瀏覽英雄','浏览英雄','Browse champions'))} ${icon('arrow',18)}</button></div>`}
      ${recent.length ? `<h2>${esc(tr('common.recent','最近看過','最近看过','Recent'))}</h2>${records(recent)}`:''}</div>`;
  }
  const views = [home,root=>board(root,'champ'),root=>board(root,'aug'),root=>Destiny.render(root,ui()),collection];
  function prepare(n) {
    const page=pages.children[n];
    if (page.firstChild) return page;
    const content = document.createElement('div');
    content.className='content';
    page.append(content);
    views[n](content);
    return page;
  }
  function select(n,fromSwipe=false) {
    if (!fromSwipe) {
      // A tap wins over any unfinished swipe animation, including a snap-back.
      for (const page of pages.children) {
        page.getAnimations().forEach(animation=>animation.cancel());
        page.classList.remove('moving');
        page.style.removeProperty('transform');
      }
    }
    if (n === active) {
      pages.children[n].scrollTo({top:0,behavior:reduced.matches?'instant':'smooth'});
      return;
    }
    document.activeElement.blur();
    active = n;
    for (const [i,page] of [...pages.children].entries()) {
      page.inert = i!==n;
      page.classList.toggle('visible',i===n);
    }
    prepare(n);
    topBar();
  }
  function redraw() {
    document.documentElement.lang=htmlLang();
    topBar();
    pages.innerHTML=views.map((_,i)=>`<section class="scroll page${i===active?' visible':''}" aria-label="${esc(title()[i])}" ${i===active?'':'inert'}></section>`).join('');
    prepare(active);
  }
  function setTheme() {
    document.documentElement.dataset.theme=theme;
    $('meta[name="theme-color"]').content=theme==='light'?'#f7f8fa':'#101115';
  }

  // A detail keeps its own scroll container and selected tab while another is on top.
  const layers = [];
  const top = () => layers.at(-1)?.node || main;
  const depth = () => layers.length + Number(panel.open);
  let busy=false, sheet='', opener, openingSheet=false;
  const starLabel = key => saved.has(key) ? tr('common.removeFavorite','取消收藏','取消收藏','Remove favorite') : tr('common.saveFavorite','加入收藏','加入收藏','Save favorite');
  const layerHeading = kind => kind==='notes'?patchLabel()+' '+patchNumber():kind==='draft'?tr('common.draftTeam','組隊試算','组队试算','Draft team'):kind==='champ'?tr('common.champGuide','英雄攻略','英雄攻略','Champion guide'):tr('common.augDetails','增幅詳情','强化详情','Augment details');
  function updateStars() {
    for (const button of stack.querySelectorAll('[data-star]')) {
      button.setAttribute('aria-pressed', saved.has(button.dataset.star));
      button.setAttribute('aria-label', starLabel(button.dataset.star));
    }
    const page=pages.children[4];
    if (page?.firstChild) collection(page.firstChild);
  }
  function refreshLayerChrome(node,key) {
    const kind=key.split(':')[0];
    const backBtn=$('[data-do="back"]',node);
    if (backBtn) backBtn.setAttribute('aria-label',tr('common.back','返回','返回','Back'));
    const h1=$('h1',node);
    if (h1) h1.textContent=layerHeading(kind);
    const starBtn=$('[data-star]',node);
    if (starBtn) {
      starBtn.setAttribute('aria-pressed', saved.has(key));
      starBtn.setAttribute('aria-label', starLabel(key));
    }
  }
  function toggle(key) {
    if (saved.has(key)) saved.delete(key); else saved.add(key);
    save('saved',[...saved]);
    updateStars();
    toast(saved.has(key) ? tr('common.savedToast','已加入收藏','已加入收藏','Saved') : tr('common.removedToast','已取消收藏','已取消收藏','Removed'));
  }
  function push() { history.pushState({mobile:depth()},''); }
  function animate(node, from, to) {
    if (!reduced.matches) node.animate([{transform:from},{transform:to}],{duration:190,easing:'cubic-bezier(.2,.8,.25,1)'});
  }
  function renderLayer(node,key) {
    const root=$('.details',node);
    if (key==='notes:patch') {
      window.mobilePatch.render(root,ui());
    } else if (key==='draft:team') {
      const content=document.createElement('div');
      root.replaceChildren(content);
      Draft.render(content,ui());
    } else {
      const [kind,id]=key.split(':');
      Detail.render(root,kind,id,ui());
    }
  }
  function openDetail(kind,id) {
    const tool=kind==='draft' || kind==='notes';
    if (busy || (!tool && !entry(kind,id))) return;
    const key=kind+':'+id;
    const replace=panel.open;
    if (replace) hideSheet();
    if (layers.at(-1)?.key===key) {if(replace)history.back();return;}
    const node = document.createElement('section');
    node.className='layer';
    const heading = layerHeading(kind);
    node.innerHTML=`<header><button class="square" data-do="back" aria-label="${esc(tr('common.back','返回','返回','Back'))}">${icon('back',24)}</button>
      <h1>${esc(heading)}</h1>${tool?'<span class="square"></span>':`<button class="square" data-star="${key}">${icon('star',23)}</button>`}</header><div class="scroll details"></div>`;
    const origin=document.activeElement;
    origin.blur();
    top().inert=true;
    stack.append(node);
    layers.push({key,node,origin});
    if (!replace) push();
    if (!tool) {
      recent=[key,...recent.filter(k=>k!==key)].slice(0,12);
      save('recent',recent);
      updateStars();
    }
    renderLayer(node,key);
    $('button',node).focus({preventScroll:true});
    animate(node,'translateX(26%)','none');
  }
  function back() {
    if (openingSheet) {
      cancelGesture();
      if (openingSheet) hideSheet();
      return;
    }
    if (!busy && depth()) {busy=true;history.back();}
  }
  function hideSheet(animateOut=false) {
    openingSheet=false;
    panel.getAnimations().forEach(animation=>animation.cancel());
    if (animateOut && !reduced.matches) {
      busy=true;
      const side=sheet==='settings';
      const target=side?'translateX(-100%)':'translateY(36px) scale(.96)';
      const out=panel.animate([{transform:getComputedStyle(panel).transform,opacity:1},
        {transform:target,opacity:0}],{duration:150,easing:'ease-in',fill:'forwards'});
      out.onfinish=out.oncancel=()=>{
        out.oncancel=out.onfinish=null;
        busy=false;
        hideSheet();
      };
      return;
    }
    panel.close();
    panel.replaceChildren();
    panel.removeAttribute('style');
    sheet='';
    if(opener?.isConnected) opener.focus({preventScroll:true});
  }
  window.addEventListener('popstate',e=>{
    cancelGesture();
    busy=false;
    const n=Math.max(0,e.state?.mobile || 0);
    if (n>depth()) {history.replaceState({mobile:depth()},'');return;}
    if (panel.open && n<depth()) hideSheet(true);
    while (layers.length>n) {
      const {node,origin}=layers.pop();
      const from=getComputedStyle(node).transform;
      if (reduced.matches || layers.length>n) node.remove();
      else {
        node.inert=true;
        node.style.pointerEvents='none';
        const slide=node.animate([{transform:from},{transform:'translateX(100%)'}],
          {duration:165,easing:'cubic-bezier(.22,.7,.35,1)'});
        slide.onfinish=slide.oncancel=()=>node.remove();
      }
      top().inert=false;
      if (origin?.isConnected) origin.focus({preventScroll:true});
      if (!reduced.matches && !layers.length && from==='none') animate(main,'translateX(-4%)','none');
    }
  });
  history.replaceState({mobile:0},'');
  let updateAvailable=false;
  let registration;
  const idleHome=()=>!panel.open && !layers.length && active===0 && !busy;
  function notifyUpdate() {
    if (updateAvailable) return;
    offerUpdate();
    toast(tr('settings.updateReady','新版已就緒，可從設定重新載入','新版已就绪，可从设置重新加载','Update ready. Reload from Settings.'));
  }
  function releaseReady(worker) {
    if (!navigator.serviceWorker.controller || !worker) return;
    if (idleHome()) worker.postMessage('activate-update');
    else notifyUpdate();
  }
  function checkRelease() {
    if (registration?.waiting) releaseReady(registration.waiting);
    else if (registration && !registration.installing) registration.update().catch(()=>{});
  }
  const reloadLabel=()=>tr('settings.reloadApp','更新並重新載入','更新并重新加载','Update and reload');
  function offerUpdate() {
    updateAvailable=true;
    const reload=$('.settings [data-do="reload"]',panel);
    if (reload) reload.hidden=false;
  }
  function settings() {
    const appleInstall=hosted && !ios && !navigator.standalone &&
      (/iPhone|iPad/.test(navigator.userAgent) || navigator.platform==='MacIntel' && navigator.maxTouchPoints>1);
    const options = (group,now,pairs) => `<div class="options">${pairs.map(([key,label])=>`<button data-${group}="${key}" aria-pressed="${now===key}">${esc(label)}</button>`).join('')}</div>`;
    const langGrid = `<div class="lang-options" role="group" aria-label="${esc(tr('settings.language','語言','语言','Language'))}">${i18n.LANGUAGES.map(item=>
      `<button data-lang="${esc(item.id)}" lang="${esc(item.htmlLang)}" aria-pressed="${lang===item.id}"${item.ariaLabel?` aria-label="${esc(item.ariaLabel)}"`:''}>${esc(item.label)}</button>`).join('')}</div>`;
    const links = [
      ['wrapped/',tr('settings.myStats','個人戰績','个人战绩','My stats')],
      ['column/',tr('settings.guides','攻略專欄','攻略专栏','Guides')],['',tr('settings.fullSite','完整網站','完整网站','Full site')]
    ];
    return `<div class="settings">
      <button class="draft-link notes-link" data-do="notes">${esc(patchLabel())} ${esc(patchNumber())} ${icon('chevron',18)}</button>
      ${options('theme',theme,[['dark',tr('settings.dark','深色','深色','Dark')],['light',tr('settings.light','淺色','浅色','Light')]])}
      ${langGrid}
      ${appleInstall?`<h3>${esc(tr('settings.addToHome','加入主畫面','添加到主屏幕','Add to Home Screen'))}</h3>
        <p>${esc(tr('settings.addToHomeBody','在 Safari 點「分享」→「加入主畫面」，開啟「打開為網頁 App」後點「加入」。','在 Safari 点“分享”→“添加到主屏幕”，开启“作为网页 App 打开”后点“添加”。','In Safari, tap Share → Add to Home Screen. Turn on Open as Web App, then tap Add.'))}</p>`:''}
      <h3>${esc(tr('settings.more','更多','更多','More'))}</h3>
      <button class="draft-link" data-do="draft">${esc(tr('common.draftTeam','組隊試算','组队试算','Draft team'))}${icon('chevron',17)}</button>
      ${links.map(([path,label])=>`<a href="${esc(webUrl(path))}" target="_blank" rel="noopener noreferrer">${esc(label)}${icon('external',18)}</a>`).join('')}
      <p class="edition">Mayhem · ${esc(patchNumber())}<span>${esc(data.detailVersion.slice(0,8).replace(/(\d{4})(\d{2})(\d{2})/,'$1/$2/$3'))}</span></p>
      ${live?`<button data-do="refresh">${esc(tr('settings.refreshData','更新資料','更新数据','Refresh data'))}</button>
        ${hosted?`<button data-do="reload" ${updateAvailable?'':'hidden'}>${esc(reloadLabel())}</button>`:''}
        ${data!==window.bundled.data?`<button data-do="offline">${esc(tr('settings.useOffline','切回離線資料','切回离线数据','Use offline data'))}</button>`:''}
        <div role="status"></div>`:''}
    </div>`;
  }
  async function setLanguage(next, restoreFocus) {
    next = i18n.normalizeLang(next);
    const seq = ++langSeq;
    if (!i18n.hasLoaded(next)) {
      const result = await i18n.load(next);
      if (seq !== langSeq) return;
      if (!result.ok) {
        toast(tr('common.localeLoadFailed','無法載入語言包，暫時顯示英文。','无法加载语言包，暂时显示英文。','Could not load language pack. Showing English.'));
        return;
      }
    }
    wantedLang = next;
    save('lang', next);
    if (sharedLanguage && hosted) {
      const url = new URL(location.href);
      if (i18n.isExtra(next)) url.searchParams.set('lang', next);
      else url.searchParams.delete('lang');
      history.replaceState(history.state, '', url);
    }
    lang = next;
    setupData();
    redraw();
    for (const {node,key} of layers) {
      refreshLayerChrome(node,key);
      renderLayer(node,key);
    }
    if (panel.open && sheet === 'settings') {
      fillSheet('settings');
      if (restoreFocus) $(`[data-lang="${lang}"]`,panel)?.focus();
    }
  }
  async function reloadApp(button) {
    if (!initialController || initialController !== navigator.serviceWorker.controller) return location.reload();
    button.disabled=true;
    const status=panel.contains(button) && $('[role="status"]',panel);
    if (status) status.textContent=tr('settings.updating','更新中…','更新中…','Updating…');
    let done=false;
    const reload=()=>{
      if (done) return;
      done=true;
      clearTimeout(timeout);
      location.reload();
    };
    const failed=()=>{
      if (done) return;
      if (initialController !== navigator.serviceWorker.controller) return reload();
      done=true;
      clearTimeout(timeout);
      navigator.serviceWorker.removeEventListener('controllerchange',reload);
      button.disabled=false;
      const msg=tr('settings.updateNotReady','新版尚未就緒，請稍後重試','新版尚未就绪，请稍后重试','Update not ready. Try again shortly.');
      if (status) status.textContent=msg;
      else toast(msg);
    };
    const timeout=setTimeout(failed,30000);
    navigator.serviceWorker.addEventListener('controllerchange',reload,{once:true});
    try {
      const reg=await navigator.serviceWorker.getRegistration();
      if (!reg.waiting && !reg.installing) await reg.update();
      if (initialController !== navigator.serviceWorker.controller) return reload();
      const worker=reg.waiting || reg.installing;
      if (!worker) {
        if (reg.active?.state!=='activating') failed();
        return;
      }
      const activate=()=>{
        if (done) return;
        if (worker.state==='installed') worker.postMessage('activate-update');
        if (worker.state==='redundant') failed();
      };
      worker.addEventListener('statechange',activate);
      activate();
    } catch { failed(); }
  }
  let refreshing=false;
  async function refresh(button,auto=false) {
    if (refreshing) return;
    if (!auto && button?.dataset.do!=='offline') checkRelease();
    if (!live) {
      toast(tr('settings.offlinePreview','離線預覽，使用隨附資料','离线预览，使用随附数据','Offline preview · bundled data'));
      return;
    }
    const settings = !!button && panel.contains(button);
    const status = settings ? $('[role="status"]',panel) : button && $('p',button.closest('.d-status'));
    const report = text => {
      if (status) status.textContent=text;
      else if (!auto) toast(text);
    };
    const original = data;
    const offline = button?.dataset.do==='offline';
    const controls = settings ? panel.querySelectorAll('[data-do="refresh"],[data-do="offline"]') : button?[button]:[];
    refreshing=true;
    controls.forEach(control=>control.disabled=true);
    if (status) status.textContent=tr('settings.updating','更新中…','更新中…','Updating…');
    let applying=false;
    try {
      const bundled=window.bundled.data;
      const next=offline ? bundled : await fetchIndex();
      if ((button && (!button.isConnected || (!settings && !top().contains(button)))) ||
          (!button && panel.open) || (auto && document.activeElement?.matches('input')) || busy) return;
      if ((!button || settings) && next.detailVersion===original.detailVersion) {
        session.checked=Date.now();
        report(tr('settings.upToDate','資料已是最新','数据已是最新','Data is up to date'));
        return;
      }
      if (!next.draftModel || !next.patchChanges || typeof next.detailVersion!=='string' ||
          !next.detailVersion || !Array.isArray(next.augmentShardIds) ||
          next.augmentShardIds.some(id=>!Number.isInteger(id) || !next.augs[id]) ||
          Object.keys(next.champs).length!==Object.keys(bundled.champs).length ||
          Object.keys(next.augs).length!==Object.keys(bundled.augs).length ||
          Object.keys(next.itemLut).some(id=>!bundled.itemLut[id]) ||
          Object.keys(next.champs).some(id=>!bundled.champs[id]) ||
          Object.keys(next.augs).some(id=>next.augs[id].icon!==bundled.augs[id]?.icon)) throw new EditionChanged();
      applying=true;
      data=next;
      setupData();
      session=onlineSession();
      const scroll=pages.children[active].scrollTop;
      if (!next.patchChanges[segment===1?'heroRisers':'heroFallers']?.[feature] && segment) feature=segment=0;
      redraw();
      pages.children[active].scrollTop=scroll;
      if (settings) back();
      else for (const {node,key} of layers) renderLayer(node,key);
      if (!auto) toast(offline?tr('settings.usingOffline','已切回離線資料','已切回离线数据','Using offline data'):tr('settings.updated','已更新','已更新','Updated'));
      if (!auto && ios) ios.postMessage({action:'haptic',style:'success'});
    } catch (error) {
      if (hosted && error instanceof EditionChanged) {
        offerUpdate();
        if (button && !settings) {
          button.dataset.do='reload';
          button.textContent=reloadLabel();
        }
        report(button?tr('settings.needAppUpdate','需更新 App，已保留原資料','需更新 App，已保留原数据','An app update is needed. Data kept.'):
          tr('settings.needAppUpdateShort','請到設定更新 App','请到设置更新 App','Update the app in Settings'));
        if (settings) status.scrollIntoView({block:'nearest'});
        return;
      }
      if (applying) {
        data=original;
        session=onlineSession();
        setupData();
        redraw();
      }
      report(tr('settings.updateFailed','無法更新，已保留原資料','无法更新，已保留原数据','Could not update. Previous data kept.'));
    } finally {
      refreshing=false;
      controls.forEach(control=>control.disabled=false);
    }
  }

  function fitSearch() {
    const viewport=window.visualViewport;
    if (!viewport || Math.abs(viewport.scale-1)>.01) return;
    if (sheet!=='search') {
      phone.style.maxHeight=viewport.height+'px';
      return;
    }
    panel.style.setProperty('--visible-height',viewport.height+'px');
    panel.style.setProperty('--keyboard',Math.max(0,innerHeight-viewport.height-viewport.offsetTop)+'px');
  }
  window.visualViewport?.addEventListener('resize',fitSearch);
  window.visualViewport?.addEventListener('scroll',fitSearch);
  function fillSheet(mode, key) {
    sheet=mode;
    panel.className=mode;
    const [kind,id] = (key || '').split(':');
    const heading = mode==='settings' ? tr('common.settings','設定','设置','Settings') : mode==='search' ? tr('common.quickSearch','快速搜尋','快速搜索','Quick search') : name(kind,id);
    panel.setAttribute('aria-label',heading);
    const lead = mode==='quick' ? img(kind,id,54) : '';
    const meta = mode==='quick' ? `<small>${tier(kind,id)} · ${esc(wr())} ${pct(entry(kind,id).wr)}</small>` : '';
    panel.innerHTML=`<div class="grip"><div class="handle"></div><div class="sheet-head">
      ${lead}<h2>${esc(heading)}${meta}</h2><button class="square" data-do="back" aria-label="${esc(closeText())}">${icon('close',18)}</button>
    </div></div>`;
    if (mode==='settings') {
      panel.insertAdjacentHTML('beforeend',`<div class="scroll">${settings()}</div>`);
    } else if(mode==='search') {
      fitSearch();
      panel.insertAdjacentHTML('beforeend',field(tr('common.searchChampAug','輸入英雄或增幅名稱','输入英雄或强化名称','Champion or augment'))+
        '<div class="scroll results"></div>');
      const input = $('input',panel);
      const results = $('.results',panel);
      input.onkeydown=e=>{
        if (e.key==='Enter' && !e.isComposing && input.value.trim()) {
          e.preventDefault();
          $('.record',results)?.click();
        }
      };
      input.oninput = () => {
        const q=input.value.trim();
        $('[data-do="clear"]',panel).hidden=!input.value;
        const rows = q ? matches(q).map(({kind,id})=>row(kind,id)).join('') :
          (recent.length ? `<h3>${esc(tr('common.recent','最近看過','最近看过','Recent'))}</h3>${records(recent)}` :
          `<h3>${esc(tr('home.topFive','勝率前五','胜率前五','Top five'))}</h3>${lists.champ.slice(0,5).map(id=>row('champ',id)).join('')}`);
        results.innerHTML=rows || empty();
        results.scrollTop=0;
      };
      input.oninput();
    } else {
      panel.insertAdjacentHTML('beforeend',`<div class="actions">
        <button data-star="${key}" aria-pressed="${saved.has(key)}">${icon('star')}${esc(starLabel(key))}</button>
        <button data-do="open" ${attrs(kind,id)}>${icon('arrow')}${esc(tr('common.viewDetails','查看詳情','查看详情','View details'))}</button></div>`);
    }
  }
  function show(mode,key,drag=false) {
    if (panel.open || busy) return;
    if (!drag && nativeSheet(mode,key)) return;
    opener=document.activeElement;
    fillSheet(mode,key);
    openingSheet=drag;
    panel.showModal();
    if (!drag) {
      push();
      if (mode==='search') $('input',panel).focus();
      animate(panel,mode==='settings'?'translateX(-100%)':'translateY(32px) scale(.97)','none');
    }
  }
  panel.addEventListener('cancel',e=>{e.preventDefault();back();});
  panel.addEventListener('click',e=>{
    const r=panel.getBoundingClientRect();
    if (e.target===panel && (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)) back();
  });
  phone.addEventListener('click',e=>{
    const button=e.target.closest('button');
    if(!button || busy || (openingSheet && button.dataset.do!=='back')) return;
    const d=button.dataset;
    if ('tab' in d && button.closest('#main')) return select(+d.tab);
    if ('segment' in d || 'feature' in d) {
      segment=Number(d.segment ?? segment);
      feature=Number(d.feature ?? 0);
      const root=pages.firstChild.firstChild;
      home(root);
      // Replacing the buttons loses keyboard focus. Touch selection needs no focus transfer.
      if (e.detail===0) {
        const target=d.segment!==undefined ? `[data-segment="${segment}"]` : `[data-feature="${feature}"]`;
        $(target,root)?.focus({preventScroll:true});
      }
      return;
    }
    if (d.lang) {
      setLanguage(d.lang, e.detail===0);
      return;
    }
    if (d.theme) {
      theme=d.theme;save('theme',theme);setTheme();
      fillSheet('settings');
      if (e.detail===0) $(`[data-theme="${theme}"]`,panel)?.focus();
      return;
    }
    if (d.star) {if(panel.open)back();toggle(d.star);return;}
    switch(d.do) {
      case 'open': openDetail(d.kind,d.id);break;
      case 'settings': case 'search':show(d.do);break;
      case 'back':back();break;
      case 'offline':case 'refresh':refresh(button);break;
      case 'notes':openDetail('notes','patch');break;
      case 'draft':openDetail('draft','team');break;
      case 'reload':reloadApp(button);break;
      case 'clear': {
        const input=$('input',button.parentNode);
        input.value=''; input.oninput(); input.focus();break;
      }
      case 'sort':
        sorts.aug=sorts.aug==='wr'?'pick':'wr';
        board(pages.children[2].firstChild,'aug');
        break;
    }
  });
  document.addEventListener('keydown',e=>{
    if (e.key==='Escape' && !panel.open && layers.length) {e.preventDefault();back();}
    if (e.key==='/' && !depth() && e.target.tagName!=='INPUT') {e.preventDefault();show('search');}
  });
  phone.addEventListener('contextmenu',e=>{
    if (e.target.closest('[data-kind]')) e.preventDefault();
  });
  setupData();
  setTheme();
  const bootReady = i18n.isExtra(wantedLang) ? (async () => {
    const result = await i18n.load(wantedLang);
    if (langSeq > 0) return;
    if (!result.ok) {
      lang = 'en';
      redraw();
      toast(tr('common.localeLoadFailed','無法載入語言包，暫時顯示英文。','无法加载语言包，暂时显示英文。','Could not load language pack. Showing English.'));
      return;
    }
    lang = wantedLang;
    if (sharedLanguage) save('lang', lang);
    setupData();
    redraw();
  })() : (redraw(), Promise.resolve());
  window.attachRefresh({phone,panel,refresh,ios,tr,ready:()=>!busy && !refreshing && !panel.open});
  // The installed snapshot is available offline. Look for newer data on later days.
  bootReady.then(() => {
    if (hosted && data.detailVersion.slice(0,8)<new Date(Date.now()+28800000).toISOString().slice(0,10).replaceAll('-','')) refresh(null,true);
  });
  const cancelGesture = window.attachGestures({
    phone,pages,panel,top,prepare,select,back,reduced,
    active:()=>active, inDetail:()=>layers.length>0, blocked:()=>busy,
    hold:key=>show('quick',key), start:mode=>show(mode,null,true),
    finish:commit=>{
      if (!openingSheet) return;
      if (!commit) return hideSheet();
      if (sheet==='search' && nativeSheet('search')) return hideSheet();
      openingSheet=false;
      push();
      if (sheet==='search') $('input',panel).focus();
    }
  });
  if (!android && location.protocol==='https:' && 'serviceWorker' in navigator) {
    let controller=navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange',()=>{
      const previous=controller;
      controller=navigator.serviceWorker.controller;
      if (!previous || !controller) return;
      if (idleHome()) return location.reload();
      notifyUpdate();
    });
    navigator.serviceWorker.register('./sw.js',{updateViaCache:'none'}).then(value=>{
      registration=value;
      const observe=()=>{
        const worker=value.installing;
        if (worker) worker.addEventListener('statechange',()=>{
          if (worker.state==='installed') releaseReady(worker);
        });
      };
      value.addEventListener('updatefound',observe);
      observe();
      releaseReady(value.waiting);
    }).catch(()=>{});
    document.addEventListener('visibilitychange',()=>{if (!document.hidden) checkRelease();});
  }
})();
