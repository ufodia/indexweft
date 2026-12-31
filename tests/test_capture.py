"""Feed HTTP wire fixtures through the collector without DNS or live sockets."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/indexweft/scripts"))
import capture


SITE = "https://www.example.org"


def response(status=200, body=b"", mime="text/plain", extra=""):
    head = f"HTTP/1.1 {status} Test\r\nContent-Type: {mime}\r\n{extra}\r\n"
    return head.encode("ascii") + body


def answer(address):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    extra = (0, 0) if family == socket.AF_INET6 else ()
    return family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, 443, *extra)


@contextmanager
def wire(replies, dns=("93.184.216.34",)):
    calls, sent = [], []

    def fake_socket(*args):
        mock = MagicMock()
        mock.__enter__.return_value = mock
        mock.connect.side_effect = calls.append
        mock.sendall.side_effect = sent.append
        mock.makefile.return_value = io.BytesIO(replies[len(calls)])
        return mock

    with (patch.object(socket, "getaddrinfo", return_value=[answer(ip) for ip in dns]) as resolve,
          patch.object(socket, "socket", side_effect=fake_socket),
          patch.object(ssl.SSLContext, "load_default_certs"),
          patch.object(ssl.SSLContext, "wrap_socket", autospec=True,
                       side_effect=lambda context, raw, **kw: raw) as wrap,
          patch.object(capture.time, "sleep")):
        yield resolve, calls, sent, wrap


class CaptureTests(unittest.TestCase):
    def test_robots_first_pins_address_and_keeps_raw_evidence(self):
        robots = b"User-agent: *\nDisallow: /\nUser-agent: IndexWeft\nAllow: /\n"
        html = '<a href="/never">İzmir</a>'
        payload = [
            response(body=robots),
            response(200, html.encode(), "text/html; charset=UTF-8",
                     "X-Robots-Tag: bingbot: noindex\r\nX-Robots-Tag: nofollow\r\nSet-Cookie: id=secret\r\n"),
            response(302, extra="Location: https://other.example.org/next\r\n"),
            response(404),
        ]
        with wire(payload) as (resolve, calls, sent, wrap):
            doc = capture.capture([SITE, SITE + "/old", SITE + ":443/missing"])
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(calls, [("93.184.216.34", 443)] * 4)
        for call in wrap.call_args_list:
            self.assertEqual(call.kwargs["server_hostname"], "www.example.org")
            self.assertTrue(call.args[0].check_hostname)
            self.assertEqual(call.args[0].verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual([r.split(b" ")[1] for r in sent], [b"/robots.txt", b"/", b"/old", b"/missing"])
        self.assertTrue(all(r.startswith(b"GET ") and b"IndexWeft/1.0" in r for r in sent))
        self.assertNotIn(b"Cookie", b"".join(sent))
        self.assertNotIn("secret", json.dumps(doc))
        self.assertNotIn("sitemap", doc)
        self.assertEqual(doc["robots"], robots.decode())
        self.assertEqual(doc["pages"][0], dict(path="/", intent="observe", status=200, html=html,
                                              x_robots="bingbot: noindex\nnofollow"))
        self.assertEqual(doc["pages"][1]["location"], "https://other.example.org/next")
        self.assertEqual(doc["pages"][2]["status"], 404)

    def test_unknown_robots_and_unicode_path(self):
        for status in (404, 410):
            with wire([response(status), response(200, b"ok", "text/html")]) as (_, _, sent, _):
                doc = capture.capture([SITE + "/%C4%B0zmir"])
            self.assertNotIn("robots", doc)
            self.assertIn(b"GET /%C4%B0zmir ", sent[1])

    def test_output_protects_previous_capture_and_non_ascii(self):
        data = {"html": "İzmir · Ürün"}
        with tempfile.TemporaryDirectory() as folder, patch.object(capture, "capture", return_value=data) as get:
            path = Path(folder) / "capture.json"
            args = [SITE, "--output", str(path)]
            self.assertEqual(capture.main(args), 0)
            self.assertEqual(json.loads(path.read_text("utf-8")), data)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(capture.main(args), 2)
            get.assert_called_once_with([SITE])

    def test_reject_scope_before_resolving(self):
        bad = ["http://www.example.org", "https://127.0.0.1", "https://localhost", "https://host.local",
               "https://u:p@www.example.org", "https://[::1]", SITE + ":80", SITE + "/a?b",
               SITE + "/a#", SITE + "/%2e%2e/", SITE + "/a/../x", SITE + "/robots.txt",
               SITE + "/a%2Fb", SITE + "//host", SITE + "/x\n", SITE + "/a\\b"]
        with wire([]) as (resolve, _, _, _):
            for urls in ([[url] for url in bad] + [[], [SITE, SITE + "/"], [SITE, "https://example.org"],
                                                  [SITE + f"/{i}" for i in range(9)]]):
                with self.subTest(urls=urls), self.assertRaises(ValueError):
                    capture.capture(urls)
            resolve.assert_not_called()

    def test_mixed_or_private_dns_never_connects(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "100.64.0.1", "192.0.0.8", "224.0.0.1",
                   "::1", "fe80::1", "fc00::1", "2002:7f00:1::", "::ffff:10.0.0.1", "64:ff9b::7f00:1"):
            with self.subTest(ip=ip), wire([], ("93.184.216.34", ip)), self.assertRaises(capture.Stop):
                capture.capture([SITE])

    def test_robots_errors_or_any_denied_page_abort_before_pages(self):
        for robots in (response(301), response(403), response(503), response(body=b"x" * 512001),
                       response(body=b"User-agent: *\nDisallow: /private*"),
                       response(body=b"User-agent: *\nCrawl-delay: 20"),
                       response(body=b"User-agent: IndexWeft\nDisallow: /private$")):
            with wire([robots]) as (_, calls, _, _):
                with self.assertRaises(capture.Stop):
                    capture.capture([SITE, SITE + "/private"])
                self.assertEqual(len(calls), 1)

    def test_no_partial_output_or_leaks_on_denial_limits_or_malformed_input(self):
        for failed in (response(429), response(401), response(403), response(302),
                       response(200, b"secret", "text/html", "Retry-After: 30\r\n"),
                       response(200, b"secret", "text/html", "Content-Length: 50\r\n"),
                       response(200, b"\xff", "text/html"), response(200, b"secret", "application/json"),
                       response(200, b"secret", "text/html; charset=latin1"),
                       response(200, b"secret", "text/html", "Content-Encoding: gzip\r\n"),
                       response(200, b"x" * (capture.PAGE + 1), "text/html"), b"bad secret status\r\n"):
            out, err = io.StringIO(), io.StringIO()
            with (wire([response(404), response(200, b"secret", "text/html"), failed]) as (_, calls, _, _),
                  redirect_stdout(out), redirect_stderr(err)):
                self.assertEqual(capture.main([SITE, SITE + "/secret", SITE + "/next"]), 2)
            self.assertEqual(len(calls), 3)
            self.assertEqual(out.getvalue(), "")
            self.assertNotIn("secret", json.loads(err.getvalue())["error"])

    def test_certificate_failure_and_elapsed_deadline_stop_cleanly(self):
        with wire([response(200)]) as (_, calls, _, wrap):
            wrap.side_effect = ssl.SSLCertVerificationError("private")
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(capture.main([SITE]), 2)
            self.assertNotIn("private", err.getvalue())
            self.assertEqual(len(calls), 1)
        with self.assertRaises(capture.Stop):
            capture.timeout(0)
