"""Mock crawler. Produces deterministic fake articles for testing the full
pipeline without network access. Replace with `CteeCrawler` once the real
company Skill / HTML samples are wired in.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import AsyncIterator, Optional

from finnews.crawlers.base import BaseCrawler
from finnews.schema import Language, Market, NormalizedNews, RawArticle

SAMPLE_ARTICLES = [
    {
        "title": "台積電法說會釋出樂觀展望 AI 訂單能見度延伸至 2027",
        "body": (
            "台積電（2330）今日召開法人說明會，董事長魏哲家指出，AI 相關營收將在 2026 年持續高速成長，"
            "客戶包括輝達（NVDA）、博通（AVGO）與超微（AMD）下單能見度已延伸至 2027 年。"
            "公司同步上修全年資本支出至 420 億美元，反映高效能運算需求強勁。\n\n"
            "在台幣升值壓力下，公司強調毛利率仍可維持在 53% 以上，預期 N2 製程將於 2026 下半年量產。"
        ),
        "category": "證券",
        "tickers": ["2330", "NVDA", "AVGO", "AMD"],
        "tags": ["AI", "半導體", "資本支出"],
    },
    {
        "title": "央行理監事會議維持利率 連續第七季不動",
        "body": (
            "中央銀行今日召開理監事會議，決議重貼現率維持 2.0% 不變，已連續第七季按兵不動。"
            "央行總裁表示，國內通膨已回落至目標區間，但仍須觀察美國聯準會降息路徑與全球地緣政治風險。\n\n"
            "市場分析師認為，本次決議符合預期，債券殖利率小幅下滑，新台幣兌美元小幅走貶。"
        ),
        "category": "財經要聞",
        "tickers": [],
        "tags": ["央行", "利率", "貨幣政策"],
    },
    {
        "title": "鴻海 Q1 營收創歷史同期新高 AI 伺服器佔比突破三成",
        "body": (
            "鴻海（2317）公布第一季合併營收 1.62 兆元，年增 24%，創歷年同期新高。"
            "AI 伺服器營收佔比首度突破 30%，董事長劉揚偉預期全年 AI 伺服器營收將翻倍。\n\n"
            "公司同時宣布在墨西哥與印度擴產，分散地緣政治風險。"
        ),
        "category": "證券",
        "tickers": ["2317"],
        "tags": ["AI伺服器", "鴻海", "財報"],
    },
]


class MockCrawler(BaseCrawler):
    """Synthetic source for offline testing. Yields SAMPLE_ARTICLES."""

    source = "mock"
    base_url = "https://mock.example.com"

    async def __aenter__(self) -> "MockCrawler":
        # Skip network setup; mock does not fetch.
        return self

    async def __aexit__(self, *_exc) -> None:
        return None

    async def discover_urls(
        self, since: Optional[datetime] = None
    ) -> AsyncIterator[str]:
        for i, _ in enumerate(SAMPLE_ARTICLES):
            yield f"{self.base_url}/news/{i + 1}"

    async def fetch_article(self, url: str) -> RawArticle:
        idx = int(url.rsplit("/", 1)[-1]) - 1
        sample = SAMPLE_ARTICLES[idx]
        return RawArticle(
            source=self.source,
            url=url,
            fetched_at=datetime.now(timezone.utc),
            http_status=200,
            html=f"<html><body>{sample['title']}</body></html>",
            title_hint=sample["title"],
            published_at_hint=datetime.now(timezone.utc) - timedelta(hours=idx),
            category_hint=sample["category"],
        )

    def parse(self, raw: RawArticle) -> NormalizedNews:
        idx = int(str(raw.url).rsplit("/", 1)[-1]) - 1
        sample = SAMPLE_ARTICLES[idx]
        canonical = str(raw.url)
        return NormalizedNews(
            id=hashlib.sha256(canonical.encode()).hexdigest()[:24],
            source=raw.source,
            url=raw.url,
            canonical_url=canonical,
            published_at=raw.published_at_hint or raw.fetched_at,
            fetched_at=raw.fetched_at,
            title=sample["title"],
            summary=sample["body"][:120],
            body=sample["body"],
            body_text_length=len(sample["body"]),
            category=sample["category"],
            tags=sample["tags"],
            tickers=sample["tickers"],
            language=Language.ZH_TW,
            market=Market.TW,
        )
