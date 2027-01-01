"""Optional Chrome smoke test. Run with uv run --with playwright python tests/site_browser.py [--live]."""
import argparse
import json
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from xml.etree import ElementTree

from playwright.sync_api import expect, sync_playwright

SITE = Path(__file__).resolve().parents[1] / "site"
LIVE = "https://indexweft.vercel.app"
REPO = "https://github.com/ufodia/indexweft"
PATHS = {"en": "/", "tr": "/tr/"}
VERIFICATION = "google6beb3f6bb777667e.html"


def check_discovery(request, base):
    # Verification requires the literal filename. Do not follow a clean-URL redirect.
    proof = request.get(f"{base}/{VERIFICATION}", max_redirects=0)
    assert proof.status == 200, (proof.status, proof.url)
    assert proof.body() == f"google-site-verification: {VERIFICATION}".encode("ascii")
    sitemap = request.get(f"{base}/sitemap.xml", max_redirects=0)
    assert sitemap.status == 200
    entries = ElementTree.fromstring(sitemap.body()).findall("{*}url/{*}loc")
    assert sorted(entry.text for entry in entries) == sorted(LIVE + path for path in PATHS.values())
    if base == LIVE:
        for rule in json.loads((SITE / "vercel.json").read_text(encoding="utf8"))["redirects"]:
            path = rule["destination"]
            assert path in PATHS.values()
            redirect = request.get(base + rule["source"], max_redirects=0)
            assert redirect.status in (301, 308), (rule, redirect.status)
            assert redirect.headers["location"] in (path, base + path), (rule, redirect.headers["location"])


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def origin(live):
    if live:
        yield LIVE
        return
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticFiles, directory=SITE)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Overflow at {page.url}"


def check(page, base, lang, mobile, reduced):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    if base != LIVE:
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/")
                   else route.abort())
    # Exercise the Clipboard API boundary without changing or reading the OS clipboard.
    page.add_init_script("navigator.clipboard.writeText = async text => { window.copied = text }")
    url = base + PATHS[lang]
    other = "en" if lang == "tr" else "tr"
    find = page.locator
    page.goto(url)
    expect(page).to_have_url(url)
    expect(find("html")).to_have_attribute("lang", lang)
    expect(find('link[rel="canonical"]')).to_have_attribute("href", LIVE + PATHS[lang])
    for code, path in {**PATHS, "x-default": "/"}.items():
        expect(find(f'link[rel="alternate"][hreflang="{code}"]')).to_have_attribute("href", LIVE + path)
    expect(find("header .git")).to_have_attribute("href", REPO)
    expect(find('#navigation a[href^="https:"]')).to_have_attribute("href", REPO + "#readme")
    expect(find("#install a.link")).to_have_attribute("href", REPO + "#install-once-for-a-user")
    expect(find(".language")).to_have_attribute("href", PATHS[other])
    assert find('a[href^="#"]').evaluate_all("links => links.every(a => document.getElementById(a.hash.slice(1)))")
    page.evaluate("document.fonts.ready")
    fits(page)

    page.keyboard.press("Tab")
    expect(find(".skip")).to_be_focused()
    menu, nav = find("#menu"), find("#navigation")
    if mobile:
        expect(nav).to_be_hidden()
        menu.press("Enter")
        expect(nav).to_be_visible()
        expect(nav.locator("a").first).to_be_focused()
        expect(menu).to_have_attribute("aria-expanded", "true")
        page.keyboard.press("Escape")
        expect(nav).to_be_hidden()
        expect(menu).to_be_focused()
    else:
        expect(menu).to_be_hidden()
        expect(nav).to_be_visible()

    motion = find("#motion")
    expect(motion).to_be_visible()
    if reduced:
        expect(motion.locator("use")).to_have_attribute("href", "#play")
        motion.click()
    expect(motion.locator("use")).to_have_attribute("href", "#pause")
    motion.press("Space")
    expect(motion.locator("use")).to_have_attribute("href", "#play")

    if mobile:
        menu.tap()
    nav.locator('a[href="#demo"]').click()
    expect(page).to_have_url(url + "#demo")
    expect(find("#demo")).to_be_in_viewport()
    expect(menu).to_have_attribute("aria-expanded", "false")

    def choose(group, value):
        find(f'[data-{group}="{value}"]').click()
        expect(find(f'[data-{group}][aria-pressed="true"]')).to_have_attribute(f"data-{group}", value)
        fits(page)

    expect(find("#issues")).to_have_text("8")
    route = find("#routes details").filter(has_text="/old/")
    route.locator("summary").press("Enter")
    expect(route.locator("p.original")).to_be_visible()
    expect(route.locator("summary span:visible")).to_have_text("301 → /tr/")
    choose("view", "after")
    expect(find("#issues")).to_have_text("0")
    expect(route.locator("summary span:visible")).to_have_text("301 → /en/")
    choose("view", "before")
    top = find("#compare").evaluate("el => el.offsetTop")
    find("#compare").press("Enter")
    expect(find("#issues")).to_have_text("0")
    assert find("#compare").evaluate("el => el.offsetTop") == top
    choose("mode", "traffic")
    expect(find("#release")).to_be_hidden()
    expect(find("#traffic")).to_be_visible()
    expect(find(".stack span")).to_have_text(["60", "40", "70", "20"])
    choose("mode", "release")
    expect(find("#release")).to_be_visible()
    expect(find("#traffic")).to_be_hidden()

    for agent, invoke in [("claude-code", "/indexweft"), ("codex", "$indexweft")]:
        choose("agent", agent)
        command = f"npx skills add ufodia/indexweft -s indexweft -g -a {agent} --copy"
        expect(find("#cmd")).to_have_text(command)
        expect(find("#invoke")).to_have_text(invoke)
        find("#copy").click()
        page.wait_for_function("expected => window.copied === expected", arg=command)
        expect(find(".feedback")).not_to_be_empty()
        fits(page)
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw new Error('denied') } }")
    find("#copy").click()
    expect(find("#cmd")).to_be_focused()
    assert page.evaluate("getSelection().toString()") == find("#cmd").inner_text()
    find(".language").click()
    expect(page).to_have_url(base + PATHS[other] + "#demo")
    expect(find("html")).to_have_attribute("lang", other)
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help=f"Use {LIVE} instead of the local site")
    with origin(parser.parse_args().live) as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        print("Chrome", browser.version, base, flush=True)
        request = playwright.request.new_context()
        try:
            check_discovery(request, base)
        finally:
            request.dispose()
        for width, height, reduced in [(320, 740, True), (390, 844, False), (1280, 800, True), (1440, 960, False)]:
            for lang in PATHS:
                mobile = width < 768
                page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=mobile,
                                        has_touch=mobile, reduced_motion="reduce" if reduced else "no-preference")
                page.set_default_timeout(5000)
                page.set_default_navigation_timeout(20000)
                print(lang, width, height, f"reduced={reduced}", end=" ", flush=True)
                check(page, base, lang, mobile, reduced)
                page.close()
                print("PASS", flush=True)
        browser.close()
