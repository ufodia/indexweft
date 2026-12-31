"""Optional local Chrome smoke test. Requires Playwright, never contacts a site."""
from pathlib import Path
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/indexweft"


def report(*args):
    return subprocess.check_output([sys.executable, "-I", "-B", SKILL / "scripts/audit.py",
                                    *args, "--format", "html"])


def check(folder):
    before, after = [SKILL / "assets" / name for name in ("before.json", "after.json")]
    first, second = folder / "before.html", folder / "recheck.html"
    first.write_bytes(report(before))
    second.write_bytes(report(after, "--before", before))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            for width, motion in [(320, "reduce"), (390, "no-preference"), (1280, "reduce"), (1440, "no-preference")]:
                page = browser.new_page(offline=True, viewport={"width": width, "height": 920}, reduced_motion=motion)
                external = []
                page.on("request", lambda r: external.append(r.url) if not r.url.startswith("file:") else None)
                for file in (first, second):
                    page.goto(file.as_uri())
                    assert page.locator("script").count() == 0
                    assert page.locator(".group").count() == (8 if file == first else 0)
                    assert page.locator("tbody tr").count() == 5
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.keyboard.press("Tab")
                    assert page.locator("summary:focus-visible").count() == 1
                    page.keyboard.press("Enter")
                    assert not page.locator("details").first.evaluate("el => el.open")
                    page.keyboard.press("Space")
                    assert page.locator("details").first.evaluate("el => el.open")
                    assert not page.evaluate("document.getAnimations().length")
                page.goto((ROOT / "assets/indexweft.svg").as_uri())
                if motion == "reduce":
                    assert not page.evaluate("document.getAnimations().length")
                assert not external
                page.close()
                print("PASS", browser.version, width, motion)
        finally:
            browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        check(Path(temp))
