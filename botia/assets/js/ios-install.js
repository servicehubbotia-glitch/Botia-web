// The manual installation hint belongs only in a top-level Safari tab on iOS.
(() => {
  const ua = navigator.userAgent;
  const device = /\b(iPhone|iPad)\b/.test(ua) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const safari = /\bVersion\/[\d.]+\s+(?:Mobile\/[\w.]+\s+)?Safari\/[\d.]+$/.test(ua);
  const otherBrowser = /CriOS|FxiOS|EdgiOS|OPiOS|DuckDuckGo|YaBrowser|GSA\/|\bBrave\b|\bFocus\/|\bAlohaBrowser\b|FBAN|FBAV|Instagram|MicroMessenger|Line\//i;
  if (!device || !safari || otherBrowser.test(ua) || navigator.brave || window.self !== window.top) return;

  const banner = document.querySelector(".botia-ios-install");
  if (!banner) return;
  const key = "botia-ios-install-dismissed";
  const standalone = window.matchMedia("(display-mode: standalone)");
  let closed = false;

  function dismissed() {
    try { if (window.localStorage.getItem(key) === "1") return true; } catch (_) {}
    try { return window.sessionStorage.getItem(key) === "1"; } catch (_) { return false; }
  }

  function update() {
    banner.hidden = closed || navigator.standalone === true || standalone.matches ||
      document.documentElement.hasAttribute("data-botia-in-app") ||
      window.BotiaSession != null || window.BotiaBarcodeBridge != null || dismissed();
  }

  banner.querySelector("button").addEventListener("click", () => {
    closed = true;
    banner.hidden = true;
    try { window.localStorage.setItem(key, "1"); }
    catch (_) {
      try { window.sessionStorage.setItem(key, "1"); } catch (_) {}
    }
  });
  window.addEventListener("pageshow", update);
  window.addEventListener("storage", update);
  document.addEventListener("botia:session-ready", update);
  document.addEventListener("botia:session-updated", update);
  if (standalone.addEventListener) standalone.addEventListener("change", update);
  update();
})();
