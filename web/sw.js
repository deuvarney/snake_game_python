// The service worker: it lets the game be installed and played without a network.
//
// Two kinds of thing are kept:
//  - our own files (the page, the game, the icons): network first, so a visitor online always
//    gets the newest game, with the copy from last time when the network is not there;
//  - pygbag's runtime (Python and pygame as WebAssembly, about 23 MB) from its CDN: cache first,
//    because its address carries a version and the file never changes. The page says which of
//    those files it used (a "warm" message) once the game is running, so there is no list here to
//    go out of date when pygbag is upgraded.
//
// build_web.py replaces the build id below, so every build is a new worker and the old copies
// of our files are thrown away when it takes over.

const BUILD = "__BUILD__";
const APP = "fake-snake-app-" + BUILD;
const RUNTIME = "fake-snake-runtime";
const CDN = "pygame-web.github.io";
const SHELL = [
    "./",
    "index.html",
    "manifest.webmanifest",
    "favicon.png",
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
    "LilitaOne-Regular.ttf",
    "src.tar.gz",
];
const WAIT_MS = 5000; // how long to wait for the network before using our copy

self.addEventListener("install", (event) => {
    event.waitUntil(caches.open(APP).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys()
            .then((names) => Promise.all(names
                .filter((name) => name.startsWith("fake-snake-app-") && name !== APP)
                .map((name) => caches.delete(name))))
            .then(() => self.clients.claim())
    );
});

function within(promise, ms) {
    return new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error("the network is too slow")), ms);
        promise.then((value) => { clearTimeout(timer); resolve(value); },
                     (error) => { clearTimeout(timer); reject(error); });
    });
}

async function networkFirst(request) {
    const cache = await caches.open(APP);
    try {
        const response = await within(fetch(request), WAIT_MS);
        if (response.ok) cache.put(request, response.clone());
        return response;
    } catch (error) {
        const kept = (await cache.match(request, { ignoreSearch: true }))
            || (request.mode === "navigate" ? await cache.match("index.html") : undefined);
        if (kept) return kept;
        throw error;
    }
}

async function cacheFirst(request) {
    const cache = await caches.open(RUNTIME);
    const kept = await cache.match(request);
    if (kept) return kept;
    const response = await fetch(request);
    if (response.ok && response.type !== "opaque") cache.put(request, response.clone());
    return response;
}

self.addEventListener("fetch", (event) => {
    const request = event.request;
    if (request.method !== "GET") return;
    const url = new URL(request.url);
    if (url.origin === self.location.origin) {
        event.respondWith(networkFirst(request));
    } else if (url.hostname === CDN) {
        event.respondWith(cacheFirst(request));
    }
});

// The page sends the addresses of the runtime files it fetched before this worker was in charge
// (on the first visit all of them), and they are kept now.
self.addEventListener("message", (event) => {
    const urls = event.data && event.data.warm;
    if (!Array.isArray(urls)) return;
    event.waitUntil((async () => {
        const cache = await caches.open(RUNTIME);
        for (const address of urls) {
            if (new URL(address).hostname !== CDN || await cache.match(address)) continue;
            try {
                const response = await fetch(address, { mode: "cors" });
                if (response.ok) await cache.put(address, response);
            } catch (error) {
                // offline or refused: it will be kept the next time it is used
            }
        }
    })());
});
