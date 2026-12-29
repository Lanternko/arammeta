const prefix = 'arammeta-mobile-' + self.registration.scope + '-';
const version = prefix + 'f9be6d3ee8b316d2';
const detailVersion = "20261229-2e2019399272";
const shell = {"app.css":"sha256-01SHdbvry4jkGHo4R7rXNHjq7EMA6IhzPenFr38DNnI=","app.js":"sha256-TRIlec1/Msp5t3LlmU8NK4tBLcgQJ6eE803K1BKm8Tw=","apple-touch-icon.png":"sha256-JPFxlQvYcQlZI14IN0pDmTqHe2L6BBZaHxbRNofGmos=","assets/home/kayle.webp":"sha256-X2JvMwePs4gcooaHFg5o7u9Quer0hsWHImmu0SG9nR0=","brand.css":"sha256-9Z+in9hh6OurPVwlZ3lVaDlIOzo8b95EcC62ILOt2ps=","data.js":"sha256-kh897MdKkWPOk4cibGqW2ntVdZtHf7xm3dYGohkXcXY=","destiny.css":"sha256-NolBnjyAdCg3YfwFSpb4DF5WZI5PL3lUmry9JZx+k3Y=","destiny.js":"sha256-13I2EcFqDYBySrn2xJlLziGjPQtpdSlx72saB/yjVCU=","detail.css":"sha256-/3xXn7EVryaSsHwi78hXN4nagbBibgpSR9u9LBmH0pk=","detail.js":"sha256-xbo8LekKamQnTB272xyUZXDLPhhwXjPSyE51wy5+Bgc=","draft-model.js":"sha256-gfYYDzAn3YmBNHaxEluzoJleyv3Uy/+1l0fT5O+GspQ=","draft.css":"sha256-s0Uu62CoiIXR711aUIMwmGC8KxscKDHxVej1ti2SM5o=","draft.js":"sha256-pdB5vzJCwFjscjA1YG4RnZOISdoLKCScZiXC22Vji3A=","gestures.js":"sha256-L23EbeckH912ZfJb6EaDlLmbTLbvwxePOVHdOW2jmlo=","icon-192.png":"sha256-yyTHYuojW+kaFb38vQ27fEG9dM+xJ9DqftO7FcWXu9E=","icon-512.png":"sha256-nJW57xeCT3jazTPCwrOMECxp4jvrUH+zYt6ck+QO4QE=","index.html":"sha256-o2jya9oJQf4XKpR0ln2g3fUvd0rsy4jk9yA/J2H48gg=","manifest.webmanifest":"sha256-1r5/xJis2DVME5yMd/wXhxswwP0zY1Gib7i62lc3yBA=","patch-data.js":"sha256-m8rX9gi4lLhXzq2hHqV/ibMLCdjMT+JvgsjK+CBF9H4=","patch.js":"sha256-BEabbi4CUdTb4SgMuQ1r767RPRygTLE/Anjv+mxiMr0=","refresh.js":"sha256-tWXf+jDTT6dnbjz+wOP4NCemYqcJ2ETjOpLu+cjL2nk="};
const isLegacy = key => key.startsWith(prefix) &&
  ['a6b0a8723f947242','9c6d728b02b81002','04dd22cb4cb3d4e9'].includes(key.slice(prefix.length));
// A partially propagated release must never replace a working offline install.
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(version);
    await cache.addAll(Object.entries(shell).map(([url,integrity]) =>
      new Request(url, {cache:'reload',integrity})));
    // These installed clients predate the update prompt. Later releases
    // wait for an idle home screen or an explicit reload from Settings.
    if ((await caches.keys()).some(isLegacy)) await self.skipWaiting();
  })());
});
self.addEventListener('message', event => {
  if (event.data === 'activate-update') event.waitUntil(self.skipWaiting());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const old = (await caches.keys()).filter(key => key.startsWith(prefix) && key !== version);
    // Older home-screen installs lack a controllerchange handler. Migrate those
    // already controlled windows once, without navigating any main-site page.
    const legacy = old.some(isLegacy);
    const windows = legacy ? await self.clients.matchAll({type:'window',includeUncontrolled:true}) : [];
    await self.clients.claim();
    await Promise.all(old.map(key => caches.delete(key)));
    for (const client of windows) {
      const path = client.url.split(/[?#]/)[0];
      if (path === self.registration.scope || path === self.registration.scope+'index.html') {
        // Navigation will complete once activation has finished.
        client.navigate(client.url).catch(()=>{});
      }
    }
  })());
});
self.addEventListener('fetch', event => {
  const {request} = event;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;
  const path = request.url.slice(self.registration.scope.length).split('?')[0] || 'index.html';
  const detail = path.startsWith('api/champions/');
  if (!Object.hasOwn(shell,path) && !path.startsWith('assets/') && !detail) return;
  event.respondWith(caches.open(version).then(async cache => {
    const cached = await cache.match(path);
    if (cached) return cached;
    const response = await fetch(request);
    if (!response.ok) return response;
    if (detail) {
      const body = await response.clone().json().catch(() => null);
      if (body?.detailVersion !== detailVersion) return response;
    }
    // A full device can still use the network response.
    await cache.put(path, response.clone()).catch(() => {});
    return response;
  }, () => fetch(request)));
});
