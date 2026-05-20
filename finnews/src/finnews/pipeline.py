"""End-to-end pipeline: crawl → store."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from finnews.config import Settings
from finnews.crawlers.base import BaseCrawler
from finnews.storage.jsonl import JsonlStore

log = logging.getLogger(__name__)


async def run(
    crawler: BaseCrawler,
    output_path: Path,
    since: Optional[datetime] = None,
    limit: Optional[int] = None,
) -> int:
    """Run a crawler end-to-end. Returns number of new items written."""
    store = JsonlStore(output_path)
    async with crawler:
        items = await crawler.crawl(since=since, limit=limit)
    return store.write_many(items)


def default_output_path(source: str, settings: Optional[Settings] = None) -> Path:
    s = settings or Settings.from_env()
    return s.output_dir / f"{source}.jsonl"
