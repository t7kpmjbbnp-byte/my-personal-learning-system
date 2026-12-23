"use strict";
const CACHE_PREFIX = "sach-troi-pwa-shell-";
const CACHE_NAME = CACHE_PREFIX + "v1";
const STATIC = [
  "./index.html", "./app.css", "./app.js", "./manifest.webmanifest",
  "./icons/icon-192.png", "./icons/icon-512.png"
].map(path => new URL(path, self.registration.scope).href);
const ALLOWED = new Set(STATIC);
const INDEX_URL = new URL("./index.html", self.registration.scope).href;

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    // Public shell files only. Never send credentials on behalf of the shell.
    await cache.addAll(STATIC.map(url => new Request(url, { credentials: "omit", cache: "reload" })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  // Exact URL match intentionally excludes query parameters, external URLs,
  // other Pages content, API endpoints, and all writes.
  if (request.method !== "GET") return;
  // The published app directory is an alias for the same cached entry,
  // exclusively for exact document navigations (no directory queries).
  const target = request.mode === "navigate" && request.url === self.registration.scope
    ? INDEX_URL : request.url;
  if (!ALLOWED.has(target)) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(target);
    return cached || fetch(new Request(target, { credentials: "omit", cache: "no-store" }));
  })());
});
