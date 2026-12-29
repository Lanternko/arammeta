window.mobilePatch.render = (root,{data,lang,t,tr,name,simplify,esc,img,icon,webUrl,patchTerm}) => {
  const {displayPatch,notes} = window.mobilePatch;
  const patch = displayPatch(data.patch_prefix);
  const changes = notes[patch] || [];
  const isExtra = lang !== 'tw' && lang !== 'cn' && lang !== 'en';
  const local = (zh,en) => {
    const fallback = en ?? zh;
    if (isExtra) return esc(patchTerm(fallback));
    return esc(t(zh,simplify(zh),fallback));
  };
  function change([zh,en,from,to,direction,fromEn,toEn]) {
    const before = from ? `<span class="was">${local(from,fromEn)}</span> → ` : '';
    return `<li><div>${local(zh,en)}</div>${before}<span class="${direction || ''}">${local(to,toEn)}</span></li>`;
  }
  function entry({id,zh,en,changes}) {
    const heading = data.augs[id] ?
      `<button data-do="open" data-kind="aug" data-id="${esc(id)}">${img('aug',id,36)}${esc(name('aug',id))}${icon('chevron',16)}</button>`
      : local(zh,en);
    return `<section><h2>${heading}</h2><ul>${changes.map(change).join('')}</ul></section>`;
  }
  const url = webUrl('changes/');
  root.innerHTML=`<div class="patch-page">
    <a href="${url}" target="_blank" rel="noopener">${esc(tr('patch.compareWeb','查看完整改版比較','查看完整改版对比','Compare patches on the web'))} ${icon('external',16)}</a>
    ${changes.length ? changes.map(entry).join('') : `<p>${esc(tr('patch.unavailable','這個版本的改動尚未收錄，可到網站查看完整比較。','这个版本的改动尚未收录，可到网站查看完整对比。','Notes for this patch are not available in the app yet. See the full comparison on the web.'))}</p>`}
  </div>`;
};
