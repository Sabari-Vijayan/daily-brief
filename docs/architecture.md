# Architecture

How The Daily Brief is put together and why. For goals, milestones and data contracts
see [`plan.md`](../plan.md); for the rules code must follow see [`agent.md`](../agent.md).

## Context

The system is a batch pipeline that produces a static website. There is no long-running
process, no database and no backend. Everything is JSON files on disk, which means each
stage is independently testable and re-runnable.

```
GitHub Actions (cron + manual)
        |
        v
 collector/   RSS fetch ------------------> data/raw/YYYY-MM-DD.json
        |
        v
 processor/   dedupe -> categorise ------> data/reviews/YYYY-MM-DD-clusters.md
        |        extractive summaries
        |        (optional Gemini) -------> data/editions/YYYY-MM-DD.json
        |                                    data/editions/index.json
        v
 frontend/    copy data -> Vite build ----> frontend/dist/
        |
        v
 GitHub Pages
```

## Design rules

1. **One file in, one file out.** Any stage can run, test and re-run alone.
2. **AI is optional.** A failed or missing Gemini call degrades to extractive
   summaries instead of failing the edition.
3. **Static site.** The browser fetches committed JSON and never calls an external API.
4. **Errors are data.** A broken feed or failed AI call lands in an `errors` list in the
   output rather than aborting the run.

## Stages

### Collection — `collector/collect.py`

Reads `collector/feeds.json`, fetches each feed with a timeout and a descriptive
`User-Agent`, and writes `data/raw/<date>.json`.

Responsibilities:

- **URL canonicalisation** — lower-case host, strip fragments and trailing slashes,
  drop tracking parameters (`utm_*`, `at_*`, `ref`, BBC campaign params). This is what
  lets the same article from two feeds resolve to one id.
- **Stable id** — first 12 hex chars of the SHA-1 of the canonical URL.
- **HTML stripping** — tags removed and entities decoded from snippets.
- **Time handling** — publication dates normalised to UTC; the edition date is the IST
  date; only entries inside a 36-hour lookback window are kept.
- **Merge, do not drop** — a repeated URL unions its `categories` instead of being
  discarded.
- **Failure isolation** — one feed failing is recorded in `errors` and the rest continue.

`feedparser` sets `bozo` for harmless XML quirks, so a feed counts as failed only when
`bozo` is set **and** there are no entries.

### Processing — `processor/`

| Module | Role |
|---|---|
| `deduplicate.py` | Clusters articles describing one event |
| `categorise.py` | Assigns a final section |
| `process.py` | Builds the edition, writes it and updates the index |
| `summarise.py` | Optional Gemini enhancement with fallback |
| `review.py` | Renders the human cluster-review report |

**Clustering** uses TF-IDF cosine similarity over title plus snippet, combined with a
title-token overlap check. An article joins a cluster only if it is similar to that
cluster's *representative*, which keeps clusters from drifting. The threshold
(`DEFAULT_SIMILARITY_THRESHOLD`) is deliberately conservative: a wrong merge is worse
than a missed merge. The method is deterministic and offline.

**Categorisation** scores sections by keyword matches in the story text and falls back
to feed categories when nothing matches. Feed category is a hint, not the answer.

**Importance** starts from a simple heuristic based on cluster size and distinct source
count. Source count is an input to the score, never the score itself; the AI stage
replaces it with editorial judgement when available.

### AI — `processor/summarise.py`

Called from `process.py` after stories exist. It:

1. Skips entirely if `GEMINI_API_KEY` or `GEMINI_MODEL` is unset.
2. Batches up to 20 stories per request to keep daily call counts low.
3. Sends titles and snippets only — never private data, never full articles.
4. Requests JSON, validates it with Pydantic, retries once.
5. Falls back to extractive text for anything the model did not return correctly.

The model name is read from the environment; it is never hard-coded. Prompt grounding
rules are in `plan.md` §5.3: use only the provided text, invent nothing, and label
`why_it_matters` as analysis. Call count and model are recorded in the edition `stats`.

### Frontend — `frontend/`

React + Vite. `scripts/prepare-data.mjs` copies `data/` into `public/data/` before dev
and build, so the site always renders real committed editions. At runtime the app
fetches `data/editions/index.json`, then the latest edition file.

The Vite `base` must equal `/<repository-name>/` or Pages asset paths break.

### Automation — `.github/workflows/daily.yml`

Scheduled at `47 22 * * *` UTC (04:17 IST, buffered ahead of a 6 AM target and away
from the busiest `:00`/`:30` slots), plus `workflow_dispatch` for manual runs. It
collects, processes, commits `data/editions/`, builds the frontend and deploys to Pages.

## Key decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| JSON files instead of a database | Trivially inspectable, no service to run, zero cost | No queries; the frontend reads whole editions |
| Static site on Pages | No server, no secrets in the client | Repo must be public on the Free plan |
| TF-IDF clustering before any AI | Deterministic, offline, cheap | Misses paraphrased stories; needs threshold tuning |
| AI is an optional layer | Quota, outages or missing keys never block publishing | Extractive editions are less polished |
| Batched AI calls | Keeps the free-tier quota comfortable | One bad batch degrades to extractive for those stories |
| Commit every edition | Keeps the archive and prevents GitHub disabling idle scheduled workflows | Repository grows; `data/raw/` stays gitignored |

## Data flow and contracts

`RawArticle` → `Story` → `Edition`, all validated by Pydantic in `common/models.py`.
Stage output that fails validation is a bug, not a warning. The contracts and full JSON
examples live in `plan.md` §4 — change them only with the user's approval.

## Known risks

Full risk table and mitigations are in `plan.md` §9. The ones that shape this design:
best-effort GitHub scheduling, 60-day schedule auto-disable, Gemini quota and model
changes, summary hallucination, and over-eager story merges.
