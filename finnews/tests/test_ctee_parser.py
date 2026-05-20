"""Parser tests against a synthetic HTML shaped like a modern news site.

When a real ctee.com.tw HTML sample is added to fixtures/ctee_sample.html,
add tests that assert against the real expected values.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from finnews.parsers.ctee_parser import parse_ctee_article
from finnews.schema import Language, Market, RawArticle

FIXTURES = Path(__file__).parent / "fixtures"

SYNTHETIC_HTML = """
<!doctype html>
<html lang="zh-TW">
<head>
  <meta property="og:title" content="台積電法說會 AI 訂單能見度至 2027">
  <meta property="og:url" content="https://www.ctee.com.tw/news/123456">
  <meta property="og:description" content="魏哲家：AI 客戶下單延伸至 2027">
  <meta property="article:published_time" content="2026-04-18T10:30:00+08:00">
  <meta property="article:section" content="證券">
  <meta name="keywords" content="台積電,AI,半導體">
  <script type="application/ld+json">
  {
    "@type": "NewsArticle",
    "headline": "台積電法說會 AI 訂單能見度至 2027",
    "datePublished": "2026-04-18T10:30:00+08:00",
    "author": {"@type": "Person", "name": "王小明"},
    "articleSection": "證券",
    "articleBody": "台積電（2330）今日召開法人說明會...",
    "keywords": "台積電,AI,半導體",
    "mainEntityOfPage": {"@id": "https://www.ctee.com.tw/news/123456"}
  }
  </script>
</head>
<body>
  <article>
    <h1>台積電法說會 AI 訂單能見度至 2027</h1>
    <div class="article-body">
      <p>台積電（2330）今日召開法人說明會...</p>
    </div>
  </article>
</body>
</html>
"""


def _raw(html: str) -> RawArticle:
    return RawArticle(
        source="ctee",
        url="https://www.ctee.com.tw/news/123456",
        fetched_at=datetime.now(timezone.utc),
        http_status=200,
        html=html,
    )


def test_parses_title_from_jsonld():
    n = parse_ctee_article(_raw(SYNTHETIC_HTML))
    assert "台積電" in n.title
    assert n.author == "王小明"
    assert n.category == "證券"
    assert "AI" in n.tags
    assert n.language == Language.ZH_TW
    assert n.market == Market.TW
    assert n.published_at.tzinfo is not None


def test_falls_back_to_meta_tags_when_no_jsonld():
    html = SYNTHETIC_HTML.replace("application/ld+json", "application/x-disabled")
    n = parse_ctee_article(_raw(html))
    assert n.title == "台積電法說會 AI 訂單能見度至 2027"
    assert n.summary and "魏哲家" in n.summary
    assert n.category == "證券"


@pytest.mark.skipif(
    not (FIXTURES / "ctee_sample.html").exists(),
    reason="real ctee HTML sample not provided yet",
)
def test_real_ctee_sample():
    """Will be filled in when a real HTML sample is added to fixtures/."""
    html = (FIXTURES / "ctee_sample.html").read_text(encoding="utf-8")
    n = parse_ctee_article(_raw(html))
    # Replace the assertions below with real expected values once sample exists.
    assert n.title
    assert n.body
    assert n.published_at
