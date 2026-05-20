"""Sitemap.xml parser. Handles sitemap-index → child sitemaps → URL entries."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import AsyncIterator, Optional
from xml.etree import ElementTree as ET

import httpx
from dateutil import parser as dateparser

log = logging.getLogger(__name__)

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def _parse_lastmod(text: Optional[str]) -> Optional[datetime]:
    if not text:
        return None
    try:
        return dateparser.parse(text)
    except (ValueError, TypeError):
        return None


async def iter_sitemap_urls(
    client: httpx.AsyncClient, sitemap_url: str
) -> AsyncIterator[tuple[str, Optional[datetime]]]:
    """Yield (url, lastmod) tuples. Recurses into sitemap indexes."""
    try:
        r = await client.get(sitemap_url)
        r.raise_for_status()
    except httpx.HTTPError as e:
        log.warning("Could not fetch sitemap %s: %s", sitemap_url, e)
        return

    try:
        root = ET.fromstring(r.content)
    except ET.ParseError as e:
        log.warning("Malformed sitemap %s: %s", sitemap_url, e)
        return

    # Sitemap index → recurse
    for sm in root.findall("sm:sitemap", NS):
        loc = sm.findtext("sm:loc", default="", namespaces=NS).strip()
        if loc:
            async for item in iter_sitemap_urls(client, loc):
                yield item

    # URL set → yield entries
    for url_el in root.findall("sm:url", NS):
        loc = url_el.findtext("sm:loc", default="", namespaces=NS).strip()
        if not loc:
            continue
        lastmod = _parse_lastmod(
            url_el.findtext("sm:lastmod", default="", namespaces=NS)
        )
        yield loc, lastmod
