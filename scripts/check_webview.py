"""Regression checks for the public URLs and the two exact paths used by Flutter."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class LocalFiles(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def copyfile(self, source, output):
        try:
            super().copyfile(source, output)
        except (BrokenPipeError, ConnectionResetError):
            pass  # The browser can cancel assets while following a redirect.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("web", type=Path, help="Generated web directory")
    parser.add_argument("--chromium", help="Path to Chrome/Chromium, if installed separately")
    args = parser.parse_args()
    web = args.web.resolve()
    if not (web / "pl/ingredients/haram.html").is_file():
        parser.error("Pass the generated web directory containing pl/ingredients/haram.html.")

    product = "gtin=8410000000000&market=ES&product=Test&trigger=haram"
    raw = "/ingredients/haram.html"
    pl = "/pl" + raw
    cases = [
        (raw + "?lang=ko&" + product, "/ko" + raw + "?" + product, 1),
        (raw + "?lang=pl&" + product, pl + "?" + product, 1),
        (pl + "?lang=pl&gtin=8410000000000", pl + "?lang=pl&gtin=8410000000000", 0),
        (pl + "?lang=es&gtin=8410000000000", "/es" + raw + "?gtin=8410000000000", 1),
        (raw + "?tag=a&lang=pl&tag=b&product=A%20B&flag#label",
         pl + "?tag=a&tag=b&product=A%20B&flag#label", 1),
    ]
    user_agent = "Mozilla/5.0 (Linux; Android 14; Device; wv) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(LocalFiles, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=args.chromium)
                for native in (False, True):
                    context = browser.new_context(user_agent=user_agent if native else None, locale="de-DE")
                    context.route("https://**/*", lambda request: request.abort())
                    page = context.new_page()
                    requests = []
                    page.on("request", lambda r: requests.append(r.url) if
                            r.is_navigation_request() and r.frame == page.main_frame else None)
                    for start, end, count in cases:
                        requests.clear()
                        page.goto(origin + start, wait_until="commit")
                        page.wait_for_url(origin + end, wait_until="load")
                        page.wait_for_timeout(2100)
                        assert len(requests) == count + 1 and page.url == origin + end, (requests, page.url)
                        invite = page.locator(".botia-app-invite")
                        if native:
                            expect(invite).to_be_hidden()
                        else:
                            expect(invite).to_be_visible()
                    for name, module in (("traceability", "traceability"), ("nutrition_facts", "nutrition")):
                        path = f"/ingredients/{name}.html"
                        start = path + "?lang=pl&" + product
                        expected = start if native else "/pl" + path + "?" + product
                        page.goto(origin + start, wait_until="commit")
                        page.wait_for_url(origin + expected, wait_until="load")
                        title = json.loads((web / f"i18n/pl/{module}.json").read_bytes())["title"]
                        expect(page.locator("h1")).to_have_text(title)
                    context.close()
                context = browser.new_context()
                context.route("https://**/*", lambda request: request.abort())
                page = context.new_page()
                page.add_init_script("""addEventListener('load', () => {
                  setTimeout(() => {window.BotiaSession = {lang:'pl'};}, 900);
                });""")
                page.goto(origin + pl)
                expect(page.locator(".botia-app-invite")).to_be_hidden(timeout=4000)
                browser.close()
        finally:
            server.shutdown()
    print("OK: public routing, native paths, WebView user agent and late session.")


if __name__ == "__main__":
    main()
