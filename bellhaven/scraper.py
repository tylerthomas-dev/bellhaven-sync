"""Scrape every community from the operator website.

Design choices (both learned from the real site):
  * Crawl, don't just paginate. The directory lists 34 communities, but the homepage
    says "35" and links one more (a newly acquired community) that is NOT in the
    directory. So we walk every same-site page and collect every /communities/<slug>
    link we see, wherever it appears.
  * Parse detail pages by their visible labels ("Address", "Care Offerings", ...)
    rather than by CSS classes, so harmless markup changes don't break the scraper.
    JSON-LD / schema.org microdata is used first if the site ever adds it.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urljoin, urlparse, urlunparse

from . import http
from .normalize import KNOWN_OFFERINGS

DETAIL_PATH = re.compile(r"^/communities/([a-z0-9][a-z0-9\-]*)/?$", re.I)
SKIP_PREFIXES = ("/api", "/crm", "/welcome", "/start", "/static", "/assets", "/admin")
SKIP_EXTENSIONS = (".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf", ".zip", ".webp")
CITY_STATE_ZIP = re.compile(r"^\s*(?P<city>[A-Za-z][A-Za-z .'\-]*?),?\s+(?P<state>[A-Z]{2})\s+(?P<zip>\d{5})(?:-\d{4})?\s*$")
FULL_ADDRESS = re.compile(
    r"^\s*(?P<street>.+?),\s*(?P<city>[A-Za-z][A-Za-z .'\-]*?),\s*(?P<state>[A-Z]{2})\s+(?P<zip>\d{5})(?:-\d{4})?\s*$")
COUNT_CLAIM = re.compile(r"\b(\d{1,4})\s+communities\b", re.I)

LABELS = {
    "address": "address", "street address": "address", "location": "address",
    "care offerings": "care", "care offering": "care", "care types": "care",
    "levels of care": "care", "services": "care", "care": "care",
    "administrator": "administrator", "executive director": "administrator",
    "phone": "phone", "phone number": "phone", "telephone": "phone",
}
STOP_PREFIXES = ("←", "back to", "©", "corporate office", "copyright")


@dataclass
class Location:
    slug: str
    url: str
    name: str = ""
    street: str = ""
    city: str = ""
    state: str = ""
    zip: str = ""
    phone: str = ""
    care_offerings: list[str] = field(default_factory=list)
    administrator: str = ""
    linked_from: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Location":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class ScrapeResult:
    locations: list[Location]
    pages_crawled: int
    count_claims: list[dict]
    outside_directory: list[str]
    warnings: list[str]

    def coverage(self) -> dict:
        return {
            "found": len(self.locations),
            "pages_crawled": self.pages_crawled,
            "count_claims": self.count_claims,
            "linked_only_outside_directory": self.outside_directory,
            "warnings": self.warnings,
        }


class _Page(HTMLParser):
    """Collects visible text chunks, links, <h1>, <title>, JSON-LD and microdata."""

    VOID = {"br", "img", "meta", "link", "input", "hr", "source", "area", "base", "col", "wbr"}
    HIDDEN = {"script", "style", "noscript", "template", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.h1: list[str] = []
        self.title = ""
        self.jsonld: list[str] = []
        self.itemprops: dict[str, str] = {}
        self._stack: list[str] = []
        self._href: str | None = None
        self._link_text: list[str] = []
        self._jsonld_buf: list[str] | None = None
        self._itemprop: list[str | None] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a":
            self._href, self._link_text = a.get("href"), []
        if tag == "script" and "ld+json" in (a.get("type") or ""):
            self._jsonld_buf = []
        prop = a.get("itemprop")
        if prop and a.get("content"):
            self.itemprops.setdefault(prop, a["content"])
        if tag in self.VOID:
            return
        self._stack.append(tag)
        self._itemprop.append(prop)

    def handle_startendtag(self, tag, attrs):
        a = dict(attrs)
        if a.get("itemprop") and a.get("content"):
            self.itemprops.setdefault(a["itemprop"], a["content"])

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._link_text).strip()))
            self._href = None
        if tag == "script" and self._jsonld_buf is not None:
            self.jsonld.append("".join(self._jsonld_buf))
            self._jsonld_buf = None
        if tag in self._stack:
            while self._stack:
                popped = self._stack.pop()
                self._itemprop.pop()
                if popped == tag:
                    break

    def handle_data(self, data):
        if self._jsonld_buf is not None:
            self._jsonld_buf.append(data)
            return
        if "title" in self._stack:
            self.title += data
            return
        if any(t in self.HIDDEN for t in self._stack):
            return
        current_prop = next((p for p in reversed(self._itemprop) if p), None)
        for line in data.splitlines():
            text = " ".join(line.split())
            if not text:
                continue
            self.chunks.append(text)
            if "h1" in self._stack:
                self.h1.append(text)
            if self._href is not None:
                self._link_text.append(text)
            if current_prop:
                self.itemprops[current_prop] = (self.itemprops.get(current_prop, "") + " " + text).strip()


def parse_html(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    page.close()
    return page


# ---------------------------------------------------------------- detail parsing
def _label_of(chunk: str) -> tuple[str | None, str]:
    """('address', '') for 'Address'; ('phone', '(614) 555') for 'Phone: (614) 555'."""
    low = chunk.strip().rstrip(":").strip().lower()
    if low in LABELS:
        return LABELS[low], ""
    if ":" in chunk:
        head, tail = chunk.split(":", 1)
        if head.strip().lower() in LABELS:
            return LABELS[head.strip().lower()], tail.strip()
    return None, ""


def _blocks(chunks: list[str]) -> dict[str, list[str]]:
    blocks: dict[str, list[str]] = {}
    current: str | None = None
    for chunk in chunks:
        if chunk.lower().startswith(STOP_PREFIXES):
            current = None
            continue
        label, inline = _label_of(chunk)
        if label:
            current = label
            blocks.setdefault(label, [])
            if inline:
                blocks[label].append(inline)
            continue
        if current:
            blocks[current].append(chunk)
    return blocks


def split_offerings(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        for part in re.split(r"\s*[;,|·•/]\s*", value):
            part = part.strip()
            if not part:
                continue
            # Handle run-together chips like "Assisted LivingMemory Support".
            found = [m.group(0) for m in re.finditer("|".join(re.escape(k) for k in KNOWN_OFFERINGS), part)]
            if len(found) > 1 and "".join(found).replace(" ", "") == part.replace(" ", ""):
                out.extend(found)
            else:
                out.append(part)
    seen, unique = set(), []
    for o in out:
        if o.lower() not in seen:
            seen.add(o.lower())
            unique.append(o)
    return unique


def _apply_address(loc: Location, lines: list[str]) -> None:
    lines = [l for l in lines if l.strip()]
    for i in range(len(lines) - 1, -1, -1):
        m = CITY_STATE_ZIP.match(lines[i])
        if m:
            loc.city, loc.state, loc.zip = m["city"].strip().rstrip(","), m["state"], m["zip"]
            loc.street = ", ".join(l.strip().rstrip(",") for l in lines[:i]).strip()
            return
    joined = ", ".join(lines)
    m = FULL_ADDRESS.match(joined)
    if m:
        loc.street, loc.city, loc.state, loc.zip = m["street"].strip(), m["city"].strip(), m["state"], m["zip"]


def _from_jsonld(page: _Page, loc: Location) -> None:
    for raw in page.jsonld:
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for node in data if isinstance(data, list) else [data]:
            if not isinstance(node, dict):
                continue
            addr = node.get("address")
            if isinstance(addr, dict):
                loc.street = loc.street or str(addr.get("streetAddress", "")).strip()
                loc.city = loc.city or str(addr.get("addressLocality", "")).strip()
                loc.state = loc.state or str(addr.get("addressRegion", "")).strip()
                loc.zip = loc.zip or str(addr.get("postalCode", "")).strip()
            loc.name = loc.name or str(node.get("name", "")).strip()
            loc.phone = loc.phone or str(node.get("telephone", "")).strip()


def parse_community(html: str, url: str) -> Location:
    page = parse_html(html)
    path = urlparse(url).path
    m = DETAIL_PATH.match(path)
    loc = Location(slug=(m.group(1).lower() if m else path.strip("/")), url=url)

    _from_jsonld(page, loc)
    ip = page.itemprops
    loc.street = loc.street or ip.get("streetAddress", "")
    loc.city = loc.city or ip.get("addressLocality", "")
    loc.state = loc.state or ip.get("addressRegion", "")
    loc.zip = loc.zip or ip.get("postalCode", "")

    blocks = _blocks(page.chunks)
    if not (loc.street and loc.city) and blocks.get("address"):
        _apply_address(loc, blocks["address"])
    if blocks.get("care"):
        loc.care_offerings = split_offerings(blocks["care"])
    if blocks.get("administrator"):
        loc.administrator = blocks["administrator"][0]
    if blocks.get("phone") and not loc.phone:
        loc.phone = blocks["phone"][0]
    if not loc.name:
        loc.name = page.h1[0] if page.h1 else re.split(r"\s+[—|\-]\s+", page.title.strip())[0]

    for fld in ("name", "street", "city", "state", "zip"):
        if not getattr(loc, fld):
            loc.warnings.append(f"missing {fld}")
    if not loc.care_offerings:
        loc.warnings.append("missing care offerings")
    return loc


# ---------------------------------------------------------------- crawling
def _normalize_url(url: str) -> str:
    p = urlparse(url)
    path = p.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((p.scheme, p.netloc.lower(), path, "", p.query, ""))


def _crawlable(url: str, host: str) -> bool:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or p.netloc.lower() != host:
        return False
    if p.path.startswith(SKIP_PREFIXES) or p.path.lower().endswith(SKIP_EXTENSIONS):
        return False
    return True


def scrape(site_url: str, fetch: Callable[[str], str] | None = None, max_pages: int = 300) -> ScrapeResult:
    fetch = fetch or (lambda u: http.get_text(u))
    root = _normalize_url(site_url.rstrip("/") + "/")
    host = urlparse(root).netloc.lower()
    directory_root = _normalize_url(urljoin(root, "/communities"))

    queue = [root, directory_root]
    seen_pages: set[str] = set(queue)
    pages: dict[str, _Page] = {}
    raw_html: dict[str, str] = {}
    detail_links: dict[str, set[str]] = {}
    claims: list[dict] = []
    warnings: list[str] = []

    try:  # sitemap is optional; use it if present
        sm = fetch(urljoin(root, "/sitemap.xml"))
        for loc_url in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm):
            u = _normalize_url(loc_url)
            if _crawlable(u, host) and u not in seen_pages:
                seen_pages.add(u)
                queue.append(u)
    except Exception:
        pass

    while queue and len(pages) < max_pages:
        url = queue.pop(0)
        try:
            html = fetch(url)
        except Exception as exc:
            warnings.append(f"could not fetch {url}: {exc}")
            continue
        page = parse_html(html)
        pages[url] = page
        raw_html[url] = html
        for m in COUNT_CLAIM.finditer(" ".join(page.chunks)):
            claim = {"page": url.split("?")[0], "count": int(m.group(1)), "text": m.group(0)}
            if claim not in claims:
                claims.append(claim)
        for href, _text in page.links:
            if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            target = _normalize_url(urljoin(url, href))
            if not _crawlable(target, host):
                continue
            path = urlparse(target).path
            if DETAIL_PATH.match(path):
                target = _normalize_url(target.split("?")[0])
                detail_links.setdefault(target, set()).add(url)
            if target not in seen_pages:
                seen_pages.add(target)
                queue.append(target)

    locations: list[Location] = []
    outside_directory: list[str] = []
    for detail_url in sorted(detail_links, key=lambda u: urlparse(u).path):
        html = raw_html.get(detail_url)
        if html is None:  # only happens if the crawl hit max_pages
            try:
                html = fetch(detail_url)
            except Exception as exc:
                warnings.append(f"could not fetch {detail_url}: {exc}")
                continue
        loc = parse_community(html, detail_url)
        loc.linked_from = sorted(detail_links[detail_url])
        if not any(urlparse(src).path.startswith("/communities") and not DETAIL_PATH.match(urlparse(src).path)
                   for src in loc.linked_from):
            outside_directory.append(loc.slug)
        for w in loc.warnings:
            warnings.append(f"{loc.slug}: {w}")
        locations.append(loc)

    # Keep the site's own directory order where possible (stable, readable reports).
    order = {}
    for url, page in pages.items():
        if urlparse(url).path == "/communities":
            for href, _ in page.links:
                t = _normalize_url(urljoin(url, href)).split("?")[0]
                order.setdefault(t, len(order))
    locations.sort(key=lambda l: (order.get(l.url, 10_000), l.slug))
    return ScrapeResult(locations, len(pages), claims, outside_directory, warnings)
