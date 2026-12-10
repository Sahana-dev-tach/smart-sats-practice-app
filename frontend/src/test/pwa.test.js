/*
  Checks for the installable app (PWA): the manifest, the icons and the
  service worker's caching rules.
*/
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";

const PUBLIC = resolve(__dirname, "../../public");

function pngSize(path) {
  const bytes = readFileSync(path);
  expect(bytes.subarray(1, 4).toString()).toBe("PNG");
  return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
}

describe("manifest", () => {
  const manifest = JSON.parse(readFileSync(resolve(PUBLIC, "manifest.json"), "utf-8"));

  it("has what browsers need to install the app", () => {
    expect(manifest.name).toBe("Smart SATs Practice");
    expect(manifest.short_name.length).toBeLessThanOrEqual(15);
    expect(manifest.start_url).toBe("/");
    expect(manifest.display).toBe("standalone");
    expect(manifest.theme_color).toMatch(/^#[0-9a-f]{6}$/);
    expect(manifest.background_color).toMatch(/^#[0-9a-f]{6}$/);
  });

  it.each([
    ["192x192", "any"],
    ["512x512", "any"],
    ["512x512", "maskable"],
  ])("has a %s %s PNG icon of the right size", (sizes, purpose) => {
    const icon = manifest.icons.find((i) => i.sizes === sizes && i.purpose === purpose);
    const [width, height] = pngSize(resolve(PUBLIC, `.${icon.src}`));

    expect(`${width}x${height}`).toBe(sizes);
  });
});

describe("service worker", () => {
  // Load public/sw.js with a pretend browser, and capture its fetch handler.
  function loadServiceWorker() {
    const handlers = {};
    const fakeSelf = {
      location: { origin: "https://sats.example" },
      addEventListener: (type, handler) => {
        handlers[type] = handler;
      },
      skipWaiting: vi.fn(),
      clients: { claim: vi.fn() },
    };
    const fakeCaches = {
      open: vi.fn().mockResolvedValue({ put: vi.fn(), addAll: vi.fn() }),
      match: vi.fn().mockResolvedValue(undefined),
      keys: vi.fn().mockResolvedValue([]),
    };
    const fakeFetch = vi.fn().mockResolvedValue({ ok: true, clone: () => ({}) });
    const code = readFileSync(resolve(PUBLIC, "sw.js"), "utf-8");
    new Function("self", "caches", "fetch", code)(fakeSelf, fakeCaches, fakeFetch);
    return { ...handlers, fakeCaches, fakeFetch };
  }

  function fetchEvent(url, { method = "GET", mode = "cors" } = {}) {
    return { request: { url, method, mode }, respondWith: vi.fn() };
  }

  it.each([
    ["an API read", fetchEvent("https://sats.example/api/papers")],
    ["saving an answer", fetchEvent("https://sats.example/api/practice-sessions/1/answers/2", { method: "PUT" })],
    ["submitting an exam", fetchEvent("https://sats.example/api/practice-sessions/1/submit", { method: "POST" })],
    ["another website", fetchEvent("https://elsewhere.example/script.js")],
  ])("never handles %s, so nothing is cached", (_, event) => {
    loadServiceWorker().fetch(event);

    expect(event.respondWith).not.toHaveBeenCalled();
  });

  it("handles page loads, so it can show the offline page", () => {
    const event = fetchEvent("https://sats.example/dashboard", { mode: "navigate" });
    loadServiceWorker().fetch(event);

    expect(event.respondWith).toHaveBeenCalled();
  });

  it("keeps the newest copy of the app page after each online visit", async () => {
    const cache = { put: vi.fn(), addAll: vi.fn() };
    const worker = loadServiceWorker();
    worker.fakeCaches.open.mockResolvedValue(cache);
    const event = fetchEvent("https://sats.example/progress", { mode: "navigate" });

    worker.fetch(event);
    await event.respondWith.mock.calls[0][0];
    await new Promise((done) => setTimeout(done, 0));

    expect(cache.put).toHaveBeenCalledWith("/", expect.anything());
  });

  it("shows the cached app when a page load fails offline", async () => {
    const worker = loadServiceWorker();
    worker.fakeFetch.mockRejectedValue(new TypeError("Failed to fetch"));
    worker.fakeCaches.match.mockImplementation((key) => Promise.resolve(key === "/" ? "cached app" : undefined));
    const event = fetchEvent("https://sats.example/dashboard", { mode: "navigate" });

    worker.fetch(event);

    expect(await event.respondWith.mock.calls[0][0]).toBe("cached app");
  });

  it("handles the app's own files, so they work offline", () => {
    const event = fetchEvent("https://sats.example/assets/index-abc123.js");
    loadServiceWorker().fetch(event);

    expect(event.respondWith).toHaveBeenCalled();
  });

  it("has an offline page", () => {
    const page = readFileSync(resolve(PUBLIC, "offline.html"), "utf-8");

    expect(page).toMatch(/You're offline/);
  });
});
