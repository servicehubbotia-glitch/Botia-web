"""Check the generated PWA metadata and simulate installation-hint contexts locally."""
import argparse
import csv
import json
from collections import Counter
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from lxml import html
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from check_webview import LocalFiles


def check_site(web, pages, locales):
    for entry in pages:
        code = entry["idioma"]
        prefix = "" if code == "en" else "/" + code
        doc = html.document_fromstring((web / entry["archivo"]).read_text(encoding="utf-8"))
        head = doc.find("head")
        for rel, target in (("manifest", prefix + "/manifest.json"), ("apple-touch-icon", "/apple-touch-icon.png")):
            assert head.xpath(f'link[@rel="{rel}"]/@href') == [target], entry
        for key, value in (("apple-mobile-web-app-capable", "yes"), ("apple-mobile-web-app-title", "BOTIA")):
            assert head.xpath(f'meta[@name="{key}"]/@content') == [value], entry
        notice, = doc.xpath('//aside[@class="botia-ios-install"]')
        assert "hidden" in notice.attrib and notice.findtext("span") == locales[code]["install_ios"], entry
        assert notice.findtext("button") == locales[code]["close_ios"], entry
        assert len(head.xpath('script[@src="/botia/assets/js/ios-install.js"][@defer]')) == 1, entry
    assert {row["idioma"] for row in pages} == locales.keys()
    for code, loc in locales.items():
        folder = web if code == "en" else web / code
        manifest = json.loads((folder / "manifest.json").read_bytes())
        assert (manifest["display"], manifest["scope"], manifest["lang"]) == ("standalone", "/", loc["tag"])
        assert manifest["dir"] == ("rtl" if code == "ar" else "ltr")
        start = folder / "try.html"
        assert start.is_file() and manifest["start_url"] == "/" + start.relative_to(web).as_posix()
        assert manifest["description"] == loc["invitation"] + ("" if code == "zh" else " ") + loc["pwa_tagline"]
        assert {icon["sizes"] for icon in manifest["icons"]} == {"192x192", "512x512"}
        for icon in manifest["icons"]:
            with Image.open(web / icon["src"].lstrip("/")) as png:
                assert png.format == "PNG" and icon["sizes"] == f"{png.width}x{png.height}"
    assert json.loads((web / "manifest.json").read_bytes())["description"] == "BOTIA reads food labels. See the science. You decide."
    with Image.open(web / "apple-touch-icon.png") as apple:
        assert apple.format == "PNG" and apple.size == (180, 180) and apple.mode == "RGB"
    print(f'{len(pages)} pages; manifests, launch pages and artwork OK. Pages per language: {dict(Counter(p["idioma"] for p in pages))}', flush=True)


def check_banners(browser, origin, engine):
    iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"
    ipad = iphone.replace("iPhone; CPU iPhone OS", "iPad; CPU OS")
    mac = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15"
    android = "Mozilla/5.0 (Linux; Android 14; Pixel; wv) AppleWebKit/537.36 Version/4.0 Chrome/131.0 Mobile Safari/537.36"
    mac_touch = 'Object.defineProperty(navigator, "platform", {value:"MacIntel"}); Object.defineProperty(navigator, "maxTouchPoints", {value:5});'
    profiles = [
        ("iPhone Safari", iphone, "", True),
        ("iPad Safari", ipad, "", True),
        ("iPad desktop-mode Safari", mac, mac_touch, True),
        ("Mac Safari", mac, "", False),
        ("iPhone standalone", iphone, 'Object.defineProperty(navigator, "standalone", {value:true})', False),
        ("standalone display", iphone, """const nativeMatch = window.matchMedia.bind(window);
         window.matchMedia = query => query === "(display-mode: standalone)" ? {matches:true} : nativeMatch(query);""", False),
        ("Chrome iOS", iphone.replace("Version/18.5", "CriOS/132.0"), "", False),
        ("Firefox iOS", iphone.replace("Version/18.5", "FxiOS/125.0"), "", False),
        ("Edge iOS", iphone.replace("Version/18.5", "EdgiOS/132.0 Version/18.5"), "", False),
        ("iOS embedded WebView", iphone.split("Version/")[0] + "Mobile/15E148", "", False),
        ("Android WebView", android, "", False),
        ("BOTIA session", iphone, "window.BotiaSession = {};", False),
    ]
    for name, ua, setup, visible in profiles:
        context = browser.new_context(user_agent=ua, viewport={"width":390, "height":844})
        context.route("https://**/*", lambda route: route.abort())
        if setup:
            context.add_init_script(setup)
        try:
            page = context.new_page()
            page.goto(origin + "/es/ingredients/haram.html", wait_until="load")
            banner = page.locator(".botia-ios-install")
            if visible:
                expect(banner).to_be_visible()
            else:
                expect(banner).to_be_hidden()
            if name == "iPhone Safari":
                if engine == "chromium":
                    reply = context.new_cdp_session(page).send("Page.getAppManifest")
                    assert not reply["errors"] and reply["url"] == origin + "/es/manifest.json", reply
                    assert json.loads(reply["data"])["start_url"] == "/es/try.html"
                page.goto(origin + "/pl/try.html")
                expect(banner).to_be_visible()
                banner.get_by_role("button", name="Zamknij").click()
                expect(banner).to_be_hidden()
                page.reload()
                expect(banner).to_be_hidden()
                page.goto(origin + "/ar/ingredients/halal.html")
                expect(banner).to_be_hidden()
            print(name + ": OK", flush=True)
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("web", type=Path)
    parser.add_argument("--browser", choices=("chromium", "webkit"), default="chromium")
    parser.add_argument("--executable", help="Optional path to a browser executable")
    args = parser.parse_args()
    web = args.web.resolve()
    with (web.parent / "informes/paginas.csv").open(encoding="utf-8-sig") as source:
        pages = list(csv.DictReader(source))
    check_site(web, pages, json.loads((web / "i18n/static-locales.json").read_bytes()))
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(LocalFiles, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = getattr(pw, args.browser).launch(executable_path=args.executable)
                check_banners(browser, f"http://127.0.0.1:{server.server_port}", args.browser)
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
