# Runbook: deploying and operating The Daily Brief

When to use this: first deployment, a failed scheduled run, a stale site, or adding/changing
configuration. For design context see [`docs/architecture.md`](architecture.md).

## Prerequisites

Access you need:

- GitHub repository **Settings** (Pages, Secrets and Variables, Actions)
- Google AI Studio, only if you want AI summaries
- A local checkout for debugging

The repository must be **public**: GitHub Free only serves Pages from public repos, so
everything committed is public. See `plan.md` §8.

---

## First deployment

### 1. Push the repository

```bash
git init
git add .
git commit -m "chore: initial Daily Brief"
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```

`data/editions/` must be committed — it is both the archive and what keeps GitHub's
schedule alive. `data/raw/`, `frontend/node_modules/` and `frontend/dist/` are
gitignored.

### 2. Match the Vite base path

`frontend/vite.config.js`:

```js
base: "/<your-repository-name>/"
```

A mismatch is the most common cause of a blank page: assets resolve to the wrong path.

### 3. Enable Pages

**Settings → Pages → Build and deployment → Source: GitHub Actions.**

### 4. Configure Gemini (optional)

Without these the pipeline publishes extractive editions, which is a supported mode.

- **Settings → Secrets and variables → Actions → Secrets:** `GEMINI_API_KEY`
- **Settings → Secrets and variables → Actions → Variables:** `GEMINI_MODEL`

Check AI Studio for current model names; they change and are never hard-coded.

### 5. Run it manually

**Actions → Build and publish Daily Brief → Run workflow.**

This is the required verification step. A schedule is best-effort and may run late or be
dropped, so never assume a manual run works because the cron exists.

### 6. Verify

- [ ] Workflow completes green
- [ ] New commit appears: `chore: publish daily edition`
- [ ] `data/editions/<date>.json` exists and is valid JSON
- [ ] Site loads at `https://<you>.github.io/<repo>/`
- [ ] Lead story, section links and source links work
- [ ] `stats.summary_mode` matches your expectation (`extractive` or `ai`)
- [ ] Layout works at a mobile width

Locally, the same build can be checked with:

```bash
cd frontend && npm ci && npm run build && npm run preview
```

---

## Routine operation

The schedule is `47 22 * * *` UTC = **04:17 IST**, buffered ahead of a 6 AM target and
away from the busy `:00`/`:30` slots. The workflow only changes on explicit request.

Daily health check:

```bash
ls -1 data/editions | tail -5
```

Confirm today's file exists and `generated_at` is recent. The site shows an "updated"
timestamp so a stale edition is visible without opening the repo.

---

## Failure handling

### Workflow failed

Open the run and read the failing step.

| Failed step | Likely cause | Action |
|---|---|---|
| Collect RSS articles | Outage or changed feed URL | Check `errors` in `data/raw/<date>.json`; fix the URL in `collector/feeds.json` |
| Process edition | Validation or code error | Reproduce locally: `python -m processor.process data/raw/<date>.json` |
| Commit edition archive | Permissions or protected branch | Confirm `contents: write` is allowed and branch protection permits the workflow |
| Build frontend | Dependency or lockfile drift | Reproduce locally: `cd frontend && npm ci && npm run build` |
| Deploy to GitHub Pages | Pages source not set to "GitHub Actions" | Fix Settings → Pages |

Per-feed and per-AI failures are **not** workflow failures: they are recorded in the
`errors` list and in `stats.feeds_failed`, and the run still publishes.

### No AI summaries

Confirm both `GEMINI_API_KEY` and `GEMINI_MODEL` are set **in the environment the
processor runs in**. A missing value is not an error — it silently falls back to
extractive mode. Check the edition:

```bash
python -c "import json;d=json.load(open('data/editions/<date>.json'));print(d['model'], d['stats'])"
```

`model: null` and `ai_calls: 0` mean credentials or the model name were missing.
Remember the model name comes from AI Studio, not memory.

### Site is stale / no new edition

1. Check **Actions** — a scheduled run may be delayed, and GitHub drops some runs.
2. Run the workflow manually.
3. If scheduled runs are absent entirely, GitHub disables them after **60 days** with no
   repository activity in public repos. The daily edition commit is what keeps it alive;
   check for this around day 55.

### Bad story merges or wrong categories

Don't delete or rewrite published editions. Fix forward:

1. Open `data/reviews/<date>-clusters.md` and note the bad cluster.
2. Tune `DEFAULT_SIMILARITY_THRESHOLD` in `processor/deduplicate.py`, or the keyword
   rules in `processor/categorise.py`.
3. Add a regression test in `tests/`.
4. Re-run the processor for the affected raw file to produce a corrected edition.

### Suspected summary hallucination

Trust the `summary` only to the extent the sources back it. Every story keeps links to
all original sources, so claims can be checked directly. Tighten the grounding prompt in
`processor/summarise.py`, or disable AI by unsetting the variables to fall back to
extractive summaries.

---

## Rollback

The site and the archive are both in git, so rollback is a redeploy.

**Site only** — revert the offending commit and re-run the workflow:

```bash
git revert <commit>
git push
# Actions -> Build and publish Daily Brief -> Run workflow
```

**A specific edition** — restore it, then re-run:

```bash
git checkout <good-sha> -- data/editions/
git commit -m "fix: restore edition"
git push
```

Editions are append-only by policy; restoring is a rare exception. Never delete the
archive wholesale — `index.json` drives which edition the frontend loads, and losing it
leaves the site with no edition to fetch.

---

## Escalation

- **Workflow/Actions problems** — GitHub status page and the run logs.
- **Gemini quota or model changes** — AI Studio; the pipeline is designed to keep
  publishing without AI while you fix this.
- **Publisher terms** — re-check before adding a feed (`agent.md`, "Ask the user before").
  Keep the site non-commercial, attribute and link every source, never copy full text.

## Known gotchas

- Vite `base` must match the repository name exactly.
- BBC feed URLs carry tracking parameters; the collector strips them, so don't "fix" the
  resulting dedupe.
- `feedparser` sets `bozo` on minor XML problems; a feed is only failed when there are
  also no entries.
- Scheduled runs are best-effort: delays and occasional drops are expected, which is why
  `workflow_dispatch` exists.
- Gemini free-tier models and limits change. Verify in AI Studio, not in old notes.
