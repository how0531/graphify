"""工商時報 (ctee.com.tw) crawler.

URL discovery is best done via sitemap. The HTML parser is delegated to
`finnews.parsers.ctee_parser` — fill in selectors after inspecting real
article HTML (see tests/fixtures/ctee_sample.html).
"""

from __future__ import annotations

from datetime import datetime
from typing import AsyncIterator, Optional

from finnews.crawlers.base import BaseCrawler
from finnews.discovery.sitemap import iter_sitemap_urls
from finnews.parsers.ctee_parser import parse_ctee_article
from finnews.schema import NormalizedNews, RawArticle


class CteeCrawler(BaseCrawler):
    source = "ctee"
    base_url = "https://www.ctee.com.tw"

    # ctee publishes a sitemap index; adjust if a more specific path is found.
    sitemap_index_url = "https://www.ctee.com.tw/sitemap.xml"

    async def discover_urls(
        self, since: Optional[datetime] = None
    ) -> AsyncIterator[str]:
        assert self._client is not None
        async for url, lastmod in iter_sitemap_urls(
            self._client, self.sitemap_index_url
        ):
            if since is not None and lastmod is not None and lastmod < since:
                continue
            # Only article URLs — filter out category/tag pages
            if "/news/" in url or "/article/" in url:
                yield url

    def parse(self, raw: RawArticle) -> NormalizedNews:
        return parse_ctee_article(raw)
