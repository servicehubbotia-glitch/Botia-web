BOTIA — Food Label Transparency

botia-safefood.com

BOTIA reads food ingredient labels and connects what they declare with published
scientific, regulatory and transparency sources — WHO, EFSA, FDA, IARC, JECFA and
Codex Alimentarius. It explains what a label says, what it does not say, and what
cannot be concluded from it.

Operated by ServiceHub (Tilburg, Netherlands). Available in 15 languages.

BOTIA does not certify food. It does not give medical, nutritional or religious
advice. It does not tell anyone what to eat. Where the evidence is contested or
under review, BOTIA says so.

The four layers

Content is organised in two families that must not be mixed.

Evidence layers signal documented scientific or regulatory concern:
sugar · sweetener · texture · flavour · enumbers

Choice layers support personal, ethical or religious decisions:
animal · muslim · woman

The distinction is deliberate. Evidence is not choice, and choice is not evidence.

Repository structure

index.html              Landing page
try.html                Live demo — upload a label photo, get the analysis
privacy.html            Privacy policy
legal.html              Legal notice
sitemap.xml             Generated — do not edit by hand
llms.txt                Site summary for language models
triggers-master.json    Generated — the app's detection table
master_kb.json          Legacy export — not used by the current web robot

pages/                  Long-form pages, read at home
ingredients/            129 ingredient records + 10 layer WebViews
i18n/{lang}/            All translatable content, 15 languages
i18n/glossary.json      Controlled terminology — the source of truth
botia/assets/           CSS, JS, icons, menu.json

Two kinds of page inside ingredients/

This is the single most important thing to understand before touching anything.

Ingredient records — 129 files such as gelatine.html, e471.html,
tartrazine.html. Long-form, indexable, reached from Google or from the index.
These are entry points.

Layer WebViews — 10 files: sugar.html, sweetener.html, texture.html,
flavor.html, enumbers.html, animal_origin.html, woman_safefood.html,
halal.html, haram.html, mashbooh.html.
Short screens the app opens with ?trigger=slug1,slug2. Read standing in a
supermarket. They are the result of a scan, not a landing page.

Every WebView has exactly the same shape and nothing more:

brand header · layer icon · title · one-paragraph lead ·
"Found in this label" · ingredient buttons · "Tap an ingredient" ·
two "More about" links · one-line disclaimer

No menu, no chat, no footer, no BOTIA CAN/CANNOT, no sources block,
no hreflang, no JSON-LD. They carry noindex.

Two exceptions:

halal.html shows no ingredients. It is the result of nothing being flagged.

woman_safefood.html handles both cases in one page: it shows ingredients
when ?trigger= is present, and a context message when it is not. That logic
lives in the page, not in the app, so the app never needs recompiling for it.

Consequences:

WebViews carry no footer and no "Try BOTIA" call to action. The user is already
inside the app.

WebViews carry header_trigger_container and ingredient_link_container, which
the loader fills from the URL.

halal.html receives no trigger. It is the outcome of nothing being flagged.

Ingredient records carry the footer and may carry a discreet "Try BOTIA".

How translation works

The HTML holds English text as a static fallback. The real content lives in
i18n/{lang}/{module}.json and is injected at runtime by
botia/assets/js/i18n-loader.js, matched by element id.

Language resolution order: ?lang= in the URL → localStorage → browser locale
→ English.

When you change a text, change it in three places: the English JSON, the HTML
fallback, and the other languages’ JSON files.

Rules learned the hard way

Every one of these caused a real bug in production.

layers is never translated. The identifiers are animal, muslim, woman,
sugar, sweetener, texture, flavour, enumbers. They drive CSS classes and
routes. The visible label is translated separately, in LAYER_LABELS inside the
loader.

flavour is spelled with a U as a layer identifier. The WebView file is
flavor.html without a U. That is a filename, not an identifier. Do not unify them.

Keys ending in _link are treated as URLs by the loader and written into
href. Never put display text in a _link key. Use a separate _text key for
the label.

Never translate from the target file. Always translate from i18n/en/.
Reading the target as a source silently propagated Spanish into Italian across
60 modules.

A failed translation must abort, not fall through. A script that returns the
original text on failure will publish the wrong language and report success.

Write translation prompts in English. A prompt written in Spanish caused
DeepSeek to return Spanish instead of the target language.

Single-word names are the highest risk. honey came back as a term of
endearment in nine languages. soy came back as the verb to be in thirteen.
can came back as a tin container in Chinese. Give the engine context.

What is generated, not written

Do not edit these by hand. Regenerate them.

File

Generated from

i18n/glossary.json → ingredient_names

each language’s ingredient_index.json

triggers-master.json

i18n/en/{slug}.json

sitemap.xml

indexable HTML files that actually exist — excludes the 10 noindex WebViews

i18n/{lang}/ingredient_index.json → aliases

the detail files

After adding an ingredient record, regenerate the glossary, ingredient indexes,
triggers and sitemap. Review the robot FAQ entries for that profile separately.
The current web robot does not load the legacy master_kb.json export.

The glossary is the source of truth

i18n/glossary.json holds controlled terminology validated against EFSA, Codex
and EU regulations:

Immutable — identifiers, E-codes, brands, institution acronyms

Interface labels — can_title, cannot_title, sources-label in 15 languages

Technical terms — halal, haram, mashbooh, ultra-processed, free sugars

False friends — documented cases, with the actual error each one produced

Ingredient names — 129 slugs × 15 languages

Any translation script must check it before sending anything to an API.

Editorial rules

Distinguish association from causation. If the evidence is observational,
say so. Do not write "causes" where the source says "is associated with".

Distinguish hazard from risk. An IARC classification describes hazard, not
risk at dietary exposure.

Do not group substances. EFSA assessed five specific phthalates. BHA and BHT
have different IARC classifications. Parabens vary by compound.

Authorised does not mean safe in absolute terms. Banned does not mean dangerous.
Jurisdictions differ. Say which one you mean.

Never promise detection of what a label does not declare. Contaminants and
packaging migrants have no ingredient record and no trigger. That is the product
definition, not a limitation.

NOVA is a FAO publication, by Monteiro et al. Not a joint FAO/WHO report.

Maltodextrin is not a WHO free sugar. It is a polysaccharide.

The WHO 2023 non-sugar sweetener guideline excludes polyols. Explicitly.

Backend

The app and try.html both post an image to a Google Cloud Function.
It runs OCR with Gemini, then a deterministic Python rules engine, then writes
two rows to Google Sheets and returns JSON.

The two-step write is a security barrier. The OCR result is logged before the
decision engine runs, and the function exits if no usable ingredient list came
back. That barrier exists because a prompt injection attempt once reached the
engine, and the Sheets record was the only evidence of what had happened.
Do not merge the two writes.

Response shape:

{
  "product_name": "…",
  "decision": "halal | haram | doubt",
  "muslim_trigger": "…",
  "muslim_note": "…",
  "woman": "specific | general",
  "layers": ["animal", "texture", "enumbers"],
  "triggers": [
    { "slug": "…", "name": "…", "e_code": "…", "layers": [], "url": "…" }
  ],
  "ingredients_read": "…",
  "ingredients_analysis": "…",
  "lang": "es",
  "region": "NL"
}

The current website robot is implemented by botia/assets/js/botia-chat.js.
Its saved questions and answers are loaded exclusively from
botia/data/robot-faq/{lang}.json (with an English fallback). Choosing a saved
question prefills the input; submitting that matching question displays its stored
answer locally.

For a free-text question, the frontend sends the current page's main text,
page/ingredient identifier, language, response rules and recent conversation to
https://botia-web.servicehub-botia.workers.dev. This endpoint's implementation
is separate from this repository. The website does not load master_kb.json,
and publishing updated page content or robot FAQ files requires no KV upload.
Do not infer the endpoint's internal storage from obsolete README statements.

Adding an ingredient

Create ingredients/{slug}.html — copy gelatine.html exactly

Create i18n/en/{slug}.json — copy gelatine.json exactly

Translate to the other languages

Add it to each language’s ingredient_index.json

Regenerate the glossary, the triggers and the sitemap.

Review botia/data/robot-faq/{lang}.json in all 15 languages.

Two sources minimum, with real URLs. WHO and JECFA take precedence over regional
regulators.

Companion repository

BOTIA-Knowledge-Base (private) holds the source documents behind every claim,
with SHA-256 checksums and a strict separation between /official/ and
/botia-criteria/. No BOTIA statement may cite a /botia-criteria/ document as
if it were an official source.

Licence

Content © ServiceHub. Referenced documents remain the property of their
respective authors.

Built with criteria. Defended with documentation.


Evidence maintenance (2026-10-27)

The website reads local i18n files and botia/data/evidence-catalog.json; the
documentary watcher does not publish changes to the site automatically.
After a documented editorial review, regenerate the source map and metadata
with BOTIA-Knowledge-Base/scripts/sync_web_evidence.py, pointing --kb-root and
--web-root at the two local checkouts. The snapshot records its source hash.
Unknown references remain explicit; metadata generation is not source validation.

Robot maintenance follows the implementation above: update the page content
and the corresponding saved FAQ pairs, then verify them in the published site.
master_kb.json and its historical generator are not part of this runtime path.

Changes to E500, E440 and E450 must keep the English HTML body, meta description,
og:description, twitter:description and JSON-LD in agreement with the English
JSON. Each of the localized JSON descriptions is also applied to those metadata fields
by the shared i18n loader for the requested language. There are no separate
per-language HTML copies for these profiles in main; the generator creates them
in gh-pages (see "How the website is published" below).

## How the website is published (since 2026-12-02)

Read this before you push anything. It changed on 2026-12-02.

### Two branches, two jobs

| Branch | What it is | Who edits it |
|---|---|---|
| `main` | The source. Pages, i18n JSON, scripts, icons, this README. | People and AI assistants. |
| `gh-pages` | The published website. It is generated from `main`. | Only the generator. Never by hand. |

GitHub Pages is set to **Deploy from a branch → `gh-pages` → `/ (root)`**.
Custom domain: `www.botia-safefood.com`. Enforce HTTPS is on.

Consequences:

- A push to `main` does **not** change the live website.
- The live website changes only when `gh-pages` is regenerated and pushed.
- A change made by hand in `gh-pages` is lost the next time it is regenerated.
  If something must stay, change it in `main` or in the generator.

Adding a language: [step-by-step guide in Spanish](docs/ANADIR_IDIOMA.md).

### How `gh-pages` is generated

The generator is `scripts/build_static.py`. The first `gh-pages` commit
(2026-12-02) was generated from `main` commit `e728df7` plus the files that
are now committed in `main` (generator, `i18n/static-locales.json`,
`botia/assets/js/locale-routes.js`, `botia/assets/js/ios-install.js` and the
updated pages).

It needs Python 3.10+, the packages below and a Chrome/Chromium. The output
folder must be **outside** the repository.

From the root of a local checkout of `main` (Windows: use `py` instead of `python3`):

```
python3 -m pip install "lxml>=5" "Pillow>=9.1" "playwright>=1.50,<2"
python3 -m playwright install chromium      # or pass --chromium /path/to/chrome
python3 scripts/build_static.py --output ../BOTIA-salida
python3 scripts/check_webview.py ../BOTIA-salida/web   # Flutter app URLs (add --chromium PATH if needed)
python3 scripts/check_pwa.py ../BOTIA-salida/web       # PWA checks (add --executable PATH if needed)
```

`../BOTIA-salida/web/` is the complete website. `../BOTIA-salida/informes/`
holds the reports (missing translations, pages, INS). Running the generator
twice on the same `main` gives identical files.

Publish it to `gh-pages` (Git Bash on Windows, or any shell):

```
git fetch origin gh-pages
git worktree add ../botia-gh-pages gh-pages
cd ../botia-gh-pages
git rm -r -q --cached . && find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -a ../BOTIA-salida/web/. .
git add -A
git commit -m "Regenerate site from main <commit>"
git push origin gh-pages
cd - && git worktree remove ../botia-gh-pages
```

What the generator adds on top of `main`:

- One folder per language: `ar de es fr id it ko nl pl pt ro ru tr zh`
  (English stays at the root). Each one has static pages in that language,
  with title, description, H1, Open Graph, canonical and hreflang in the HTML.
- One `manifest.json` per language folder, plus the root one: 15 in total.
  They copy the root `manifest.json` of `main` and change only `start_url`,
  `description`, `lang` and `dir`.
- `botia/assets/pwa/icon-192.png` (old jar icon, kept so old links work).
- `sitemap.xml` with every language and its hreflang alternatives, and
  `sitemap-i18n.xml` pointing to it.
- The "INS" codes next to the E numbers in additive pages (`scripts/ins_codes.py`,
  `scripts/codex_ins.json`, Codex CXG 36).

What it leaves out: `README.md`, `AGENTS.md`, `scripts/`, `docs/`, `informes/`, `.git`, `.github`.

Both branches must keep the `CNAME` file (`www.botia-safefood.com`) and
`.nojekyll`. Without `CNAME` the custom domain is lost.

The Flutter app opens `/ingredients/*.html?lang=xx&gtin=...` inside a WebView,
and needs `/ingredients/traceability.html` and `/ingredients/nutrition_facts.html`
at those exact paths. Run `scripts/check_webview.py` after any change to
`locale-routes.js` or to those pages.

### Going back

If a new version breaks the site: **Settings → Pages → Branch → `main` → Save**.
The site returns to the `main` version in a few minutes. Nothing is deleted.
Better: revert the last commit of `gh-pages` and push it.

---

## Icons: the jar and the robot

BOTIA has two images. They are used in different places on purpose.
Do not unify them.

| Where | Image | Files |
|---|---|---|
| Inside the website (landing page, browser tab, link previews) | The retro jar | `/botia_jar_512.png`, `/botia/assets/botia_jar_512.png` |
| Outside the website (home-screen icon after "Install" / "Add to Home Screen") | The robot | see below |

### Install icon files (the robot)

These files are committed in `main`. The generator copies them and checks
their sizes; it does not create them.

| File | Size | Used by |
|---|---|---|
| `botia/assets/pwa/robot-192.png` | 192×192, rounded corners | Android / desktop, `"purpose": "any"` |
| `botia/assets/pwa/robot-512.png` | 512×512, rounded corners | Android / desktop, install dialog and splash screen, `"purpose": "any"` |
| `botia/assets/pwa/robot-maskable-192.png` | 192×192, full square, extra margin | Android phones that cut the icon into a circle, `"purpose": "maskable"` |
| `botia/assets/pwa/robot-maskable-512.png` | 512×512, full square, extra margin | same, large |
| `apple-touch-icon.png` (root) | 180×180, full square, no transparency | iPhone / iPad |

All 15 `manifest.json` files list the same four `robot-*.png` icons, because
the generator copies the `"icons"` block of the root `manifest.json` in `main`.
To change the install icon, change those files and that block in `main`.
`start_url` is different per language (`/try.html`, `/es/try.html`, …) and is
set by the generator.

The old files `botia/assets/pwa/icon-192.png` and
`botia/assets/botia_jar_512.png` are not deleted. Pages still use the jar.

### Where the robot comes from

- Originals: private repository `BOTIA-Creative-Studio`, folder
  `assets/robots/`. Files ending in `capa.png` are the large ones
  (1122×1402, transparent background).
- The install icon uses `robot saludando capa.png`: the whole robot, with legs,
  on a dark background with a soft golden glow.
- `botia/assets/robot/*.png` in this repository are small copies (125×156) for
  use inside pages. They are too small for an icon. Do not enlarge them.

### Rules for icons

- An icon needs a solid background. A transparent one turns black on iPhone
  and white on many Android phones.
- Keep the robot whole. Do not crop the legs.
- The generator stops with an error if the robot files are missing, have the
  wrong size, or if `manifest.json` does not list exactly the four robot icons.
- A phone keeps the icon from the day of installation. After changing icons,
  uninstall the web app and install it again to see the new one.
