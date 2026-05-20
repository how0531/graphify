"""Parser tests for money.udn.com.

Synthetic HTML modelled on UDN's typical JSON-LD + OpenGraph payload.
When a real article HTML is added to fixtures/udn_sample.html the
last test will assert against real values.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from finnews.parsers.udn_parser import _extract_tickers, parse_udn_article
from finnews.schema import Language, Market, RawArticle

FIXTURES = Path(__file__).parent / "fixtures"

SYNTHETIC_HTML = """
<!doctype html>
<html lang="zh-TW">
<head>
  <meta property="og:title" content="台積電 ADR 大漲 法人喊買">
  <meta property="og:url" content="https://money.udn.com/money/story/5612/9515765">
  <meta property="og:description" content="台積電（2330）ADR 隔夜大漲 3.5%">
  <meta property="article:published_time" content="2026-05-19T15:32:00+08:00">
  <meta property="article:section" content="證券">
  <link rel="canonical" href="https://money.udn.com/money/story/5612/9515765">
  <script type="application/ld+json">
  {
    "@type": "NewsArticle",
    "headline": "台積電 ADR 大漲 法人喊買",
    "datePublished": "2026-05-19T15:32:00+08:00",
    "author": {"@type": "Person", "name": "記者王小明／台北報導"},
    "articleSection": "證券",
    "articleBody": "台積電（2330）ADR 在美股交易時段大漲 3.5%，輝達（NVDA）同步走高。法人指出 AI 需求強勁。",
    "keywords": "台積電,ADR,AI",
    "mainEntityOfPage": {"@id": "https://money.udn.com/money/story/5612/9515765"}
  }
  </script>
</head>
<body>
  <section class="article-body">
    <h1>台積電 ADR 大漲 法人喊買</h1>
    <div class="article-content__editor">
      <p>台積電（2330）ADR 在美股交易時段大漲 3.5%，輝達（NVDA）同步走高。</p>
    </div>
  </section>
</body>
</html>
"""


def _raw(html: str) -> RawArticle:
    return RawArticle(
        source="udn_money",
        url="https://money.udn.com/money/story/5612/9515765",
        fetched_at=datetime.now(timezone.utc),
        http_status=200,
        html=html,
    )


def test_parses_jsonld_fields():
    n = parse_udn_article(_raw(SYNTHETIC_HTML))
    assert n.title == "台積電 ADR 大漲 法人喊買"
    assert n.category == "證券"
    assert "台積電" in (n.tags or [])
    assert n.author and "王小明" in n.author
    assert n.language == Language.ZH_TW
    assert n.market == Market.TW
    assert str(n.canonical_url) == "https://money.udn.com/money/story/5612/9515765"


def test_ticker_extraction_finds_tw_and_us():
    n = parse_udn_article(_raw(SYNTHETIC_HTML))
    assert "2330" in n.tickers
    assert "NVDA" in n.tickers


def test_ticker_heuristic_rejects_years():
    assert "2026" not in _extract_tickers("2026 年第一季營收創新高")
    assert "1995" not in _extract_tickers("1995 年成立")


@pytest.mark.skipif(
    not (FIXTURES / "udn_sample.html").exists(),
    reason="real UDN HTML sample not provided yet",
)
def test_real_udn_sample():
    html = (FIXTURES / "udn_sample.html").read_text(encoding="utf-8")
    n = parse_udn_article(_raw(html))
    # Filled in once we have the real article — assert on stable fields.
    assert n.title
    assert n.body
    assert n.published_at
    assert n.canonical_url
