// Service worker (D-26): keeps the app shell for offline starts and installability.
// The API is never cached: plans depend on today's agenda and on the conversation.
const CACHE = 'adv-shell-v2'
const SHELL = ['/', '/index.html', '/icon.svg', '/manifest.webmanifest']
const MAX_ASSETS = 40 // each build adds hashed files: keep only the newest ones

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)))
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))),
  )
  self.clients.claim()
})

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return
  if (url.pathname.startsWith('/api/')) return // always the network
  if (url.pathname.startsWith('/assets/')) {
    // Built files have content hashes: once cached, they never change.
    event.respondWith(caches.match(event.request).then((cached) => cached || fetchAndKeep(event.request)))
    return
  }
  // The page, the logo, the manifest: the network first, so a deploy shows up; the cache offline.
  event.respondWith(
    fetchAndKeep(event.request).catch(() =>
      caches.match(event.request).then((cached) => cached || caches.match('/index.html')),
    ),
  )
})

async function fetchAndKeep(request) {
  const response = await fetch(request)
  if (response.ok) {
    const cache = await caches.open(CACHE)
    await cache.put(request, response.clone())
    const assets = (await cache.keys()).filter((key) => new URL(key.url).pathname.startsWith('/assets/'))
    await Promise.all(assets.slice(0, -MAX_ASSETS).map((key) => cache.delete(key)))
  }
  return response
}
