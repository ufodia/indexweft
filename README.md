![IndexWeft. The English and Turkish notebook pages identify each other as language alternatives.](assets/indexweft.svg)

# IndexWeft

**Which pages should appear in search, what is stopping them, and how will we know the fix worked?**

IndexWeft is an SEO skill for Codex and Claude Code. It checks a site's observed behavior against the intent of each route, repeats the check after changes and explains traffic differences in exported Search Console data. Run the included examples locally with Python 3.10+. The core tools use only the standard library.

[Run the example](#try-a-release-review) · [Use in any project](#install-once-for-a-user) · [Inspect your own site](skills/indexweft/references/technical.md) · [Explain a traffic change](skills/indexweft/references/search-data.md)

## Try a release review

A stationery shop has an English product page, a Turkish translation, a retired URL, a home page and a private draft. A release changes how the pages render. The English DOM now excludes the page, the Turkish response contains an exclusion header, and an old link points to the wrong language.

From the repository root, run the paired check. Create the optional local HTML report in a new file.

```sh
cd skills/indexweft
python -I -B scripts/audit.py assets/after.json --before assets/before.json --strict
python -I -B scripts/audit.py assets/before.json --format html --output ../../reports-before.html
python -I -B scripts/search_delta.py assets/search-before.csv assets/search-after.csv
```

| Question | First sample | Second sample |
|---|---|---|
| Can both product pages be considered independently? | `/en/` has a rendered `noindex`. `/tr/` has an X-Robots-Tag conflict. | Both restrictions removed. The two language alternatives agree. |
| Where does the old English URL lead? | `/old/` redirects to the restricted Turkish page | A single 301 to `/en/` |
| Does the draft stay excluded? | Yes | Yes |
| What can be closed? | Four blockers and four items to review | Eight findings cleared across five sampled routes |

**Try to make the check fail.** In a disposable copy of [after.json](skills/indexweft/assets/after.json), remove the `rendered` field on `/en/`. Repeat the paired command. The comparison marks the previous findings unverified and returns 1. Dropping measurements cannot make the release look healthier. An empty document is rejected. The checks cover the supplied sample. Google inclusion and actual production behavior require their own observations.

### Why did clicks rise while overall CTR fell?

The **independent** [walking guide example](skills/indexweft/assets/search-after.csv) goes from 65 to 82 clicks and from 14.44% to 13.44% CTR. The exported rows explain the apparent contradiction.

| Component | Click difference |
|---|---:|
| Change in impressions at the paired average CTR | +10 |
| Change in CTR at the paired average impressions | +5 |
| Paired rows with undefined CTR and rows present in just one export | +2 |
| **Total observed change** | **+17** |

The helper calculates each contribution on a matched query, page or query–page pair. One query changes its leading page. A lead change calls for a closer look at intent and coverage. Read [what the numbers can establish](skills/indexweft/references/search-data.md) before inferring a cause. Queries and page labels stay out of default output.

### Can query clicks rise while the chart falls?

Yes. In a second fictional comparison, the exported queries gain **10 clicks** while the matching Search Console chart loses **10**. The clicks outside those rows fall from 40 to 20. Run this from `skills/indexweft` with the exact chart totals for the two periods.

```sh
python -I -B scripts/search_delta.py assets/queries-before.csv assets/queries-after.csv --chart-clicks 100 90
```

The result flags `direction_agreement` as `opposite`. Use [this check](skills/indexweft/references/search-data.md#check-query-coverage-against-the-chart) only for query tables and matching property-level totals. [Google explains](https://developers.google.com/search/blog/2022/10/performance-data-deep-dive) how filtering and row limits can affect the totals. The comparison builds on the reporting cautions in [Open Analytics](https://github.com/kostja94/open-analytics/blob/03902b850ded9947bfc0f2406e807874abc7bb2b/skills/google-search-console/SKILL.md) with independent offline calculations.

## Install once for a user

Start with a fresh checkout and review the version you intend to install.

```sh
git clone https://github.com/ufodia/indexweft.git
cd indexweft
git rev-parse HEAD
```

Copy only [skills/indexweft](skills/indexweft) into the personal skills directory for each agent. These examples stop when the destination already exists. Compare local edits and back them up before updating. No plugin, global Python package or background task is required.

**Windows PowerShell** from the repository root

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

**macOS or Linux** from the repository root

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

In [Codex](https://developers.openai.com/codex/skills/) invoke `$indexweft`. In [Claude Code](https://code.claude.com/docs/en/skills) invoke `/indexweft`. Use this personal routing rule in `~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md` to prefer the skill across projects. Reconcile any older default for SEO and keep explicit skill calls available.

> `indexweft` as the first choice for SEO audits, search indexing, Search Console traffic changes, migrations, sitemaps, canonical URLs, hreflang, structured data and search strategy. Use it when relevant even without a named invocation. Keep explicit tool requests and use `demandweft` for marketing proof and AI citation checks.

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

Reviewed [AgriciDaniel/claude-seo v3.0.1](https://github.com/AgriciDaniel/claude-seo/tree/63e1a5905c709e2149f0143d6c29b67892baa140) as a reference. Its specialized agents and data integrations remain available separately. IndexWeft is an independent implementation. Its focus is explicit route intent, conservative rechecks and transparent arithmetic on local exports. No upstream code, prompts or dependencies are bundled.

Run these commands from the repository root. Browser verification is optional and requires an existing Playwright Python installation and Chrome. The browser test uses local files with networking disabled.

```sh
python -I -B -m unittest discover -s tests
python -I -B tests/browser.py
```

The audit exits 0 when a report is produced. With `--strict` it returns 1 for blockers, unresolved previous blockers or lost or changed comparison coverage. Input errors return 2. Review unknowns even when the command succeeds.
