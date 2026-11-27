// Service worker mínimo: permite "Añadir a pantalla de inicio" y cachea la interfaz.
const CACHE = 'tridente-v1';
const ASSETS = ['./', 'index.html', 'styles.css', 'app.js', 'icon.svg', 'manifest.webmanifest'];
self.addEventListener('install', (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).catch(() => {})));
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return; // datos siempre en vivo
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
