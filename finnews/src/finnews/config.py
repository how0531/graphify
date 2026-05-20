"""Runtime configuration. Override via env vars or CLI flags."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    user_agent: str = (
        "finnews/0.1 (+https://example.com/bot; brokerage research; "
        "contact: ops@example.com)"
    )
    request_timeout_seconds: float = 20.0
    rate_limit_seconds: float = 2.0
    max_retries: int = 3
    respect_robots_txt: bool = True

    data_dir: Path = Path("data")
    cache_dir: Path = Path("data/cache")
    output_dir: Path = Path("data/news")

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            user_agent=os.getenv("FINNEWS_USER_AGENT", cls.user_agent),
            request_timeout_seconds=float(os.getenv("FINNEWS_TIMEOUT", "20")),
            rate_limit_seconds=float(os.getenv("FINNEWS_RATE_LIMIT", "2.0")),
            max_retries=int(os.getenv("FINNEWS_MAX_RETRIES", "3")),
            respect_robots_txt=os.getenv("FINNEWS_RESPECT_ROBOTS", "1") == "1",
            data_dir=Path(os.getenv("FINNEWS_DATA_DIR", "data")),
            cache_dir=Path(os.getenv("FINNEWS_CACHE_DIR", "data/cache")),
            output_dir=Path(os.getenv("FINNEWS_OUTPUT_DIR", "data/news")),
        )
