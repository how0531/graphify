"""經濟日報 UDN Money article parser.

UDN sites historically embed full JSON-LD NewsArticle payloads. The parser
relies on that as the primary source of truth and falls back to OpenGraph
meta tags, then to DOM scraping. Selectors below are reasonable defaults
based on UDN's typical layout; refine after inspecting a real sample.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from dateutil import parser as dateparser
from selectolax.parser import HTMLParser

from finnews.schema import Language, Market, NormalizedNews, RawArticle

log = logging.getLogger(__name__)

TPE = timezone(timedelta(hours=8))

# Crude TW stock ticker pattern: 4 digits, optionally followed by letter (e.g. 2330, 6488B)
TICKER_RE = re.compile(r"(?<![0-9])(\d{4}[A-Z]?)(?![0-9])")
# US ticker pattern in parentheses, e.g. (NVDA)
US_TICKER_RE = re.compile(r"[（(]([A-Z]{1,5})[)）]")


def _text(node) -> str:
    return (node.text(strip=True) if node else "") or ""


def _stable_id(canonical_url: str) -> str:
    return hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:24]


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = dateparser.parse(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TPE)
        return dt
    except (ValueError, TypeError):
        return None


def _extract_jsonld(tree: HTMLParser) -> dict[str, Any]:
    for node in tree.css('script[type="application/ld+json"]'):
        try:
            payload = json.loads(node.text() or "{}")
        except json.JSONDecodeError:
            continue
        candidates = payload if isinstance(payload, list) else [payload]
        for obj in candidates:
            if not isinstance(obj, dict):
                continue
            t = obj.get("@type", "")
            if isinstance(t, list):
                t = next(iter(t), "")
            if t in {"NewsArticle", "Article", "ReportageNewsArticle"}:
                return obj
    return {}


def _meta(tree: HTMLParser, attr: str, value: str) -> Optional[str]:
    node = tree.css_first(f'meta[{attr}="{value}"]')
    return node.attributes.get("content") if node is not None else None


def _extract_tickers(text: str) -> list[str]:
    """Cheap heuristic. Will be replaced by company-master-list resolver."""
    if not text:
        return []
    tw = TICKER_RE.findall(text)
    us = US_TICKER_RE.findall(text)
    # Filter obvious noise: years (19xx/20xx) misread as tickers
    tw = [t for t in tw if not (t.startswith(("19", "20")) and t.isdigit())]
    # Dedupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for t in tw + us:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def parse_udn_article(raw: RawArticle) -> NormalizedNews:
    """Parse a money.udn.com article HTML into NormalizedNews."""
    tree = HTMLParser(raw.html)
    ld = _extract_jsonld(tree)

    canonical = (
        _meta(tree, "property", "og:url")
        or (
            tree.css_first('link[rel="canonical"]').attributes.get("href")
            if tree.css_first('link[rel="canonical"]')
            else None
        )
        or (ld.get("mainEntityOfPage") or {}).get("@id")
        or ld.get("url")
        or str(raw.url)
    )

    title = (
        ld.get("headline")
        or _meta(tree, "property", "og:title")
        or _text(tree.css_first("h1"))
        or raw.title_hint
        or ""
    ).strip()

    published_at = (
        _parse_dt(ld.get("datePublished"))
        or _parse_dt(_meta(tree, "property", "article:published_time"))
        or _parse_dt(_meta(tree, "itemprop", "datePublished"))
        or raw.published_at_hint
        or datetime.now(timezone.utc)
    )

    author_obj = ld.get("author")
    if isinstance(author_obj, list):
        author_obj = next(iter(author_obj), {})
    if isinstance(author_obj, dict):
        author = author_obj.get("name")
    elif isinstance(author_obj, str):
        author = author_obj
    else:
        author = None
    # UDN bylines often appear in DOM as ".article-content__author" etc.
    if not author:
        for sel in (".article-content__author", ".story_bady_info_author", ".author"):
            node = tree.css_first(sel)
            if node and _text(node):
                author = _text(node)
                break

    summary = (
        ld.get("description")
        or _meta(tree, "property", "og:description")
        or _meta(tree, "name", "description")
    )

    category = (
        ld.get("articleSection")
        or _meta(tree, "property", "article:section")
        or raw.category_hint
    )

    body = ld.get("articleBody") or ""
    if not body:
        container = (
            tree.css_first("section.article-body")
            or tree.css_first("div.article-content__editor")
            or tree.css_first("article")
            or tree.css_first("section#article_body")
            or tree.css_first("main")
        )
        if container is not None:
            paragraphs = [
                p.text(strip=True) for p in container.css("p") if p.text(strip=True)
            ]
            body = "\n\n".join(paragraphs)

    tags: list[str] = []
    if isinstance(ld.get("keywords"), str):
        tags = [t.strip() for t in ld["keywords"].split(",") if t.strip()]
    elif isinstance(ld.get("keywords"), list):
        tags = [str(t).strip() for t in ld["keywords"] if str(t).strip()]
    if not tags:
        kw = _meta(tree, "name", "keywords")
        if kw:
            tags = [t.strip() for t in kw.split(",") if t.strip()]

    tickers = _extract_tickers(f"{title}\n{body}")

    return NormalizedNews(
        id=_stable_id(canonical),
        source=raw.source,
        url=raw.url,
        canonical_url=canonical,
        published_at=published_at,
        fetched_at=raw.fetched_at,
        title=title,
        summary=summary,
        body=body,
        body_text_length=len(body),
        author=author,
        category=category,
        tags=tags,
        tickers=tickers,
        language=Language.ZH_TW,
        market=Market.TW,
    )
