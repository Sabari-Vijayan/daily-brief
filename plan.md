# The Daily Brief: Project Plan

A personal, automated global newspaper. A scheduled pipeline builds one edition each morning (target: ready by 6:00 AM IST) and serves it as a static site. No server, no database, ₹0 within free tiers.

Last reviewed: 2026-12-04

---

## 1. Verification of the proposed architecture

**Verdict: the architecture is sound.** A scheduled batch job feeding a static site is the right shape for this problem. The points below are corrections and risks found while checking it against current documentation (checked 2026-12-04). Items marked *unverified* come from secondary sources or memory and must be re-checked before relying on them.

| # | Area | Finding | Status | Action |
|---|------|---------|--------|--------|
| 1 | Schedule maths | 6:00 AM IST = 00:30 UTC (IST is UTC+5:30). | Confirmed | None |
| 2 | GitHub Actions scheduling | `schedule` runs are best-effort. GitHub documents delays under load and possible dropped jobs; the start of each hour is the busiest. Community reports show delays of an hour or more, occasionally several hours. | Risk | Trigger early (see §6), avoid `:00`, keep `workflow_dispatch` |
| 3 | 60-day rule | Scheduled workflows in public repos are auto-disabled after 60 days without repo activity. | Confirmed | Commit each edition to the repo; add a failure alert; verify whether bot commits count as activity (*unverified*) |
| 4 | GitHub Pages privacy | The blueprint's note is correct but incomplete. On GitHub Free, Pages requires a **public** repository. Pages from a private repo needs Pro/Team/Enterprise, and a *privately visible* site needs Enterprise Cloud. | **Correction** | Assume repo and site are public (see §8) |
| 5 | Gemini free tier | A free tier exists for Flash and Flash-Lite class models, rate-limited per project (not per key). Free-tier prompts may be used to improve Google products. | Confirmed | Send public news text only |
| 6 | Gemini model names and limits | Secondary sources disagree on model names and exact limits, and one reports Google no longer prints per-model numbers in its docs. Older models are being deprecated and rerouted. Community figures (about 10 requests/min, about 1,500/day) are unconfirmed. | Risk | Model name comes from config, not code. Read real limits in AI Studio at Milestone 3 |
| 7 | Deduplication | "URL canonicalisation + similarity" only dedupes the *same URL*. Five publishers covering one event have five different URLs. Clustering needs text similarity. | **Gap** | See §5.2 |
| 8 | Importance scoring | "Not just article count" is right, but cluster size is a useful input signal. | Refinement | Score = LLM editorial judgement using a rubric, with cluster size and source count as inputs |
| 9 | AI grounding | RSS gives only a title and a short snippet. A model asked to "explain context" will invent details. `why_it_matters` is the highest-risk field. | **Gap** | Grounding rules in §5.3; label analysis as analysis |
| 10 | Starter feeds | Starter list covers World, Business, Technology, Science only. India, Environment and Society have no feeds. | Gap | Add feeds in Milestone 1b. URLs are not validated here; the collector run is the validation |
| 11 | Collector code in the blueprint | The pasted `collect.py` is a fragment: no imports, no `normalise_url`, `clean_text`, `get_published_date`, `cutoff`, `now`, `IST`, `main()` or file-writing code. It also drops a repeated URL instead of merging categories, and `feedparser.parse(url)` has no timeout. | **Gap** | Fixes in §7 (Milestone 1) |
| 12 | Pydantic | Listed in the stack but not used by the collector, which builds plain dicts. | Gap | Shared models module (§4) |
| 13 | BBC feed terms | BBC content in RSS feeds is covered by the BBC Terms of Use. Historically attribution is required and use is aimed at non-commercial display. | Check | Read the current terms, keep the site non-commercial, attribute and link every source |
| 14 | Dependencies | One `collector/requirements.txt` will not cover the processor. | Minor | One root `requirements.txt` |

---

## 2. Goals and non-goals

**Goals**
- One fresh edition per day, readable in under 15 minutes.
- Each real-world event appears once, with all its sources.
- Every story links to its original sources.
- Runs unattended; failure is visible.
- Costs ₹0.

**Non-goals (for now)**
- No accounts, no database, no backend, no server.
- No full-article scraping (RSS snippets and links only).
- No personalisation beyond what the browser can store locally.

---

## 3. Architecture

```
GitHub Actions (schedule + manual trigger)
        |
        v
 collector/   RSS fetch -> data/raw/YYYY-MM-DD.json
        |
        v
 processor/   normalise -> dedupe -> cluster -> categorise -> rank
        |
        v
 processor/   AI summarise (Gemini, batched, validated) -> data/editions/YYYY-MM-DD.json
        |
        v
 frontend/    Vite build reads edition JSON -> static site
        |
        v
 GitHub Pages
```

Design rules:
1. Each stage reads one JSON file and writes one JSON file. Any stage can be run, tested and re-run alone.
2. The AI stage is optional. If Gemini fails or the quota is hit, the edition still publishes with extractive summaries (the source snippet) and no `why_it_matters`.
3. The site is static. It never calls an API from the browser.
4. Secrets exist only in GitHub Actions secrets, never in the frontend.

---

## 4. Repository structure

Same as the blueprint, with two small changes: a root `requirements.txt` and a shared models module.

```
daily-brief/
├── collector/
│   ├── feeds.json
│   └── collect.py
├── processor/
│   ├── deduplicate.py
│   ├── categorise.py
│   └── summarise.py
├── common/
│   └── models.py          # Pydantic models shared by all stages
├── data/
│   ├── raw/               # gitignored; short retention
│   └── editions/          # committed; the archive
├── frontend/
├── tests/
│   └── fixtures/          # saved feed XML for offline tests
├── .github/workflows/daily.yml
├── requirements.txt
├── plan.md
├── agent.md
└── README.md
```

### Data contracts

**RawArticle** (collector output)
```json
{
  "id": "a1b2c3d4e5f6",
  "title": "...",
  "url": "https://...",
  "source": "BBC World",
  "categories": ["world"],
  "summary": "...",
  "published_at": "2026-12-04T03:10:00+00:00",
  "fetched_at": "2026-12-04T23:00:00+00:00"
}
```
`id` is the first 12 hex characters of the SHA-1 of the canonical URL. `categories` is a list because one article can appear in several feeds.

**Story** (processor output)
```json
{
  "id": "s-20261204-001",
  "title": "...",
  "category": "world",
  "summary": "What happened, in plain language.",
  "why_it_matters": "Analysis, clearly separate from the facts.",
  "published_at": "2026-12-04T03:10:00+00:00",
  "sources": [
    {"name": "BBC World", "url": "https://...", "title": "...", "published_at": "..."}
  ],
  "importance": 8,
  "summary_mode": "ai"
}
```
`summary_mode` is `ai` or `extractive`, so the frontend can tell which it is showing.

**Edition**
```json
{
  "edition_date": "2026-12-04",
  "generated_at": "2026-12-04T23:20:00+00:00",
  "model": "<value of GEMINI_MODEL, or null>",
  "sections": [{"key": "world", "stories": ["s-20261204-001"]}],
  "stories": [ ... ],
  "stats": {"articles_in": 0, "stories_out": 0, "feeds_failed": []}
}
```
Also write `data/editions/index.json` with `{"latest": "2026-12-04", "dates": [...]}` so the frontend never has to guess a filename.

---

## 5. Editorial and processing rules

### 5.1 Sections
World, India, Business, Technology, Science, Environment, Society. Feed category is only a hint. The categorise step assigns the final section.

### 5.2 Clustering (one event = one story)
Order of operations:
1. Canonicalise URLs (strip tracking parameters, fragments, trailing slashes, lower-case host). Merge exact duplicates and union their categories.
2. Cluster by text similarity on title plus snippet. Start with TF-IDF cosine similarity plus a title-token overlap check, with a threshold chosen by testing against saved real data. Keep the threshold in config.
3. Optional: send only *borderline* pairs to Gemini for a yes/no merge decision. Do not send every pair.
4. Wrong merges are worse than missed merges. Prefer under-merging.

Measure quality by hand on 3 to 5 saved days before adding any AI to this step.

### 5.3 AI summarisation rules
- Input is title and snippet only. Prompt must say: use only the provided text; do not add facts, names, numbers or dates that are not present; say "not stated in sources" rather than guess.
- `summary`: what happened, 2 to 3 sentences, neutral tone.
- `why_it_matters`: short, hedged analysis. It is commentary, and the UI should label it so.
- Request structured JSON (schema-constrained output where the API supports it), then validate with Pydantic. On validation failure: retry once, then fall back to extractive.
- Batch many stories per call. Keep total calls per day small (target 15 or fewer) so the free quota is not the bottleneck.
- Retry with exponential backoff on 429 and 5xx.
- Only public news text goes to the API.

### 5.4 Importance (1 to 10)
Rubric given to the model: scale of impact, number of people affected, novelty, long-term consequence, reliability of reporting. Cluster size and distinct-source count are supplied as inputs, not as the score. The section lead is the highest-importance story.

---

## 6. Automation and deployment

- Workflow triggers: `schedule` and `workflow_dispatch`.
- **Recommended cron: `47 22 * * *` (UTC) = 04:17 IST.** This gives a buffer for GitHub delays so the edition is ready by 6 AM. Avoid `0` and `30` minute marks, which are popular slots. The blueprint's 00:30 UTC is fine if "published at 6" matters more than "ready by 6".
- Steps: checkout, set up Python, install deps, collect, process, commit `data/editions/`, set up Node, build frontend, upload Pages artifact, deploy.
- Pages deploy uses the official Pages actions with `pages: write` and `id-token: write` permissions. Pin action versions.
- Secrets: `GEMINI_API_KEY` in repository secrets.
- Alerting: on failure, GitHub emails the workflow actor by default. Add a visible "last updated" timestamp on the site so a stale edition is obvious.
- Keep the repo active: the daily edition commit serves this purpose, but check after the first 60 days.
- Vite on a project Pages site needs `base: '/daily-brief/'`.

---

## 7. Milestones

### M1: RSS collector (start here)
Acceptance:
- [ ] Repo, venv, `requirements.txt`, `feeds.json`.
- [ ] `collect.py` is **complete** (imports, helpers, `main()`, file output).
- [ ] Network calls use a timeout and a descriptive User-Agent; one failing feed never stops the run.
- [ ] URLs canonicalised; the same URL in two feeds is merged with `categories` unioned.
- [ ] Time window set (suggest 36 hours back); dates are timezone-aware UTC; edition date uses IST.
- [ ] HTML stripped from snippets.
- [ ] Output written to `data/raw/YYYY-MM-DD.json` with an `errors` list.
- [ ] Unit tests on saved feed fixtures (URL normalisation, date parsing, merge).
- [ ] Run output and a sample of the JSON reviewed by hand.

**M1b:** add India, Environment, Society and non-Western sources. Validate each feed URL by running the collector and checking entry counts. Check each publisher's RSS terms.

### M2: Processing engine
Dedupe, cluster, categorise, extractive fallback summary, importance heuristic. Acceptance: on 3 saved days, clusters reviewed by hand and the threshold tuned; output validates against the Pydantic models.

### M3: AI editorial engine
Check current Gemini free-tier models and limits in AI Studio, then choose a model and set it in config. Acceptance: batched calls, validation, retry, fallback to extractive, and a measured daily call count within quota.

### M4: Frontend
React + Vite + Tailwind (follow the current Tailwind install guide for Vite). Front page with lead stories, section views, source list per story, "last updated" stamp, mobile-first layout. Reads `index.json` then the edition file.

### M5: Automation and deployment
Workflow, secrets, Pages deploy, manual-trigger test, one week of unattended runs observed.

### M6: Editorial improvements
Archive browsing, search, historical context, source comparison. Reading history stays in the browser (`localStorage`), never on a server.

---

## 8. Privacy and hosting decision

On GitHub Free the repo must be public to use Pages, so **the repo, the editions and the site are all public**. That is acceptable for v1 because the content is public news and AI summaries of it. Rules that follow from it:
- Nothing personal goes in the repo, the data files or any prompt.
- Reading history and preferences live in the browser only.

If a private site is wanted later, the options are: GitHub Enterprise Cloud (paid), another host with access control (for example Cloudflare Pages with Cloudflare Access; free-plan limits *unverified*), or serving it only on the local machine or home network.

---

## 9. Risks

| Risk | Mitigation |
|------|------------|
| Scheduled run delayed or dropped | Early cron, manual trigger, visible "last updated" |
| Schedule auto-disabled after 60 days | Daily commits, check at day 55 |
| Gemini quota or model change | Model in config, batching, extractive fallback |
| Hallucinated summaries | Grounded prompts, schema validation, source links on every story |
| Wrong story merges | Conservative threshold, manual review of clusters |
| Feed URL changes or outages | Per-feed error capture, `errors` list in output, alert on repeated failure |
| Publisher terms | Non-commercial, attribute, link out, no full-text copying |
| Repo growth | Commit editions only; gitignore `data/raw/` |

---

## 10. Open decisions

1. Cron time: ready-by-6 buffer (22:47 UTC) or exact 00:30 UTC.
2. Public repo and site for v1: confirm acceptable.
3. Starting India and Asia feed list.
4. Clustering method for M2 (TF-IDF first, embeddings only if it proves insufficient).
5. Gemini model choice (decide at M3 from AI Studio).
