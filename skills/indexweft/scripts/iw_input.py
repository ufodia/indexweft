"""Local evidence input. No URL fetches, template execution or implicit file references."""
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlsplit
import xml.etree.ElementTree as ET

PAGE = 2 * 1024 * 1024
MAX_BYTES = 32 * 1024 * 1024
MAX_PAGES = 500
REDIRECT = (301, 302, 303, 307, 308)


def require(test, message):
    if not test:
        raise ValueError(message)


def emit(data, output=None):
    """Preserve UTF-8 bytes under legacy shells. Never overwrite an existing file."""
    if output is None:
        sys.stdout.buffer.write(data)
        return
    target = Path(output)
    reserved = os.path.isreserved(target) if hasattr(os.path, "isreserved") else target.is_reserved()
    require(not str(target).startswith(("//", "\\\\")) and not reserved
            and ":" not in target.name and target.suffix.lower() in (".html", ".json"),
            "choose a new regular local HTML or JSON file")
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
    except OSError:
        raise ValueError("cannot write output, choose a new file in a private local directory") from None


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate JSON key")
        result[k] = v
    return result


def read(path, limit):
    require(not path.is_symlink() and path.is_file(), "use regular files")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "file exceeds input limit")
    return data.decode("utf-8-sig")


def encoded(path):
    """Encode Unicode paths without folding case, trailing slashes or escaped separators."""
    escaped = quote(path, safe="/%:@!$&'()*+,;=-._~")
    return re.sub(r"%[0-9a-fA-F]{2}", lambda m: m[0].upper(), escaped)


def address(value, origin=None):
    """Keep query variants distinct. Don't pass raw URLs to reports or network calls."""
    if not isinstance(value, str) or not value or re.search(r"[\x00-\x20\x7f\\]", value):
        return None
    try:
        u = urlsplit(value)
        if u.scheme not in ("http", "https") or not u.hostname or u.username is not None or u.port == 0:
            return None
        netloc = u.netloc.lower()
        if (u.scheme, u.port) in (("https", 443), ("http", 80)):
            netloc = netloc.rsplit(":", 1)[0]
        site = u.scheme + "://" + netloc
        if origin is not None and site != origin:
            return None
        return site + encoded(u.path or "/") + (("?" + u.query) if u.query else "")
    except ValueError:
        return None


def path_ok(value):
    return (type(value) is str and value.startswith("/") and not value.startswith("//")
            and len(value) <= 2048 and not re.search(r"[\s?#\\\x00-\x1f\x7f]", value)
            and not any(part in (".", "..") for part in value.split("/")))


def validate(doc):
    require(type(doc) is dict and not doc.keys() - {"version", "origin", "pages", "robots", "sitemap"},
            "expected a versioned evidence object")
    require(type(doc.get("version")) is int and doc["version"] == 1, "expected version 1")
    origin = doc.get("origin")
    require(isinstance(origin, str) and address(origin) == origin + "/" and "#" not in origin
            and "?" not in origin and not origin.endswith("/"), "use a lower-case HTTP(S) origin without a trailing slash")
    pages = doc.get("pages")
    require(type(pages) is list and 1 <= len(pages) <= MAX_PAGES, "expected 1–500 pages")
    seen = set()
    for i, p in enumerate(pages):
        hint = f"pages[{i}]"
        require(type(p) is dict and not p.keys() - {
            "path", "intent", "status", "html", "rendered", "x_robots", "location", "target", "google_canonical"
        }, hint + " has unsupported fields")
        require(path_ok(p.get("path")) and encoded(p["path"]) not in seen, hint + " needs a unique absolute path without a query")
        seen.add(encoded(p["path"]))
        require(p.get("intent") in ("index", "exclude", "redirect", "observe"), hint + " needs an intent")
        status = p.get("status")
        if "status" in p:
            require(type(status) is int and 100 <= status <= 599, hint + " has an invalid status")
        for field in ("html", "rendered", "x_robots", "location", "google_canonical"):
            if field in p:
                value = p[field]
                cap = PAGE if field in ("html", "rendered") else 8192
                require(isinstance(value, str) and len(value.encode()) <= cap, hint + " invalid or oversized " + field)
                if field in ("html", "rendered"):
                    require(value.strip(), hint + " empty " + field + " evidence, omit unavailable documents")
        if "location" in p:
            require(status in REDIRECT and p["location"].strip(), hint + " needs a redirect response")
        if p["intent"] == "redirect":
            require(path_ok(p.get("target")) and encoded(p["path"]) != encoded(p["target"]), hint + " needs a different final target path")
        else:
            require("target" not in p, hint + " target only applies to redirect intent")
        if "google_canonical" in p:
            require(address(p["google_canonical"]), hint + " requires an absolute Google-selected URL")
    if "robots" in doc:
        require(isinstance(doc["robots"], str) and len(doc["robots"].encode()) <= 512000, "robots text exceeds 500 KiB or is invalid")
    if "sitemap" in doc:
        urls = doc["sitemap"]
        require(isinstance(urls, list) and len(urls) <= 50000 and all(address(u) and "#" not in u for u in urls),
                "expected up to 50,000 absolute sitemap URLs without fragments")
    return doc


def sitemap_urls(text):
    require(not re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.I), "DTD and entity declarations are unsupported")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("malformed sitemap XML") from exc
    require(root.tag.split("}")[-1] == "urlset", "supply a urlset or export the child sitemap URLs as JSON")
    result = []
    for node in root:
        if node.tag.split("}")[-1] != "url":
            continue
        loc = [x for x in node if x.tag in ("loc", "{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        require(len(loc) == 1, "each sitemap entry needs one loc")
        result.append((loc[0].text or "").strip())
    return result


def load(path, origin=None, index_all=False):
    require(not str(path).startswith(("//", "\\\\")), "use a local input")
    if not path.is_dir():
        require(not origin, "origin applies only to a static directory")
        doc = validate(json.loads(read(path, MAX_BYTES), object_pairs_hook=unique))
        if index_all:
            require(all(p["intent"] == "observe" for p in doc["pages"]), "index-all requires a neutral sample")
            for p in doc["pages"]:
                p["intent"] = "index"
        return doc
    require(origin and not path.is_symlink(), "static export needs --origin and a regular directory")
    root = path.resolve()
    doc = {"version": 1, "origin": origin, "pages": []}
    used = entries = 0

    def failed(_):
        raise ValueError("could not enumerate the export")

    for folder, dirs, files in os.walk(root, onerror=failed, followlinks=False):
        entries += len(dirs) + len(files)
        require(entries <= 25000, "scope the export to at most 25,000 filesystem entries")
        d = Path(folder)
        dirs[:] = sorted(s for s in dirs if not s.startswith(".") and s != "node_modules")
        for name in dirs:
            child = d / name
            require(not child.is_symlink() and child.resolve() == child, "linked directories are unsupported")
        for name in sorted(files):
            if name.startswith("."):
                continue
            file = d / name
            rel = file.relative_to(root).as_posix()
            if rel not in ("robots.txt", "sitemap.xml") and not name.lower().endswith((".htm", ".html")):
                continue
            require(file.resolve() == file, "linked inputs are unsupported")
            text = read(file, PAGE)
            used += len(text.encode())
            require(used <= MAX_BYTES, "static export exceeds 32 MiB")
            if rel == "robots.txt":
                doc["robots"] = text
            elif rel == "sitemap.xml":
                doc["sitemap"] = sitemap_urls(text)
            else:
                require(len(doc["pages"]) < MAX_PAGES, "narrow the export to 500 pages")
                route = "/" + quote(rel.removesuffix("index.html") if name == "index.html" else rel)
                doc["pages"].append({"path": route, "intent": "index" if index_all else "observe", "html": text})
    return validate(doc)


def robot_rules(text, agent="googlebot"):
    """Subset for ordinary Googlebot or a named collector. No network or robots retrieval."""
    groups = []
    names, rules = [], []
    for line in text.lstrip("\ufeff").splitlines():
        key, _, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent" and value:
            if rules:
                groups.append((names, rules))
                names, rules = [], []
            names.append(value.lower().rstrip("*") or "*")
        elif key in ("allow", "disallow") and names:
            rules.append((value, key == "allow"))
    groups.append((names, rules))
    pick = agent if any(agent in names for names, _ in groups) else "*"
    selected = []
    for names, group in groups:
        if pick not in names:
            continue
        for value, allow in group:
            if not value:
                continue
            require(value.startswith("/") or value.startswith("*"), "unsupported robots pattern")
            require(len(value) <= 2048 and len(selected) < 3000, "scope robots rules to the supported limits")
            selected.append((encoded(value).replace("%3F", "?") if "?" in value else encoded(value), allow))
    return selected


def matches(pattern, path):
    # Literal segments avoid regex backtracking on untrusted wildcard chains.
    exact = pattern.endswith("$")
    pieces = pattern.removesuffix("$").split("*")
    if len(pieces) == 1:
        return path == pieces[0] if exact else path.startswith(pieces[0])
    if not path.startswith(pieces[0]):
        return False
    pos = len(pieces[0])
    for piece in pieces[1:-1]:
        found = path.find(piece, pos)
        if found == -1:
            return False
        pos = found + len(piece)
    return path.endswith(pieces[-1], pos) if exact else path.find(pieces[-1], pos) >= 0


def allowed(rules, path):
    path = encoded(path)
    return max(((len(p), allow) for p, allow in rules if matches(p, path)), default=(0, True))[1]
