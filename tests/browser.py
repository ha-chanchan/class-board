"""Run with Playwright Python and Chromium. Set CHROMIUM_PATH for a system browser."""
import os
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=root))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
errors = []
with sync_playwright() as pw, TemporaryDirectory() as profile:
    def launch():
        engine = getattr(pw, os.getenv("BROWSER", "chromium"))
        return engine.launch_persistent_context(profile,
            executable_path=os.getenv("CHROMIUM_PATH"), timezone_id="America/Los_Angeles", has_touch=True)

    ctx = launch()
    page = ctx.pages[0]
    page.on("pageerror", lambda error: errors.append(str(error)))

    def moment(value):
        return datetime.fromisoformat(value + "+09:00")

    page.clock.install(time=moment("2026-12-03T07:59:00"))
    page.goto(url)

    def at(value):
        page.clock.set_system_time(moment(value))
        page.clock.run_for(1000)

    def value(id):
        return page.locator("#" + id).inner_text()

    def click(id):
        page.locator("#" + id).click()

    for t, subject in [
        ("07:59", "つぎのじかんを まとう"), ("08:00", "じゅんびちゅう"),
        ("08:25", "あさせいそう"), ("08:40", "あさのかい"), ("08:50", "さんすう"),
        ("09:35", "やすみじかん"), ("09:45", "こくご"), ("10:30", "ぎょうかんやすみ"),
        ("12:30", "きゅうしょく"), ("13:05", "はみがき"), ("13:15", "ひるやすみ"),
        ("14:20", "かえりのかい"), ("14:30", "きょうも おつかれさま！")]:
        at("2026-12-03T" + t)
        assert value("subject") == subject, (t, value("subject"))
    click("prevBtn")
    assert value("subject") == "かえりのかい"
    click("autoBtn")
    at("2026-12-03T09:35")
    click("nextBtn")
    assert value("period") == "2じかんめ"
    click("autoBtn")
    at("2026-12-03T09:33")
    assert value("remaining") == "2ふん"
    click("todayBtn")
    page.locator("#todayEditor select").first.select_option("ずこう")
    click("saveToday")
    page.reload()
    assert value("subject") == "ずこう"
    at("2026-12-03T08:45")
    assert value("nextSubject") == "ずこう"
    click("settingsBtn")
    page.select_option("#daySelect", "4")
    field = page.locator('[data-field="note"]').first
    field.fill("保存のテスト")
    page.select_option("#daySelect", "5")
    page.select_option("#daySelect", "4")
    assert field.input_value() == "保存のテスト"
    click("save")
    click("settingsBtn")
    click("addRow")
    page.locator("[data-remove]").first.click()
    click("closeSettings")
    at("2026-12-03T08:00")
    assert value("note") == "保存のテスト"
    click("settingsBtn")
    page.locator('[data-field="end"]').first.fill("08:26")
    page.once("dialog", lambda dialog: dialog.accept())
    click("save")
    assert page.locator("#settings").is_visible()
    click("closeSettings")
    click("todayBtn")
    at("2026-12-04T00:00")
    page.once("dialog", lambda dialog: dialog.accept())
    click("saveToday")
    assert page.locator("#todayDialog").is_visible()
    click("closeToday")
    at("2026-12-04T09:00")
    assert value("subject") == "こくご"
    ctx.set_offline(True)
    page.clock.fast_forward(46 * 60000)
    assert value("subject") == "さんすう"
    ctx.set_offline(False)
    for w,h in [(1920,1080),(1280,720),(1366,768),(1024,768),(393,852),(852,393)]:
        page.set_viewport_size({"width": w, "height": h})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (w,h)
        if w >= 1024:
            bottom = page.locator(".bottom").bounding_box()
            assert bottom["y"] + bottom["height"] <= h, (w,h,bottom)
    page.evaluate("() => {document.documentElement.requestFullscreen=()=>Promise.reject()}")
    click("fullBtn")
    click("fullBtn")
    assert page.locator("#settingsBtn").is_visible()
    at("2026-12-05T09:00")
    assert value("nextSubject") == "おしまい"
    ctx.close()
    ctx = launch()
    page = ctx.pages[0]
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.clock.install(time=moment("2026-12-10T08:05:00"))
    page.goto(url)
    assert value("note") == "保存のテスト"
    # Drive the same tick callback across two full school days. Sample the
    # retained heap after GC where the browser exposes Chromium diagnostics.
    cdp = ctx.new_cdp_session(page) if os.getenv("BROWSER", "chromium") == "chromium" else None
    def retained():
        if cdp:
            cdp.send("HeapProfiler.collectGarbage")
            return cdp.send("Runtime.getHeapUsage")["usedSize"]

    heap = []
    for day in [10, 11]:
        start = int(moment(f"2026-12-{day}T07:30").timestamp() * 1000)
        page.evaluate("""start => {
            for(let second=0; second<8*3600; second++)
                render(new Date(start+second*1000),true);
        }""", start)
        assert value("clock") == "15:29:59"
        assert value("nextSubject") == "おしまい"
        heap.append(retained())
    print("Retained JS heap after each simulated school day (bytes):", heap)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    assert value("subject") == "じゅんびちゅう"
    for i in range(12):
        click("nextBtn")
    click("autoBtn")
    assert value("subject") == "じゅんびちゅう"
    click("settingsBtn")
    page.select_option("#displayDay", "1")
    click("closeSettings")
    click("nextBtn")
    assert value("subject") == "あさどくしょ・よみきかせ"
    click("autoBtn")
    assert value("subject") == "じゅんびちゅう"
    click("todayBtn")
    page.locator("#todayEditor select").first.select_option("ずこう")
    click("saveToday")
    click("todayBtn")
    click("resetToday")
    assert page.locator("#todayEditor select").first.input_value() == "さんすう"
    click("closeToday")
    assert page.evaluate("Array.from({length:11},(_,n)=>minuteReading(n))") == [
        "0ぷん","1ぷん","2ふん","3ぷん","4ぷん","5ふん","6ぷん","7ふん","8ぷん","9ふん","10ぷん"]
    # Older settings remain readable even if the newer key is malformed.
    page.evaluate("""() => {
        localStorage.setItem('classboard-schedule-v2', localStorage.getItem('classboard-schedule-v3'));
        localStorage.setItem('classboard-schedule-v3', '{');
    }""")
    page.reload()
    assert value("note") == "保存のテスト"
    assert page.evaluate("localStorage.getItem('classboard-schedule-v3')") == "{"
    assert not errors, errors
    ctx.close()
server.server_close()
print("Browser regression checks passed.")
