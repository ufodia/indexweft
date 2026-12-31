import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/indexweft"
sys.path.insert(0, str(SKILL / "scripts"))
from audit import audit, compare
from iw_input import address, allowed, load, robot_rules, sitemap_urls
from iw_report import render

ORIGIN = "https://store.test"


def fixture(name="after"):
    return load(SKILL / "assets" / (name + ".json"))


def codes(doc, path=None):
    return {f["code"] for f in audit(doc)["findings"] if not path or f["path"] == path}


def cli(*args):
    return subprocess.run([sys.executable, "-I", "-B", str(SKILL / "scripts/audit.py"), *args],
                          capture_output=True, timeout=12)


class Review(unittest.TestCase):
    def test_neutral_noindex_and_safe_output(self):
        doc = {"version": 1, "origin": ORIGIN, "pages": [
            {"path": "/ürün/", "intent": "observe", "status": 200, "x_robots": "noindex"}]}
        self.assertIn("noindex", codes(doc))
        with tempfile.TemporaryDirectory() as wd:
            path = Path(wd) / "input.json"
            out = Path(wd) / "report.html"
            data = json.dumps(doc).encode()
            path.write_bytes(data)
            args = (path, "--index-all", "--strict", "--format", "html", "--output", out)
            result = cli(*args)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, b"")
            self.assertIn("Noindex", out.read_text("utf-8"))
            self.assertEqual(cli(*args).returncode, 2)
            self.assertEqual(cli(path, "--output", path).returncode, 2)
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(cli(SKILL / "assets/after.json", "--index-all").returncode, 2)

    def test_empty_documents_cannot_clear_findings(self):
        for field in ("html", "rendered"):
            doc = fixture()
            next(p for p in doc["pages"] if p["path"] == "/en/")[field] = " \t\n"
            with self.assertRaisesRegex(ValueError, "empty " + field):
                audit(doc)

    def test_strict_requires_positive_recheck_of_previous_blocker(self):
        doc = fixture()
        next(p for p in doc["pages"] if p["path"] == "/old/")["location"] = "/else/"
        with tempfile.TemporaryDirectory() as wd:
            path = Path(wd) / "evidence.json"
            path.write_text(json.dumps(doc), encoding="utf8")
            result = cli(path, "--before", SKILL / "assets/before.json", "--strict")
            self.assertEqual(result.returncode, 1)
            delta = json.loads(result.stdout)["comparison"]
            self.assertIn(["/old/", "redirect_target", "blocker"], delta["unverified"])

    def test_neutral_capture_surfaces_http_and_crawl_signals_for_review(self):
        doc = {"version": 1, "origin": ORIGIN, "robots": "User-agent: *\nDisallow: /",
               "pages": [{"path": "/", "intent": "observe", "status": 404}]}
        self.assertTrue({"robots_block", "http_conflict"} <= codes(doc))
        self.assertEqual(audit(doc)["counts"]["blocker"], 0)

    def test_demo_and_cli(self):
        before = SKILL / "assets/before.json"
        after = SKILL / "assets/after.json"
        one = cli(before, "--strict")
        self.assertEqual(one.returncode, 1)
        self.assertEqual(json.loads(one.stdout)["counts"]["blocker"], 4)
        two = cli(after, "--before", before, "--strict")
        self.assertEqual(two.returncode, 0, two.stderr)
        report = json.loads(two.stdout)
        self.assertFalse(report["findings"])
        self.assertIn(["/en/", "noindex", "blocker"], report["comparison"]["cleared"])
        self.assertTrue(report["pages"]["/draft/"]["noindex_seen"])
        self.assertEqual(cli(after, "--before", before, "--format", "html").returncode, 0)

    def test_declared_exclusion_is_not_an_indexing_fix(self):
        doc = fixture()
        draft = doc["pages"][-1]
        draft["x_robots"] = ""
        self.assertIn("exclusion_unconfirmed", codes(doc, "/draft/"))
        draft["status"] = 404
        self.assertNotIn("exclusion_unconfirmed", codes(doc))
        doc["sitemap"].append(ORIGIN + "/draft/")
        self.assertIn("sitemap_conflict", codes(doc, "/draft/"))

    def test_constraints_and_missing_readback(self):
        doc = fixture()
        doc["robots"] = "User-agent: *\nDisallow: /tr/"
        p = doc["pages"][1]
        p["x_robots"] = "bingbot: noindex\ngooglebot: noindex"
        p["google_canonical"] = ORIGIN + "/en/"
        self.assertTrue({"unreadable_noindex", "robots_block", "google_choice", "noindex"} <= codes(doc, "/tr/"))
        old = audit(doc)
        del p["x_robots"]
        self.assertIn(("/tr/", "noindex", "blocker"), compare(old, audit(doc))["unverified"])

    def test_no_false_clearance_on_scope_changes_or_removed_pages(self):
        old = audit(fixture("before"))
        for change in ("remove", "intent", "render"):
            doc = fixture()
            if change == "remove":
                doc["pages"].pop(2)
            elif change == "intent":
                doc["pages"][2]["intent"] = "observe"
            else:
                del doc["pages"][2]["rendered"]
            delta = compare(old, audit(doc))
            self.assertFalse(delta["cleared"])
            self.assertTrue(delta["unverified"])

    def test_destinations_are_not_inferred(self):
        doc = fixture()
        p = doc["pages"][3]
        p["location"] = "/tr/"
        old = audit(doc)
        p["location"] = "/unseen/"
        diff = compare(old, audit(doc))
        self.assertIn(("/old/", "redirect_target", "blocker"), diff["unverified"])
        doc["pages"].append(dict(intent="observe", path="/unseen/", status=302, location="mailto:x"))
        self.assertNotIn("redirect_cycle", codes(doc))
        self.assertIn("destination_missing", codes(doc, "/old/"))
        doc["pages"][-1]["location"] = "/old/"
        self.assertIn("redirect_cycle", codes(doc, "/old/"))
        doc["pages"][-1]["location"] = "/en/"
        self.assertIn("redirect_chain", codes(doc, "/old/"))

    def test_canonical_and_language_graph(self):
        doc = fixture()
        tr, en = doc["pages"][1:3]
        for p, target in ((tr, "/en/"), (en, "/tr/")):
            del p["rendered"]
            p["html"] = f'<link rel="canonical" href="{target}">'
        self.assertIn("canonical_cycle", codes(doc, "/en/"))
        en["html"] = '<link rel="canonical" href="/draft/">'
        self.assertTrue({"canonical_chain", "canonical_target"} <= codes(doc, "/tr/"))
        doc = fixture()
        en = doc["pages"][2]
        en["rendered"] = "<title>English</title>"
        self.assertIn("language_return", codes(doc, "/tr/"))
        doc["pages"][2] = dict(path="/en/", status=404, intent="index")
        self.assertIn("language_target", codes(doc, "/tr/"))
        self.assertIn("broken_link", codes(doc, "/"))

    def test_render_removal_does_not_hide_source_noindex(self):
        doc = fixture()
        doc["pages"][0]["html"] += '<meta name="robots" content="noindex">'
        self.assertTrue({"render_noindex", "noindex"} <= codes(doc, "/"))

    def test_privacy_and_safe_output(self):
        doc = fixture()
        p = doc["pages"][0]
        p["path"] = "/<script>bad</script>"
        p["html"] = "<h1>SECRET</h1>"
        result = audit(doc)
        self.assertNotIn("SECRET", json.dumps(result))
        html = render(result)
        self.assertNotIn("<script>", html)
        self.assertIn("/%3Cscript%3Ebad%3C/script%3E", html)
        result["findings"][0]["evidence"] = "<script>bad</script>"
        self.assertIn("&lt;script&gt;", render(result))
        self.assertIn("default-src 'none'", html)

    def test_invalid_keys_and_duplicates(self):
        for change in ({"intent": "maybe"}, {"status": True}, {"path": "/tr/"},
                       {"path": "/secret?q=x"}, {"path": "/../"}, {"intent": "redirect"},
                       {"path": "//other.test"}, {"status": 200, "location": "outside"}):
            doc = fixture()
            doc["pages"][0].update(change)
            with self.assertRaises(ValueError):
                audit(doc)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            path.write_text('{"version":1,"version":2}', encoding="utf8")
            result = cli(path)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"duplicate", result.stderr)

    def test_static_export_does_not_assume_http_or_index_intent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "türk").mkdir()
            (root / "türk/index.html").write_text('<link rel="canonical" href="/türk/">', encoding="utf8")
            (root / "index.html").write_text('<a href="/türk/">TR</a>', encoding="utf8")
            (root / "sitemap.xml").write_text(
                "<urlset><url><loc>https://store.test/türk/</loc></url></urlset>", encoding="utf8")
            doc = load(root, ORIGIN)
            self.assertTrue(all(x["intent"] == "observe" for x in doc["pages"]))
            doc = load(root, ORIGIN, True)
            path = "/t%C3%BCrk/"
            found = codes(doc, path)
            self.assertFalse({"canonical_away", "no_inbound", "sitemap_absent"} & found)
            self.assertTrue({"http_missing", "headers_missing"} <= found)
            self.assertIsNone(audit(doc)["pages"][path]["status"])

    def test_xml_and_address(self):
        for xml in ('<!DOCTYPE a><urlset/>', '<sitemapindex/>', '<urlset><url/></urlset>', '<bad'):
            with self.assertRaises(ValueError):
                sitemap_urls(xml)
        self.assertEqual(address("https://STORE.test:443/a%2fb#x"), ORIGIN + "/a%2Fb")
        self.assertIsNone(address("https://name:secret@store.test/"))

    def test_googlebot_groups_and_path_specificity(self):
        rules = robot_rules("User-agent: *\nDisallow: /\nUser-agent: Googlebot\nDisallow: /tr/*\n"
                            "Allow: /tr/open$\nUser-agent: Googlebot\nDisallow: /x\nAllow: /x")
        self.assertTrue(allowed(rules, "/en/"))
        self.assertTrue(allowed(rules, "/tr/open"))
        self.assertFalse(allowed(rules, "/tr/open/"))
        self.assertTrue(allowed(rules, "/x"))
        self.assertFalse(allowed(robot_rules("User-agent: *\nDisallow: /türk"), "/t%c3%bcrk/"))
