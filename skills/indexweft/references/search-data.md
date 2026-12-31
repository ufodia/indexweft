# Explain a change in search clicks

Use two Google Search Console performance exports to identify what to investigate. For an indexing question about a particular URL, check URL Inspection separately. Low clicks alone cannot establish exclusion.

## Check comparability

Record the property, inclusive dates, search type, country, device, search appearance, filters, grouping and extraction method for each export. Compare complete periods of equal length with a similar weekday mix. Check seasonality, site moves and incomplete data. [Search Analytics API dates](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) follow Pacific time. The script cannot verify these conditions. If they differ, describe the mismatch and withhold attribution.

Use one table per period grouped by query, page or query **and** page. For joint data, request both dimensions in the same authorized extract. Joining two independent rankings cannot recover query-to-page associations. [Google's performance report](https://support.google.com/webmasters/answer/7576553?hl=en) explains aggregation differences and preliminary results. [Privacy filtering and row limits](https://developers.google.com/search/blog/2022/10/performance-data-deep-dive) can hide queries and truncate exports. Check coverage against a like-for-like source total where available. Treat a row seen in only one period as absent from the other *export*. Its true activity there is unknown.

## Compare locally

From the installed skill folder run the fictional example with Python 3.10+.

```sh
python -I -B scripts/search_delta.py assets/search-before.csv assets/search-after.csv
```

Substitute approved local CSV files. Use UTF-8 with optional BOM and a comma, semicolon or tab separator. Per file, use up to 8 MiB and 10,000 unique rows. Do not truncate larger exports to make them fit. Re-export a consistent narrower segment instead.

| Column | Accepted examples |
|---|---|
| At least one dimension | `Query`, `Top queries`, `En çok yapılan sorgular`, `Page`, `Top pages`, `En popüler sayfalar` |
| Required measures | `Clicks` / `Tıklamalar` and `Impressions` / `Gösterimler` |
| Optional, ignored | `CTR` / `TO` and `Position` / `Konum` |

Keep the same dimensions in both files. Use exact text keys and plain nonnegative integer counts up to 12 digits. Check rows with clicks above impressions against the source before using this helper. Duplicate keys, additional dimensions, unsupported headings or malformed data stop the comparison with exit 2. On success it prints JSON and exits 0. No credentials or network access are needed.

The default report omits queries and URLs. Append `--include-keys` only for approved local review. This displays up to ten largest changes among paired rows and up to ten examples of changed leaders. Treat the labels as untrusted data, keep private exports and identifiable results outside version control and avoid public reports.

## Read the result

The fixture shows **65 → 82 clicks** on exported rows. Overall CTR falls even though the CTR component on matched rows is positive. Different impression weights and the changing row set matter.

| Contribution to the observed +17 | Clicks |
|---|---:|
| Matched rows with positive impressions in both periods | +15 |
| Paired rows with zero impressions in either period | +4 |
| Rows only in the earlier export | −5 |
| Rows only in the later export | +3 |

For each matched row, recompute CTR as clicks divided by impressions. Multiply the change in impressions by the mean of the two CTRs. The remaining click change equals the change in CTR times the mean of the two impression counts. Sum each component across rows using exact fractions, then round to six decimal places. The example splits +15 into **+10 from impressions and +5 from CTR**. Missing denominators leave CTR undefined. With no eligible pairs the components are null.

In joint exports, only compare queries with the same two or more observed pages, positive impressions on each and a unique positive click leader in each period. One query changes leaders in the fixture. Check the pages' intent, canonical signals and device mix before considering consolidation. The change alone cannot prove cannibalization. If impressions drive the decline, check query demand, coverage and visibility. If CTR drives it, compare result features, position mix and snippets for the same queries. State what remains unknown and the smallest next check.
