"""經濟日報 UDN Money (money.udn.com) crawler.

URL pattern: https://money.udn.com/money/story/{section_id}/{article_id}
e.g. https://money.udn.com/money/story/5612/9515765

The parser lives in `finnews.parsers.udn_parser`. Selectors will be
finalised once a real HTML sample is added to tests/fixtures/.
"""

from __future__ import annotations

from datetime import datetime
from typing import AsyncIterator, Optional

from finnews.crawlers.base import BaseCrawler
from finnews.discovery.sitemap import iter_sitemap_urls
from finnews.parsers.udn_parser import parse_udn_article
from finnews.schema import NormalizedNews, RawArticle


class UdnMoneyCrawler(BaseCrawler):
    source = "udn_money"
    base_url = "https://money.udn.com"

    # UDN publishes per-channel sitemap files. money.udn.com has its own.
    # Verified once a real HTML sample / robots.txt is fetched.
    sitemap_url = "https://money.udn.com/sitemap.xml"

    async def discover_urls(
        self, since: Optional[datetime] = None
    ) -> AsyncIterator[str]:
        assert self._client is not None
        async for url, lastmod in iter_sitemap_urls(self._client, self.sitemap_url):
            if since is not None and lastmod is not None and lastmod < since:
                continue
            if "/money/story/" in url:
                yield url

    def parse(self, raw: RawArticle) -> NormalizedNews:
        return parse_udn_article(raw)
