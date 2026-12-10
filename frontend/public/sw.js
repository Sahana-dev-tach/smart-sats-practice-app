/*
  Service worker: makes Smart SATs Practice installable and gives a friendly
  page when there is no internet connection.

  What is cached:  the app itself (HTML, JavaScript, CSS, fonts, icons).
  What is NEVER cached: anything from the API (/api/...). Papers, answers,
  marks and AI replies always come straight from the server, so exam
  answers are never stored on the device.
*/

const CACHE_NAME = "smart-sats-app-v2";
const OFFLINE_PAGE = "/offline.html";
const APP_SHELL = ["/", OFFLINE_PAGE, "/manifest.json", "/icons/icon.svg", "/icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  // Remove caches from older versions of the app.
  event.waitUntil(
    caches
      .keys()
      .then((names) => Promise.all(names.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name))))
  );
  self.clients.claim();
});

function isApiRequest(url) {
  return url.pathname === "/api" || url.pathname.startsWith("/api/");
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Leave alone: other websites, anything that is not a simple read, and the API.
  if (url.origin !== self.location.origin || request.method !== "GET" || isApiRequest(url)) {
    return;
  }

  // Pages: always try the network first, and keep the newest copy of the app page,
  // so after an update the offline copy matches the app files cached with it.
  // If offline, show the cached app or the offline page.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/", copy));
          }
          return response;
        })
        .catch(() => caches.match("/").then((cachedApp) => cachedApp || caches.match(OFFLINE_PAGE)))
    );
    return;
  }

  // App files (scripts, styles, fonts, icons): use the cached copy if there is one,
  // otherwise fetch it and keep a copy for next time.
  event.respondWith(
    caches.match(request).then(
      (cached) =>
        cached ||
        fetch(request).then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        })
    )
  );
});
