"""Check the compiled companion or the public production link, without sending media."""

import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
output = root / ".testbrowser"
output.mkdir(exist_ok=True)
local = "http://127.0.0.1:18761/"
production = "https://grabit-prabhmannat.vercel.app/"


class Static(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        calls = []
        page.on("request", lambda request: calls.append(request.url))
        assert page.goto(url).status == 200

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def link(name):
            return page.get_by_role("link", name=name, exact=True)

        box = page.get_by_label("Media links")
        expect(box).to_be_visible()
        for name in ("Queue", "History", "Settings"):
            expect(link("Open " + name + " on this PC")).to_have_attribute(
                "href", local + "#view=" + name.lower()
            )
        expect(link("Windows ZIP")).to_have_attribute(
            "href", "https://github.com/PRABHMANNAT/GrabIt/archive/refs/heads/main.zip"
        )
        seen = set()
        picture = page.locator(".guide img")
        for width in (1240, 950, 651, 390, 320):
            page.set_viewport_size({"width": width, "height": 800})
            page.evaluate("document.fonts.ready")
            picture.evaluate("img=>img.decode()")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width
            )
            if width in (1240, 390, 320):
                page.screenshot(
                    path=output / f"companion-{width}.png",
                    full_page=True,
                    animations="disabled",
                )
        for _ in range(6):
            picture.evaluate("img=>img.decode()")
            seen.add(picture.get_attribute("src"))
            button("Next screenshot").click()
        assert len(seen) == 6
        button("Previous screenshot").click()
        box.fill("@instagram\n@instagram\nhttps://example.org/clip.webm")
        expect(page.locator(".draft")).to_have_count(2)
        box.evaluate(
            """el=>{const data=new DataTransfer();data.setData('text/uri-list','https://example.org/film.mov');el.dispatchEvent(new DragEvent('drop',{dataTransfer:data,bubbles:true,cancelable:true}))}"""
        )
        expect(page.locator(".draft")).to_have_count(3)
        expect(link("Open GrabIt")).to_have_attribute(
            "href",
            local
            + "#links=%40instagram%0Ahttps%3A%2F%2Fexample.org%2Fclip.webm%0Ahttps%3A%2F%2Fexample.org%2Ffilm.mov",
        )
        box.fill("https://example.org/setup.exe")
        expect(page.get_by_role("alert")).to_be_visible()
        expect(link("Open GrabIt")).to_have_count(0)
        button("Clear links").click()
        expect(link("Open GrabIt")).to_have_attribute("href", local)
        assert all(u.startswith(url) and "/api/" not in u for u in calls), calls
        print(
            "Companion passed on",
            url,
            "with six screenshots and no API calls",
            flush=True,
        )
        browser.close()


if __name__ == "__main__":
    if "--production" in sys.argv:
        check(production)
    else:
        with ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(Static, directory=str(root / "web-dist"))
        ) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}/")
            finally:
                server.shutdown()
