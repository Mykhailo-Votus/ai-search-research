-- Cloudflare D1 schema for primary AI Crawler & Markdown Experiment ($0 free tier)
-- Privacy-safe: logs NO visitor IPs or PII, only verified bot / agent HTTP request signals.

CREATE TABLE IF NOT EXISTS bot_hits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,                 -- ISO-8601 UTC timestamp
  bot_family TEXT NOT NULL,         -- e.g. OAI-SearchBot, GPTBot, PerplexityBot, ClaudeBot, Googlebot, Agent-Markdown
  path TEXT NOT NULL,               -- e.g. /, /llms.txt, /research/links-vs-recommendations/
  accept_header TEXT,               -- raw Accept header (truncated to 160 chars)
  wants_markdown INTEGER NOT NULL,  -- 1 if Accept includes text/markdown
  served_format TEXT NOT NULL,      -- 'html', 'markdown', 'text', 'other'
  status_code INTEGER NOT NULL,
  country TEXT,                     -- Cloudflare edge country code (non-PII)
  user_agent TEXT                   -- truncated to 240 chars
);

CREATE INDEX IF NOT EXISTS idx_bot_hits_ts ON bot_hits(ts);
CREATE INDEX IF NOT EXISTS idx_bot_hits_bot ON bot_hits(bot_family);
CREATE INDEX IF NOT EXISTS idx_bot_hits_path ON bot_hits(path);
