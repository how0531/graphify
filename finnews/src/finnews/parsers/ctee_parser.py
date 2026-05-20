"""工商時報 article parser.

Selectors here are best-guess defaults. Adjust after inspecting real HTML
samples in tests/fixtures/. Strategy:

1. Try JSON-LD (`<script type="application/ld+json">`) — most reliable on
   modern news sites and survives layout changes.
2. Fall back to OpenGraph / Twitter meta tags.
3. Fall back to CSS selectors on visible markup.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from dateutil import parser as dateparser
from selectolax.parser import HTMLParser

from finnews.schema import Language, Market, NormalizedNews, RawArticle

log = logging.getLogger(__name__)


# ----------------------------------------------------------- helpers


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
            # ctee operates in Asia/Taipei (UTC+8). Assume local time.
            from datetime import timedelta

            dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError) as e:
        log.debug("Could not parse datetime %r: %s", value, e)
        return None


def _extract_jsonld(tree: HTMLParser) -> dict[str, Any]:
    """Find the first NewsArticle/Article JSON-LD block."""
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
    if node is None:
        return None
    return node.attributes.get("content")


# ----------------------------------------------------------- public API


def parse_ctee_article(raw: RawArticle) -> NormalizedNews:
    """Parse a ctee.com.tw article HTML into NormalizedNews."""
    tree = HTMLParser(raw.html)
    ld = _extract_jsonld(tree)

    # ---- canonical url
    canonical = (
        _meta(tree, "property", "og:url")
        or ld.get("mainEntityOfPage", {}).get("@id")
        or ld.get("url")
        or str(raw.url)
    )

    # ---- title
    title = (
        ld.get("headline")
        or _meta(tree, "property", "og:title")
        or _text(tree.css_first("h1"))
        or raw.title_hint
        or ""
    ).strip()

    # ---- published_at
    published_at = (
        _parse_dt(ld.get("datePublished"))
        or _parse_dt(_meta(tree, "property", "article:published_time"))
        or _parse_dt(_meta(tree, "itemprop", "datePublished"))
        or raw.published_at_hint
        or datetime.now(timezone.utc)
    )

    # ---- author
    author_obj = ld.get("author")
    if isinstance(author_obj, list):
        author_obj = next(iter(author_obj), {})
    author = (
        (author_obj or {}).get("name")
        if isinstance(author_obj, dict)
        else (author_obj if isinstance(author_obj, str) else None)
    )

    # ---- summary
    summary = (
        ld.get("description")
        or _meta(tree, "property", "og:description")
        or _meta(tree, "name", "description")
    )

    # ---- category
    category = (
        ld.get("articleSection")
        or _meta(tree, "property", "article:section")
        or raw.category_hint
    )

    # ---- body
    body = ld.get("articleBody") or ""
    if not body:
        # Best-guess article container. Adjust after inspecting real HTML.
        container = (
            tree.css_first("article")
            or tree.css_first("div.article-body")
            or tree.css_first("div.entry-content")
            or tree.css_first("main")
        )
        if container is not None:
            paragraphs = [
                p.text(strip=True) for p in container.css("p") if p.text(strip=True)
            ]
            body = "\n\n".join(paragraphs)

    # ---- tags
    tags: list[str] = []
    if isinstance(ld.get("keywords"), str):
        tags = [t.strip() for t in ld["keywords"].split(",") if t.strip()]
    elif isinstance(ld.get("keywords"), list):
        tags = [str(t).strip() for t in ld["keywords"] if str(t).strip()]
    if not tags:
        kw = _meta(tree, "name", "keywords")
        if kw:
            tags = [t.strip() for t in kw.split(",") if t.strip()]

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
        language=Language.ZH_TW,
        market=Market.TW,
    )
