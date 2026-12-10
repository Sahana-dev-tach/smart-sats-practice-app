/*
  Register the service worker (public/sw.js) so the app can be installed
  and can show a friendly page when offline.

  Only in the built app: during development it would keep old files
  cached and make changes hard to see.
*/
export default function registerServiceWorker() {
  if (!import.meta.env.PROD || !("serviceWorker" in navigator)) {
    return;
  }

  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch((error) => {
      console.warn("Service worker registration failed:", error);
    });
  });
}
