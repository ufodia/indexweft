"""Build both localised pages from the same template and offline skill fixtures."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE, SKILL = ROOT / 'site', ROOT / 'skills/indexweft'
ORIGIN = 'https://indexweft.vercel.app'
REPO = 'https://github.com/ufodia/indexweft'

# Reader-facing interpretations of the bundled release. Keep the controls and
# the intentional exclusion visible in both snapshots.
ROUTES = [
    ('/en/', 'noindex', 'Eligible|Uygun',
     'JavaScript adds noindex to the rendered English page. The sitemap still lists it.|İngilizce sayfaya JavaScript ile noindex ekleniyor. Sayfa hâlâ site haritasında.',
     'The source and rendered page agree. The English page links back to its Turkish alternative.|Kaynak ve oluşturulan sayfa uyumlu. İngilizce sayfa Türkçe karşılığına geri bağlanıyor.'),
    ('/tr/', 'X-Robots-Tag', 'Eligible|Uygun',
     'The HTTP header says noindex. The sitemap includes this URL and the language links need review.|HTTP başlığı noindex diyor. Site haritası bu adresi içeriyor ve dil bağlantıları incelenmeli.',
     'The exclusion header is gone. Both language versions link to each other.|Engelleyici başlık kaldırıldı. İki dil sürümü birbirine bağlanıyor.'),
    ('/old/', '301 → /tr/', '301 → /en/',
     'The retired English address points to a restricted Turkish page. Its planned destination is /en/.|Eski İngilizce adres, dizine kapalı Türkçe sayfaya gidiyor. Hedef /en/ olmalı.',
     'One permanent redirect leads to the intended English page.|Tek bir kalıcı yönlendirme doğru İngilizce sayfaya gidiyor.'),
    ('/', 'Eligible|Uygun', 'Eligible|Uygun',
     'The home page returns 200 and stays in the sitemap.|Ana sayfa 200 döndürüyor ve site haritasında yer alıyor.', None),
    ('/draft/', 'Excluded|Dizin dışı', 'Excluded|Dizin dışı',
     'The draft is intentionally excluded. Keep its noindex rule and leave it out of the sitemap.|Taslak bilinçli olarak dizine kapalı. noindex kuralını koruyun ve bu adresi site haritasına eklemeyin.', None),
]


def routes(language):
    def local(s):
        return s.split('|')[language] if '|' in s else s

    for i, (path, start, end, evidence, fixed) in enumerate(ROUTES):
        attrs = ' open' if not i else ''
        yield (f'<details name="route"{attrs}><summary><code>{path}</code>'
               f'<span class="original{" flag" if fixed else ""}">{local(start)}</span>'
               f'<span class="revised">{local(end)}</span>'
               '<svg><use href="#plus"/></svg></summary>'
               f'<p class="original">{local(evidence)}</p><p class="revised">{local(fixed or evidence)}</p></details>')


def sample(script, *args):
    result = subprocess.run(
        [sys.executable, '-I', '-B', 'scripts/' + script, *args],
        cwd=SKILL, capture_output=True, check=True)
    return json.loads(result.stdout)


def pages():
    before = sample('audit.py', 'assets/before.json')
    after = sample('audit.py', 'assets/after.json', '--before', 'assets/before.json', '--strict')
    clicks = sample('search_delta.py', 'assets/queries-before.csv', 'assets/queries-after.csv',
                    '--chart-clicks', '100', '90')
    chart = clicks['chart_comparison']
    snapshot = (len(before['pages']), before['counts']['blocker'], before['counts']['review'],
                len(after['comparison']['cleared']), len(after['findings']), len(after['comparison']['unverified']),
                clicks['before']['clicks'], clicks['after']['clicks'], chart['chart_click_delta'])
    if snapshot != (5, 4, 4, 8, 0, 0, 60, 70, -10):
        raise ValueError('The demo fixtures changed. Reconcile the charts and copy before publishing.')
    template = (ROOT / 'tools/page.html').read_text(encoding='utf8')
    for i, lang in enumerate(('en', 'tr')):
        path = '/' if i == 0 else '/tr/'
        html = re.sub(r'\{\{([^|{}]+)\|([^|{}]+)\}\}', lambda m: m.group(i+1), template)
        html = html.replace('{{routes}}', '\n'.join(routes(i)))
        for key, value in {'lang':lang, 'origin':ORIGIN, 'repo':REPO, 'path':path,
                           'other':'/tr/' if i == 0 else '/'}.items():
            html = html.replace('{{' + key + '}}', value)
        if '{{' in html:
            raise ValueError('Unresolved page field')
        yield SITE / path.lstrip('/') / 'index.html', html
    links = ''.join(f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{ORIGIN}{path}"/>' + '\n'
                    for lang, path in [('en', '/'), ('tr', '/tr/'), ('x-default', '/')])
    items = ''.join(f'  <url>\n    <loc>{ORIGIN}{url}</loc>\n{links}  </url>\n' for url in ['/', '/tr/'])
    yield SITE / 'sitemap.xml', ('<?xml version="1.0" encoding="UTF-8"?>\n'
                                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + items + '</urlset>\n')
    yield SITE / 'robots.txt', f'User-agent: *\nAllow: /\n\nSitemap: {ORIGIN}/sitemap.xml\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for file, content in pages():
        if args.check:
            if not file.is_file() or file.read_text(encoding='utf8') != content:
                sys.exit(f'Rebuild {file.name} with python -B tools/build_site.py')
        else:
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(content.encode('utf8'))
        print(file.relative_to(ROOT))
