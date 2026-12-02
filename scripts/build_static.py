"""Generate the complete GitHub Pages directory from the original HTML and translations."""
import argparse
import csv
import json
import shutil
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from lxml import etree, html
from PIL import Image
from playwright.sync_api import sync_playwright
from ins_codes import apply_codes, declared_codes, write_reports as write_ins_reports


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts"
SITE = "https://" + (ROOT / "CNAME").read_text().strip()
SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML = "http://www.w3.org/1999/xhtml"


@lru_cache(maxsize=384)
def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Locale:
    tag: str
    og: str
    store: str
    name: str
    invitation: str
    download: str
    pwa_tagline: str
    install_ios: str
    close_ios: str


LOCALES = {key: Locale(**values) for key, values in read_json("i18n/static-locales.json").items()}


def route(filename):
    if filename in ("index.html", "regulatory/index.html"):
        return "/" + filename.removesuffix("index.html")
    return "/" + filename


def localized(path, lang):
    return ("" if lang == "en" else "/" + lang) + path


def alternatives(path):
    return {**{loc.tag: SITE + localized(path, lang) for lang, loc in LOCALES.items()}, "x-default": SITE + path}


def local_link(raw, base, lang, paths):
    if not raw or raw.startswith(("#", "mailto:", "tel:", "data:")):
        return raw
    url = urlsplit(urljoin(SITE + base, raw))
    if url.netloc != urlsplit(SITE).netloc:
        return raw
    path = url.path
    segments = path.split("/")
    if len(segments) > 1 and segments[1] in LOCALES:
        path = "/" + "/".join(segments[2:])
    path = {"/ingredients/": "/ingredients/index.html", "/index.html": "/", "/regulatory/index.html": "/regulatory/"}.get(path, path)
    if path not in paths:
        # Keep relative assets working from nested language folders.
        return urlunsplit(("", "", url.path, url.query, url.fragment)) if not raw.startswith(("/", "http:","https:")) else raw
    query = [(k, v) for k, v in parse_qsl(url.query, keep_blank_values=True) if k != "lang"]
    return urlunsplit(("", "", localized(path, lang), urlencode(query), url.fragment))


def element(parent, selector, tag, **attrs):
    nodes = parent.xpath(selector)
    node = nodes[0] if nodes else etree.SubElement(parent, tag, attrs)
    for extra in nodes[1:]:
        parent.remove(extra)
    return node


def meta(head, attr, key, value):
    element(head, f'meta[@{attr}="{key}"]', "meta", **{attr:key}).set("content", value)


def pwa_files(site):
    template = read_json("manifest.json")
    for lang, loc in LOCALES.items():
        start = localized("/try.html", lang)
        if not (site / start.lstrip("/")).is_file():
            start = "/try.html"
        separator = "" if lang == "zh" else " "
        manifest = dict(template, lang=loc.tag, dir="rtl" if lang == "ar" else "ltr",
                        start_url=start, description=loc.invitation + separator + loc.pwa_tagline)
        target = site / localized("/manifest.json", lang).lstrip("/")
        target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Install icons = the robot (see README "Icons: the jar and the robot").
    # They are committed in main and copied into the site with the rest of
    # the source; here we only check that they are present and correct.
    robot = {"botia/assets/pwa/robot-192.png": (192, 192),
             "botia/assets/pwa/robot-512.png": (512, 512),
             "botia/assets/pwa/robot-maskable-192.png": (192, 192),
             "botia/assets/pwa/robot-maskable-512.png": (512, 512),
             "apple-touch-icon.png": (180, 180)}
    for name, size in robot.items():
        with Image.open(site / name) as img:
            if img.size != size:
                raise ValueError(f"{name}: expected {size}, found {img.size}")
            if name == "apple-touch-icon.png" and img.mode != "RGB":
                raise ValueError("apple-touch-icon.png must have no transparency")
    listed = {icon["src"] for icon in template["icons"]}
    expected = {"/" + name for name in robot if name.startswith("botia/assets/pwa/robot-")}
    if listed != expected:
        raise ValueError(f"manifest.json icons must be the four robot-*.png files, found {sorted(listed)}")

    # The jar stays as the image inside the website. Keep the old 192 px
    # jar icon so nothing that still links to it breaks.
    with Image.open(site / "botia/assets/botia_jar_512.png") as original:
        if original.size != (512, 512):
            raise ValueError("Expected the square 512 × 512 BOTIA jar artwork")
        icon_dir = site / "botia/assets/pwa"
        icon_dir.mkdir(parents=True, exist_ok=True)
        original.convert("RGBA").resize((192, 192), Image.Resampling.LANCZOS).save(icon_dir / "icon-192.png")


def pwa_markup(doc, main, lang):
    head = doc.find("head")
    for rel, url in (("manifest", localized("/manifest.json", lang)),
                     ("apple-touch-icon", "/apple-touch-icon.png")):
        element(head, f'link[@rel="{rel}"]', "link", rel=rel).set("href", url)
    meta(head, "name", "apple-mobile-web-app-capable", "yes")
    meta(head, "name", "apple-mobile-web-app-title", "BOTIA")
    etree.SubElement(head, "script", src="/botia/assets/js/ios-install.js",
                     attrib={"defer": "defer"})
    loc = LOCALES[lang]
    banner = etree.Element("aside", {"class": "botia-ios-install", "hidden": "hidden"})
    etree.SubElement(banner, "span").text = loc.install_ios
    etree.SubElement(banner, "button", type="button").text = loc.close_ios
    main.addprevious(banner)


def metadata(doc, module, data, lang, install, base):
    head = doc.find("head")
    loc = LOCALES[lang]
    url = SITE + localized(base, lang)
    h1 = " ".join(doc.xpath("string(//h1)").split())
    if not h1:
        raise ValueError(f"{base} {lang}: empty H1")
    title = data.get("page_title") or data.get("meta_title")
    if not title:
        name = data.get("title") or data.get("name") or h1
        if module == "try":
            name = read_json(f"i18n/{lang}/landing.json")["home_try_cta"]
        title = "BOTIA — " + name
    desc = next((data[k].strip() for k in ("description","meta_description","what_is","lead","subtitle","intro") if isinstance(data.get(k),str) and data[k].strip()), None)
    if not desc:
        raise ValueError(f"{base} {lang}: missing description/lead")
    element(head, "title", "title").text = title
    meta(head, "name", "description", desc)
    for key, value in [("og:title",title), ("og:description",desc), ("og:locale",loc.og), ("og:url",url)]:
        meta(head, "property", key, value)
    for key,value in [("twitter:title",title), ("twitter:description",desc)]:
        if head.xpath(f'meta[@name="{key}"]'):
            meta(head,"name",key,value)
    element(head,'link[@rel="canonical"]',"link",rel="canonical").set("href",url)
    for node in head.xpath('link[@hreflang]'):
        head.remove(node)
    for tag,target in alternatives(base).items():
        etree.SubElement(head,"link",rel="alternate",hreflang=tag,href=target)
    for script in head.xpath('script[@type="application/ld+json"]'):
        graph = json.loads(script.text)
        if graph.get("@type") in ("WebPage","CollectionPage","ItemList","WebSite"):
            graph.update(description=desc, url=url, inLanguage=loc.tag)
            if graph["@type"] != "WebSite":
                graph["name"] = title
        if graph.get("@type")=="MobileApplication":
            graph["installUrl"] = install
        script.text = json.dumps(graph,ensure_ascii=False).replace("<","\\u003c")


def finish(rendered, module, data, lang, install_url, base, paths, codes):
    # Parse Unicode explicitly so every output stays UTF-8.
    doc = html.document_fromstring(rendered)
    loc = LOCALES[lang]
    doc.set("lang",loc.tag)
    if lang=="ar":
        doc.set("dir","rtl")
    store_parts = urlsplit(install_url)
    query = [(k,v) for k,v in parse_qsl(store_parts.query) if k!="hl"] + [("hl",loc.store)]
    install = store_parts._replace(query=urlencode(query)).geturl()
    for select in doc.xpath('//select[@id="lang-select"]'):
        existing = set(select.xpath("option/@value"))
        for code, language in LOCALES.items():
            if code not in existing:
                option = etree.SubElement(select, "option", value=code)
                option.text = language.name
                if code == lang:
                    option.set("selected", "selected")
    metadata(doc,module,data,lang,install,base)
    apply_codes(doc, module, codes)
    for a in doc.xpath("//a[@href]"):
        raw = a.get("href")
        if urlsplit(raw).netloc == store_parts.netloc and raw.split("&hl=")[0] == install_url:
            a.set("href",install)
        else:
            a.set("href",local_link(raw,base,lang,paths))
    for node in doc.xpath('//*[@src] | //link[@rel="stylesheet"] | //link[@rel="icon"]'):
        attr = "src" if "src" in node.attrib else "href"
        value = node.get(attr, "")
        if value and not value.startswith(("/", "#")) and not urlsplit(value).scheme:
            node.set(attr,urljoin(SITE + base,value).removeprefix(SITE))
    body = doc.find("body")
    main = doc.find(".//main")
    if main is None:
        main, = body.xpath('div[contains(concat(" ",normalize-space(@class)," ")," wrap ")]')
        main.tag = "main"
    pwa_markup(doc, main, lang)
    cta = etree.SubElement(main,"p",{"class":"botia-app-invite"})
    cta.text = loc.invitation + " "
    etree.SubElement(cta,"a",href=install).text = loc.download
    noscript = etree.Element("noscript")
    body.insert(body.index(main) if main.getparent() is body else 0,noscript)
    nav = etree.SubElement(noscript,"nav",{"class":"botia-language-links","data-botia-languages":""})
    for code, other in LOCALES.items():
        a = etree.SubElement(nav,"a", href=localized(base,code),lang=other.tag,hreflang=other.tag,dir="auto")
        a.text = other.name
        a.tail = "\n"
    return html.tostring(doc,method="html",encoding="utf-8",doctype="<!DOCTYPE html>")


def dictionary(lang,module):
    return read_json(f"i18n/{lang}/{module}.json")


def missing_texts(reference, translation, prefix=""):
    """Match records by stable identifier, including lists with different local ordering."""
    if isinstance(reference,str):
        if reference.strip() and (not isinstance(translation,str) or not translation.strip()):
            yield prefix
    elif isinstance(reference,dict):
        translated = translation if isinstance(translation,dict) else {}
        for key,value in reference.items():
            if key not in {"_meta","url","slug","module_icon","e_code","layers","record_id","ingredient_slug"}:
                yield from missing_texts(value,translated.get(key),f"{prefix}.{key}".lstrip("."))
    elif isinstance(reference,list):
        rows = translation if isinstance(translation,list) else []
        identity = next((k for k in ("record_id","slug","url") if reference and all(isinstance(v,dict) and v.get(k) for v in reference)),None)
        index = {x.get(identity):x for x in rows if isinstance(x,dict)} if identity else {}
        for i,value in enumerate(reference):
            key = value[identity] if identity else i
            target = index.get(key) if identity else (rows[i] if i<len(rows) else None)
            yield from missing_texts(value,target,f"{prefix}[{key}]")


def require_heading_keys(template, reference, translated, path, lang):
    # Some headings contain separately translated spans (home and 404).
    for key in template.xpath("//h1/@id | //h1//*[@id]/@id"):
        if isinstance(reference.get(key), str) and not str(translated.get(key) or "").strip():
            raise ValueError(f"{path} | {lang} | {key}: missing H1 translation")
    for key in ("page_title", "meta_title", "description", "meta_description"):
        if reference.get(key) and not str(translated.get(key) or "").strip():
            raise ValueError(f"{path} | {lang} | {key}: missing metadata translation")


def csv_file(path, headings, rows):
    with path.open("w",encoding="utf-8-sig",newline="") as out:
        writer=csv.writer(out)
        writer.writerow(headings)
        writer.writerows(rows)


def sitemap(site, indexed):
    root=etree.Element("{%s}urlset"%SITEMAP,nsmap={None:SITEMAP,"xhtml":XHTML})
    for base in indexed:
        links=alternatives(base)
        for lang in LOCALES:
            entry=etree.SubElement(root,"{%s}url"%SITEMAP)
            etree.SubElement(entry,"{%s}loc"%SITEMAP).text=SITE+localized(base,lang)
            for tag,href in links.items():
                etree.SubElement(entry,"{%s}link"%XHTML,rel="alternate",hreflang=tag,href=href)
    (site/"sitemap.xml").write_bytes(etree.tostring(root,encoding="utf-8",xml_declaration=True,pretty_print=True))
    # Previous Search Console submissions can continue to find the current sitemap.
    index=etree.Element("{%s}sitemapindex"%SITEMAP,nsmap={None:SITEMAP})
    etree.SubElement(etree.SubElement(index,"{%s}sitemap"%SITEMAP),"{%s}loc"%SITEMAP).text=SITE+"/sitemap.xml"
    (site/"sitemap-i18n.xml").write_bytes(etree.tostring(index,encoding="utf-8",xml_declaration=True,pretty_print=True))


def build(site, reports, browser_path):
    shutil.copytree(ROOT,site,dirs_exist_ok=True,ignore=shutil.ignore_patterns(".git",".github",".venv","venv","node_modules","scripts","docs","informes","__pycache__","README.md","AGENTS.md"))
    pages={}
    for file in sorted(site.rglob("*.html")):
        doc=html.document_fromstring(file.read_bytes())
        module=doc.xpath("string(//body/@data-botia-module)")
        if module:
            pages[file.relative_to(site).as_posix()]=(module,doc.xpath('string(//meta[@name="robots"]/@content)'))
    paths={route(name) for name in pages}
    indexed=[route(name) for name,(_,robots) in pages.items() if "noindex" not in robots.lower()]
    homepage=html.parse(str(ROOT/"index.html"))
    install,=[g["installUrl"] for s in homepage.xpath('//script[@type="application/ld+json"]/text()') if (g:=json.loads(s)).get("@type")=="MobileApplication"]
    reports.mkdir()
    gaps=[]
    outputs=[]
    additive_profiles = {}
    runner=(SCRIPT/"render_static.js").read_text()
    shared={f"/i18n/{lang}/{name}.json":dictionary(lang,name) for lang in LOCALES for name in
            ("landing","camera","ingredient_index","barcode_capture")}
    shared["/i18n/template-labels.json"] = read_json("i18n/template-labels.json")
    shared["/i18n/en/regulatory.json"]=dictionary("en","regulatory")
    jsbase=ROOT/"botia/assets/js"
    scripts={name:path.read_text() for name,path in {"routes":jsbase/"locale-routes.js","loader":jsbase/"i18n-loader.js",
             "registry":ROOT/"regulatory/regulatory.js","footer":jsbase/"footer.js"}.items()}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=browser_path)
        page=browser.new_page()
        def intercept(req):
            if req.request.resource_type=="document":
                req.fulfill(content_type="text/html",body="<!doctype html><body></body>",
                            headers={"Content-Security-Policy":"default-src 'none'; frame-src 'self'; script-src 'unsafe-eval' 'unsafe-inline'"})
            else:
                req.abort()
        page.route("**/*",intercept)
        page.goto(SITE+"/")
        page.evaluate("([data,scripts]) => {window.buildData=data;window.buildScripts=scripts}",[shared,scripts])
        for number,(filename,(module,robots)) in enumerate(pages.items(),1):
            base=route(filename)
            source=(ROOT/filename).read_text(encoding="utf-8")
            template=html.document_fromstring(source)
            codes = ()
            if filename.startswith("ingredients/"):
                base_data = dictionary("en", module)
                if "e_code" in base_data:
                    codes = declared_codes(base_data["e_code"])
                    additive_profiles[module] = codes
            linked=template.xpath('//*[@data-profile-slug]/@data-profile-slug')
            english=None
            for lang in LOCALES:
                files={f"/i18n/{lang}/{name}.json":dictionary(lang,name) for name in linked}
                if module!="help":
                    files[f"/i18n/{lang}/{module}.json"]=dictionary(lang,module)
                result=page.evaluate(runner,dict(source=source,path=localized(base,lang),language=lang,
                    tag=LOCALES[lang].tag,route=base,dictionaries=files))
                data=result["help"] if module=="help" else dictionary(lang,module)
                if lang=="en": english=data
                require_heading_keys(template, english, data, base, lang)
                if module == "try":
                    require_heading_keys(template, dictionary("en","camera"), dictionary(lang,"camera"), base, lang)
                missing=list(missing_texts(english,data))
                gaps.extend((base,lang,key) for key in missing)
                if module == "try":
                    for auxiliary in ("camera","barcode_capture"):
                        gaps.extend((base,lang,auxiliary+"."+key) for key in
                                    missing_texts(dictionary("en",auxiliary),dictionary(lang,auxiliary)))
                target=site/(filename if lang=="en" else lang+"/"+filename)
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(finish(result["html"],module,data,lang,install,base,paths,codes))
                outputs.append((lang,target.relative_to(site).as_posix(),localized(base,lang),base in indexed))
            if number%20==0: print(f"{number}/{len(pages)} routes",flush=True)
        browser.close()
    pwa_files(site)
    write_ins_reports(reports, additive_profiles)
    sitemap(site,indexed)
    csv_file(reports/"paginas.csv",("idioma","archivo","ruta","en_sitemap"),outputs)
    csv_file(reports/"textos-faltantes.csv",("página","idioma","clave"),sorted(set(gaps)))
    print(f"{len(pages)} pages × {len(LOCALES)} languages; {len(indexed)*len(LOCALES)} sitemap entries.",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True,help="Directory outside the source tree; contains web/ and informes/")
    parser.add_argument("--chromium",help="Optional path to an installed Chrome/Chromium")
    args=parser.parse_args()
    out=args.output.resolve()
    if out==ROOT or ROOT in out.parents or out in ROOT.parents:
        parser.error("Choose an output directory separate from the source repository.")
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists() and not (out/".botia-static-build").is_file():
        parser.error("The output already exists and does not belong to this generator.")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"build"
        stage.mkdir()
        (stage/".botia-static-build").write_text("BOTIA static site\n")
        build(stage/"web",stage/"informes",args.chromium)
        old=Path(tmp)/"previous"
        if out.exists(): out.rename(old)
        try: stage.rename(out)
        except OSError:
            if old.exists(): old.rename(out)
            raise


if __name__=="__main__":
    main()
