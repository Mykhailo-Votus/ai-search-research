-- Useful queries for Primary Experiment #1:
-- "Do AI bots actually read Markdown, Accept: text/markdown, and llms.txt?"

-- 1. Total hits by bot family
SELECT bot_family, COUNT(*) AS hits, SUM(wants_markdown) AS asked_for_md
FROM bot_hits
GROUP BY bot_family
ORDER BY hits DESC;

-- 2. Who actually fetched /llms.txt or .md files?
SELECT bot_family, path, served_format, COUNT(*) AS hits
FROM bot_hits
WHERE path LIKE '%llms.txt%' OR path LIKE '%.md' OR wants_markdown = 1
GROUP BY bot_family, path, served_format
ORDER BY hits DESC;

-- 3. Daily crawl trend per AI search vs training bot
SELECT substr(ts, 1, 10) AS day, bot_family, COUNT(*) AS hits
FROM bot_hits
GROUP BY day, bot_family
ORDER BY day DESC, hits DESC;
