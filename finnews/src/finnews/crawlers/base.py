"""Base crawler: polite HTTP fetching with rate limiting, retries, robots.txt."""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import AsyncIterator, Iterable, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from finnews.config import Settings
from finnews.schema import RawArticle

log = logging.getLogger(__name__)


class CrawlerError(Exception):
    pass


class BlockedByRobotsError(CrawlerError):
    pass


class BaseCrawler(ABC):
    """Abstract base. Subclasses implement `source`, `discover_urls`, `parse`."""

    source: str = "base"
    base_url: str = ""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or Settings.from_env()
        self._robots: Optional[RobotFileParser] = None
        self._last_request_at: float = 0.0
        self._client: Optional[httpx.AsyncClient] = None

    # ------------------------------------------------------------------ lifecycle
    async def __aenter__(self) -> "BaseCrawler":
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": self.settings.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            },
            timeout=self.settings.request_timeout_seconds,
            follow_redirects=True,
        )
        if self.settings.respect_robots_txt and self.base_url:
            await self._load_robots()
        return self

    async def __aexit__(self, *_exc) -> None:
        if self._client is not None:
            await self._client.aclose()

    # -------------------------------------------------------------------- robots
    async def _load_robots(self) -> None:
        assert self._client is not None
        robots_url = f"{self.base_url.rstrip('/')}/robots.txt"
        try:
            r = await self._client.get(robots_url)
            r.raise_for_status()
            rp = RobotFileParser()
            rp.parse(r.text.splitlines())
            self._robots = rp
            log.info("Loaded robots.txt from %s", robots_url)
        except Exception as e:
            log.warning("Could not load %s: %s. Proceeding without robots check.", robots_url, e)
            self._robots = None

    def _allowed(self, url: str) -> bool:
        if self._robots is None:
            return True
        return self._robots.can_fetch(self.settings.user_agent, url)

    # ------------------------------------------------------------------- fetching
    async def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        wait = self.settings.rate_limit_seconds - elapsed
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request_at = time.monotonic()

    @retry(
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    async def _fetch(self, url: str) -> httpx.Response:
        assert self._client is not None
        await self._throttle()
        r = await self._client.get(url)
        # Retry on 5xx and 429; treat 4xx (except 429) as terminal.
        if r.status_code >= 500 or r.status_code == 429:
            r.raise_for_status()
        return r

    async def fetch_article(self, url: str) -> RawArticle:
        if not self._allowed(url):
            raise BlockedByRobotsError(f"robots.txt disallows {url}")
        r = await self._fetch(url)
        return RawArticle(
            source=self.source,
            url=url,
            fetched_at=datetime.now(timezone.utc),
            http_status=r.status_code,
            html=r.text,
            headers={k: v for k, v in r.headers.items()},
        )

    # --------------------------------------------------------------- to override
    @abstractmethod
    async def discover_urls(self, since: Optional[datetime] = None) -> AsyncIterator[str]:
        """Yield article URLs newer than `since` (UTC). Implementations may use
        sitemap, RSS, category listings, or paginated indexes."""
        if False:  # pragma: no cover - make this an async generator
            yield ""

    @abstractmethod
    def parse(self, raw: RawArticle):
        """Turn a RawArticle into a NormalizedNews. Returns NormalizedNews."""
        ...

    # ------------------------------------------------------------- orchestration
    async def crawl(
        self,
        since: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> Iterable:
        """Discover → fetch → parse. Returns NormalizedNews list."""
        results = []
        count = 0
        async for url in self.discover_urls(since=since):
            if limit is not None and count >= limit:
                break
            try:
                raw = await self.fetch_article(url)
                news = self.parse(raw)
                results.append(news)
                count += 1
            except BlockedByRobotsError:
                log.warning("Skipping (robots): %s", url)
            except Exception as e:  # noqa: BLE001
                log.exception("Failed on %s: %s", url, e)
        return results

    # ----------------------------------------------------------------- utilities
    @staticmethod
    def same_host(url: str, base: str) -> bool:
        return urlparse(url).netloc == urlparse(base).netloc
