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

# Synthetic articles dated to "yesterday" in Asia/Taipei. Used for offline
# pipeline demos until the real ctee crawler / company Skill is wired in.
TPE = timezone(timedelta(hours=8))


def _yesterday_at(hour: int, minute: int = 0) -> datetime:
    """Yesterday in Asia/Taipei wall-clock terms (i.e. UTC date - 1 day)."""
    today_utc = datetime.now(timezone.utc).date()
    y = today_utc - timedelta(days=1)
    return datetime(y.year, y.month, y.day, hour, minute, tzinfo=TPE)


SAMPLE_ARTICLES = [
    {
        "title": "台積電法說會釋出樂觀展望 AI 訂單能見度延伸至 2027",
        "body": (
            "台積電（2330）昨日召開法人說明會，董事長魏哲家指出，AI 相關營收將在 2026 年持續高速成長，"
            "客戶包括輝達（NVDA）、博通（AVGO）與超微（AMD）下單能見度已延伸至 2027 年。"
            "公司同步上修全年資本支出至 420 億美元，反映高效能運算需求強勁。\n\n"
            "在台幣升值壓力下，公司強調毛利率仍可維持在 53% 以上，預期 N2 製程將於 2026 下半年量產。"
        ),
        "category": "證券",
        "tickers": ["2330", "NVDA", "AVGO", "AMD"],
        "tags": ["AI", "半導體", "資本支出"],
        "published_at": _yesterday_at(15, 32),
        "author": "張家豪",
    },
    {
        "title": "央行理監事會議維持利率 連續第七季不動",
        "body": (
            "中央銀行昨日召開理監事會議，決議重貼現率維持 2.0% 不變，已連續第七季按兵不動。"
            "央行總裁表示，國內通膨已回落至目標區間，但仍須觀察美國聯準會降息路徑與全球地緣政治風險。\n\n"
            "市場分析師認為，本次決議符合預期，債券殖利率小幅下滑，新台幣兌美元小幅走貶。"
        ),
        "category": "財經要聞",
        "tickers": [],
        "tags": ["央行", "利率", "貨幣政策"],
        "published_at": _yesterday_at(17, 5),
        "author": "李雅婷",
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
        "published_at": _yesterday_at(11, 18),
        "author": "陳俊宏",
    },
    {
        "title": "Fed 5 月會議紀要：多數官員傾向再觀察 通膨黏性疑慮升溫",
        "body": (
            "美國聯準會（Fed）公布 5 月 FOMC 會議紀要，多數官員認為通膨回落速度低於預期，"
            "傾向維持利率不變直到看到更明確的減壓訊號。會議紀要顯示，部分官員開始討論若服務業通膨持續，"
            "可能需要更長時間維持限制性政策。\n\n"
            "美股四大指數小幅收跌，10 年期美債殖利率回升至 4.42%，美元指數走強，台幣承壓。"
        ),
        "category": "國際",
        "tickers": ["^GSPC", "^IXIC", "DXY"],
        "tags": ["Fed", "FOMC", "利率", "通膨"],
        "published_at": _yesterday_at(22, 40),
        "author": "外電綜合",
    },
    {
        "title": "聯發科攜手 NVIDIA 推出 AI PC 平台 鎖定 Copilot+ 認證",
        "body": (
            "聯發科（2454）昨日與輝達（NVDA）共同發表面向 AI PC 的次世代運算平台，預計於 2026 年第四季送樣，"
            "目標切入微軟 Copilot+ PC 認證門檻。法人估計，AI PC 將為聯發科 2027 年帶來雙位數的營收增量。\n\n"
            "聯發科股價收盤上漲 3.2%，外資同步調升目標價至 1,420 元。"
        ),
        "category": "證券",
        "tickers": ["2454", "NVDA", "MSFT"],
        "tags": ["AI PC", "聯發科", "NVIDIA", "Copilot+"],
        "published_at": _yesterday_at(14, 6),
        "author": "黃志偉",
    },
    {
        "title": "金管會擬鬆綁 ETF 連結境外指數規範 引導壽險資金回台",
        "body": (
            "金管會主委昨日於立法院財委會表示，將檢討 ETF 連結境外指數的規範，預計第三季提出修法草案，"
            "目的在於擴大本土資產管理規模，並引導壽險資金回流台灣資本市場。\n\n"
            "證券公會表示樂見其成，預期將直接受惠國內主動式 ETF 業者，包括元大、富邦、國泰投信等。"
        ),
        "category": "金融",
        "tickers": ["2885", "2881", "2882"],
        "tags": ["ETF", "金管會", "壽險", "資產管理"],
        "published_at": _yesterday_at(10, 22),
        "author": "周文君",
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
        for i, sample in enumerate(SAMPLE_ARTICLES):
            if since is not None and sample["published_at"] < since:
                continue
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
            published_at_hint=sample["published_at"],
            category_hint=sample["category"],
        )

    def parse(self, raw: RawArticle) -> NormalizedNews:
        idx = int(str(raw.url).rsplit("/", 1)[-1]) - 1
        sample = SAMPLE_ARTICLES[idx]
        canonical = str(raw.url)
        market = Market.US if sample["category"] == "國際" else Market.TW
        return NormalizedNews(
            id=hashlib.sha256(canonical.encode()).hexdigest()[:24],
            source=raw.source,
            url=raw.url,
            canonical_url=canonical,
            published_at=sample["published_at"],
            fetched_at=raw.fetched_at,
            title=sample["title"],
            summary=sample["body"].split("\n\n", 1)[0],
            body=sample["body"],
            body_text_length=len(sample["body"]),
            author=sample["author"],
            category=sample["category"],
            tags=sample["tags"],
            tickers=sample["tickers"],
            language=Language.ZH_TW,
            market=market,
        )
