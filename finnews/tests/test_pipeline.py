"""End-to-end pipeline test using the mock crawler. No network required."""

from __future__ import annotations

from pathlib import Path

import orjson
import pytest

from finnews.crawlers.mock import MockCrawler
from finnews.pipeline import run


@pytest.mark.asyncio
async def test_mock_pipeline_writes_all_articles(tmp_path: Path) -> None:
    out = tmp_path / "mock.jsonl"
    written = await run(MockCrawler(), out)
    assert written == 6
    assert out.exists()

    items = [orjson.loads(line) for line in out.read_bytes().splitlines() if line]
    assert len(items) == 6
    titles = {i["title"] for i in items}
    assert any("台積電" in t for t in titles)
    assert all(i["language"] == "zh-TW" for i in items)
    markets = {i["market"] for i in items}
    assert "TW" in markets


@pytest.mark.asyncio
async def test_mock_pipeline_dedupes_on_rerun(tmp_path: Path) -> None:
    out = tmp_path / "mock.jsonl"
    first = await run(MockCrawler(), out)
    second = await run(MockCrawler(), out)
    assert first == 6
    assert second == 0  # all duplicates skipped


@pytest.mark.asyncio
async def test_mock_respects_limit(tmp_path: Path) -> None:
    out = tmp_path / "mock.jsonl"
    written = await run(MockCrawler(), out, limit=1)
    assert written == 1
