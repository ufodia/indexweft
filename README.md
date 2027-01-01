[![IndexWeft. Technical SEO for Codex and Claude Code. Threads connect the English and Turkish versions of a product page.](assets/indexweft.svg)](https://indexweft.vercel.app/)

<p align="center">
  <a href="https://indexweft.vercel.app/">Website</a> ·
  <a href="https://indexweft.vercel.app/tr/" lang="tr">Türkçe</a> ·
  <a href="https://indexweft.vercel.app/#demo">Interactive demo</a> ·
  <a href="#install-once-for-a-user">Install</a> ·
  <a href="#try-a-release-review">Release review</a> ·
  <a href="#search-console">Search Console</a> ·
  <a href="#choose-the-right-evidence">Guides</a>
</p>

# IndexWeft

**A product page and a draft both say `noindex`. Which one needs a fix?**

IndexWeft is a technical SEO skill for **Codex** and **Claude Code**. Tell it which URLs should appear in search, redirect elsewhere or stay excluded. It checks the response and rendered page against that intent, then compares the same URLs after a fix. If a measurement disappears, the earlier finding stays unverified.

For traffic changes, IndexWeft separates the effects of impressions and click-through rate (CTR) and checks whether exported query rows tell the same story as the Search Console chart.

**Try it offline.** The examples below use fictional data and Python 3.10+ with the standard library. You can run them from a checkout without installing the skill or connecting a Google account.

## Try a release review

A stationery shop lists one notebook on separate English and Turkish pages. Both return HTTP 200, yet one excludes itself after rendering and the other sends an exclusion header. An old English link also sends readers to the wrong language.

Compare the [original capture](skills/indexweft/assets/before.json) with the [recheck](skills/indexweft/assets/after.json) from the repository root.

```sh
cd skills/indexweft
python -I -B scripts/audit.py assets/after.json --before assets/before.json --strict
```

**The recheck clears all eight findings** across five routes. The initial sample had four blockers and four items to review.

| Route | Before | After |
|---|---|---|
| `/en/` | Rendered `noindex` and missing Turkish alternate | Restriction removed and reciprocal `hreflang` restored |
| `/tr/` | `X-Robots-Tag: noindex` | Header cleared |
| `/old/` | Redirects to `/tr/` | One 301 to `/en/` |
| `/draft/` | Excluded by design | Keeps `noindex` |
| `/` | Links to both languages | Both links intact |

<details>
<summary><strong>Inspect the report or simulate a missing measurement</strong></summary>

From `skills/indexweft`, save the first sample as a local HTML report. Choose a new filename if the file already exists.

```sh
python -I -B scripts/audit.py assets/before.json --format html --output ../../reports-before.html
```

In a disposable copy of `after.json`, remove the `rendered` field from `/en/`. Repeat the paired command with the copy as the first input. The comparison marks affected findings unverified and strict mode exits with code 1. A clean local recheck alone cannot establish what is live or which URLs Google has indexed.

</details>

## Search Console

### Can query clicks rise while the chart falls?

Yes. The exported rows gain **10 clicks** (60 → 70). The chart loses **10 clicks** (100 → 90). The difference comes from the clicks outside the export, which fall by 20.

![Before, 60 clicks in query rows plus 40 outside the export total 100. After, 70 plus 20 total 90.](assets/query-coverage.svg)

From `skills/indexweft`, supply both chart totals in date order.

```sh
python -I -B scripts/search_delta.py assets/queries-before.csv assets/queries-after.csv --chart-clicks 100 90
```

The result flags `direction_agreement` as `opposite`. Use [the coverage check](skills/indexweft/references/search-data.md#check-query-coverage-against-the-chart) only with query tables and property-level chart totals for the same dates and filters. The gap alone cannot identify the missing queries. [Google explains how filtering and row limits affect totals.](https://developers.google.com/search/blog/2022/10/performance-data-deep-dive)

### Why did clicks rise while overall CTR fell?

In a separate [walking guide example](skills/indexweft/assets/search-after.csv), impressions grow from 450 to 610. Clicks rise more slowly, from 65 to 82, so the overall CTR drops from 14.44% to 13.44%.

```sh
python -I -B scripts/search_delta.py assets/search-before.csv assets/search-after.csv
```

| Component | Click difference |
|---|---:|
| Change in impressions at the paired average CTR | +10 |
| Change in CTR at the paired average impressions | +5 |
| Paired rows with undefined CTR and rows present in just one export | +2 |
| **Total observed change** | **+17** |

The helper calculates each contribution on a matched query, page or query–page pair. One query changes its leading page. A lead change calls for a closer look at intent and coverage. Read [what the numbers can establish](skills/indexweft/references/search-data.md) before inferring a cause. Queries and page labels stay out of default output.

## Install once for a user

Use the [agent-specific install command](https://indexweft.vercel.app/#install) if you have Node.js and `npx`. For a manual install, start with a fresh checkout and review the version you intend to copy.

```sh
git clone https://github.com/ufodia/indexweft.git
cd indexweft
git rev-parse HEAD
```

Copy only [skills/indexweft](skills/indexweft) into the personal skills directory for each agent. These examples stop when the destination already exists. Compare local edits and back them up before updating. No plugin, global Python package or background task is required.

<details>
<summary><strong>Windows PowerShell</strong> · Run from the repository root</summary>

```powershell
$ErrorActionPreference = 'Stop'
foreach ($folder in '.agents/skills', '.claude/skills') {
    $base = Join-Path $HOME $folder
    $dest = Join-Path $base 'indexweft'
    if (Test-Path -LiteralPath $dest) { throw "Review existing folder $dest" }
    New-Item -ItemType Directory -Force -Path $base | Out-Null
    Copy-Item -LiteralPath './skills/indexweft' -Destination $dest -Recurse
}
```

</details>

<details>
<summary><strong>macOS or Linux</strong> · Run from the repository root</summary>

```sh
(
  set -eu
  for base in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
    dest="$base/indexweft"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      echo "Review existing folder $dest" >&2
      exit 1
    fi
    mkdir -p "$base"
    cp -R skills/indexweft "$dest"
  done
)
```

</details>

| Agent | Personal skill folder | Try it in a project |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/indexweft` | `$indexweft Check the product page canonicals and language links.` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/indexweft` | `/indexweft Compare the two Search Console exports in this folder.` |

To prefer IndexWeft across projects, adapt this optional routing rule in `~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md`. Reconcile any older SEO default and keep explicit skill calls available.

> Prefer `indexweft` for SEO audits, indexing, Search Console traffic changes, migrations, sitemaps, canonical URLs, hreflang, structured data and search strategy. Respect explicit tool requests. Use `demandweft` for marketing proof and AI citation checks when available.

**Example requests**

- “Yayına çıkmadan önce bu iki sürümü karşılaştır. Türkçe ürün sayfalarının dizine eklenmesini engelleyen bir değişiklik var mı?”
- “Search Console’da tıklamalar düştü. Aynı filtrelerle alınan bu iki CSV’de gösterim ve tıklama oranı etkisini ayır.”
- “Check the sitemap and language versions for the new collection. Give me a test that would catch a regression.”

## Choose the right evidence

| Task | Start here |
|---|---|
| Static HTML, local captures, URL signals, robots policy, canonical graphs, internal links | [Technical evidence and limits](skills/indexweft/references/technical.md) |
| Redirect maps, search incidents, Core Web Vitals and recrawl decisions | [Release review](skills/indexweft/references/release.md) |
| English and Turkish CSV exports, attribution and page overlap | [Search data](skills/indexweft/references/search-data.md) |
| Content briefs, competitors, backlinks, AI search and citations | [Search strategy](skills/indexweft/references/search-strategy.md) |
| Local business, product variants, structured data, large page sets and publishers | [Specialized checks](skills/indexweft/references/verticals.md) |

The audit and traffic comparison work offline. The optional `capture.py` reads robots.txt and up to eight explicitly authorized public HTTPS paths on one host. It never follows redirects. Keep raw HTML, reports, query exports and site credentials in private storage outside the checkout. The skill does not deploy, submit URLs or buy data. Treat the strategy and specialized checks as guided reviews that require real evidence.

## Design and verification

IndexWeft is an independent implementation. The design references [AgriciDaniel/claude-seo v3.0.1](https://github.com/AgriciDaniel/claude-seo/tree/63e1a5905c709e2149f0143d6c29b67892baa140) and the Search Console reporting cautions in [Open Analytics](https://github.com/kostja94/open-analytics/blob/03902b850ded9947bfc0f2406e807874abc7bb2b/skills/google-search-console/SKILL.md). No upstream code, prompts or dependencies are bundled.

Run these commands from the repository root. Browser verification is optional and requires an existing Playwright Python installation and Chrome. The browser test uses local files with networking disabled.

```sh
python -I -B -m unittest discover -s tests
python -I -B tests/browser.py
```

The audit exits 0 when a report is produced. With `--strict` it returns 1 for blockers, unresolved previous blockers or lost or changed comparison coverage. Input errors return 2. Review unknowns even when the command succeeds.

### Preview the website

The [static site](site/) is ready to serve from a checkout. Run this from the repository root and open `http://127.0.0.1:8080/` for English or `http://127.0.0.1:8080/tr/` for Turkish.

```sh
python -m http.server 8080 --bind 127.0.0.1 --directory site
```

After editing the bilingual template in `tools/page.html`, regenerate both pages with `python -B tools/build_site.py`. Run `python -B tools/build_site.py --check` to verify the generated files against the template and demo samples.

With Chrome and Playwright for Python installed, run `python -B tools/share.py` to render the two social preview cards and `python -B tests/site_browser.py` to exercise both languages, screen sizes, keyboard controls, motion preferences and clipboard fallback. The site uses a local [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope) subset under the [SIL Open Font License](site/fonts/OFL.txt).

For an approved production update, export only the committed `site/` tree from the verified main revision into a clean directory. Link that directory to the existing `indexweft` project with `vercel link --project indexweft` in the correct team. The site is static and needs no build step. Deploy from that directory with `vercel deploy --prod` and run `python -B tests/site_browser.py --live` from the checkout to check the canonical site.
