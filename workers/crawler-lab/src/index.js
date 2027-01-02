/**
 * Cloudflare Worker: AI Crawler Observatory + Accept: text/markdown Negotiation ($0 Free Tier)
 *
 * What it does:
 * 1. Intercepts requests to your Cloudflare Pages site (or static assets).
 * 2. Detects known AI/search crawlers AND any client sending `Accept: text/markdown`.
 * 3. If a client requests `Accept: text/markdown` on a page that has a sibling `index.md`,
 *    serves the clean Markdown twin with `Content-Type: text/markdown; charset=utf-8` and `Vary: Accept`.
 * 4. Asynchronously logs bot/agent hits to Cloudflare D1 (zero latency impact via ctx.waitUntil, zero PII).
 */

const BOT_PATTERNS = [
  ["OAI-SearchBot", /OAI-SearchBot/i],
  ["ChatGPT-User", /ChatGPT-User/i],
  ["GPTBot", /GPTBot/i],
  ["Perplexity-User", /Perplexity-User/i],
  ["PerplexityBot", /PerplexityBot/i],
  ["Claude-SearchBot", /Claude-SearchBot/i],
  ["Claude-User", /Claude-User/i],
  ["ClaudeBot", /ClaudeBot|anthropic-ai/i],
  ["Google-Extended", /Google-Extended/i],
  ["GoogleOther", /GoogleOther/i],
  ["Googlebot", /Googlebot/i],
  ["Bingbot", /bingbot/i],
  ["Applebot-Extended", /Applebot-Extended/i],
  ["Applebot", /Applebot/i],
  ["Meta-ExternalAgent", /Meta-ExternalAgent/i],
  ["DuckAssistBot", /DuckAssistBot/i],
  ["Amazonbot", /Amazonbot/i],
  ["CCBot", /CCBot/i],
];

function detectBot(ua, wantsMarkdown) {
  for (const [name, regex] of BOT_PATTERNS) {
    if (regex.test(ua)) return name;
  }
  if (wantsMarkdown) return "Agent-Markdown-Client";
  return null;
}

function toMarkdownUrl(url) {
  const mdUrl = new URL(url.toString());
  if (mdUrl.pathname.endsWith("/")) {
    mdUrl.pathname += "index.md";
  } else if (mdUrl.pathname.endsWith(".html")) {
    mdUrl.pathname = mdUrl.pathname.replace(/\.html$/, ".md");
  } else if (!mdUrl.pathname.includes(".")) {
    mdUrl.pathname += "/index.md";
  } else {
    return null;
  }
  return mdUrl;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Canonical 301 redirect: www.aisearchlab.dev and *.workers.dev -> https://aisearchlab.dev
    if (url.hostname === "www.aisearchlab.dev" || url.hostname.endsWith(".workers.dev")) {
      const target = `https://aisearchlab.dev${url.pathname}${url.search}`;
      return Response.redirect(target, 301);
    }

    const ua = request.headers.get("user-agent") || "";
    const accept = request.headers.get("accept") || "";
    const wantsMarkdown = /text\/markdown/i.test(accept);
    const botFamily = detectBot(ua, wantsMarkdown);

    let response;
    let servedFormat = "html";

    // Optional content negotiation: serve .md twin when client explicitly asks for text/markdown
    if (wantsMarkdown && request.method === "GET") {
      const mdUrl = toMarkdownUrl(url);
      if (mdUrl) {
        const mdResp = await env.ASSETS.fetch(new Request(mdUrl.toString(), { method: "GET" }));
        if (mdResp.ok) {
          const headers = new Headers(mdResp.headers);
          headers.set("Content-Type", "text/markdown; charset=utf-8");
          headers.set("Vary", "Accept");
          headers.set("X-Served-By", "votus-markdown-negotiation");
          response = new Response(mdResp.body, { status: 200, headers });
          servedFormat = "markdown";
        }
      }
    }

    // Default: serve normal static asset
    if (!response) {
      response = await env.ASSETS.fetch(request);
      const ct = response.headers.get("content-type") || "";
      if (ct.includes("text/markdown") || url.pathname.endsWith(".md")) {
        servedFormat = "markdown";
      } else if (ct.includes("text/plain") || url.pathname.endsWith(".txt")) {
        servedFormat = "text";
      } else if (!ct.includes("text/html")) {
        servedFormat = "other";
      }
    }

    // Log ONLY bots, Markdown agents, or direct hits to /llms.txt & .md files (keeps D1 tiny & clean)
    const isSpecialFile = url.pathname.endsWith("/llms.txt") || url.pathname.endsWith(".md") || url.pathname === "/robots.txt";
    if (env.DB && (botFamily || isSpecialFile) && servedFormat !== "other") {
      const row = {
        ts: new Date().toISOString(),
        bot_family: botFamily || "Non-Bot-Special-File",
        path: url.pathname.slice(0, 200),
        accept_header: accept.slice(0, 160),
        wants_markdown: wantsMarkdown ? 1 : 0,
        served_format: servedFormat,
        status_code: response.status,
        country: (request.cf && request.cf.country) || "",
        user_agent: ua.slice(0, 240),
      };

      ctx.waitUntil(
        env.DB.prepare(
          `INSERT INTO bot_hits (ts, bot_family, path, accept_header, wants_markdown, served_format, status_code, country, user_agent)
           VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)`
        )
          .bind(
            row.ts,
            row.bot_family,
            row.path,
            row.accept_header,
            row.wants_markdown,
            row.served_format,
            row.status_code,
            row.country,
            row.user_agent
          )
          .run()
          .catch(() => {})
      );
    }

    return response;
  },
};
