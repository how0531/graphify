# finnews

Financial news ingestion pipeline for a brokerage digital-finance team.
Built to be **complete, correct, timely, and auditable** — fit for client-facing
information services where compliance matters.

## Status

- [x] Project scaffolding (schema, base crawler, storage, CLI, tests)
- [x] Mock crawler — full pipeline runnable without network
- [x] `ctee.com.tw` crawler skeleton (sitemap discovery + JSON-LD parser)
- [ ] Real HTML sample wired into parser tests (waiting on sample)
- [ ] Company master list (台股 1700+ / S&P 500) + ticker resolver
- [ ] PostgreSQL storage adapter
- [ ] Enrichment: sentiment, summary, topic, importance
- [ ] Cross-source event deduplication
- [ ] Compliance layer: citation enforcement, sensitive-content guards
- [ ] Real-time alerts for client portfolios

## Quickstart

```bash
cd finnews
pip install -e .[dev]

# Offline smoke test — uses mock data, no network
finnews crawl mock
finnews inspect data/news/mock.jsonl

# Real source — requires outbound network access to ctee.com.tw
finnews crawl ctee --since 2026-05-01 --limit 10
```

## Architecture

```
finnews/
├── src/finnews/
│   ├── schema.py             RawArticle, NormalizedNews (pydantic)
│   ├── config.py             Runtime settings (env-overridable)
│   ├── crawlers/
│   │   ├── base.py           Polite HTTP: UA, robots.txt, rate limit, retries
│   │   ├── ctee.py           工商時報
│   │   └── mock.py           Offline test source
│   ├── discovery/sitemap.py  sitemap.xml → article URL stream
│   ├── parsers/ctee_parser.py JSON-LD first, OG meta fallback, DOM last
│   ├── storage/jsonl.py      Append-only with URL-dedup
│   ├── pipeline.py           crawl → store
│   └── cli.py                `finnews crawl|inspect|list-sources`
├── migrations/001_news.sql   PostgreSQL schema (Phase 1)
└── tests/                    pytest, asyncio, parser fixtures
```

## How crawlers are designed

Every crawler subclasses `BaseCrawler` and implements two methods:

```python
async def discover_urls(self, since): ...   # yield URLs to fetch
def parse(self, raw: RawArticle): ...        # HTML → NormalizedNews
```

`BaseCrawler` handles the boring-but-critical concerns: UA header, robots.txt,
2-second rate limit, exponential-backoff retries on 5xx/429, request timeouts.

## Parser philosophy

Modern news sites publish structured metadata in `<script type="application/ld+json">`
following [schema.org/NewsArticle](https://schema.org/NewsArticle). The parser
tries JSON-LD first, then OpenGraph meta tags, then CSS selectors — in that
order of robustness. This keeps the parser working across layout redesigns.

## Adding a new source

1. Subclass `BaseCrawler` in `crawlers/<source>.py`
2. Implement `discover_urls` (sitemap, RSS, or category index)
3. Add a parser in `parsers/<source>_parser.py`
4. Drop a real HTML sample into `tests/fixtures/<source>_sample.html`
5. Register in `cli.CRAWLERS`

## Compliance notes

- `robots.txt` is fetched and enforced by default (`FINNEWS_RESPECT_ROBOTS=1`)
- Rate limit defaults to 1 request / 2 seconds per host
- A descriptive User-Agent with contact email is mandatory before production use
- `crawl_log` table records every request for audit
- Downstream consumers MUST display the original `url` next to any AI-generated
  summary — never present article content without attribution
- Do not bypass paywalls or scrape login-gated content

## Roadmap

See the parent project's overall plan. Phase 1 = JSONL + mock + real-ctee parser.
Phase 2 = PostgreSQL + company resolver + enrichment. Phase 3 = Neo4j graph +
RAG API for client services.
