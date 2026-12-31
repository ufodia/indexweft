#!/usr/bin/env python3
"""Read a site export or observed evidence. Never fetch or change a URL."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iw_html import header_directives, parse_html
from iw_input import REDIRECT, address, allowed, emit, encoded, load, require, robot_rules, validate


def observe(page, origin, rules):
    path = encoded(page["path"])
    url = origin + path
    source = parse_html(page.get("html", ""), url)
    view = parse_html(page["rendered"], url) if "rendered" in page else source
    ban, stop = header_directives(page.get("x_robots", ""))
    return {
        "input": page, "url": url, "intent": page["intent"], "status": page.get("status"),
        "source": source, "view": view, "header": ban,
        "blocked": rules is not None and not allowed(rules, path),
        "noindex": ban or source["noindex"] or view["noindex"],
        "nofollow": stop or source["nofollow"] or view["nofollow"],
        "canonical": [address(x) for x in view["canonicals"]],
        "alternates": [(lang, address(href)) for lang, href in view["alternates"]],
    }


def unsuitable(row):
    return (row["blocked"] or row["noindex"] or row["intent"] in ("redirect", "exclude")
            or row["status"] not in (None, 200) or row["canonical"] not in ([], [row["url"]]))


def walk(start, edges):
    """Stop at the last observed edge. A cycle never has an inferred destination."""
    seen = set()
    while start in edges:
        if start in seen:
            return None, len(seen)
        seen.add(start)
        start = edges[start]
    return start, len(seen)


def audit(doc):
    validate(doc)
    origin = doc["origin"]
    rules = robot_rules(doc["robots"]) if "robots" in doc else None
    rows = {origin + encoded(p["path"]): observe(p, origin, rules) for p in doc["pages"]}
    sitemap = [address(x) for x in doc.get("sitemap", [])]
    listed = set(sitemap)
    findings = []
    facts = {}
    aliases = {}
    redirects = {}
    incoming = defaultdict(set)
    broken = defaultdict(set)
    titles = Counter()
    for url, row in rows.items():
        p, view = row["input"], row["view"]
        if row["status"] in REDIRECT:
            if "location" in p:
                try:
                    dest = address(urljoin(url, p["location"]))
                except ValueError:
                    dest = None
                if dest:
                    redirects[url] = dest
            continue
        if row["status"] not in (None, 200):
            continue
        if len(row["canonical"]) == 1 and row["canonical"][0] not in (None, url):
            aliases[url] = row["canonical"][0]
        if view["title"] and not unsuitable(row):
            titles[view["title"].casefold()] += 1
        for href in view["links"]:
            dest = address(href, origin)
            if not dest or dest == url or dest not in rows:
                continue
            if (rows[dest]["status"] or 0) >= 400:
                broken[url].add(dest)
            if not row["nofollow"] and not row["blocked"]:
                incoming[dest].add(url)

    def add(path, severity, code, evidence, action):
        findings.append(dict(path=path, severity=severity, code=code, evidence=evidence, action=action))

    if rules is None:
        add("*", "unknown", "robots_missing", "No robots evidence", "Check the live origin's robots.txt and response status.")
    if "sitemap" not in doc:
        add("*", "unknown", "sitemap_missing", "No sitemap supplied", "Check the relevant sitemap and its processing status.")
    else:
        if len(sitemap) != len(listed):
            add("*", "review", "sitemap_duplicates", f"{len(sitemap)-len(listed)} repeated entries", "List each intended canonical once.")
        outside = len(listed - rows.keys())
        if outside:
            add("*", "unknown", "sitemap_scope", f"{outside} URLs outside this sample", "Inspect unobserved entries before reporting site coverage.")

    for url, r in sorted(rows.items()):
        p, status, source, view = r["input"], r["status"], r["source"], r["view"]
        path, intent = encoded(p["path"]), p["intent"]
        index = intent == "index"
        expected = index or intent == "redirect"
        priority = "blocker" if index else "review"
        tags = [key for key in ("status", "x_robots", "html", "rendered", "google_canonical", "location") if key in p]
        if rules is not None:
            tags.append("robots")
        if "sitemap" in doc:
            tags.append("sitemap")
        facts[path] = dict(intent=intent, status=status, observed=tags, target=p.get("target"),
                           inbound=len(incoming[url]), schema_types=sorted(view["schema_types"]),
                           listed=url in listed if "sitemap" in doc else None,
                           noindex_seen=r["noindex"], robots_allowed=not r["blocked"] if rules is not None else None)

        def note(code, evidence, action, severity="review"):
            add(path, severity, code, evidence, action)

        if status is None:
            note("http_missing", "No HTTP status", "Check the deployed response without assuming a 200.", "unknown")
        if r["blocked"] and (expected or intent == "observe" or url in listed):
            note("robots_block", "Googlebot path rule denies crawling", "Verify intent and the matching rule. A crawl block does not guarantee exclusion.", "blocker" if expected else "review")
        if url in listed and unsuitable(r):
            note("sitemap_conflict", "Listed URL conflicts with route intent or page signals", "Reconcile the sitemap with the intended public destination.")
        if index and "sitemap" in doc and url not in listed:
            note("sitemap_absent", "Absent from supplied sitemap", "Check other sitemaps and discovery paths before adding it.")
        if status in REDIRECT or intent == "redirect":
            if index or (intent == "redirect" and status is not None and status not in REDIRECT):
                note("route_mismatch", f"HTTP {status} conflicts with {intent} intent", "Check routing at the origin and edge.", "blocker")
            if status in REDIRECT:
                if status not in (301, 308) and intent == "redirect":
                    note("temporary_move", f"HTTP {status}", "Confirm this is temporary before accepting the migration.")
                if not redirects.get(url):
                    note("location_missing", "No usable Location", "Inspect the first response before following it.", "unknown")
                else:
                    end, hops = walk(url, redirects)
                    if end is None:
                        note("redirect_cycle", "No terminal page in the observed chain", "Point the source directly at the intended final page.", "blocker")
                    else:
                        if hops > 1:
                            note("redirect_chain", f"{hops} hops", "Replace intermediate hops with a direct move.")
                        pending = end not in rows or rows[end]["status"] in (*REDIRECT, None)
                        if intent == "redirect" and end != origin + encoded(p["target"]):
                            note("redirect_target", "Observed path differs from the planned destination", "Check the mapping and verify every hop.", "unknown" if pending else "blocker")
                        if pending:
                            note("destination_missing", "Destination response unavailable", "Capture the destination separately.", "unknown")
                        elif unsuitable(rows[end]):
                            note("destination_conflict", "Destination is not a clean index candidate", "Inspect its status, robots and canonical.", "blocker" if intent == "redirect" else "review")
            continue
        if status is not None and status != 200:
            if index or intent == "observe":
                note("http_conflict", f"HTTP {status}", "Verify the intended response, body and routing.", priority)
            elif status >= 500 or status == 429:
                note("server_error", f"HTTP {status}", "Check availability separately from exclusion.")
            continue
        if "x_robots" not in p:
            note("headers_missing", "X-Robots-Tag was not checked", "Capture the final headers, including repeated fields.", "unknown")
        if "html" not in p:
            note("source_missing", "Initial HTML unavailable", "Check the raw response before interpreting the rendered page.", "unknown")
        if r["noindex"]:
            sources = [name for name, val in (("header", r["header"]), ("HTML", source["noindex"]),
                       ("rendered", "rendered" in p and view["noindex"])) if val]
            if index or intent == "observe":
                note("noindex", "Rule observed in " + ", ".join(sources), "Confirm public intent, then reconcile the restrictive layers.", priority)
            if r["blocked"]:
                note("unreadable_noindex", "Crawl block and noindex coincide", "Check whether crawlers can read the rule. Protect private data with access controls.")
        elif intent == "exclude":
            complete = all(x in p for x in ("status", "html", "x_robots"))
            note("exclusion_unconfirmed", "No exclusion observed", "Verify access control or exclusion before release. Do not request indexing.", "blocker" if complete else "unknown")
        if intent == "exclude":
            continue
        if "html" not in p and "rendered" not in p:
            continue
        if "html" in p and "rendered" in p:
            for key in ("noindex", "canonicals", "title", "alternates", "schema_types"):
                if source[key] != view[key]:
                    note("render_" + key, "Source and DOM differ", "Verify the intended signal before and after hydration.")
        for warning in sorted(set(source["warnings"] + view["warnings"])):
            note("markup_" + warning, "HTML parser warning", "Inspect the source and browser DOM at the affected declaration.")
        if not view["title"]:
            note("title_missing", "No nonempty head title", "Write a distinct title reflecting the page task.")
        elif not unsuitable(r) and titles[view["title"].casefold()] > 1:
            note("title_shared", "Same title on multiple sampled candidates", "Compare intent and content before consolidating.")
        if not view["description"]:
            note("description_missing", "No meta description", "Check whether a specific snippet would help the searcher.")
        if not view["h1_count"]:
            note("heading_missing", "No h1 observed", "Check the visible heading and accessible hierarchy.")
        if view["invalid_jsonld"]:
            note("jsonld_invalid", f"{view['invalid_jsonld']} unreadable blocks", "Repair syntax, then test feature eligibility and visible claims.")
        if view["images_missing_alt"]:
            note("image_alt", f"{view['images_missing_alt']} images lack alt", "Describe meaningful images and use empty alt for decoration.")
        if broken[url]:
            note("broken_link", f"{len(broken[url])} linked destinations returned 4xx/5xx", "Verify linked responses and update the source.")
        if index and path != "/" and not incoming[url] and len(rows) > 1:
            note("no_inbound", "Zero followed inbound links in this sample", "Check navigation from a relevant hub before calling the page orphaned.")
        canon = r["canonical"]
        if not canon:
            note("canonical_missing", "No HTML canonical seen", "Check HTTP Link headers and duplication risk. A canonical is optional.")
        elif len(canon) > 1 or not canon[0]:
            note("canonical_conflict", "Multiple or invalid canonicals", "Keep one coherent signal across templates and headers.", priority)
        elif url in aliases:
            dest, hops = walk(url, aliases)
            if index:
                note("canonical_away", "Canonical points elsewhere", "Check whether this URL should rank independently. Canonicals are hints.")
            if dest is None:
                note("canonical_cycle", "Circular canonical declarations", "Choose one representative and link all equivalents to it.", priority)
            elif dest not in rows:
                note("canonical_unseen", "Canonical destination outside sample", "Check the destination and its own signals.", "unknown")
            elif unsuitable(rows[dest]):
                note("canonical_target", "Canonical ends on a conflicting destination", "Choose a reachable, indexable equivalent.", priority)
            if hops > 1 and dest is not None:
                note("canonical_chain", f"{hops} canonical hops", "Reference the final representative directly.")
        if "google_canonical" in p and address(p["google_canonical"]) != (canon[0] if len(canon) == 1 else url):
            note("google_choice", "Inspection and current representative differ", "Compare inspection date, content and conflicting links before changing tags.")
        alternates = r["alternates"]
        if alternates:
            self_langs = {lang for lang, dest in alternates if dest == url}
            if not self_langs:
                note("language_self", "No self reference in language set", "Check the language map on every variant.")
            if len(set(x[0] for x in alternates)) < len(alternates):
                note("language_duplicate", "Repeated language key", "Check that each language targets the intended page.")
            counts = Counter()
            for lang, dest in set(alternates):
                if dest == url:
                    continue
                if dest not in rows:
                    counts["language_unseen"] += 1
                elif unsuitable(rows[dest]):
                    counts["language_target"] += 1
                elif not ({"html", "rendered"} & rows[dest]["input"].keys()):
                    counts["language_unseen"] += 1
                elif not any(d == url and (not self_langs or k in self_langs) for k, d in rows[dest]["alternates"]):
                    counts["language_return"] += 1
            for code, count in sorted(counts.items()):
                note(code, f"{count} language targets need verification", "Check coverage, return annotations and each localized canonical.",
                     "unknown" if code == "language_unseen" else "review")
    findings.sort(key=lambda f: (("blocker", "review", "unknown").index(f["severity"]), f["path"], f["code"]))
    return {"version": 1, "origin": origin, "pages": facts, "findings": findings,
            "counts": {k: sum(f["severity"] == k for f in findings) for k in ("blocker", "review", "unknown")}}


def compare(old, current):
    require(old["origin"] == current["origin"], "compare the same origin")
    def keys(report):
        return {(f["path"], f["code"], f["severity"]) for f in report["findings"]}
    prev, now = keys(old), keys(current)
    a, b = old["pages"], current["pages"]
    lost = sorted(set(a) - set(b))
    changed = sorted(path for path in a.keys() & b.keys() if
                     (a[path]["intent"], a[path]["target"]) != (b[path]["intent"], b[path]["target"]))
    reduced = sorted(path for path in a.keys() & b.keys() if set(a[path]["observed"]) - set(b[path]["observed"]))
    # Even a page still present may depend on a previously sampled destination.
    incomplete = bool(lost or changed or reduced)
    blockers = {f["path"] for f in current["findings"] if f["severity"] == "blocker"}
    uncertain = {path for path, _, level in now - prev if level == "unknown"}
    present = {(path, code) for path, code, _ in now}
    delta = dict(missing_pages=lost, scope_changes=changed, reduced_evidence=reduced,
                 added_pages=sorted(set(b)-set(a)), introduced=sorted(now-prev),
                 persisting=sorted(now & prev), cleared=[], unverified=[])
    for path, code, severity in sorted(prev-now):
        uncertain_result = (incomplete or path in blockers or path in uncertain or "*" in uncertain
                            or (path, code) in present)
        bucket = "unverified" if uncertain_result else "cleared"
        delta[bucket].append((path, code, severity))
    return delta


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--before", type=Path, help="Previous evidence in the same format")
    cli.add_argument("--origin", help="Origin for static exports, for example https://shop.test")
    cli.add_argument("--index-all", action="store_true", help="Declare every path in a neutral sample an intended index candidate")
    cli.add_argument("--strict", action="store_true", help="Exit 1 on blockers, unverified previous blockers or lost comparison coverage")
    cli.add_argument("--format", choices=["json", "html"], default="json")
    cli.add_argument("--output", type=Path, help="Write a new local UTF-8 file instead of stdout")
    args = cli.parse_args(argv)
    try:
        require(not args.output or args.output.suffix.lower() == "." + args.format,
                "use an output extension matching the selected format")
        result = audit(load(args.input, args.origin, args.index_all))
        if args.before:
            delta = compare(audit(load(args.before, args.origin, args.index_all)), result)
            result["comparison"] = delta
        if args.format == "html":
            from iw_report import render
            output = render(result)
        else:
            output = json.dumps(result, indent=2, ensure_ascii=True)
        emit((output + "\n").encode("utf-8"), args.output)
        unresolved = args.before and (
            any(delta[k] for k in ("missing_pages", "scope_changes", "reduced_evidence"))
            or any(level == "blocker" for _, _, level in delta["unverified"]))
        if args.strict and (result["counts"]["blocker"] or unresolved):
            return 1
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        error = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError) else "unreadable or invalid input"
        print(json.dumps({"error": error}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
