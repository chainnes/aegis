/* AEGIS dashboard configuration.
   On Cloudflare Pages, set window.AEGIS_API_BASE before this file loads,
   or pass ?api=https://your-api.example to the page URL.
   Leave empty to use the same origin (FastAPI serves this UI locally). */
(function () {
  const params = new URLSearchParams(window.location.search);
  const fromQuery = params.get("api");
  const fromWindow = window.AEGIS_API_BASE;
  const stored = window.localStorage.getItem("aegis.apiBase");
  const sameOrigin = window.location.origin && window.location.protocol.startsWith("http")
    ? window.location.origin
    : "http://127.0.0.1:8000";
  window.AEGIS = window.AEGIS || {};
  window.AEGIS.apiBase = (fromQuery || fromWindow || stored || sameOrigin).replace(/\/$/, "");
})();
