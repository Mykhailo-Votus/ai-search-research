# AI Search & Discovery — Open Verification Code & Lab Tools

Reproducible Python verification scripts, summary outputs, and open-source crawler measurement tools behind the independent AI search research published by **Mykhailo Votus**.

- **Published Research:** https://aisearchlab.dev/
- **Author:** [Mykhailo Votus](https://www.linkedin.com/in/votus/) (Search & AI Discovery Lead @ SoftServe — strictly independent personal research; zero client or employer data).
- **Technical SEO & Analytics Notes:** [votus.com.ua](https://votus.com.ua/)

---

## Reproducible Studies

### 01 · If AI links to your site, does it recommend you? (`2026-12-12`)
- **Article:** https://aisearchlab.dev/research/links-vs-recommendations/
- **Source Dataset:** eSizemore Consulting, *AI Visibility Ladder Study* (`esizemore/ai-visibility-ladder-study`, ODC-By 1.0, DOI: `10.5281/zenodo.25029614`).
- **Headline verified metrics (8,977 judged answers, 6 AI platforms, 25 industries):**
  - **39.6%** of clean brand links (`3,454 / 8,725`) appeared without a recommendation (**13.6%** on `best_options` product-selection prompts vs. **81.8%** on `informational`; **28.8%** ghost citations; **15.1%** excluding ghost citations; **0.21%** negative sentiment).
  - **80.4%** of recommendations (`21,688 / 26,959`) had zero links to the brand's site (**81.4%** on `best_options`; **73.8%** in B2B software, `6,808 / 9,228`).
  - **81.4%** of Perplexity brand links were not recommendations (`43.2%` on `best_options`) vs. **9.9%** on ChatGPT (`3.2%` on `best_options`).
- **Reproduce locally:**
  ```bash
  python studies/01-links-vs-recommendations/fetch_data.py
  python studies/01-links-vs-recommendations/verify.py
  ```

### 02 · Same first query, 83% different next steps: how AI agent search diverges across 12 APIs (`2026-12-27`)
- **Article:** https://aisearchlab.dev/research/query-fan-out-divergence/
- **Source Dataset:** Cloro *Web Search API Benchmark* (`cloro-dev/web-search-api-benchmark`, `runs/agent-2026-11/results`, MIT license — 2,024 tasks, 24,288 runs, 141,671 logged search calls, 112,198 published query strings).
- **Headline verified metrics (sequential multi-hop Claude agent search across all 66 search API pairs):**
  - Across **all 66 provider pairs**, Step-2 query wording differed after an identical Step-1 query in **75.0% to 87.4%** of matched tasks (**median 82.8%**, median `Jaccard < 0.5`: **44.9%**).
  - Featured pair (**Perplexity Search API vs. Google via SerpApi**, `n = 495` matched tasks): **82.4%** (`408 / 495`) had different Step-2 wording (**74.4%** on FRAMES, **90.4%** on DeepSearchQA); **47.9%** (`237 / 495`) had `Jaccard < 0.5`; **8.5%** (`42 / 495`) had zero words in common.
- **Reproduce locally:**
  ```bash
  python studies/02-query-fan-out/fetch_and_verify.py
  ```

---

## Open-Source Tool: $0 AI Crawler Logger & `Accept: text/markdown` Worker

Located in `workers/crawler-lab/`:
- Serves clean Markdown twins (`index.md`) when an AI agent sends `Accept: text/markdown` (`Vary: Accept`).
- Logs verified search/AI crawler visits (`OAI-SearchBot`, `GPTBot`, `ChatGPT-User`, `PerplexityBot`, `ClaudeBot`, `Googlebot`, etc.) and `/llms.txt` hits to Cloudflare D1 (SQLite) with **zero visitor IPs or PII**.

---

## License
- All original verification scripts and worker code in this repository are released under the **MIT License**.
- Third-party datasets fetched by the scripts retain their own licenses (ODC-By 1.0 for eSizemore; MIT for Cloro).
