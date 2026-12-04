# agent.md: Instructions for AI coding agents

Read `plan.md` first. It holds the architecture, data contracts, milestones and decisions. This file says how to work in the repo.

## Project in one paragraph

The Daily Brief is a personal, automated global newspaper. A scheduled GitHub Actions job collects RSS feeds, clusters articles into stories, summarises them with the Gemini API, writes a JSON edition, builds a React site and deploys it to GitHub Pages. No server, no database, ₹0 budget.

## Current milestone

**M5: Automation and deployment.** Run the workflow manually once, configure Pages and the optional Gemini model, then observe the first scheduled editions. Update this line when the milestone changes.

## Stack

- Python 3, `feedparser`, `python-dateutil`, `pydantic`, `pytest`
- Gemini API, free tier (from M3)
- React + Vite + Tailwind CSS (from M4)
- GitHub Actions + GitHub Pages (from M5)
- Storage: JSON files in `data/`

## Commands

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python collector/collect.py        # writes data/raw/YYYY-MM-DD.json
pytest                              # offline tests, no network
```

```bash
cd frontend
npm ci
npm run dev
npm run build
```

## Rules

### Hard boundaries (never do these)
- Never commit secrets. `GEMINI_API_KEY` lives only in the environment or GitHub Actions secrets. Never put it in the frontend or in a prompt.
- Never send private or personal data to Gemini. Free-tier prompts may be used by Google. Only public news text.
- Never add a database, a backend server, a paid service or a paid dependency. If something seems to need one, stop and ask.
- Never scrape full article pages. RSS title, snippet and link only.
- Never hard-code a Gemini model name. Read it from config or the `GEMINI_MODEL` environment variable.
- Never have the browser call an external API.

### Ask the user before
- Changing a data contract (RawArticle, Story, Edition) in `common/models.py` or `plan.md`.
- Adding a dependency.
- Adding a news source (publisher terms need a check).
- Changing the cron schedule or workflow permissions.

### Conventions
- Each pipeline stage reads one JSON file and writes one JSON file, and can run alone.
- All datetimes are timezone-aware and stored as UTC ISO 8601. The *edition date* is the IST date (UTC+5:30).
- Validate stage output with the Pydantic models in `common/models.py`.
- One failing feed or one failing AI call must never abort the whole run. Record it in an `errors` list and continue.
- Network calls always have a timeout and a descriptive `User-Agent`.
- Prefer the standard library and small, readable code. This project should stay easy for one person to understand and self-host.
- Type hints on all functions. Format and lint with `ruff` once configured.
- Keep functions small and pure where possible so they can be tested without the network.

### Data handling
- `data/raw/` is gitignored. `data/editions/` is committed (it is the archive and keeps the schedule active).
- Output files are deterministic given the same input, apart from `generated_at`.
- Do not rewrite or delete past editions.

## Editorial rules (apply to code and to any prompt you write)

1. One real-world event is one story with many sources, not many stories. Prefer missing a merge over a wrong merge.
2. Summaries use only the text provided. No invented facts, names, numbers or dates. If something is not in the sources, say so.
3. `summary` states facts. `why_it_matters` is analysis, hedged and short, and the UI labels it as analysis.
4. Every story keeps links to all its original sources.
5. Importance (1 to 10) is an editorial judgement against a rubric. Source count is an input, not the score.
6. If AI is unavailable, publish extractive summaries and set `summary_mode` to `extractive`. An edition with no AI is better than no edition.

## AI call checklist (M3 onward)
- Batch stories per call; target 15 calls per day or fewer.
- Request structured JSON, validate with Pydantic, retry once, then fall back to extractive.
- Exponential backoff on 429 and 5xx.
- Log call count and model used into the edition `stats`.

## Testing
- Tests run offline using saved feed XML in `tests/fixtures/`. Never hit live feeds in tests.
- Add a test for every bug fixed.
- Cover at minimum: URL canonicalisation, date parsing and timezones, HTML stripping, duplicate merging with category union, and the failure path for a broken feed.

## Definition of done for a change
- [ ] Runs from a clean checkout following the commands above.
- [ ] `pytest` passes offline.
- [ ] Output validates against the Pydantic models.
- [ ] No secrets, no personal data, no new paid dependency.
- [ ] `plan.md` or this file updated if behaviour, contracts or milestone changed.
- [ ] A short summary of what changed and how to verify it.

## Known gotchas
- GitHub scheduled workflows are best-effort and can run late or be dropped. They are disabled after 60 days of no repo activity in public repos.
- GitHub Pages on the Free plan requires a public repo, so everything committed is public.
- Vite on a project Pages site needs `base: '/daily-brief/'`.
- BBC feed URLs carry tracking query parameters; strip them before deduplicating.
- The same article can appear in several feeds. Merge categories, do not drop.
- `feedparser` sets `bozo` on minor XML problems; only treat a feed as failed when `bozo` is set and there are no entries.
- Gemini model names, free-tier models and limits change. Check AI Studio, not memory or old blog posts.
