---
name: stock-news-skill
description: "Aggregate, normalize, and store financial news for brokerage digital-finance use cases. Use when the user wants to fetch / refresh / inspect stock-market news, build a news database, or feed news into graphify. Sources: ctee.com.tw, money.udn.com (extensible). Output: NormalizedNews JSONL with tickers, categories, timestamps, author, language, market."
trigger: /stock-news-skill
---

# /stock-news-skill

Aggregate financial news from multiple sources into a single auditable
`NormalizedNews` JSONL store. Powered by the `finnews` package in this
repo. Designed for a brokerage digital-finance team — completeness,
correctness, timeliness, and citation discipline are first-class.

## Usage

```
/stock-news-skill                          # fetch all configured sources since yesterday, write JSONL
/stock-news-skill --source udn             # one source only
/stock-news-skill --source ctee --since 2026-05-01
/stock-news-skill --source udn --limit 20  # smoke test
/stock-news-skill inspect                  # summary of data/news/*.jsonl
/stock-news-skill list                     # list available sources
/stock-news-skill --mock                   # offline demo run using synthetic samples
/stock-news-skill --to-graphify            # after crawl, run /graphify on data/news/ to build a news knowledge graph
```

## What this skill is for

Brokerage clients need timely, complete, and **provably-cited** market
news. This skill is the ingestion layer: it pulls from configured
sources, normalises into one schema, deduplicates, and writes JSONL
that downstream stages (NER, knowledge graph, RAG) consume.

It is **not** an advice engine. It records facts and provenance.
Every downstream answer must carry the source URL.

## What You Must Do When Invoked

If the user invoked `/stock-news-skill --help` or `-h` (no other args),
print the `## Usage` section verbatim and stop. Otherwise:

### Step 0 — Locate the working directory

The `finnews` package lives at `finnews/` relative to the repo root.
Default output goes to `finnews/data/news/<source>.jsonl`. Always
operate from the repo root unless the user specifies otherwise.

### Step 1 — Ensure finnews is installed

Check if the `finnews` command is available:

```bash
which finnews || (cd finnews && pip install -e . --quiet)
```

If install is needed, do it without prompting.

### Step 2 — Parse the user's intent

Map the user's request to one of these modes:

| User says… | Mode |
|---|---|
| "fetch yesterday's news" / 抓昨天新聞 / no args | **crawl-all-since-yesterday** |
| "/stock-news-skill --source X" | **crawl-one** |
| "inspect" / 看看資料 / 統計 | **inspect** |
| "list sources" / 來源 | **list** |
| "--mock" | **mock** (offline) |
| "--to-graphify" / 建知識圖 | **crawl-then-graphify** |

Default mode when ambiguous: **crawl-all-since-yesterday**.

### Step 3 — Execute

#### crawl-all-since-yesterday

```bash
YDAY=$(date -u -d 'yesterday' +%Y-%m-%d 2>/dev/null || date -u -v-1d +%Y-%m-%d)
for SRC in udn ctee; do
  finnews crawl "$SRC" --since "$YDAY" --limit 50 || true
done
finnews inspect finnews/data/news/udn.jsonl  2>/dev/null
finnews inspect finnews/data/news/ctee.jsonl 2>/dev/null
```

Show the per-source counts and the top tickers to the user. Note: if a
source's network host is not allowlisted in the current environment,
the command will fail — call this out plainly and tell the user to
either relax the egress policy or paste an HTML sample.

#### crawl-one

Run `finnews crawl <source> --since <date> --limit <N>` then `inspect`
the resulting JSONL. Honour `--since`, `--limit`, `--output` flags.

#### inspect

```bash
for f in finnews/data/news/*.jsonl; do
  [ -f "$f" ] || continue
  echo "=== $f ==="
  finnews inspect "$f"
done
```

#### list

```bash
finnews list-sources
```

Then explain how to enable / add a new source (subclass `BaseCrawler`,
add a parser, register in CLI).

#### mock

```bash
finnews crawl mock --since 2026-05-19
finnews inspect finnews/data/news/mock.jsonl
```

Use this when network access is restricted, or when validating
storage / dedup / schema without burning real bandwidth.

#### crawl-then-graphify

```bash
# 1. crawl as above
# 2. point graphify at the corpus
/graphify finnews/data/news --mode deep
```

This builds a news knowledge graph: companies, events, persons,
industries — with edges from co-occurrence in articles.

### Step 4 — Report results

End your turn with:

- Number of new articles per source
- Time range covered (earliest / latest `published_at`)
- Top tickers (use `finnews inspect`'s table)
- Any sources that failed and why
- Path to the JSONL files

**Never** invent article content. **Never** drop the source URL.
**Never** crawl behind paywalls or login walls.

## Compliance discipline

- `robots.txt` enforced by `BaseCrawler` (default ON via env var
  `FINNEWS_RESPECT_ROBOTS=1`).
- Rate limit: 1 request / 2 s per host. Override with
  `FINNEWS_RATE_LIMIT=<seconds>`.
- User-Agent must include a contact email before production use —
  see `finnews/src/finnews/config.py`.
- Every HTTP request can be logged to the `crawl_log` PostgreSQL
  table (see `finnews/migrations/001_news.sql`).
- When summarising or quoting an article downstream, **always**
  include the canonical URL.

## Adding a new source

1. Subclass `BaseCrawler` in `finnews/src/finnews/crawlers/<source>.py`
2. Implement `discover_urls` (sitemap / RSS / category index)
3. Write a parser at `finnews/src/finnews/parsers/<source>_parser.py`
   following the JSON-LD → OpenGraph → DOM fallback order
4. Drop a real HTML sample into
   `finnews/tests/fixtures/<source>_sample.html`
5. Register in `finnews.cli.CRAWLERS`
6. Add tests at `finnews/tests/test_<source>_parser.py`

## Schema reference

`NormalizedNews` (see `finnews/src/finnews/schema.py`):

| Field | Notes |
|---|---|
| `id` | SHA-256 of canonical URL, first 24 hex chars |
| `source` | Source slug (`udn`, `ctee`, `mock`) |
| `url` / `canonical_url` | Both stored — canonical drives dedup |
| `published_at` / `fetched_at` | Both UTC-aware datetime |
| `title` / `summary` / `body` | Plain text, no HTML |
| `author`, `category`, `tags[]` | Optional |
| `language`, `market` | Enums (`zh-TW`, `TW`/`US`/`GLOBAL`) |
| `tickers[]` | Heuristically extracted; resolved against
            company master list in Phase 2 |
| `simhash` | Filled by enrichment for cross-source dedup |

## Limits / known gaps

- No company master list yet — ticker extraction is regex-based,
  may have false positives outside Taiwan / US.
- No sentiment / topic / importance scoring yet (Phase 2).
- No real-time push — pull-based crawl only.
- Sources currently scaffolded: `udn`, `ctee`, `mock`. Real-site
  parsers may need selector tweaks after first live HTML fetch.
