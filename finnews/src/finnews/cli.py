"""Command-line interface.

Examples:
    finnews crawl mock                       # offline pipeline check
    finnews crawl ctee --since 2026-05-01    # real source (needs network)
    finnews crawl ctee --limit 5             # smoke test
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from finnews.config import Settings
from finnews.crawlers.base import BaseCrawler
from finnews.crawlers.ctee import CteeCrawler
from finnews.crawlers.mock import MockCrawler
from finnews.crawlers.udn import UdnMoneyCrawler
from finnews.pipeline import default_output_path, run

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

CRAWLERS: dict[str, type[BaseCrawler]] = {
    "mock": MockCrawler,
    "ctee": CteeCrawler,
    "udn": UdnMoneyCrawler,
}


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )


@app.command()
def crawl(
    source: str = typer.Argument(..., help=f"Source slug: {list(CRAWLERS)}"),
    since: Optional[str] = typer.Option(
        None, "--since", help="ISO date, only fetch articles modified after this"
    ),
    limit: Optional[int] = typer.Option(None, "--limit", help="Max articles"),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Override output JSONL path"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Crawl a single source and write NormalizedNews to JSONL."""
    _setup_logging(verbose)

    if source not in CRAWLERS:
        raise typer.BadParameter(f"Unknown source {source!r}. Try: {list(CRAWLERS)}")

    settings = Settings.from_env()
    since_dt: Optional[datetime] = None
    if since:
        since_dt = datetime.fromisoformat(since)
        if since_dt.tzinfo is None:
            since_dt = since_dt.replace(tzinfo=timezone(timedelta(hours=8)))
    out = output or default_output_path(source, settings)

    crawler = CRAWLERS[source](settings)
    written = asyncio.run(run(crawler, out, since=since_dt, limit=limit))
    console.print(f"[green]✓[/green] wrote {written} new articles to [bold]{out}[/bold]")


@app.command(name="list-sources")
def list_sources() -> None:
    """List available crawlers."""
    t = Table(title="Available crawlers")
    t.add_column("Source")
    t.add_column("Base URL")
    for slug, cls in CRAWLERS.items():
        t.add_row(slug, cls.base_url or "—")
    console.print(t)


@app.command()
def inspect(path: Path = typer.Argument(..., help="JSONL file to summarize")) -> None:
    """Summarize a JSONL output file."""
    import orjson

    if not path.exists():
        raise typer.Exit(f"Not found: {path}")

    n = 0
    sources: dict[str, int] = {}
    tickers: dict[str, int] = {}
    with path.open("rb") as f:
        for line in f:
            obj = orjson.loads(line)
            n += 1
            sources[obj.get("source", "?")] = sources.get(obj.get("source", "?"), 0) + 1
            for t in obj.get("tickers") or []:
                tickers[t] = tickers.get(t, 0) + 1

    console.print(f"Total articles: [bold]{n}[/bold]")
    if sources:
        st = Table(title="By source")
        st.add_column("source"); st.add_column("count", justify="right")
        for k, v in sorted(sources.items(), key=lambda x: -x[1]):
            st.add_row(k, str(v))
        console.print(st)
    if tickers:
        tt = Table(title="Top tickers")
        tt.add_column("ticker"); tt.add_column("count", justify="right")
        for k, v in sorted(tickers.items(), key=lambda x: -x[1])[:20]:
            tt.add_row(k, str(v))
        console.print(tt)


if __name__ == "__main__":
    app()
