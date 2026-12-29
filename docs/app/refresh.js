// Only take over a downward pull that started at the top of the active list.
window.attachRefresh = function({phone,panel,refresh,ios,tr,ready}) {
  const badge = phone.querySelector('#pull');
  const label = badge.querySelector('span');
  let start, pending=false, suppressTapUntil=0;
  function reset() {
    start=null;
    badge.hidden=true;
    badge.className='';
  }
  function cancel() {
    if (!pending) reset();
  }
  function draw(distance) {
    const armed=distance>=84;
    if (armed && !start.armed && ios) ios.postMessage({action:'haptic',style:'ready'});
    start.armed=armed;
    badge.hidden=false;
    badge.classList.toggle('armed',armed);
    badge.style.setProperty('--amount',Math.min(1,distance/84));
    label.textContent=armed?tr('refresh.release','放開更新','松开更新','Release to refresh'):tr('refresh.pull','下拉更新','下拉更新','Pull to refresh');
  }
  // WebKit can send a click at the original touch point after a slow pull.
  // A fresh touch, even immediately after release, is always intentional.
  phone.addEventListener('click',e=>{
    if (e.detail===0 || performance.now()>=suppressTapUntil) return;
    suppressTapUntil=0;
    e.preventDefault();
    e.stopImmediatePropagation();
  },true);
  phone.addEventListener('touchstart',e=>{
    suppressTapUntil=0;
    cancel();
    if (pending || !ready() || e.touches.length!==1 ||
        e.target.closest('input,textarea,select,[data-no-swipe],dialog')) return;
    const scroller=e.target.closest('.page.visible,.details');
    if (!scroller || scroller.scrollTop>0) return;
    const {clientX:x,clientY:y}=e.touches[0];
    start={x,y,scroller};
  },{passive:true});
  phone.addEventListener('touchmove',e=>{
    if (!start) return;
    if (!ready() || e.touches.length!==1 || start.scroller.scrollTop>0) return cancel();
    const dx=e.touches[0].clientX-start.x;
    const dy=e.touches[0].clientY-start.y;
    if (!start.active) {
      if (Math.hypot(dx,dy)<9) return;
      if (!e.cancelable || dy<=Math.abs(dx)*1.35) return cancel();
      start.active=true;
    }
    if (e.cancelable) e.preventDefault();
    draw(Math.max(0,dy));
  },{passive:false});
  phone.addEventListener('touchend',async e=>{
    if (start?.active) {
      if (e.cancelable) e.preventDefault();
      suppressTapUntil=performance.now()+700;
    }
    if (!start?.armed || !ready() || !start.scroller.isConnected) return cancel();
    start=null;
    pending=true;
    if (document.activeElement?.matches('input')) document.activeElement.blur();
    label.textContent=tr('refresh.refreshing','更新中…','更新中…','Refreshing…');
    badge.className='updating';
    try { await refresh(); }
    finally { pending=false;reset(); }
  },{passive:false});
  phone.addEventListener('touchcancel',cancel);
  window.addEventListener('blur',cancel);
  panel.addEventListener('close',cancel);
};
