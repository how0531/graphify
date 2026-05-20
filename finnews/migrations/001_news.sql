-- Phase 1 storage schema. Run against PostgreSQL 14+.
-- TimescaleDB extension is optional; enables fast time-range queries.

CREATE EXTENSION IF NOT EXISTS pg_trgm;
-- CREATE EXTENSION IF NOT EXISTS timescaledb;
-- CREATE EXTENSION IF NOT EXISTS vector;  -- for pgvector RAG

CREATE TABLE IF NOT EXISTS news_items (
    id              TEXT PRIMARY KEY,
    source          TEXT NOT NULL,
    url             TEXT NOT NULL,
    canonical_url   TEXT NOT NULL,
    published_at    TIMESTAMPTZ NOT NULL,
    fetched_at      TIMESTAMPTZ NOT NULL,
    title           TEXT NOT NULL,
    summary         TEXT,
    body            TEXT NOT NULL,
    body_text_length INT NOT NULL DEFAULT 0,
    author          TEXT,
    category        TEXT,
    tags            TEXT[] NOT NULL DEFAULT '{}',
    language        TEXT NOT NULL DEFAULT 'zh-TW',
    market          TEXT NOT NULL DEFAULT 'UNKNOWN',
    simhash         TEXT,
    UNIQUE (canonical_url)
);

CREATE INDEX IF NOT EXISTS idx_news_published_at ON news_items (published_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_source       ON news_items (source);
CREATE INDEX IF NOT EXISTS idx_news_category     ON news_items (category);
CREATE INDEX IF NOT EXISTS idx_news_title_trgm   ON news_items USING gin (title gin_trgm_ops);

-- Many-to-many: news ↔ resolved company tickers
CREATE TABLE IF NOT EXISTS news_tickers (
    news_id  TEXT NOT NULL REFERENCES news_items(id) ON DELETE CASCADE,
    ticker   TEXT NOT NULL,
    market   TEXT NOT NULL,
    salience REAL,
    PRIMARY KEY (news_id, ticker, market)
);
CREATE INDEX IF NOT EXISTS idx_news_tickers_ticker ON news_tickers (ticker, market);

-- Company master list. Bootstrap from open data (TWSE listed, S&P 500, etc.)
CREATE TABLE IF NOT EXISTS companies (
    ticker     TEXT NOT NULL,
    market     TEXT NOT NULL,
    name_zh    TEXT,
    name_en    TEXT,
    industry   TEXT,
    aliases    TEXT[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (ticker, market)
);
CREATE INDEX IF NOT EXISTS idx_companies_name_zh ON companies USING gin (name_zh gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_companies_aliases ON companies USING gin (aliases);

-- Crawl audit log — every HTTP request, for compliance/debugging.
CREATE TABLE IF NOT EXISTS crawl_log (
    id           BIGSERIAL PRIMARY KEY,
    source       TEXT NOT NULL,
    url          TEXT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status_code  INT,
    bytes        INT,
    latency_ms   INT,
    error        TEXT
);
CREATE INDEX IF NOT EXISTS idx_crawl_log_source_time ON crawl_log (source, requested_at DESC);
