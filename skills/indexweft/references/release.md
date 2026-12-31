# Verify a release, migration or search incident

## First determine which layer changed

Record the production origin, final route, locale, observation time, device, sample selection and release identifier. For a sudden drop compare the affected template with an unaffected one over equivalent periods. Preserve an unchanged control and an intentional exclusion through the recheck.

| Observation | Discriminating check | Acceptance evidence |
|---|---|---|
| Correct URL, wrong page | Inspect status and a unique visible marker. Compare logged-out desktop and mobile. Check consent, locale redirects, app shells and error templates. | The intended page loads by direct navigation, including after refresh. A real missing URL has the expected missing response. |
| Search bot cannot crawl | Compare applicable robots group, HTTP response and access policy. Verify intended visibility before editing. | Intended public route is fetchable, private areas remain protected. |
| A 200 page disappears | Inspect initial robots meta, all X-Robots-Tag fields and the DOM. Initial noindex may stop rendering. | No unintended restrictive directive in the response or rendered view. Preserve intended exclusions. |
| Google picks another URL | Inspect returned and rendered canonical, HTTP Link header, redirects, duplicate text, sitemap and frequently linked variants. Compare latest crawl with release date. | Representative is coherent and reachable. Record Google's selection separately once recrawled. |
| Only one language loses visibility | Compare the actual translation, regional routing, canonical and full alternate set in each direction. | Each supported equivalent links to itself and the other members with absolute addresses. Check language and region codes and deliberate x-default fallback. |
| Search traffic changes while index signals hold | Compare like-for-like query, page and device exports with [search data](search-data.md). | Separate changing demand and CTR from missing observations, date boundaries and seasonal effects. |

Use the official guidance on [exclusion](https://developers.google.com/search/docs/crawling-indexing/block-indexing), [robots meta and headers](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag), [canonicals](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls), [language versions](https://developers.google.com/search/docs/specialty/international/localized-versions) and [JavaScript rendering](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics). A blocked URL can still appear by reference. Do not treat robots.txt as a removal mechanism.

## Migration rehearsal

1. Map old URL, intended replacement or retirement, locale, template, expected status and accountable owner. Include high-demand deep routes, legacy variants, cross-host redirects and one old URL with no replacement. Capture a pre-change sample before altering routing.
2. For a permanent move verify the first response and every hop independently. Prefer a direct 301 or 308 to a relevant final destination. Treat loops, destination errors and mass redirects to an unrelated homepage as launch risks. For retired content verify the chosen missing response and absence of misleading success content.
3. Check internal links, canonical URLs, language alternates, structured entity identifiers, assets and the intended public sitemap against the final destination. A sitemap of retired URLs used for migration monitoring is a separate source. For a hostname change verify both properties and use an explicit old-to-new map. The helper compares only the same origin.
4. Before release nominate a rollback trigger, such as unintended exclusion of a revenue template. Report what is safe to roll back and who can approve it. After an authorized deployment rerun the same sample, compare real crawls and search traffic over a documented window. Preserve useful redirects. See [Google's migration checklist](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## Render and measure

Inspect the original HTML and a settled DOM from the same final URL with JavaScript enabled. Use a visible page marker, not a delay alone. Compare essential text, anchor hrefs, titles, language, robots, canonicals, images and structured entities. Confirm meaningful access at a narrow viewport. An interaction-only link may leave a crawler without a discovery path. Verify an actual route rather than an in-memory state.

Use [Web Vitals](https://web.dev/articles/vitals) with date, source and population. Separate mobile and desktop and origin-wide fallback from URL data. The good thresholds at the 75th percentile are LCP ≤ 2.5 s, INP ≤ 200 ms and CLS ≤ 0.1. A single lab run cannot measure field INP. If field samples are absent, keep that result open. Repeat a controlled lab route with matched conditions. Trace one slow image, long interaction or shifting element before recommending preload, deferred work or reserved space. Recheck the intended task and accessibility after any repair.

## Search Console follow-through

Use the verified production property and an authorized account. Confirm the actual deployment, then check [sitemap processing](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap), inspect changed canonical URLs and distinguish [indexed inspection](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect) from a live test. The inspection API describes the indexed version. It does not submit ordinary pages for indexing.

For authorized submissions use [Google's recrawl guidance](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl). Submit only reachable public URLs intended for search. Use an accurate sitemap for batches. A quota notice is a pending action. Record the exact acceptance state and recheck later. Do not send repeated requests, claim a quota reset without evidence or treat a successful request as proof of indexing. Never submit a preview, report or private URL.
