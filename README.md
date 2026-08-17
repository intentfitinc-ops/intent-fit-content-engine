# intent-fit-content-engine
Scrap existing content to provide winning scrips for affiliates

## What this repo does

Two tools:

1. **Content engine** — runs every Monday at 2am MST. Scrapes YouTube for viral
   content, classifies with AI, writes 3 breakdown cards to Notion for weekly
   review.
2. **[90-day exercise generator](#90-day-exercise-generator)** — turns a
   questionnaire into a fully customised 13-week training plan. Runs offline,
   no API keys needed.

## Setup

### 1. GitHub Secrets

Settings → Secrets and variables → Actions → New repository secret.

Add these 6 secrets:

| Secret Name | Where to find |
|---|---|
| `YOUTUBE_API_KEY` | Google Cloud Console → APIs & Services → Credentials → "My First Project" API key |
| `ANTHROPIC_API_KEY` | console.anthropic.com → API Keys |
| `NOTION_TOKEN` | notion.so/profile/integrations → "Intent Fit Intel Pipeline" → Internal Integration Token |
| `NOTION_OBSERVATIONS_DB_ID` | `74a13c9d-63bd-4d03-b66e-d486e0c8ac81` |
| `NOTION_BREAKDOWNS_DB_ID` | `58d5f10b-7ad3-40a4-a073-678a6215cfb0` |
| `NOTION_WEEKLY_HUB_DB_ID` | `3a38b5a3-5aa4-8000-8fa8-c02353ffad18` |

### 2. Manual test run

After secrets are added, go to the Actions tab → "Weekly Pipeline" workflow
→ "Run workflow" button. Watch the logs.

## Weekly workflow

- Every Monday 2am MST: pipeline runs automatically.
- Quinten reviews the 3 new cards in Notion during the day.
- Sunday night: Quinten opens the Claude Project chat, says "Run this
  week" — Claude finalizes the Weekly Hub filter for the affiliate view.
- Approved cards appear in the affiliate Fresh Content gallery.

## 90-day exercise generator

A second, self-contained tool in this repo: someone fills out an 11-question
questionnaire and gets a complete, customised 13-week training plan — every
session, every exercise, every set, rep, RPE target and rest period, plus rest
day guidance.

It is fully deterministic and offline. No API keys, no model calls, no network
— the same answers always produce the same plan, so a plan URL is stable and
shareable.

### Try it

```bash
pip install -r requirements.txt

# Web questionnaire — open http://127.0.0.1:5000
python scripts/run_webapp.py

# Or from the command line, answering the questions in the terminal
python scripts/generate_plan.py

# Or non-interactively from a saved answer file
python scripts/generate_plan.py --answers examples/intake_example.json --out plans
```

The CLI writes four files: `.html` (printable, with weight/rep boxes for
logging), `.md`, `.json`, and `.csv` (one row per exercise, for spreadsheets).

### What it asks

Name, age, main goal, lifting experience, days per week, minutes per session,
available equipment, joints or areas to work around, whether to avoid
jumping and running, start date, and bodyweight.

### How the plan is built

**Structure — 90 days, 13 weeks, four blocks:**

| Weeks | Block | What changes |
|---|---|---|
| 1–4 | Foundation | Technique and work capacity. Volume climbs, loads stay controllable. |
| 5–8 | Build | An extra set on the main lifts — the highest-volume block. |
| 9–12 | Intensify | Volume backs off, intensity rises. Reps get heavier. |
| 13 | Peak & Retest | Six days: retest the same main lifts with a recorded AMRAP set. |

Weeks 4, 8 and 12 are deloads: same movements, ~60% of the sets, nothing near
failure.

**Customisation, in the order it is applied:**

1. **Split** — chosen from training frequency, goal, and experience. Two or
   three days gives full-body; four gives upper/lower; five and six give
   push/pull/legs variants. Beginners stay on full-body longer, and fat-loss
   and endurance goals trade one strength day for a conditioning day.
2. **Exercise selection** — filtered to what the person can actually perform:
   their equipment, their experience level, nothing that stresses a joint they
   flagged, and nothing high-impact if they asked to avoid jumping and running.
   Main lifts additionally have to be loadable, so progression has somewhere to
   go. A choice is held steady for a whole four-week block so weight can go up
   week to week, then rotates at the block boundary.
3. **Sets, reps, rest, RPE** — from the goal (strength trains 4–6 reps with
   three-minute rests; endurance trains 10–20 with one-minute rests), adjusted
   for experience, then progressed week by week inside each block.
4. **Fitting the session to the clock** — the plan is sized to the minutes the
   person actually has. Rest periods compress first, then antagonist and
   accessory work is supersetted, then sets are shaved, and only last is an
   exercise dropped — and anything dropped is listed on the session so they can
   add it back on a day with more time.

Loads are prescribed by RPE and double progression rather than percentages of a
one-rep max, because the questionnaire never asks for tested maxes.

### Guarantees the test suite enforces

- Exactly 90 consecutive days, every day either a session or a rest day with
  guidance.
- No session ever exceeds the time the person said they had.
- No exercise ever requires equipment they don't have, exceeds their experience
  level, or loads a joint they flagged — checked across every day of every plan.
- Every plan trains push, pull, and legs each week, including bodyweight-only
  plans.
- Main lifts hold steady within a block and rotate between blocks.
- Identical answers produce byte-identical plans.

```bash
python -m pytest tests/ -q
```

## Repo layout

```
intent-fit-content-engine/
├── .github/
│   └── workflows/
│       ├── weekly-pipeline.yml
│       └── tests.yml
├── examples/
│   └── intake_example.json     # sample questionnaire answers
├── scripts/
│   ├── run_weekly.py
│   ├── generate_plan.py        # CLI: questionnaire -> 90-day plan
│   └── run_webapp.py           # serves the web questionnaire
├── src/
│   ├── __init__.py
│   │
│   │   # content engine
│   ├── config.py               # loads env vars from secrets
│   ├── youtube_adapter.py      # scrapes YouTube API
│   ├── scorer.py               # outlier scoring
│   ├── classifier.py           # AI classification via Claude API
│   ├── notion_writer.py        # writes to all 3 Notion DBs
│   ├── taxonomy.py             # hook types, drivers, formats, segments
│   │
│   │   # 90-day exercise generator
│   ├── exercise_library.py     # tagged exercise database
│   ├── questionnaire.py        # the 11 questions + answer validation
│   ├── programming.py          # blocks, splits, sets/reps/RPE rules
│   ├── plan_generator.py       # builds the 90 days
│   ├── plan_export.py          # Markdown / HTML / JSON / CSV output
│   └── webapp.py               # Flask form + plan pages
├── tests/
│   ├── test_taxonomy.py
│   ├── test_questionnaire.py
│   ├── test_exercise_library.py
│   ├── test_programming.py
│   ├── test_plan_generator.py
│   ├── test_plan_export.py
│   └── test_webapp.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Local dev

```bash
cp .env.example .env  # fill in real values
pip install -r requirements.txt
python scripts/run_weekly.py
```
