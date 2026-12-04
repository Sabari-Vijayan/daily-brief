# The Daily Brief

A personal, automated global newspaper. Once a day a scheduled job reads RSS feeds,
groups articles that describe the same event into stories, writes a JSON edition,
builds a static site and publishes it to GitHub Pages.

No server, no database, no paid service. The site works with or without AI.

- **Plan and architecture:** [`plan.md`](plan.md)
- **Working rules for AI agents:** [`agent.md`](agent.md)
- **How the pieces fit:** [`docs/architecture.md`](docs/architecture.md)
- **Deploy and operate:** [`docs/runbook.md`](docs/runbook.md)

---

## Quick start

Requires Python 3.12+ and Node 20+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m collector.collect                 # fetch RSS -> data/raw/<date>.json
python -m processor.process data/raw/<date>.json   # -> data/editions/<date>.json
pytest                                      # offline tests

cd frontend
npm ci
npm run dev                                 # http://localhost:5173/daily-brief/
```

`npm run build` produces the static site in `frontend/dist/`.

### Optional: AI summaries

The pipeline runs fully without AI. To add Gemini summaries, set two environment
variables before running the processor:

```bash
export GEMINI_API_KEY="..."     # from Google AI Studio; never commit this
export GEMINI_MODEL="..."        # check AI Studio for current model names
python -m processor.process data/raw/<date>.json
```

If the key or model is missing, or the call fails, every story keeps its original RSS
snippet and the edition records `summary_mode: "extractive"`.

---

## Commands

| Command | Result |
|---|---|
| `python -m collector.collect` | Writes `data/raw/YYYY-MM-DD.json` |
| `python -m processor.process data/raw/<date>.json` | Writes `data/editions/<date>.json` and `data/editions/index.json` |
| `pytest` | Offline tests, no network |
| `cd frontend && npm run dev` | Local dev server |
| `cd frontend && npm run build` | Production build in `frontend/dist/` |

The processor takes the raw file path as an argument; always pass it explicitly.

---

## Project layout

```
collector/   RSS fetch, URL canonicalisation, HTML stripping, per-feed errors
processor/   deduplicate -> categorise -> summarise -> review report
common/      Pydantic models shared by every stage
data/raw/    collected articles (gitignored)
data/editions/  published editions + index.json (committed archive)
data/reviews/   cluster review reports for manual quality checks
frontend/    React + Vite static site
tests/       offline tests with saved feed fixtures
.github/workflows/daily.yml   scheduled build and deploy
```

Each stage reads one JSON file and writes one JSON file, so any stage can be run or
re-run on its own.

---

## Configuration

| Name | Where | Required | Purpose |
|---|---|---|---|
| `collector/feeds.json` | repo | yes | Feed URLs, names and categories |
| `GEMINI_API_KEY` | env / Actions secret | no | Enables AI summaries |
| `GEMINI_MODEL` | env / Actions variable | no | Gemini model name |
| `base` in `frontend/vite.config.js` | repo | yes for Pages | Must match the repository name |

**Never** put a Gemini key in the frontend, a prompt or a committed file. The browser
never calls an external API.

---

## Data handling

- `data/raw/` is gitignored; `data/editions/` is committed and is the archive.
- Timestamps are timezone-aware UTC ISO 8601. The **edition date** is the IST date.
- Past editions are never rewritten or deleted.
- Only public RSS titles, snippets and links are processed or sent to AI.

## Testing

Tests run offline against saved feed XML in `tests/fixtures/`. Never hit live feeds
from tests. Coverage includes URL canonicalisation, date parsing and timezones, HTML
stripping, duplicate merging with category union, the broken-feed failure path, and the
no-AI fallback.

Add a test for every bug fixed.

## Contributing

Read [`agent.md`](agent.md) first. The short version: one event is one story, prefer a
missed merge over a wrong merge, summaries may not invent facts, one failing feed or AI
call must never abort a run, and a data-contract change needs the user's approval.
