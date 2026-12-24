"""Live browser test on a separate loopback port with an isolated profile."""

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
output = root / ".testbrowser"
output.mkdir(exist_ok=True)
url = "http://127.0.0.1:18762"
with tempfile.TemporaryDirectory(dir=output) as temp:
    os.environ["FETCH_HOME"] = str(Path(temp) / "profile")
    from backend.core import Settings, db, save

    save("settings", Settings(folder=str(output / "Downloads" / "Media")).model_dump())
    db.close()
    server = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import backend.core as core,uvicorn; core.HOST='127.0.0.1:18762'; uvicorn.run('backend.main:app',host='127.0.0.1',port=18762,access_log=False)",
        ],
        cwd=root,
    )
    try:
        for i in range(30):
            time.sleep(0.25)
            if server.poll() is not None:
                raise RuntimeError("Server failed to start")
            try:
                with urllib.request.urlopen(url + "/api/health") as r:
                    if b"yt-dlp" in r.read():
                        break
            except OSError:
                pass
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(has_touch=True)
            page.on("pageerror", lambda exc: print("PAGE ERROR", exc))
            for name in ("Queue", "History", "Settings"):
                page.goto(url + "#view=" + name.lower())
                if name == "Settings":
                    expect(
                        page.get_by_role("combobox", name="Default quality")
                    ).to_be_visible()
                else:
                    expect(
                        page.get_by_role("heading", name=name, exact=True)
                    ).to_be_visible()
                assert "#" not in page.url
                page.goto("about:blank")
            page.goto(url)
            for width in [1440, 1215, 1024, 768, 390, 320]:
                page.set_viewport_size(
                    dict(width=width, height=732 if width == 1215 else 880)
                )
                page.wait_for_timeout(500)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.screenshot(path=output / f"{width}.png")
                toolbar = page.locator(".toolbar").bounding_box()
                assert toolbar["height"] <= 54 and 10 <= toolbar["y"] <= 36
                assert abs(toolbar["x"] + toolbar["width"] / 2 - width / 2) < 1
                for view in ["Queue", "History", "Downloads"]:
                    page.get_by_role("button", name=view, exact=True).click()
                    panel = page.locator(".workspace").bounding_box()
                    assert page.locator(".toolbar").bounding_box() == toolbar
                    assert abs(panel["x"] - toolbar["x"]) < 1
                    assert abs(panel["width"] - toolbar["width"]) < 1
                    assert 10 <= panel["y"] - toolbar["y"] - toolbar["height"] <= 14
                    if view == "Queue":
                        page.screenshot(
                            path=output / f"{width}-queue.png", animations="disabled"
                        )
                bar = page.locator(".paste")
                compact = bar.bounding_box()["height"]
                assert compact <= 54
                field = page.get_by_role("textbox", name="Media links")
                field.fill("https://example.com/one\nhttps://example.com/two")
                assert bar.bounding_box()["height"] > compact
                field.fill("")
            page.set_viewport_size(dict(width=1440, height=850))
            page.get_by_role("button", name="Download settings", exact=True).click()
            destination = page.get_by_role("button", name="Change download location")
            expect(destination).to_be_visible()
            page.get_by_text("Files and naming", exact=True).click()
            expect(
                page.get_by_role("button", name="Browse", exact=True)
            ).to_be_visible()
            new_folder = Path(temp) / "Saved media"
            page.get_by_label("Download folder", exact=True).fill(str(new_folder))
            page.set_viewport_size(dict(width=320, height=730))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.get_by_text("Save settings", exact=True).click()
            expect(destination).to_contain_text("Saved media")
            page.reload()
            expect(destination).to_contain_text("Saved media")
            page.set_viewport_size(dict(width=1440, height=850))
            page.get_by_role("button", name="Download settings", exact=True).click()
            page.get_by_text("Engine health", exact=True).click()
            expect(page.get_by_text("yt-dlp", exact=True)).to_be_visible(timeout=15000)
            quality = page.get_by_role("combobox", name="Default quality")
            quality.click()
            expect(page.get_by_role("option", name="1080p")).to_be_visible()
            page.wait_for_timeout(230)
            page.screenshot(path=output / "quality-settings.png")
            page.keyboard.press("ArrowDown")
            expect(page.get_by_role("option", name="4320p")).to_be_focused()
            page.keyboard.press("Enter")
            expect(quality).to_have_text("4320p")
            quality.click()
            page.get_by_role("option", name="Best quality", exact=True).click()
            workers = page.get_by_role("spinbutton", name="Simultaneous downloads")
            expect(workers).to_have_value("5")
            expect(page.get_by_role("spinbutton", name="Speed limit")).to_have_value(
                "0"
            )
            page.get_by_role("button", name="Increase Simultaneous downloads").click()
            expect(workers).to_have_value("6")
            workers.press("ArrowDown")
            expect(workers).to_have_value("5")
            page.set_viewport_size(dict(width=320, height=730))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=output / "settings-mobile.png", full_page=True)
            page.set_viewport_size(dict(width=1440, height=850))
            page.get_by_text("Save settings").click()
            expect(page.get_by_role("status")).to_contain_text("Settings saved")
            page.wait_for_timeout(300)
            page.screenshot(path=output / "settings.png", full_page=True)
            page.get_by_role("button", name="Downloads", exact=True).click()
            for width in [1440, 390]:
                page.set_viewport_size(dict(width=width, height=850))
                box = page.get_by_role("textbox", name="Media links")
                box.fill("http://127.0.0.1/")
                box.press("Enter")
                expect(page.get_by_role("alert")).to_be_visible()
                page.get_by_label("Remove preview").click()
                box.evaluate(
                    """(el,url)=>{const dt=new DataTransfer();dt.setData('text/plain',url);el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))}""",
                    "https://www.youtube.com/watch?v=jNQXAC9IVRw",
                )
                expect(page.locator(".result .primary")).to_be_visible(timeout=120000)
                page.locator(".poster").evaluate("(image) => image.decode()")
                page.screenshot(path=output / f"{width}-preview.png", full_page=True)
                menu = page.get_by_role("combobox", name="Quality", exact=True)
                if width == 390:
                    menu.tap()
                else:
                    menu.click()
                expect(page.get_by_role("listbox")).to_be_visible()
                page.wait_for_timeout(230)
                page.screenshot(path=output / f"{width}-menu.png")
                page.keyboard.press("Escape")
                expect(menu).to_be_focused()
                output_type = page.get_by_role("combobox", name="Download as")
                output_type.click()
                page.get_by_role("option", name="MP3 audio").click()
                expect(menu).to_have_count(0)
                output_type.click()
                page.get_by_role("option", name="Video with audio").click()
                more = page.get_by_text("More options", exact=True)
                more.click()
                page.get_by_role("button", name="Increase Start").click()
                start = page.get_by_role("spinbutton", name="Start")
                expect(start).to_have_value("1")
                start.fill("")
                toggle = page.get_by_role("switch", name="Save thumbnail")
                toggle.click()
                expect(toggle).to_be_checked()
                page.wait_for_timeout(250)
                page.evaluate("window.scrollTo(0, 0)")
                page.screenshot(path=output / f"{width}-extras.png", full_page=True)
                toggle.press("Space")
                expect(toggle).not_to_be_checked()
                more.click()
                if width == 1440:
                    box.press("Enter")
                else:
                    page.locator(".result .primary").click()
                expect(page.locator(".job").first).to_be_visible()
                expect(page.get_by_text("Open file", exact=True)).to_have_count(
                    1 if width == 1440 else 2, timeout=180000
                )
                page.screenshot(path=output / f"{width}-finished.png", full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert any(file.is_file() for file in new_folder.rglob("*"))
                print("Download finished", width, flush=True)
                if width == 1440 and os.getenv("TEST_SCREENSHOT"):
                    page.set_viewport_size(dict(width=1260, height=710))
                    box.fill(
                        "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
                    )
                    box.press("Enter")
                    expect(page.locator(".poster")).to_be_visible(timeout=30000)
                    page.locator(".poster").evaluate("(image) => image.decode()")
                    page.mouse.move(0, 0)
                    page.wait_for_timeout(450)
                    page.screenshot(path=output / "workspace.png")
                    page.get_by_label("Remove preview").click()
            page.get_by_role("button", name="History", exact=True).click()
            page.get_by_label("Search history", exact=True).fill("zoo")
            expect(page.locator(".job")).to_have_count(2)
            row = page.locator(".historyRow").first
            for width in [1215, 768, 320, 390]:
                page.set_viewport_size(dict(width=width, height=732))
                expect(row.locator("time")).to_be_visible()
                expect(row.locator(".jobInfo")).to_contain_text("320 × 240")
                if width == 1215:
                    assert row.bounding_box()["height"] <= 58
                actions = [
                    row.get_by_role("button", name=label, exact=True)
                    for label in ("Re-download", "Open file", "Open folder")
                ]
                for button in actions:
                    expect(button).to_be_visible()
                assert len({button.bounding_box()["y"] for button in actions}) == 1
                assert row.evaluate("el => el.scrollWidth <= el.clientWidth")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.screenshot(
                    path=output / f"{width}-history.png", animations="disabled"
                )
            page.get_by_label("Search history", exact=True).fill("nonmatching")
            expect(page.locator(".job")).to_have_count(0)
            page.get_by_role("button", name="Clear Search history").click()
            expect(page.locator(".job")).to_have_count(2)
            row.get_by_role("button", name="Convert", exact=True).click()
            expect(row.get_by_role("combobox", name="Convert to")).to_be_visible()
            row.get_by_role("combobox", name="Output size").click()
            page.get_by_role("option", name="144p").click()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=output / "convert-phone.png", full_page=True)
            convert = row.get_by_role("button", name="Convert copy")
            assert convert.evaluate(
                "el => getComputedStyle(el).backgroundColor === 'rgb(8, 9, 10)'"
            )
            convert.click()
            expect(row.locator(".jobInfo")).to_contain_text("144 ·", timeout=60000)
            expect(row.locator(".jobInfo")).to_contain_text("MP4")
            row.get_by_label("File details").click()
            row.get_by_role("button", name="Favorite", exact=True).click()
            expect(row.get_by_role("button", name="Unfavorite")).to_be_visible()
            page.get_by_label("Favorites only").click()
            expect(page.locator(".job")).to_have_count(1)
            row.get_by_text("Archive", exact=True).click()
            expect(page.locator(".job")).to_have_count(0)
            page.get_by_label("History filters").click()
            page.get_by_role("button", name="View archive").click()
            expect(row).to_be_visible()
            row.get_by_label("File details").click()
            row.get_by_text("Restore", exact=True).click()
            expect(page.locator(".job")).to_have_count(0)
            page.get_by_role("button", name="Back to history").click()
            page.get_by_label("Favorites only").click()
            expect(page.locator(".job")).to_have_count(3)
            page.get_by_role("combobox", name="File type").click()
            page.get_by_role("option", name="MP4", exact=True).click()
            expect(page.locator(".job")).to_have_count(1)
            with page.expect_download() as export:
                page.get_by_role("button", name="Export JSON").click()
            import json

            records = json.loads(export.value.path().read_text())
            assert (
                len(records) == 1
                and "path" not in records[0]["files"][0]
                and "url" not in records[0]
            )
            page.get_by_role("combobox", name="File type").click()
            page.get_by_role("option", name="All formats").click()
            page.get_by_label("History filters").click()
            print(
                "History conversion, favorites, archive and export passed", flush=True
            )
            if os.getenv("TEST_CAROUSEL"):
                page.get_by_role("button", name="Downloads", exact=True).click()
                expect(
                    page.get_by_role("button", name="Instagram", exact=True)
                ).to_have_count(0)
                box.fill("https://www.instagram.com/p/BQ0eAlwhDrw/")
                box.press("Enter")
                all_items = page.get_by_role("checkbox", name="Select all")
                expect(all_items).to_be_checked(timeout=90000)
                page.locator(".griditems").get_by_role("checkbox").first.tap()
                expect(all_items).to_have_attribute("aria-checked", "mixed")
                page.get_by_role("switch", name="Save as ZIP").tap()
                page.wait_for_timeout(300)
                page.evaluate("window.scrollTo(0, 0)")
                page.screenshot(path=output / "carousel.png", full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert page.locator(".griditems .checkControl").evaluate_all(
                    "items => items.every(el => el.scrollHeight <= el.clientHeight + 1)"
                )
                all_items.press("Space")
                expect(all_items).to_be_checked()
                all_items.press("Space")
                expect(page.locator(".result .primary")).to_be_disabled()
                print("Carousel controls passed", flush=True)
            import secrets

            pin = str(100000 + secrets.randbelow(900000))
            lock_all = page.get_by_role("button", name="Lock all views", exact=True)
            unlock_all = page.get_by_role("button", name="Unlock all views", exact=True)
            lock_all.click()
            page.get_by_label("PIN", exact=True).fill(pin)
            page.get_by_label("Confirm PIN", exact=True).fill(pin)
            page.get_by_text("Set PIN and hide", exact=True).click()
            expect(page.locator(".poster")).to_have_count(0)

            def navigate(view):
                page.get_by_role("button", name=view, exact=True).click()

            def unlock():
                unlock_all.click()
                page.get_by_label("PIN", exact=True).fill(pin)
                page.get_by_role("button", name="Unlock", exact=True).click()
                expect(lock_all).to_be_visible()

            title = page.locator(".job h3").first
            navigate("Queue")
            expect(title).to_have_text("Hidden download")
            unlock()
            for view in ["Queue", "History", "Downloads", "History"]:
                navigate(view)
                expect(title).to_have_text("Me at the zoo")
                expect(lock_all).to_be_visible()
                expect(page.get_by_role("dialog")).to_have_count(0)
            page.get_by_role("button", name="Re-download", exact=True).first.click()
            expect(page.locator(".poster").first).to_be_visible(timeout=120000)
            navigate("Queue")
            lock_all.click()
            for view in ["Queue", "History", "Downloads"]:
                navigate(view)
                expect(title).to_have_text("Hidden download")
                expect(unlock_all).to_be_visible()
                expect(page.get_by_text("Open file", exact=True)).to_have_count(0)
            expect(page.locator(".poster")).to_have_count(0)
            expect(page.get_by_text("Me at the zoo", exact=True)).to_have_count(0)
            unlock()
            expect(page.locator(".poster").first).to_be_visible()
            navigate("History")
            expect(title).to_have_text("Me at the zoo")
            for view in ["History", "Queue", "Downloads"]:
                navigate(view)
                page.reload()
                expect(
                    page.get_by_role("button", name=view, exact=True)
                ).to_have_attribute("aria-current", "page")
                expect(lock_all).to_be_visible()
                expect(title).to_have_text("Me at the zoo")
                expect(page.get_by_role("dialog")).to_have_count(0)
            lock_all.click()
            expect(unlock_all).to_be_visible()
            page.reload()
            expect(title).to_have_text("Hidden download")
            expect(unlock_all).to_be_visible()
            print("App-wide unlock, lock and reload privacy passed", flush=True)
            unlock()
            navigate("Downloads")
            # Simulate the browser's link drag payload, including a duplicate.
            flower = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
            box.evaluate(
                """(el,url)=>{
                const data=new DataTransfer()
                data.setData("text/uri-list",[url,url,url+"?copy=2"].join("\\r\\n"))
                el.dispatchEvent(new DragEvent("drop",{dataTransfer:data,bubbles:true,cancelable:true}))
            }""",
                flower,
            )
            batch = page.get_by_role("button", name="Queue all selected")
            expect(batch).to_be_enabled(timeout=60000)
            expect(page.locator(".result")).to_have_count(2)
            first = page.locator(".result").first
            first.get_by_role("combobox", name="Container").click()
            page.get_by_role("option", name="Matroska MKV").click()
            first.get_by_text("File name", exact=True).click()
            first.get_by_label("Name without extension", exact=True).fill("Flower test")
            batch.click()
            expect(page.locator(".result")).to_have_count(0)
            navigate("Queue")
            expect(page.get_by_text("Open file", exact=True)).to_have_count(
                5, timeout=90000
            )
            expect(page.locator(".job").filter(has_text="MKV")).to_have_count(1)
            print("Drop, deduplication and mixed-format batch passed", flush=True)
            browser.close()
    finally:
        server.terminate()
        server.wait()
