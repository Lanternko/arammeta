const prefix = 'arammeta-mobile-' + self.registration.scope + '-';
const version = prefix + '04dd22cb4cb3d4e9';
const detailVersion = "20261229-2e2019399272";
const shell = ["app.css","app.js","apple-touch-icon.png","brand.css","data.js","detail.css","detail.js","draft-model.js","draft.css","draft.js","gestures.js","icon-192.png","icon-512.png","index.html","manifest.webmanifest","refresh.js","assets/home/kayle.webp"];
// An open tab can explicitly activate a waiting release when data has changed.
self.addEventListener('message', event => {
  if (event.data === 'activate-update') event.waitUntil(self.skipWaiting());
});
self.addEventListener('install', event => {
  event.waitUntil(caches.open(version).then(cache =>
    cache.addAll(shell.map(url => new Request(url, {cache: 'reload'})))));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys
    .filter(key => key.startsWith(prefix) && key !== version)
    .map(key => caches.delete(key)))));
});
self.addEventListener('fetch', event => {
  const {request} = event;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;
  const path = request.url.slice(self.registration.scope.length).split('?')[0] || 'index.html';
  const detail = path.startsWith('api/champions/');
  if (!shell.includes(path) && !path.startsWith('assets/') && !detail) return;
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
