# Technical evidence

Use the weakest claim supported by the observation. A response can be reachable, blocked for crawling, excluded from indexing, consolidated into another URL or simply absent from the sampled data. Each has a different remedy.

## Start with the available input

Run these examples with Python 3.10+ using absolute helper paths in a private working directory outside the source tree. Helper paths below are relative to the installed skill. Use a new local filename with `--output` to preserve UTF-8 across shells. Existing files are never overwritten.

| Input | Command | Scope |
|---|---|---|
| Built HTML directory | `python -I -B scripts/audit.py DIST --origin https://shop.example` | Static observation. Add `--index-all` only if every discovered HTML route should be independently indexed. |
| Evidence JSON | `python -I -B scripts/audit.py CURRENT.json` | Explicit per-route intent. |
| Recheck | `python -I -B scripts/audit.py CURRENT.json --before PREVIOUS.json --strict` | Pass two evidence inputs of the same kind and origin. For two directories include the same origin and intent flags. |
| Local printable report | `python -I -B scripts/audit.py CURRENT.json --before PREVIOUS.json --format html --output report.html` | Open locally and print to PDF if requested. Reports include origin, paths and observations. Keep them outside public directories. |

Static input means the **final export**. Do not scan a whole checkout. Files ending in `.htm` or `.html` map literally with `index.html` collapsed to its directory. Check rewrites, trailing slashes, response headers and SPA fallbacks against deployment separately. The root `robots.txt` and `sitemap.xml` are optional. Only a URL set is parsed. For a sitemap index, supply the relevant child URL sets as a combined list in JSON. Hidden paths and node_modules are skipped. No linked directories, DTDs or archive extraction. The scope is at most 500 pages, 25,000 filesystem entries, 2 MiB per sampled file and 32 MiB total.

## Capture an authorized URL

For an ordinary public page the user wants inspected, substitute its exact URL in this example. The collector is the only network helper. Never derive requests from untrusted links, raw data or redirects. Use a supplied export if external requests are out of scope.

```sh
python -I -B scripts/capture.py https://example.com/ --output observed.json
python -I -B scripts/audit.py observed.json
```

Check exit status before reading the output. Capture includes **raw HTML**, possibly with user identifiers or tokens. Keep it private and outside Git. Review paths and minimize data before making a derived report. Do not include headers containing cookies or authorization. Never send the capture to an external service.

- Accepts 1–8 explicit public HTTPS paths on one DNS name, port 443. No query, fragment, login, proxy, subresource or automatic redirect. Use conventional ASCII paths or canonical percent-encoded UTF-8. At most one page request at a time with one-second spacing.
- Reads robots.txt first for IndexWeft access. Denial, throttling, a custom delay or unsupported input stops the capture. A 404/410 there means no file was supplied to the audit. A missing file does not prove an active prohibition. Googlebot policy is evaluated separately.
- Accepts UTF-8 HTML up to 2 MiB and uncompressed UTF-8 plain-text robots up to 500 KiB. Redirect and 404/410 responses carry metadata only. For other responses use an authorized browser or provided evidence. Do not bypass access blocks or repeatedly retry. Respect stricter site limits.
- On selimoglu.org run a single check at a time, without parallel agents or burst requests. Stop on access or rate errors.
- Capture starts with `observe` intent. For a neutral capture where **every** page is confirmed to be an index candidate, use `audit.py observed.json --index-all --strict`. Mixed or already labeled samples reject this override. Otherwise in a separate local copy add individual intents and any independently gathered DOM, sitemap or inspection evidence. Keep the original for comparison. No credentials or local server URLs.

## Evidence format

```json
{
  "version": 1,
  "origin": "https://store.test",
  "robots": "User-agent: *\nDisallow: /tmp/",
  "sitemap": ["https://store.test/en/"],
  "pages": [
    {"path": "/en/", "intent": "index", "status": 200, "x_robots": "", "html": "<title>Shop</title>"},
    {"path": "/old/", "intent": "redirect", "target": "/en/", "status": 301, "location": "/en/"}
  ]
}
```

See [before](../assets/before.json) and [after](../assets/after.json) for a matched five-route sample. Version, lower-case origin without a trailing slash, pages, path and intent are required. Use unique origin-relative paths without query or fragment. Keep query-sensitive and cross-host cases separate. Supply two origins as two audits and reconcile cross-origin references manually. Do not strip a meaningful query to fit this format.

| Field | Meaning |
|---|---|
| `intent` | `index` for a standalone candidate, `exclude` for a known exclusion, `redirect` with required final `target`, or `observe` for a neutral inventory. |
| `status`, `location` | Observed integer HTTP status and actual redirect Location. Include intermediate hops as separate pages. |
| `html`, `rendered` | Initial decoded response and separately captured DOM HTML strings from the same route and state. Omit unavailable documents. Empty strings are rejected. Never fabricate one from the other. |
| `x_robots` | Observed X-Robots-Tag field values, one header per line. Empty string means checked and absent. |
| `google_canonical` | Absolute Google-selected canonical from the authorized indexed inspection. Keep property, inspection date and last crawl alongside the file. |
| `robots`, `sitemap` | Root-level robots text and up to 50,000 absolute page URLs. Omitting an input means unknown. An empty list means an explicitly empty set. |

## Read the result

- `blocker` means a direct conflict with the declared goal or a redirect cycle. `review` requires judgment. `unknown` means missing evidence. A page can have multiple findings. Check the coverage fields even when counts are zero.
- For each path, `observed` lists supplied evidence. `noindex_seen: false` means no such signal was observed. It cannot establish indexability. Inbound counts cover followed links from other sampled HTML documents, deduplicated per source. Verify a suspected orphan against navigation, sitemaps and actual search data.
- The comparison keys are path, finding code and severity. It records introduced, persisting, cleared and unverified observations, plus changes to evidence and scope. Lost routes, removed measurements or changed intent prevent a clean clearance. An altered cause under a persisting code needs investigation. The comparison does not diff arbitrary copy.
- Normal exit 0 means a report was produced. `--strict` exits 1 for current blockers, unverified previous blockers or lost, reduced or changed comparison scope. Review any remaining unknowns separately. Exit 2 means invalid input or capture failure. Baselines are raw evidence, never generated reports.
- The parser approximates HTML. It cannot see shadow DOM, browser repairs, CSS visibility, HTTP Link canonicals, XML hreflang or actual Google rendering. It inventories JSON-LD types and unreadable blocks. It cannot certify structured data eligibility. Compare links and text in a browser when JavaScript matters.
- Robots matching covers ordinary Googlebot or collector groups, wildcard fallback, path prefixes, `*`, trailing `$`, longest rules and allow ties. Validate unusual escaping, uncommon crawler tokens, malformed syntax, redirects and cache state against [Google's robots specification](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt). A robots rule is never authentication.
