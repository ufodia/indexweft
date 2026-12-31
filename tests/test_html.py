"""Offline parsing contracts using invented documents only."""
from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/indexweft/scripts"))
from iw_html import header_directives, parse_html


PAGE = "https://fixture.test/news/index.html"


class SignalTests(unittest.TestCase):
    def test_head_base_and_duplicate_declarations(self):
        html = """<!doctype html>
        <html><head><TITLE> Shoes &amp; hats </TITLE><title>Later</title>
        <meta name="DESCRIPTION" content=" A  &amp; B "><meta name="description" content="Later">
        <link REL="canonical" href="red"><link rel="canonical" href="/blue">
        <base target="_blank"><base href="../catalog/"><base href="/elsewhere/">
        <link rel="alternate" hreflang="tr-TR" href="tr/">
        <link rel="alternate" href="https://fixture.test/tr-2/" hreflang="tr-TR">
        <link rel="alternate" type="application/rss+xml" href="rss">
        </head><body><h1>Title</h1>
        <img src="art.png" alt=""><img src="photo.jpg"></body></html>"""
        result = parse_html(html, PAGE)
        self.assertEqual(result["title"], "Shoes & hats")
        self.assertEqual(result["description"], "A & B")
        self.assertEqual(result["canonicals"], ["https://fixture.test/catalog/red", "https://fixture.test/blue"])
        self.assertEqual(result["alternates"], [
            ["tr-tr", "https://fixture.test/catalog/tr/"], ["tr-tr", "https://fixture.test/tr-2/"]])
        self.assertEqual(result["h1_count"], 1)
        self.assertEqual(result["images_missing_alt"], 1)
        self.assertEqual(set(result["warnings"]), {
            "multiple_title", "multiple_description", "multiple_base", "relative_hreflang"})

    def test_invalid_head_stops_canonicals_but_body_robots_still_counts(self):
        for boundary in ("</head>", "<body>", "<div>", "text"):
            with self.subTest(boundary=boundary):
                result = parse_html(f"""<head><link rel=canonical href="./primary">{boundary}
                    <link rel=canonical href="/wrong"><link rel=alternate hreflang=en href="/en">
                    <meta name=robots content="noindex">
                    <meta name=googlebot content="follow, nofollow">
                    <meta name=robots content=all>""", PAGE)
                self.assertEqual(result["canonicals"], ["https://fixture.test/news/primary"])
                self.assertEqual(result["alternates"], [])
                self.assertTrue(result["noindex"] and result["nofollow"])
                self.assertIn("canonical_outside_head", result["warnings"])

    def test_inert_content_and_real_links(self):
        result = parse_html("""<head>
            <template><template><h1>Ignored</h1></template><link rel=canonical href="/x"></template>
            <noscript><meta name=robots content=none></noscript>
            <script>var x="<h1>Hidden</h1>"</script>
            <style>p::before {content: "<img>"}</style>
            <title>5 &lt; 10 &amp;amp; more</title></head>
            <body><textarea><a href="/ignored">ignore</a></textarea>
            <iframe><img src="x"></iframe><h1>Real</h1>
            <a href="shop?x=1&amp;y=2">go</a>
            <a href="/out" rel="external NOFOLLOW">skip</a>
            <a href="/out" rel="ugc,nofollow">skip</a>
            <a href="javascript:void(0)">skip</a><a href="#menu">skip</a>
            <a href="mailto:test@fixture.test">skip</a>
            <a href="//store.test/orders">Orders</a></body>""", PAGE)
        self.assertEqual(result, dict(
            title="5 < 10 &amp; more", description="", canonicals=[], alternates=[],
            noindex=False, nofollow=False, h1_count=1, images_missing_alt=0,
            links=["https://fixture.test/news/shop?x=1&y=2", "https://store.test/orders"],
            schema_types=[], invalid_jsonld=0, warnings=[]))

    def test_bad_urls_do_not_escape_into_diagnostics(self):
        result = parse_html("""<base href="javascript:private"><base href="https://other.test">
          <link rel=canonical href="http://[broken"><link rel=canonical href="/x" media=print>
          <link rel=canonical href="https://user:pass@fixture.test/secret">
          <a href="https://fixture.test:bad/private">skip</a><a href="real">ok</a>""", PAGE)
        self.assertEqual(result["canonicals"], [])
        self.assertEqual(result["links"], ["https://fixture.test/news/real"])
        self.assertEqual(set(result["warnings"]), {
            "invalid_base", "multiple_base", "invalid_canonical", "canonical_qualified"})

    def test_malformed_authorities_cannot_become_self_canonicals(self):
        for ref in ("https://", "//", "https:foo", "https://fixture.test:0", "///broken"):
            with self.subTest(ref=ref):
                result = parse_html(f'<link rel="canonical" href="{ref}">', PAGE)
                self.assertEqual(result["canonicals"], [])
                self.assertIn("invalid_canonical", result["warnings"])

    def test_long_base_has_a_bounded_expansion_and_visible_warning(self):
        html = '<base href="/' + "a" * 4000 + '/">' + '<a href="b">b</a>' * 100
        result = parse_html(html, PAGE)
        self.assertIn("reference_limit", result["warnings"])
        self.assertLess(len(result["links"]), 100)

    def test_jsonld_arrays_graph_and_recovery(self):
        deep = "[" * 2000 + "]" * 2000
        result = parse_html(f"""<script type="application/ld+json">{deep}</script>
            <script type="application/ld+json">NaN</script>
            <script type="application/ld+json">{{"@type":incomplete}}</script>
            <script type="application/json">{{"@type":"IgnoreMe"}}</script>
            <body><script type="APPLICATION/LD+JSON; charset=utf-8">
            [{{"@context":{{"property":{{"@type":"IgnoreMe"}}}},
               "@graph":[{{"@type":"WebSite"}},{{"@type":["Product","https://schema.org/Book"],
               "offers":{{"@type":"Offer"}}}}]}},{{"@type":"Product"}}]</script>""", PAGE)
        self.assertEqual(result["invalid_jsonld"], 2)
        self.assertEqual(result["schema_types"], ["WebSite", "Product", "Book", "Offer"])
        self.assertEqual(result["warnings"], ["schema_depth_limit"])

    def test_literal_brackets_and_quotes_do_not_consume_the_nesting_limit(self):
        value = r'\"' + ("[" * 1000)
        doc = '<script type="application/ld+json">{"@type":"Article","name":"' + value + '"}</script>'
        result = parse_html(doc, PAGE)
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["schema_types"], ["Article"])

    def test_x_robots_scope_resets_per_field(self):
        for header, flags in [
            ("NOINDEX, follow", (True, False)),
            ("none", (True, True)),
            ("googlebot-image: noindex, nofollow", (False, False)),
            ("OtherBot: noindex, nofollow, GoogleBot: nofollow", (False, True)),
            ("X-Robots-Tag: otherbot: noindex\r\nX-Robots-Tag: nofollow", (False, True)),
            ("max-image-preview: none, max-snippet: -1, noimageindex", (False, False)),
            ("unavailable_after: Wed, 18 Dec 2030 00:00:00 GMT, noindex", (True, False)),
            ("indexifembedded, noindexable nonesuch nofollowed", (False, False)),
        ]:
            with self.subTest(header=header):
                self.assertEqual(header_directives(header), flags)

    def test_page_directive_does_not_erase_the_link_inventory(self):
        doc = """<meta name=googlebot-news content="noindex">
                 <meta name=googlebot content="max-image-preview: none, nofollow">
                 <meta name=robots content="index"><a href="/public">public</a>"""
        result = parse_html(doc, PAGE)
        self.assertTrue(result["nofollow"])
        self.assertFalse(result["noindex"])
        self.assertEqual(result["links"], ["https://fixture.test/public"])
