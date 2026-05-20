from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from finnews.schema import Language, Market, NormalizedNews


def test_normalized_news_minimal_valid():
    now = datetime.now(timezone.utc)
    n = NormalizedNews(
        id="abc",
        source="ctee",
        url="https://www.ctee.com.tw/news/1",
        canonical_url="https://www.ctee.com.tw/news/1",
        published_at=now,
        fetched_at=now,
        title="台積電 Q1 法說會",
        body="內文",
    )
    assert n.market == Market.UNKNOWN
    assert n.language == Language.ZH_TW
    assert n.body_text_length == 2


def test_invalid_url_rejected():
    with pytest.raises(ValidationError):
        NormalizedNews(
            id="x",
            source="ctee",
            url="not-a-url",
            canonical_url="not-a-url",
            published_at=datetime.now(timezone.utc),
            fetched_at=datetime.now(timezone.utc),
            title="t",
            body="b",
        )
