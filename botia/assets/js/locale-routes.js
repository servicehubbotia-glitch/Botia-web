// Public routes use the language folder. The published Flutter host also checks
// two paths verbatim before delivering product traceability or nutrition data.
(() => {
  const root = document.documentElement;
  const published = root.hasAttribute("data-botia-lang");
  const languages = new Set("en es ar de fr nl it pt pl ro ru tr zh id ko".split(" "));
  const nativePanels = new Set([
    "/ingredients/traceability.html",
    "/ingredients/nutrition_facts.html"
  ]);

  function basePath(path) {
    const parts = path.split("/");
    if (languages.has(parts[1])) parts.splice(1, 1);
    const base = parts.join("/") || "/";
    if (base === "/index.html") return "/";
    if (base === "/regulatory/index.html") return "/regulatory/";
    if (base === "/ingredients/") return "/ingredients/index.html";
    return base;
  }

  const path = basePath(location.pathname);
  const prefixed = languages.has(location.pathname.split("/")[1]);
  const panel = nativePanels.has(path);
  const query = new URLSearchParams(location.search).get("lang");
  const requested = languages.has(query) ? query : null;
  const queryPanel = panel && !prefixed && requested !== null;
  const language = (queryPanel || !published ? requested : root.dataset.botiaLang) || "en";
  let inApp = false;
  let navigating = false;

  // If a session is injected late on a localized panel, its single navigation
  // to the native path must survive the creation of a new window. Remember only
  // the fixed panel path, consume it once, and never store session or query data.
  const handoffKey = "botia-native-panel-handoff";
  try {
    inApp = !prefixed && panel && sessionStorage.getItem(handoffKey) === path;
    sessionStorage.removeItem(handoffKey);
  } catch (_) { /* Android may disable DOM storage. */ }

  function href(value, code = language) {
    const url = new URL(value, location.href);
    if (!languages.has(code)) return url.href;
    if (url.origin !== location.origin && url.origin !== "https://www.botia-safefood.com") return url.href;
    const base = basePath(url.pathname);
    if (!(/\.html$/.test(base) || ["/", "/regulatory/"].includes(base))) return url.href;
    const useQuery = !published || (inApp && nativePanels.has(base));
    const dest = new URL(location.origin);
    dest.pathname = (useQuery || code === "en" ? "" : "/" + code) + base;

    // Removing lang through URLSearchParams would re-encode unrelated fields.
    const fields = url.search ? url.search.slice(1).split("&") : [];
    const preserved = fields.filter(field => !new URLSearchParams("&" + field).has("lang"));
    if (useQuery) preserved.push("lang=" + code);
    dest.search = preserved.join("&");
    const fragment = url.href.indexOf("#");
    if (fragment >= 0) dest.hash = url.href.slice(fragment);
    return dest.href;
  }

  function change(code) {
    if (languages.has(code)) location.assign(href(location.href, code));
  }
  function applyTemplateLabels(labels) {
    for (const [attribute, target] of [
      ["data-botia-copy", null], ["data-botia-aria-label", "aria-label"], ["data-botia-alt", "alt"]
    ]) {
      for (const node of document.querySelectorAll("[" + attribute + "]")) {
        const value = labels[node.getAttribute(attribute)];
        if (!value) continue;
        if (target) node.setAttribute(target, value);
        else node.textContent = value;
      }
    }
  }

  window.BotiaRoutes = {language, href, change, basePath, published, queryPanel, applyTemplateLabels};
  window.cambiarIdioma = change;

  if (queryPanel) {
    root.lang = language === "zh" ? "zh-Hans" : language;
    root.dir = language === "ar" ? "rtl" : "ltr";
  }

  if (!published || queryPanel) {
    async function completeLanguageSelector() {
      if (document.querySelector("[data-botia-copy], [data-botia-aria-label], [data-botia-alt]")) {
        fetch("/i18n/template-labels.json").then(response => response.json())
          .then(labels => applyTemplateLabels(labels[language] || {})).catch(() => {});
      }
      const select = document.getElementById("lang-select");
      if (!select || published) return;
      try {
        const response = await fetch("/i18n/static-locales.json");
        if (!response.ok) return;
        const locales = await response.json();
        const existing = new Set(Array.from(select.options, option => option.value));
        for (const [code, locale] of Object.entries(locales)) {
          if (!existing.has(code)) select.add(new Option(locale.name, code));
        }
        select.value = language;
      } catch (_) { /* The options in the HTML remain available offline. */ }
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", completeLanguageSelector, {once: true});
    } else {
      completeLanguageSelector();
    }
  }

  function reconcile(afterGrace = false) {
    if (navigator.userAgent.includes("; wv)") || window.BotiaSession != null ||
        typeof window.BotiaBridge?.postMessage === "function") inApp = true;
    if (inApp) root.setAttribute("data-botia-in-app", "");
    if (navigating || !published || path !== root.dataset.botiaPath) return;

    if (inApp && panel) {
      // Flutter's onPageFinished receives this exact unprefixed path. A camera
      // return to it already carries lang and needs no additional navigation.
      if (!prefixed) return;
      try { sessionStorage.setItem(handoffKey, path); } catch (_) {}
    } else {
      if (!requested || (prefixed && requested === language)) return;
      // Give session-only hosts time to identify themselves on the two native
      // entry points. Other legacy URLs are normalized immediately.
      if (queryPanel && !afterGrace) return;
    }
    navigating = true;
    location.replace(href(location.href, requested || language));
  }

  reconcile();
  document.addEventListener("botia:session-ready", () => reconcile());
  document.addEventListener("botia:session-updated", () => reconcile());
  function checkAfterLoad() {
    reconcile();
    window.setTimeout(() => reconcile(true), 2000);
  }
  if (document.readyState === "complete") checkAfterLoad();
  else window.addEventListener("load", checkAfterLoad, {once:true});

  // Native menus or evidence links can be rendered before the session arrives.
  document.addEventListener("click", event => {
    if (!inApp) return;
    const link = event.target.closest?.("a[href]");
    if (link && nativePanels.has(basePath(link.pathname))) {
      const explicit = link.hreflang?.split("-")[0];
      link.href = href(link.href, languages.has(explicit) ? explicit : language);
    }
  }, true);
})();
