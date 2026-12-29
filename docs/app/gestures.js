// Leave vertical scrolling and zoom to the OS. Lock the axis only once a drag is clear.
window.attachGestures = function(api) {
  const {phone,pages,panel,reduced} = api;
  // A native fling following a custom swipe would eat the next tap.
  const blockFling=e=>{
    if (e.cancelable && drag?.mode) e.preventDefault();
  };
  let drag, hold, consumed=false;
  const move = (node,x,y=0) => {
    node.style.transform=`translate3d(${x}px,${y}px,0)`;
  };
  function settle(node,x=0,y=0,done=()=>{}) {
    if (!node) return;
    const from=getComputedStyle(node).transform;
    node.getAnimations().forEach(a=>a.cancel());
    node.style.transform='';
    if (reduced.matches) return done();
    const a=node.animate([{transform:from},{transform:`translate(${x}px,${y}px)`}],
      {duration:175,easing:'cubic-bezier(.18,.84,.28,1)'});
    a.onfinish=done;
  }
  function finish(e,cancel=false) {
    phone.removeEventListener('touchmove',blockFling);
    clearTimeout(hold);
    if (!drag || (e && e.pointerId!==drag.id)) return;
    const {mode,progress,dir,current,next,n,velocity,size,when}=drag;
    drag=null;
    if (!mode) return;
    consumed=true;
    const fling=performance.now()-when<90 ? velocity : 0;
    const commit=!cancel && progress>18 && fling>-.25 && (progress>size*.27 || fling>.5);
    if(mode==='page') {
      if (commit) api.select(n,true);
      const leaving=commit ? current : next;
      const arriving=commit ? next : current;
      leaving.classList.add('moving');
      arriving.classList.remove('moving');
      settle(leaving,(commit?dir:-dir)*size,0,()=>leaving.classList.remove('moving'));
      settle(arriving);
    } else if (mode==='tabs') {
      if (commit) {
        n.click();
        move(current,-dir*size*.18);
      }
      settle(current);
    } else if (mode==='back') {
      if (commit) api.back();
      else settle(current);
    } else if(mode==='dismiss') {
      if (commit) api.back();
      else {panel.style.removeProperty('--shade');settle(panel);}
    } else {
      panel.style.removeProperty('--shade');
      if(commit) {settle(panel);api.finish(true);}
      else api.finish(false);
    }
  }
  document.addEventListener('click',e=>{
    if(consumed && e.detail!==0){e.preventDefault();e.stopImmediatePropagation();consumed=false;}
  },true);
  phone.addEventListener('pointerdown',e=>{
    if (!e.isPrimary) {finish(null,true);return;}
    consumed=false;
    if (api.blocked() || e.button!==0 || e.target.closest('input,textarea,select,[data-no-swipe]')) return;
    const grip=e.target.closest('.grip');
    if (panel.open && !grip) return;
    const rect=phone.getBoundingClientRect();
    drag={id:e.pointerId,x:e.clientX-rect.left,y:e.clientY,left:rect.left,size:rect.width,
      bottom:!!e.target.closest('#nav'),grip,when:performance.now(),progress:0,velocity:0};
    phone.addEventListener('touchmove',blockFling,{passive:false});
    const record=e.target.closest('[data-kind][data-id]');
    if (record && !panel.open) {
      hold=setTimeout(()=>{
        if (!drag || drag.mode) return;
        drag=null; consumed=true;
        api.hold(record.dataset.kind+':'+record.dataset.id);
      },475);
    }
  });
  document.addEventListener('pointermove',e=>{
    const d=drag;
    if(!d || e.pointerId!==d.id) return;
    const dx=e.clientX-d.left-d.x, dy=e.clientY-d.y;
    if(!d.mode) {
      if(Math.hypot(dx,dy)<9) return;
      clearTimeout(hold);
      const horizontal=Math.abs(dx)>Math.abs(dy)*1.25;
      const side=panel.classList.contains('settings');
      if(d.grip && (side ? horizontal && dx<0 : dy>0 && !horizontal)) {
        d.mode='dismiss';d.side=side;
      } else if(d.bottom && !horizontal && dy<0) {
        d.mode='search';api.start('search');
      } else if (!horizontal || d.grip) {
        drag=null;return;
      } else if (api.inDetail()) {
        const layer=api.top();
        const tab=layer.querySelector('.d-tab button[aria-pressed="true"]');
        if (tab && (dx<0 || d.x>56)) {
          d.n=dx<0 ? tab.nextElementSibling : tab.previousElementSibling;
          if (!d.n) {drag=null;return;}
          d.mode='tabs';d.dir=Math.sign(dx);
          d.current=layer.querySelector('.d-panel');
        } else {
          if (dx<0) {drag=null;return;}
          d.mode='back';d.current=layer;
        }
        d.current.getAnimations().forEach(a=>a.cancel());
      } else if (dx>0 && (api.active()===0 || d.x<56)) {
        d.mode='settings';d.side=true;api.start('settings');
      } else {
        d.dir=Math.sign(dx);
        d.n=api.active()-d.dir;
        if (d.n<0 || d.n>=pages.children.length) {drag=null;return;}
        d.mode='page';d.current=pages.children[api.active()];d.next=api.prepare(d.n);
        for(const page of pages.children) {
          page.getAnimations().forEach(a=>a.cancel());
          page.classList.toggle('moving',page===d.next);
        }
      }
      if (panel.open) {
        d.size = d.side ? panel.offsetWidth : panel.offsetHeight;
        panel.getAnimations().forEach(a=>a.cancel());
      }
      const target=panel.open ? panel : phone;
      try {
        if (!target.hasPointerCapture(e.pointerId)) target.setPointerCapture(e.pointerId);
      } catch {
        // The OS can take over a pointer between the move and capture.
        finish(e,true);
        return;
      }
    }
    const raw=d.mode==='page'||d.mode==='tabs'?dx*d.dir:d.mode==='back'?dx:
      (d.side?dx:-dy)*(d.mode==='dismiss'?-1:1);
    const now=performance.now(), progress=Math.min(d.size,Math.max(0,raw));
    d.velocity=(progress-d.progress)/Math.max(1,now-d.when);
    d.progress=progress;d.when=now;
    if (d.mode==='page') {
      move(d.current,progress*d.dir);
      move(d.next,(progress-d.size)*d.dir);
    } else if(d.mode==='tabs') move(d.current,progress*d.dir*.24);
    else if(d.mode==='back') move(d.current,progress);
    else {
      const offset=d.mode==='dismiss'?progress:d.size-progress;
      move(panel,d.side?-offset:0,d.side?0:offset);
      panel.style.setProperty('--shade',String((1-offset/d.size)*.55));
    }
  });
  document.addEventListener('pointerup',e=>finish(e));
  document.addEventListener('pointercancel',e=>finish(e,true));
  window.addEventListener('blur',()=>finish(null,true));
  return () => finish(null,true);
};
