"""Generate localized Open Graph cards using the local site, Chrome and Playwright."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[1] / 'site'

CARD = """
html {scrollbar-gutter: auto}
.wrap {width: 90%}
header {position:absolute; left:0; right:0; top:44px; border:0}
.bar {height:auto}
.brand {font-size:32px}
.brand img {width:43px; height:43px}
nav, .actions, .buttons, .art-tools, .intro p {display:none}
.stage {height:630px}
.intro {padding:182px 0 0; width:58%}
.eyebrow {font-size:16px}
h1 {font-size:76px; margin-top:28px}
.platforms {position:absolute; top:522px; font-size:21px; gap:24px}
.platforms svg {font-size:29px}
.art {left:47%; width:59%}
"""

if __name__ == '__main__':
    handler = partial(SimpleHTTPRequestHandler, directory=SITE)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as p:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = p.chromium.launch(channel='chrome')
            page = browser.new_page(viewport={'width': 1200, 'height': 630}, reduced_motion='reduce')
            for lang, path in [('tr', '/tr/'), ('en', '/')]:
                page.goto(f'http://127.0.0.1:{server.server_port}{path}')
                page.add_style_tag(content=CARD)
                page.evaluate('document.fonts.ready')
                page.wait_for_function('document.querySelector("#weave").width > 600')
                page.screenshot(path=SITE / f'share-{lang}.png')
            browser.close()
        finally:
            server.shutdown()
            thread.join()
