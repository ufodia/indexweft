"""Collect Google-oriented HTML signals without fetching links or executing scripts."""
from __future__ import annotations

from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit


_PARAMETERS = {"max-snippet", "max-image-preview", "max-video-preview", "unavailable_after"}
_HEAD_TAGS = {"html", "head", "title", "meta", "link", "base", "script", "style",
              "noscript", "template"}


def header_directives(value: str) -> tuple[bool, bool]:
    """Combine restrictions for Googlebot. Separate repeat header fields with LF."""
    noindex = nofollow = False
    for line in value.lower().splitlines():
        applies = True
        line = re.sub(r"^\s*x-robots-tag\s*:", "", line)
        for item in line.split(","):
            scope = re.match(r"\s*([a-z*][\w.-]*)\s*:\s*", item)
            if scope and scope[1] not in _PARAMETERS:
                applies = scope[1] in {"googlebot", "*"}
                item = item[scope.end():]
            if applies:
                # The 'none' in max-image-preview: none isn't the standalone rule.
                words = re.sub(r"(?<!\S)[\w-]+\s*:\s*\S*", " ", item).split()
                noindex |= "noindex" in words or "none" in words
                nofollow |= "nofollow" in words or "none" in words
    return noindex, nofollow


def _invalid_constant(value):
    raise ValueError("non-JSON number")


def _too_deep(raw):
    # Cap nesting before decoding. The native decoder's recursion budget varies by host.
    quoted = escaped = False
    depth = 0
    for char in raw:
        if escaped:
            escaped = False
        elif char == "\\" and quoted:
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted and char in "{[":
            depth += 1
            if depth > 96:
                return True
        elif not quoted and char in "}]":
            depth -= 1
    return False


def _types(raw):
    """Read type names, including arrays and @graph. This does not validate a schema."""
    doc = json.loads(raw, parse_constant=_invalid_constant)
    if not isinstance(doc, (dict, list)):
        raise ValueError("expected JSON-LD object or array")
    pending = [doc]
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(reversed(node))
        elif isinstance(node, dict):
            kinds = node.get("@type", [])
            for kind in (kinds if isinstance(kinds, list) else [kinds]):
                if isinstance(kind, str):
                    yield kind
            pending.extend(v for k, v in reversed(node.items()) if k not in {"@context", "@type"})


def _http(base, href):
    try:
        if len(href) > 8192 or "\\" in href or " " in href or not href.isprintable():
            return None
        # urljoin otherwise turns an incomplete "https://" into a self-reference.
        ref = urlsplit(href)
        if (ref.scheme or href.startswith("//")) and not ref.hostname:
            return None
        result = urljoin(base, href)
        parts = urlsplit(result)
        if (parts.scheme in {"http", "https"} and parts.hostname and parts.username is None
                and parts.port != 0 and len(result) <= 8192):
            return result
    except ValueError:
        pass
    return None


class _Signals(HTMLParser):
    # Use the same text-only handling across Python versions, including title entities.
    CDATA_CONTENT_ELEMENTS = ("script", "style", "noscript", "title", "textarea",
                              "iframe", "xmp", "noembed", "noframes")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = dict(title="", description="", canonicals=[], alternates=[], noindex=False,
                        nofollow=False, h1_count=0, links=[], images_missing_alt=0,
                        schema_types=[], invalid_jsonld=0, warnings=[])
        self.in_head = True
        self.template_depth = 0
        self.raw_tag = None
        self.buffer = []
        self.jsonld = False
        self.seen = set()
        self.base = None
        self.refs = []
        self.types = set()

    def warn(self, code):
        if code not in self.out["warnings"]:
            self.out["warnings"].append(code)

    def handle_starttag(self, tag, attrs):
        if tag == "template":
            self.template_depth += 1
        if self.template_depth:
            return
        if tag not in _HEAD_TAGS:
            self.in_head = False
        a = {k: v or "" for k, v in reversed(attrs)}  # HTML keeps the first attribute.
        if tag in self.CDATA_CONTENT_ELEMENTS:
            self.raw_tag = tag
            self.buffer = []
            self.jsonld = tag == "script" and a.get("type", "").split(";")[0].strip().lower() == "application/ld+json"
        elif tag == "meta":
            name = a.get("name", "").strip().lower()
            content = a.get("content", "")
            if name in {"robots", "googlebot"}:
                # Google also reads robots metadata after the head has ended.
                noindex, nofollow = header_directives(content)
                self.out["noindex"] |= noindex
                self.out["nofollow"] |= nofollow
            elif name == "description" and self.in_head:
                self.record_text(name, content)
        elif tag == "base" and "href" in a and self.in_head:
            if self.base is None:
                self.base = a["href"].strip()
            else:
                self.warn("multiple_base")
        elif tag == "link":
            self.metadata_link(a)
        elif tag == "a" and "nofollow" not in re.split(r"[,\s]+", a.get("rel", "").lower()):
            href = a.get("href", "").strip()
            if href and not href.startswith("#"):
                self.refs.append(("links", href, None))
        elif tag == "h1":
            self.out["h1_count"] += 1
        elif tag == "img" and "alt" not in a:
            self.out["images_missing_alt"] += 1

    def metadata_link(self, a):
        rel = a.get("rel", "").lower().split()
        href = a.get("href", "").strip()
        if "canonical" in rel:
            if not self.in_head:
                self.warn("canonical_outside_head")
            elif a.keys() & {"hreflang", "lang", "media", "type"}:
                self.warn("canonical_qualified")
            else:
                self.refs.append(("canonicals", href, None))
        if "alternate" in rel and "hreflang" in a:
            lang = a["hreflang"].strip().lower()
            if not self.in_head:
                self.warn("hreflang_outside_head")
            elif not lang:
                self.warn("invalid_hreflang")
            else:
                if not re.match(r"^https?://", href, re.I):
                    self.warn("relative_hreflang")
                self.refs.append(("alternates", href, lang))

    def handle_data(self, data):
        if self.template_depth:
            return
        if self.raw_tag == "title" or self.jsonld:
            self.buffer.append(data)
        elif not self.raw_tag and data.strip():
            self.in_head = False

    def record_text(self, key, value):
        if key in self.seen:
            self.warn("multiple_" + key)
        else:
            self.seen.add(key)
            self.out[key] = " ".join(value.split())

    def handle_endtag(self, tag):
        if self.template_depth:
            if tag == "template":
                self.template_depth -= 1
            return
        if tag in {"head", "body"}:
            self.in_head = False
        if tag != self.raw_tag:
            return
        if tag == "title" and self.in_head:
            self.record_text("title", unescape("".join(self.buffer)))
        if self.jsonld:
            self.read_types("".join(self.buffer))
        self.raw_tag = None
        self.jsonld = False
        self.buffer = []

    def read_types(self, raw):
        if _too_deep(raw):
            self.warn("schema_depth_limit")
            return
        try:
            for kind in _types(raw):
                match = re.fullmatch(r"(?:https?://schema\.org/)?([A-Za-z][\w.-]{0,127})", kind)
                if not match:
                    self.warn("unrecognized_schema_type")
                elif match[1] not in self.types:
                    if len(self.types) >= 512:
                        self.warn("schema_type_limit")
                        return
                    self.types.add(match[1])
                    self.out["schema_types"].append(match[1])
        except (ValueError, RecursionError):
            self.out["invalid_jsonld"] += 1

    def resolve(self, url, source_size):
        base = _http(url, self.base) if self.base is not None else url
        if not base:
            self.warn("invalid_base")
            base = url
        # Bound expansion of many short references against a very long base URL.
        remaining = min(4 * 1024 * 1024, 8192 + 8 * source_size)
        for field, href, lang in self.refs:
            target = _http(base, href) if href else None
            if not target:
                if field != "links":
                    self.warn("invalid_canonical" if field == "canonicals" else "invalid_hreflang")
                continue
            remaining -= len(target)
            if remaining < 0:
                self.warn("reference_limit")
                break
            self.out[field].append([lang, target] if lang else target)


def parse_html(html: str, url: str) -> dict:
    """Inspect a single bounded source or rendered HTML snapshot with an absolute page URL."""
    parser = _Signals()
    try:
        parser.feed(html.removeprefix("\ufeff"))
        parser.close()
    except (AssertionError, ValueError):
        parser.warn("malformed_html")
    if parser.raw_tag or parser.template_depth:
        parser.warn("unclosed_markup")
        if parser.jsonld:
            parser.out["invalid_jsonld"] += 1
    parser.resolve(url, len(html))
    return parser.out
