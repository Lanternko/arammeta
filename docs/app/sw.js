const prefix = 'arammeta-mobile-' + self.registration.scope + '-';
const version = prefix + '1805805c23a14fa2';
const detailVersion = "20261230-c382d13ec907";
const shell = {"app.css":"sha256-M0pmyrIisbAoiaQJ7BZjMTsrRkUZPZRifWSjEGuSKTQ=","app.js":"sha256-Jo3oerxkdZZqjD7xYqTBuNnUvAkITOk8PKTzAGrjmJE=","apple-touch-icon.png":"sha256-JPFxlQvYcQlZI14IN0pDmTqHe2L6BBZaHxbRNofGmos=","assets/home/kayle.webp":"sha256-X2JvMwePs4gcooaHFg5o7u9Quer0hsWHImmu0SG9nR0=","brand.css":"sha256-9Z+in9hh6OurPVwlZ3lVaDlIOzo8b95EcC62ILOt2ps=","data.js":"sha256-qEMClookkOICLhzF2x6QAlMLklmqYZXXu4X8pM6n6as=","destiny.css":"sha256-ueXD25C8pc5zyFytYmrQzyrXo5f20NGWZMXUCnhZMU0=","destiny.js":"sha256-38JrxQQMIAk9PBh2TTWXNASlBIvdM5q7Q7i3IY3wQ8U=","detail.css":"sha256-CZV7idcsCHJoaReRRaddZDvo12I3AVHl1UCDsjLXc/o=","detail.js":"sha256-3AtbaN5iXUxzTAlBbCeIH2k+bRXhPnsReppvp57urd0=","draft-model.js":"sha256-gfYYDzAn3YmBNHaxEluzoJleyv3Uy/+1l0fT5O+GspQ=","draft.css":"sha256-s0Uu62CoiIXR711aUIMwmGC8KxscKDHxVej1ti2SM5o=","draft.js":"sha256-od9883j7uLKy9r2jS1jDHJlqGipPzsYbD8r8wwndFzM=","gestures.js":"sha256-L23EbeckH912ZfJb6EaDlLmbTLbvwxePOVHdOW2jmlo=","i18n.js":"sha256-JDQj/YA00xsir30uw60ZkOcORfA5OienwDXz903el0A=","icon-192.png":"sha256-yyTHYuojW+kaFb38vQ27fEG9dM+xJ9DqftO7FcWXu9E=","icon-512.png":"sha256-nJW57xeCT3jazTPCwrOMECxp4jvrUH+zYt6ck+QO4QE=","index.html":"sha256-hL3UQh4DtrnZxVucF/hlnGRZcZx8Pfk1Bzva+BmI8vM=","manifest.webmanifest":"sha256-1r5/xJis2DVME5yMd/wXhxswwP0zY1Gib7i62lc3yBA=","patch-data.js":"sha256-m8rX9gi4lLhXzq2hHqV/ibMLCdjMT+JvgsjK+CBF9H4=","patch.js":"sha256-qjafuymw4b70b2AS9SeEq3ive2/aaaLZY0Ne/SbYN3U=","refresh.js":"sha256-rzxTJw66pcZdQXKaaRyx+y0SQn9vpsB+IQaq9O2I9Ko="};
const locales = {"locales/game/es.json":"sha256-C5k0tyhjV30ThyhVrZaqS/ArTf2Weu0CoMMhe1BPHUk=","locales/game/fr.json":"sha256-hZXhNlyRw8Cd0uf/sfckqmSywmPhAkVb5E8q978gr7k=","locales/game/ja.json":"sha256-I9brlg2e98U1KBtdKS9VrHbS2JG9NU9gs4BTaFjIo4A=","locales/game/ko.json":"sha256-M9wNXFXIaD9KbztkZ1GvwTSkn8ChFjCsDN5EmJqQDEE=","locales/game/pt-BR.json":"sha256-EWcSuZyVq/PSOKGC3GqXYcnMI5E9vjCKzeAF73KSAVs=","locales/game/vi.json":"sha256-8Y9UJRE/8vQ3dgVaGzBkWhJ22CnVyi3VsoW3Cbc12pQ=","locales/ui/es.json":"sha256-jHANTLXB7k/VMeXameTXN24Llrx7OSFUU+MbFPRQ/nA=","locales/ui/fr.json":"sha256-7HJxW/g6OalbU2VEQrsej/8ldVSnylHP0LXcyj5ltPw=","locales/ui/ja.json":"sha256-+aUvanwkj8azR1+/8lCHRZw67U6BWrwZ7XJV4yAWgpY=","locales/ui/ko.json":"sha256-Acw15goEv1NRdgjUWq94y76ATfQSUOBiNNbX1GSBU4k=","locales/ui/pt-BR.json":"sha256-5BvpclZMSxeGUd6HwY9+9RZ4e8NBX4bXE1DpXA6NMw0=","locales/ui/vi.json":"sha256-RVCqi75AbIz+rO+//2ZuOvFoBSBVJjF1ZT0EmYePVNY="};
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
  const locale = Object.hasOwn(locales,path);
  if (!Object.hasOwn(shell,path) && !path.startsWith('assets/') && !detail && !locale) return;
  event.respondWith(caches.open(version).then(async cache => {
    const cached = await cache.match(path);
    if (cached) return cached;
    const response = await fetch(locale
      ? new Request(request.url, {cache:'reload',integrity:locales[path]})
      : request);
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
