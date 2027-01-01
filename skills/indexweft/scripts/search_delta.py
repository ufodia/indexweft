"""Compare two local Search Console result tables. No network or third-party dependencies."""

import csv
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import re
import stat
import sys


MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 10_000
HEADINGS = {
    "query": ("query", "queries", "top queries", "sorgu", "sorgular", "en çok yapılan sorgular",
              "en çok yapılan aramalar",
              "en popüler sorgular", "en çok aranan sorgular", "en sık yapılan sorgular"),
    "page": ("page", "pages", "top pages", "sayfa", "sayfalar", "en popüler sayfalar",
             "en çok görüntülenen sayfalar", "en çok ziyaret edilen sayfalar"),
    "clicks": ("clicks", "tıklamalar", "tıklama sayısı", "tıklama"),
    "impressions": ("impressions", "gösterimler", "gösterim sayısı", "gösterim"),
    "ctr": ("ctr", "to", "ortalama to", "tıklama oranı"),
    "position": ("position", "average position", "konum", "ortalama konum", "pozisyon",
                 "ortalama pozisyon", "sıra", "ortalama sıra"),
}
ALIASES = {name: key for key, names in HEADINGS.items() for name in names}


def read_local(path):
    if str(path).startswith(("//", "\\\\")):
        raise ValueError("use a regular local CSV")
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        raise ValueError("expected a regular CSV up to 8 MiB")
    with path.open("rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("input changed during opening")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("CSV exceeds 8 MiB")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        raise ValueError("expected UTF-8 CSV") from None


def parse(text):
    source = io.StringIO(text, newline="")
    header = source.readline(1025)
    if len(header) > 1024 or not header.strip():
        raise ValueError("missing or oversized CSV header")
    delimiter = max((",", ";", "\t"), key=header.count)
    source.seek(0)
    def lines():
        for line in source:
            if len(line) > 16384:
                raise ValueError("oversized CSV line")
            yield line

    rows = csv.reader(lines(), delimiter=delimiter, strict=True)
    fields = [ALIASES.get(s.strip().casefold().replace("i\u0307", "i")) for s in next(rows)]
    dimensions = tuple(k for k in ("query", "page") if k in fields)
    if (None in fields or len(set(fields)) != len(fields) or not dimensions
            or not {"clicks", "impressions"}.issubset(fields)):
        raise ValueError("use query and/or page, clicks, impressions and optional CTR/position only")
    values = {}
    for row in rows:
        if not row:
            continue
        if len(values) >= MAX_ROWS:
            raise ValueError("more than 10000 rows, provide a smaller complete comparison")
        if len(row) != len(fields):
            raise ValueError(f"line {rows.line_num}: unexpected column count")
        record = dict(zip(fields, row))
        key = tuple(record[k] for k in dimensions)
        if any(not k.strip() or len(k) > 4096 or not k.isprintable() for k in key) or key in values:
            raise ValueError(f"line {rows.line_num}: duplicate or invalid dimension key")
        raw = [record[k].strip() for k in ("clicks", "impressions")]
        if not all(re.fullmatch("[0-9]{1,12}", s) for s in raw):
            raise ValueError(f"line {rows.line_num}: expected plain whole counts up to 12 digits")
        clicks, impressions = map(int, raw)
        if clicks > impressions:
            raise ValueError(f"line {rows.line_num}: clicks exceed impressions, verify input")
        values[key] = (clicks, impressions)
    if not values:
        raise ValueError("no data rows")
    return dimensions, values


def totals(values):
    clicks = sum(c for c, _ in values.values())
    impressions = sum(i for _, i in values.values())
    return {"rows": len(values), "clicks": clicks, "impressions": impressions,
            "ctr_pct": round(100 * clicks / impressions, 6) if impressions else None}


def leading_pages(before, after, reveal):
    def group(values):
        groups = {}
        for (query, page), metrics in values.items():
            groups.setdefault(query, {})[page] = metrics
        return groups

    def winner(pages):
        best = max(c for c, _ in pages.values())
        leaders = [p for p, (c, _) in pages.items() if c == best]
        return leaders[0] if best and len(leaders) == 1 else None

    left, right = group(before), group(after)
    comparable, changed = 0, []
    queries = left.keys() | right.keys()
    for q in sorted(queries):
        a, b = left.get(q, {}), right.get(q, {})
        if len(a) < 2 or a.keys() != b.keys() or any(not a[k][1] or not b[k][1] for k in a):
            continue
        old, new = winner(a), winner(b)
        if old and new:
            comparable += 1
            if old != new:
                changed.append({"query": q, "before_page": old, "after_page": new})
    result = {"observed_queries": len(queries), "comparable_queries": comparable,
              "changed_leaders": len(changed)}
    if reveal:
        result["examples"] = changed[:10]
    return result


def compare(before, after, reveal=False):
    dimensions, left = before
    if dimensions != after[0]:
        raise ValueError("dimensions differ across windows")
    right = after[1]
    buckets = {k: {"rows": 0, "click_delta": 0} for k in
               ("matched", "zero_impressions", "before_only", "after_only")}
    terms = []
    changes = []
    for key in left.keys() | right.keys():
        c0, i0 = left.get(key, (0, 0))
        c1, i1 = right.get(key, (0, 0))
        if key not in left:
            kind = "after_only"
        elif key not in right:
            kind = "before_only"
        elif not i0 or not i1:
            kind = "zero_impressions"
        else:
            kind = "matched"
            terms.append((i1 - i0) * (Fraction(c0, i0) + Fraction(c1, i1)) / 2)
        buckets[kind]["rows"] += 1
        buckets[kind]["click_delta"] += c1 - c0
        if reveal and c0 != c1 and key in left and key in right:
            changes.append((key, c0, c1))

    # A balanced sum limits intermediate denominator growth. Round only at output.
    while len(terms) > 1:
        terms = [sum(terms[j:j + 2]) for j in range(0, len(terms), 2)]
    matched = buckets["matched"]
    if terms:
        exposure = terms[0]
        matched["impression_component"] = float(round(exposure, 6))
        matched["ctr_component"] = float(round(matched["click_delta"] - exposure, 6))
    else:
        matched.update(impression_component=None, ctr_component=None)
    start, end = totals(left), totals(right)
    result = {"scope": "exported_rows_only", "dimensions": list(dimensions),
              "before": start, "after": end, "click_delta": end["clicks"] - start["clicks"],
              "components": buckets,
              "click_leaders": leading_pages(left, right, reveal) if len(dimensions) == 2 else None}
    if reveal:
        changes.sort(key=lambda row: (-abs(row[2] - row[1]), row[0]))
        result["largest_paired_changes"] = [
            {**dict(zip(dimensions, key)), "before_clicks": c0, "after_clicks": c1}
            for key, c0, c1 in changes[:10]
        ]
    return result


def chart_comparison(report, before, after):
    """Reconcile property-level clicks without inferring the cause of a gap."""
    if report["dimensions"] != ["query"]:
        raise ValueError("chart clicks require query-only exports using property aggregation")
    comparison = {}
    for period, total in (("before", before), ("after", after)):
        observed = report[period]["clicks"]
        if observed > total:
            raise ValueError(f"{period}: exported clicks exceed chart clicks, check dates and filters")
        comparison[period] = {
            "chart_clicks": total,
            "unrepresented_clicks": total - observed,
            "coverage_pct": float(round(Fraction(100 * observed, total), 6)) if total else None,
        }
    chart_delta = after - before
    row_delta = report["click_delta"]
    if not chart_delta:
        direction = "chart_flat" if row_delta else "both_flat"
    elif not row_delta:
        direction = "export_flat"
    else:
        direction = "same" if chart_delta * row_delta > 0 else "opposite"
    comparison.update(chart_click_delta=chart_delta,
                      unrepresented_click_delta=chart_delta - row_delta,
                      direction_agreement=direction)
    return comparison


def main(args):
    usage = "usage: search_delta.py BEFORE.csv AFTER.csv [--chart-clicks BEFORE AFTER] [--include-keys]"
    paths, options = args[:2], args[2:]
    if len(paths) != 2 or any(x.startswith("--") for x in paths):
        raise ValueError(usage)
    reveal = options[-1:] == ["--include-keys"]
    if reveal:
        options = options[:-1]
    if options:
        if len(options) != 3 or options[0] != "--chart-clicks":
            raise ValueError(usage)
        if any(not re.fullmatch("[0-9]{1,16}", s) for s in options[1:]):
            raise ValueError("expected two plain whole chart click counts up to 16 digits each")
    inputs = []
    for label, path in zip(("before", "after"), paths):
        try:
            inputs.append(parse(read_local(path)))
        except (OSError, csv.Error):
            raise ValueError(f"{label}: cannot read regular local CSV or invalid CSV syntax") from None
        except ValueError as exc:
            raise ValueError(f"{label}: {exc}") from None
    report = compare(*inputs, reveal=reveal)
    if options:
        report["chart_comparison"] = chart_comparison(report, int(options[1]), int(options[2]))
    return report


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1:]), allow_nan=False, indent=2))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
        raise SystemExit(2)
