#!/usr/bin/env python3
"""GET a small authorized sample and print local version-1 audit input.

Supply 1–8 explicit HTTPS URLs on one public DNS name, port 443. Use ASCII host
names and simple paths, with non-ASCII text UTF-8 percent-encoded. No credentials,
queries, fragments, proxy, cookies, redirects followed or links discovered.
Append --output FILE for a new, private UTF-8 capture instead of standard output.
Fetch robots.txt first (UTF-8 plain text up to 500 KiB, 404/410 means absent).
Check IndexWeft or wildcard rules before any pages. Space requests by a second.
Collect UTF-8 HTML up to 2 MiB per page. Redirects and missing pages return
metadata only. Abort on denial, throttling or unsupported responses. Five-second
socket timeout, 40-second budget checked between operations. The OS resolver
can block independently. Output includes raw untrusted HTML, keep it private.
"""
import http.client
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import sys
import time
from urllib.parse import quote, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iw_input import MAX_BYTES, PAGE, REDIRECT, allowed, emit, path_ok, robot_rules, validate


class Stop(ValueError):
    """Only fixed, local messages may be printed by the CLI."""


def targets(urls):
    if not 1 <= len(urls) <= 8:
        raise Stop("supply 1–8 explicit HTTPS page URLs")
    host, paths = None, []
    for url in urls:
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::443)?(?:/[a-zA-Z0-9%._~/-]*)?", url):
            raise Stop("expected HTTPS URLs with simple paths and no credentials, queries or fragments")
        parts = urlsplit(url)
        name, path = parts.hostname, parts.path or "/"
        labels = name.split(".")
        if (len(name) > 253 or len(labels) < 2 or not labels[-1].isalpha()
                or labels[-1] in {"local", "localhost", "localdomain", "internal", "lan", "home",
                                  "corp", "arpa", "onion", "test", "invalid", "example"}
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels)):
            raise Stop("expected a public DNS name")
        if host and name != host:
            raise Stop("supply pages on one origin")
        host = name
        decoded = unquote(path, errors="strict")
        if (not path_ok(path) or "//" in path or not decoded.isprintable()
                or quote(decoded, safe="/") != path or path in paths or path == "/robots.txt"):
            raise Stop("expected distinct canonical page paths")
        paths.append(path)
    return host, paths


def endpoint(host):
    # Resolve once. Reject mixed public/private answers and use only a checked
    # numeric socket address, including on later requests to the same origin.
    addresses = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    if not addresses:
        raise Stop("no DNS address")
    for family, _, _, _, addr in addresses:
        ip = ipaddress.ip_address(addr[0])
        if (family not in (socket.AF_INET, socket.AF_INET6) or addr[1] != 443
                or not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                or ip.is_link_local or "%" in addr[0]
                or (ip.version == 4 and addr[0].startswith(("192.0.0.", "192.88.99.")))
                or (ip.version == 6 and (ip not in ipaddress.ip_network("2000::/3")
                    or ip in ipaddress.ip_network("2001::/23") or ip in ipaddress.ip_network("2002::/16")
                    or ip in ipaddress.ip_network("3fff::/20") or addr[3]))):
            raise Stop("DNS includes an unsupported or nonpublic address")
    return addresses[0][0], addresses[0][4]


def timeout(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise Stop("capture time budget exhausted")
    return min(5, remaining)


def body(response, robots, deadline):
    headers = response.headers
    mime = "text/plain" if robots else "text/html"
    if (len(headers.get_all("Content-Type", [])) != 1 or headers.get_content_type() != mime
            or headers.get_content_charset("utf-8") not in ("utf-8", "utf8")
            or [v.lower() for v in headers.get_all("Content-Encoding", [])] not in ([], ["identity"])
            or [v.lower() for v in headers.get_all("Transfer-Encoding", [])] not in ([], ["chunked"])):
        raise Stop("unsupported media type, charset or compression")
    limit = 512000 if robots else PAGE
    sizes = headers.get_all("Content-Length", [])
    if sizes and (len(sizes) != 1 or not sizes[0].isdigit() or int(sizes[0]) > limit
                  or "Transfer-Encoding" in headers):
        raise Stop("invalid or excessive response length")
    raw = bytearray()
    while True:
        timeout(deadline)
        chunk = response.read1(min(65536, limit + 1 - len(raw)))
        if not chunk:
            break
        raw.extend(chunk)
        if len(raw) > limit:
            raise Stop("response exceeds the size limit")
    if sizes and len(raw) != int(sizes[0]):
        raise Stop("truncated response")
    return raw.decode("utf-8-sig")


def get(host, path, address, context, deadline):
    family, sockaddr = address
    robots = path == "/robots.txt"
    headers = {"User-Agent": "IndexWeft/1.0", "Accept-Encoding": "identity", "Connection": "close",
               "Accept": "text/plain" if robots else "text/html"}
    conn = http.client.HTTPSConnection(host, 443, context=context, timeout=timeout(deadline))
    conn.auto_open = False  # A closed socket must never trigger a second DNS resolution.
    try:
        with socket.socket(family, socket.SOCK_STREAM) as raw:
            raw.settimeout(timeout(deadline))
            raw.connect(sockaddr)
            conn.sock = context.wrap_socket(raw, server_hostname=host)
            conn.sock.settimeout(timeout(deadline))
            conn.request("GET", path, headers=headers)
            with conn.getresponse() as response:
                status = response.status
                if ("Retry-After" in response.headers
                        or status not in (200, 404, 410) + (() if robots else REDIRECT)):
                    raise Stop("access denied, throttled or unsupported HTTP status")
                if robots:
                    return body(response, True, deadline) if status == 200 else None
                page = {"path": path, "intent": "observe", "status": status,
                        "x_robots": "\n".join(response.headers.get_all("X-Robots-Tag", []))}
                if status in REDIRECT:
                    locations = response.headers.get_all("Location", [])
                    if len(locations) != 1 or not locations[0].strip():
                        raise Stop("missing or ambiguous redirect location")
                    page["location"] = locations[0]
                elif status == 200:
                    page["html"] = body(response, False, deadline)
                return page
    finally:
        conn.close()


def capture(urls):
    host, paths = targets(urls)
    deadline = time.monotonic() + 40
    address = endpoint(host)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    doc = {"version": 1, "origin": "https://" + host, "pages": []}
    robots = get(host, "/robots.txt", address, context, deadline)
    if robots is not None:
        if robots.lstrip().startswith("<") or re.search(r"(?im)^[ \t]*crawl-delay[ \t]*:", robots):
            raise Stop("unsupported robots file or custom delay, inspect manually")
        rules = robot_rules(robots, "indexweft")
        if any(not allowed(rules, path) for path in paths):
            raise Stop("robots.txt disallows a requested page")
        doc["robots"] = robots
    for path in paths:
        time.sleep(1)
        doc["pages"].append(get(host, path, address, context, deadline))
    timeout(deadline)
    return validate(doc)


def main(urls):
    try:
        target = None
        if urls[-2:-1] == ["--output"]:
            target = Path(urls[-1])
            if target.suffix.lower() != ".json" or str(target).startswith(("//", "\\\\")) or target.exists():
                raise Stop("choose a new local JSON file")
            urls = urls[:-2]
        output = json.dumps(capture(urls), ensure_ascii=False).encode("utf-8") + b"\n"
        if len(output) > MAX_BYTES:
            raise Stop("capture exceeds the JSON input limit")
        emit(output, target)
        return 0
    except Stop as exc:
        message = str(exc)
    except (OSError, ValueError, http.client.HTTPException):
        message = "capture stopped, verify DNS, TLS, HTTP and UTF-8 limits"
    print(json.dumps({"error": message}), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
