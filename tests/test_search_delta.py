"""Offline Search Console comparison. Inputs are all fictional."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/indexweft"
SCRIPT = SKILL / "scripts/search_delta.py"
SPEC = importlib.util.spec_from_file_location("search_delta", SCRIPT)
delta = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(delta)
SAMPLES = [SKILL / "assets" / f"search-{period}.csv" for period in ("before", "after")]
QUERIES = [SKILL / "assets" / f"queries-{period}.csv" for period in ("before", "after")]


def cli(*args, code=0):
    result = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *map(str, args)],
                            capture_output=True, timeout=10)
    if result.returncode != code or result.stderr:
        raise AssertionError((result.returncode, result.stdout, result.stderr))
    return json.loads(result.stdout)


class DeltaTests(unittest.TestCase):
    def test_chart_and_query_clicks_can_move_in_opposite_directions(self):
        original = cli(*QUERIES)
        self.assertEqual(original["click_delta"], 10)
        self.assertNotIn("chart_comparison", original)
        report = cli(*QUERIES, "--chart-clicks", "100", "90")
        self.assertNotIn("forest", json.dumps(report))
        chart = report.pop("chart_comparison")
        self.assertEqual(report, original)
        self.assertEqual(chart, {
            "before": {"chart_clicks": 100, "unrepresented_clicks": 40, "coverage_pct": 60},
            "after": {"chart_clicks": 90, "unrepresented_clicks": 20, "coverage_pct": 77.777778},
            "chart_click_delta": -10, "unrepresented_click_delta": -20,
            "direction_agreement": "opposite",
        })
        reverse = cli(*QUERIES[::-1], "--chart-clicks", "90", "100", "--include-keys")
        self.assertEqual(reverse["chart_comparison"]["unrepresented_click_delta"], 20)
        self.assertEqual(reverse["chart_comparison"]["direction_agreement"], "opposite")
        self.assertEqual(reverse["largest_paired_changes"][0]["query"], "forest walk")

    def test_coverage_zero_flat_and_matching_clicks(self):
        with tempfile.TemporaryDirectory() as temp:
            empty = Path(temp) / "zero.csv"
            empty.write_text("Query,Clicks,Impressions\nforest,0,12\n", encoding="utf-8")
            chart = cli(empty, QUERIES[0], "--chart-clicks", "0", "60")["chart_comparison"]
            self.assertIsNone(chart["before"]["coverage_pct"])
            self.assertEqual(chart["after"]["coverage_pct"], 100)
            self.assertEqual(chart["direction_agreement"], "same")
            for inputs, counts, expected in [
                (QUERIES, ("80", "80"), "chart_flat"),
                ((empty, empty), ("1", "0"), "export_flat"),
                ((empty, empty), ("0", "0"), "both_flat"),
            ]:
                result = cli(*inputs, "--chart-clicks", *counts)["chart_comparison"]
                self.assertEqual(result["direction_agreement"], expected)

    def test_chart_requires_query_rows_and_matching_whole_counts(self):
        for counts in [(), ("100",), ("59", "100"), ("95", "69"), ("secret", "99"),
                       ("-3", "8"), ("80.5", "99"), ("10000000000000000", "99"),
                       ("100", "90", "--chart-clicks", "100", "90")]:
            with self.subTest(counts=counts):
                result = cli(*QUERIES, "--chart-clicks", *counts, code=2)
                self.assertEqual(set(result), {"error"})
                self.assertNotIn("secret", str(result))
        with tempfile.TemporaryDirectory() as temp:
            pages = Path(temp) / "pages.csv"
            pages.write_text("Page,Clicks,Impressions\n/forest,2,30\n", encoding="utf-8")
            for samples in (SAMPLES, (pages, pages)):
                error = cli(*samples, "--chart-clicks", "100", "90", code=2)
                self.assertIn("query-only", error["error"])

    def test_joint_fixture_is_private_by_default(self):
        report = cli(*SAMPLES)
        self.assertNotIn("trail map", json.dumps(report))
        self.assertNotIn("walk.example", json.dumps(report))
        self.assertEqual(report["before"]["clicks"], 65)
        self.assertEqual(report["after"]["clicks"], 82)
        self.assertEqual(report["click_delta"], 17)
        self.assertEqual(report["components"], {
            "matched": {"rows": 3, "click_delta": 15, "impression_component": 10, "ctr_component": 5},
            "before_only": {"rows": 1, "click_delta": -5},
            "after_only": {"rows": 1, "click_delta": 3},
            "zero_impressions": {"rows": 1, "click_delta": 4},
        })
        self.assertEqual(report["click_leaders"], {
            "observed_queries": 5, "comparable_queries": 1, "changed_leaders": 1})
        revealed = cli(*SAMPLES, "--include-keys")
        self.assertEqual(revealed["click_leaders"]["examples"], [
            {"query": "trail map", "before_page": "https://walk.example/paths",
             "after_page": "https://walk.example/map"}])
        self.assertEqual(revealed["largest_paired_changes"][0]["after_clicks"], 45)

    def test_localized_exports_recompute_rates_and_preserve_files(self):
        before = 'Top queries,Clicks,Impressions,CTR,Position\n"walk, park",2,5,99%,1\n'
        after = 'En çok yapılan sorgular;TO;Konum;Gösterimler;Tıklamalar\nwalk, park;99%;2,7;10;3\n'
        with tempfile.TemporaryDirectory() as temp:
            paths = [Path(temp) / f"period {i}.csv" for i in (1, 2)]
            for path, value in zip(paths, (before, after)):
                path.write_bytes(value.encode("utf-8-sig"))
            original = [p.read_bytes() for p in paths]
            result = cli(*paths)
            self.assertEqual(original, [p.read_bytes() for p in paths])
        self.assertEqual(result["before"]["ctr_pct"], 40)
        self.assertEqual(result["after"]["ctr_pct"], 30)
        self.assertEqual(result["components"]["matched"]["impression_component"], 1.75)
        self.assertEqual(result["components"]["matched"]["ctr_component"], -0.75)
        self.assertIsNone(result["click_leaders"])

    def test_page_keys_stay_exact_and_no_matching_rate_is_unknown(self):
        a = delta.parse("Top pages\tClicks\tImpressions\n/Blog\t0\t0\n/a\t0\t0\n")
        b = delta.parse("En popüler sayfalar,Tıklama sayısı,Gösterim sayısı\n/blog,1,2\n/a,3,4\n")
        report = delta.compare(a, b)
        self.assertIsNone(report["before"]["ctr_pct"])
        self.assertIsNone(report["components"]["matched"]["ctr_component"])
        self.assertEqual(report["components"]["after_only"]["rows"], 1)
        self.assertEqual(report["components"]["zero_impressions"]["click_delta"], 3)

    def test_round_only_after_summing_and_reverse_windows(self):
        text = "Page,Clicks,Impressions\n"
        a = delta.parse(text + "".join(f"/{i},1,3\n" for i in range(300)))
        b = delta.parse(text + "".join(f"/{i},1,4\n" for i in range(300)))
        for before, after, sign in ((a, b, 1), (b, a, -1)):
            matched = delta.compare(before, after)["components"]["matched"]
            self.assertEqual(matched["impression_component"], 87.5 * sign)
            self.assertEqual(matched["ctr_component"], -87.5 * sign)

    def test_switch_requires_unique_click_leaders_and_same_positive_page_set(self):
        header = "Query,Page,Clicks,Impressions\n"
        left = delta.parse(header + "q,/A,2,3\nq,/B,1,2\n")
        for bad in ("q,/A,2,3\nq,/B,2,3\n", "q,/A,0,0\nq,/B,2,2\n",
                    "q,/C,1,2\nq,/B,2,2\n", "q,/B,1,2\n"):
            result = delta.compare(left, delta.parse(header + bad))["click_leaders"]
            self.assertEqual(result["comparable_queries"], 0)
            self.assertEqual(result["changed_leaders"], 0)
        self.assertEqual(delta.compare(left, left)["click_leaders"]["comparable_queries"], 1)

    def test_bad_headers_keys_and_counts(self):
        header = "Query,Clicks,Impressions\n"
        for bad in ("", header, "Query,Clicks,Tıklamalar,Impressions\nq,1,1,2",
                    "Query,Clicks,Impressions,Country\nq,1,2,TR", header + "q,1,2,3",
                    header + ",1,2", header + "q,1,2\nq,1,2", header + "q,-1,2",
                    header + "q,1.0,2", header + "q,3,2", header + "q,1,1000000000000"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                delta.parse(bad)
        with self.assertRaises(ValueError):
            delta.compare(delta.parse(header + "q,1,2"), delta.parse("Page,Clicks,Impressions\n/p,1,2"))

    def test_cli_errors_hide_input_and_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "private-name.csv"
            for payload in (b"Query,Clicks,Impressions\nprivate-key,1,x", b'Query,Clicks,Impressions\n"private-key',
                            b"\xff", b"x" * (delta.MAX_BYTES + 1)):
                path.write_bytes(payload)
                result = cli(path, SAMPLES[0], code=2)
                self.assertEqual(set(result), {"error"})
                self.assertNotIn("private", str(result))
            self.assertNotIn("private", str(cli(path.with_suffix(".missing"), SAMPLES[0], code=2)))
            self.assertIn("error", cli(temp, SAMPLES[0], code=2))
        self.assertIn("error", cli(*SAMPLES, "--unknown", code=2))


if __name__ == "__main__":
    unittest.main()
