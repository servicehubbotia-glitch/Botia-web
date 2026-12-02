// Run only BOTIA's editorial renderers in a fresh document. No camera, login,
// analytics or chat services are started. All translation requests read local files.
async ({source, path, language, tag, route, dictionaries}) => {
  const iframe = document.createElement("iframe");
  iframe.style.display = "none";
  const loaded = new Promise(resolve => iframe.addEventListener("load", resolve, {once:true}));
  iframe.src = path;
  document.body.append(iframe);
  await loaded;
  try {
    const w = iframe.contentWindow;
    const d = w.document;
    const input = new DOMParser().parseFromString(source, "text/html");
    // Images cannot load inside the build sandbox. Without this, every
    // onerror="this.src=fallback" fires and the fallback (the jar) is
    // written into the static page instead of the real icon. Park the
    // handlers during rendering and put them back before serialising.
    for (const node of input.querySelectorAll('[onerror]')) {
      node.setAttribute('data-botia-build-onerror', node.getAttribute('onerror'));
      node.removeAttribute('onerror');
    }
    for (const [target, original] of [[d.documentElement,input.documentElement], [d.body,input.body]]) {
      for (const {name,value} of original.attributes) target.setAttribute(name,value);
    }
    d.documentElement.dataset.botiaLang = language;
    d.documentElement.dataset.botiaPath = route;
    d.documentElement.lang = tag;
    d.documentElement.dir = language === "ar" ? "rtl" : "ltr";
    d.head.innerHTML = input.head.innerHTML;
    d.body.innerHTML = input.body.innerHTML;
    const module = d.body.dataset.botiaModule;
    const lookup = url => dictionaries[url] ?? window.buildData[url];
    const missing = new Set();
    w.fetch = async raw => {
      const url = new URL(raw, w.location.href).pathname;
      const data = lookup(url);
      if (data === undefined) missing.add(url);
      return {ok:data !== undefined, status:data === undefined ? 404 : 200, json:async () => data};
    };
    w.eval(window.buildScripts.routes);
    const dict = lookup('/i18n/' + language + '/' + module + '.json');
    if (module === 'help') {
      const script = Array.from(d.scripts).find(s => s.text.includes('const COPY=') || /const COPY\s*=/.test(s.text));
      w.eval(script.text + '\nwindow.helpDictionary = COPY[' + JSON.stringify(language) + '];');
      if (!w.helpDictionary) throw new Error('Missing help dictionary: ' + language);
    } else if (module === 'barcode_capture') {
      for (const [key,value] of Object.entries(dict)) {
        const node = d.getElementById(key);
        if (node && typeof value === 'string') node.textContent = value;
      }
    } else {
      w.eval(window.buildScripts.loader);
      if (!await w.BOTIA.init()) throw new Error('Missing page translation: ' + path);
    }
    if (module === 'regulatory') w.eval(window.buildScripts.registry);
    if (module === 'nutrition_overview') {
      const script = Array.from(d.scripts).find(s => s.text.includes('nutrition-grid') && s.text.includes('const SLUGS'));
      w.eval(script.text);
    }
    for (const node of d.querySelectorAll('[data-profile-slug]')) {
      const slug = node.dataset.profileSlug;
      const item = lookup('/i18n/' + language + '/' + slug + '.json');
      node.textContent = item.name || item.title;
      node.href = w.BotiaRoutes.href('/ingredients/' + slug + '.html');
    }
    if (module === 'try') {
      const camera = lookup('/i18n/' + language + '/camera.json');
      const barcode = lookup('/i18n/' + language + '/barcode_capture.json');
      for (const [key,value] of Object.entries(camera)) {
        const node = d.getElementById(key);
        if (node && typeof value === 'string' && !dict[key]) node.textContent = value;
      }
      const aliases = {'repeat-btn':camera.repeat,'accept-btn':camera.accept,'ready-btn':camera.ready,
        'capture_mode_title':camera.ingredients_short,'barcode-manual-label':barcode.manual_title,
        'barcode-manual-help':barcode.manual_help,'barcode-manual-btn':barcode.manual_btn};
      for (const [id,label] of Object.entries(aliases)) d.getElementById(id).textContent = label;
    }
    if (d.querySelector('script[src*="/js/footer.js"]')) w.eval(window.buildScripts.footer);
    // In-memory fetches settle as microtasks, including registry and nutrition rendering.
    await new Promise(resolve => setTimeout(resolve, 0));
    if (missing.size) throw new Error('Missing build resources: ' + [...missing].join(', '));
    if (module === 'regulatory' && !d.querySelector('#registry-body tr')) throw new Error('Registry is empty');
    if (module === 'nutrition_overview' && !d.querySelector('#nutrition-grid a')) throw new Error('Nutrition grid is empty');
    for (const node of d.querySelectorAll('[data-botia-back-bound]')) node.removeAttribute('data-botia-back-bound');
    w.BotiaRoutes.applyTemplateLabels(lookup("/i18n/template-labels.json")[language] || {});
    const menuButton = d.getElementById("menuBtn");
    if (menuButton) menuButton.setAttribute("aria-label", lookup("/i18n/" + language + "/landing.json").menu_open_label);
    for (const node of d.querySelectorAll('[data-botia-build-onerror]')) {
      node.setAttribute('onerror', node.getAttribute('data-botia-build-onerror'));
      node.removeAttribute('data-botia-build-onerror');
    }
    const select = d.getElementById('lang-select');
    if (select) for (const option of select.options) option.toggleAttribute('selected', option.value === language);
    return {html:d.documentElement.outerHTML, help:w.helpDictionary || null};
  } finally { iframe.remove(); }
}
