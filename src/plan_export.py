"""Renders a generated plan as JSON, Markdown, CSV, or a printable HTML page.

Nothing in here makes training decisions — it only formats what
`plan_generator` produced. The HTML export doubles as the training log: it
prints cleanly and has weight/rep boxes for every set.
"""

import csv
import io
import json
from html import escape

from src.plan_generator import Plan, PlannedDay, Session
from src.programming import PEAK_WEEK, ROLE_LABELS, is_deload
from src.questionnaire import (
    EQUIPMENT_LABELS,
    LEVEL_LABELS,
    LIMITATION_LABELS,
)

DISCLAIMER = (
    "General fitness programming, not medical advice. Stop any exercise that "
    "causes sharp pain and check with a clinician before starting if you have "
    "a medical condition or are returning from injury."
)


def to_json(plan: Plan, indent: int = 2) -> str:
    return json.dumps(plan.to_dict(), indent=indent)


# --- Shared helpers ---------------------------------------------------------


def _weeks(plan: Plan) -> list[tuple[int, list[PlannedDay]]]:
    weeks: dict[int, list[PlannedDay]] = {}
    for day in plan.days:
        weeks.setdefault(day.week, []).append(day)
    return sorted(weeks.items())


def _week_heading(plan: Plan, week: int) -> str:
    block = next(b for b in plan.blocks if b.first_week <= week <= b.last_week)
    label = f"Week {week} — {block.name}"
    if is_deload(week):
        label += " (deload)"
    elif week == PEAK_WEEK:
        label += " (retest)"
    return label


def _equipment_summary(plan: Plan) -> str:
    if not plan.intake.equipment:
        return "Bodyweight only"
    return ", ".join(
        EQUIPMENT_LABELS[e] for e in sorted(plan.intake.equipment)
    )


def _limitations_summary(plan: Plan) -> str:
    if not plan.intake.limitations:
        return "None reported"
    return ", ".join(
        LIMITATION_LABELS[l] for l in sorted(plan.intake.limitations)
    )


def _superset_label(session: Session, index: int) -> str:
    item = session.exercises[index]
    if item.superset_group is None:
        return ""
    partners = [
        e.name for i, e in enumerate(session.exercises)
        if e.superset_group == item.superset_group and i != index
    ]
    if not partners:
        return ""
    return f"Superset with {partners[0]}."


# --- Markdown ---------------------------------------------------------------


def to_markdown(plan: Plan) -> str:
    intake = plan.intake
    s = plan.summary
    out: list[str] = []
    add = out.append

    add(f"# 90-Day Training Plan — {intake.name}")
    add("")
    add(f"**{s['goal']}** · {s['start_date']} → {s['end_date']}")
    add("")
    add("| | |")
    add("|---|---|")
    add(f"| Goal | {s['goal']} |")
    add(f"| Experience | {LEVEL_LABELS[intake.experience].split('—')[0].strip()} |")
    add(f"| Schedule | {intake.days_per_week} days/week, up to {intake.session_minutes} min |")
    add(f"| Split | {s['split']} |")
    add(f"| Equipment | {_equipment_summary(plan)} |")
    add(f"| Working around | {_limitations_summary(plan)} |")
    add(f"| Sessions | {s['training_sessions']} over {s['weeks']} weeks |")
    add(f"| Average session | ~{s['avg_session_minutes']} min |")
    add(f"| Distinct exercises | {s['distinct_exercises']} |")
    add("")

    add("## How the 90 days are structured")
    add("")
    for block in plan.blocks:
        add(f"- **Weeks {block.first_week}–{block.last_week} · {block.name}** — {block.focus}")
    add("")

    add("## Rules that make this work")
    add("")
    for note in plan.notes:
        add(f"- {note}")
    add("")

    for week, days in _weeks(plan):
        add(f"## {_week_heading(plan, week)}")
        add("")
        for day in days:
            date_label = day.day_date.strftime("%a %d %b")
            if day.kind == "rest":
                add(f"**Day {day.day_number} · {date_label} — Rest.** {day.note}")
                add("")
                continue

            session = day.session
            add(f"### Day {day.day_number} · {date_label} — {session.name}")
            add("")
            add(f"_{session.focus}_")
            add("")
            add(f"**Estimated time:** {session.est_minutes} min")
            add("")
            add("**Warm-up**")
            add("")
            for item in session.warmup:
                add(f"- {item}")
            add("")
            add("| # | Exercise | Prescription | Notes |")
            add("|---|---|---|---|")
            for index, item in enumerate(session.exercises, start=1):
                notes = " ".join(
                    part for part in (
                        item.exercise.cue,
                        item.note,
                        _superset_label(session, index - 1),
                    ) if part
                )
                add(
                    f"| {index} | **{item.name}** <br>_{ROLE_LABELS[item.role]}_ "
                    f"| {item.detail} | {notes} |"
                )
            add("")
            if session.trimmed:
                add(
                    "_Not included at your session length: "
                    + ", ".join(session.trimmed)
                    + ". Add them back if you have spare time._"
                )
                add("")
            add("**Cool-down**")
            add("")
            for item in session.cooldown:
                add(f"- {item}")
            add("")

    add("---")
    add("")
    add(f"_{DISCLAIMER}_")
    add("")
    return "\n".join(out)


# --- CSV --------------------------------------------------------------------

CSV_COLUMNS = (
    "day", "date", "week", "block", "day_type", "session", "order", "role",
    "exercise", "sets", "rep_low", "rep_high", "rpe", "rest_seconds",
    "duration_minutes", "superset_group", "prescription", "cue",
)


def to_csv(plan: Plan) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for day in plan.days:
        base = {
            "day": day.day_number,
            "date": day.day_date.isoformat(),
            "week": day.week,
            "block": day.block_name,
            "day_type": day.kind,
        }
        if day.kind == "rest":
            writer.writerow(base | {"session": "Rest", "prescription": day.note})
            continue
        for order, item in enumerate(day.session.exercises, start=1):
            row = base | {
                "session": day.session.name,
                "order": order,
                "role": item.role.value,
                "exercise": item.name,
                "duration_minutes": item.duration_minutes or "",
                "superset_group": item.superset_group or "",
                "prescription": item.detail,
                "cue": item.exercise.cue,
            }
            if item.prescription:
                p = item.prescription
                row |= {
                    "sets": p.sets, "rep_low": p.rep_low, "rep_high": p.rep_high,
                    "rpe": p.rpe, "rest_seconds": p.rest_seconds,
                }
            writer.writerow(row)
    return buffer.getvalue()


# --- HTML -------------------------------------------------------------------

_CSS = """
:root {
  --bg: #ffffff; --fg: #16181d; --muted: #5f6672; --line: #e3e6ec;
  --card: #f7f8fa; --accent: #1f6feb; --warn: #a4571a; --peak: #146b45;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #14161a; --fg: #e8eaed; --muted: #9aa1ac; --line: #2b2f36;
    --card: #1c1f25; --accent: #6ea8ff; --warn: #e0a458; --peak: #4cc38a;
  }
}
* { box-sizing: border-box; }
body { margin: 0; padding: 2rem 1rem 4rem; background: var(--bg); color: var(--fg);
  font: 16px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
.wrap { max-width: 60rem; margin: 0 auto; }
h1 { font-size: 1.9rem; margin: 0 0 .3rem; letter-spacing: -.02em; }
h2 { font-size: 1.3rem; margin: 2.5rem 0 1rem; padding-bottom: .4rem;
  border-bottom: 2px solid var(--line); }
h3 { font-size: 1.05rem; margin: 0 0 .2rem; }
p.sub { color: var(--muted); margin: 0 0 1.5rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
  gap: .75rem; margin: 1.5rem 0; }
.stat { background: var(--card); border: 1px solid var(--line); border-radius: .6rem;
  padding: .7rem .8rem; }
.stat .k { font-size: .72rem; text-transform: uppercase; letter-spacing: .05em;
  color: var(--muted); }
.stat .v { font-size: 1.05rem; font-weight: 600; margin-top: .15rem; }
.day { border: 1px solid var(--line); border-radius: .7rem; margin: 0 0 1rem;
  overflow: hidden; break-inside: avoid; }
.day > header { background: var(--card); padding: .7rem .9rem;
  border-bottom: 1px solid var(--line); }
.day .focus { color: var(--muted); font-size: .85rem; margin-top: .25rem; }
.day .body { padding: .9rem; }
.rest { border-style: dashed; }
.rest .body { color: var(--muted); font-size: .92rem; }
.badge { display: inline-block; font-size: .68rem; text-transform: uppercase;
  letter-spacing: .05em; padding: .12rem .45rem; border-radius: .3rem;
  border: 1px solid currentColor; margin-left: .4rem; vertical-align: 2px; }
.badge.deload { color: var(--warn); }
.badge.peak { color: var(--peak); }
table { width: 100%; border-collapse: collapse; font-size: .9rem; }
th { text-align: left; font-size: .7rem; text-transform: uppercase;
  letter-spacing: .05em; color: var(--muted); border-bottom: 1px solid var(--line);
  padding: .35rem .4rem; }
td { padding: .5rem .4rem; border-bottom: 1px solid var(--line); vertical-align: top; }
tr:last-child td { border-bottom: none; }
.ex { font-weight: 600; }
.role { font-size: .72rem; color: var(--muted); text-transform: uppercase;
  letter-spacing: .04em; }
.cue { font-size: .82rem; color: var(--muted); margin-top: .2rem; }
.rx { white-space: nowrap; font-variant-numeric: tabular-nums; }
.log { border: 1px dashed var(--line); border-radius: .3rem; min-width: 5.5rem;
  height: 1.6rem; display: block; }
details { margin: .6rem 0 0; font-size: .85rem; color: var(--muted); }
summary { cursor: pointer; }
ul.list { margin: .3rem 0 0; padding-left: 1.1rem; }
ul.list li { margin: .15rem 0; }
.ss { color: var(--accent); font-size: .78rem; }
.trimmed { font-size: .8rem; color: var(--muted); margin-top: .7rem;
  padding-top: .5rem; border-top: 1px dashed var(--line); }
footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line);
  color: var(--muted); font-size: .82rem; }
.toc { columns: 2; font-size: .88rem; }
@media print {
  body { padding: 0; font-size: 11pt; }
  h2 { break-before: page; }
  .day { break-inside: avoid; }
  .toc { display: none; }
}
"""


def _html_session(day: PlannedDay) -> str:
    session = day.session
    date_label = day.day_date.strftime("%a %d %b")
    rows = []
    for index, item in enumerate(session.exercises):
        superset = _superset_label(session, index)
        cue_bits = [b for b in (item.exercise.cue, item.note) if b]
        rows.append(
            f"""<tr>
  <td>
    <div class="ex">{escape(item.name)}</div>
    <div class="role">{escape(ROLE_LABELS[item.role])}</div>
    {f'<div class="ss">{escape(superset)}</div>' if superset else ''}
  </td>
  <td class="rx">{escape(item.detail)}</td>
  <td><div class="cue">{escape(' '.join(cue_bits))}</div></td>
  <td><span class="log"></span></td>
</tr>"""
        )

    trimmed = ""
    if session.trimmed:
        trimmed = (
            '<div class="trimmed">Not included at your session length: '
            + escape(", ".join(session.trimmed))
            + ". Add them back on days you have extra time.</div>"
        )

    warmup = "".join(f"<li>{escape(w)}</li>" for w in session.warmup)
    cooldown = "".join(f"<li>{escape(c)}</li>" for c in session.cooldown)

    return f"""<section class="day">
  <header>
    <h3>Day {day.day_number} · {escape(date_label)} — {escape(session.name)}</h3>
    <div class="focus">{escape(session.focus)} · ~{session.est_minutes} min</div>
  </header>
  <div class="body">
    <details><summary>Warm-up</summary><ul class="list">{warmup}</ul></details>
    <table>
      <thead><tr><th>Exercise</th><th>Prescription</th><th>How to do it</th>
        <th>Weight / reps</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    {trimmed}
    <details><summary>Cool-down</summary><ul class="list">{cooldown}</ul></details>
  </div>
</section>"""


def _html_rest(day: PlannedDay) -> str:
    date_label = day.day_date.strftime("%a %d %b")
    return f"""<section class="day rest">
  <header><h3>Day {day.day_number} · {escape(date_label)} — Rest</h3></header>
  <div class="body">{escape(day.note)}</div>
</section>"""


def to_html(plan: Plan, *, standalone: bool = True) -> str:
    """Render the plan as a printable page.

    `standalone=False` returns just the plan body, for embedding in the web
    app's own page shell.
    """
    intake = plan.intake
    s = plan.summary

    stats = [
        ("Goal", s["goal"]),
        ("Dates", f"{s['start_date']} → {s['end_date']}"),
        ("Schedule", f"{intake.days_per_week} days/week"),
        ("Session length", f"up to {intake.session_minutes} min"),
        ("Sessions", str(s["training_sessions"])),
        ("Avg session", f"~{s['avg_session_minutes']} min"),
        ("Exercises", str(s["distinct_exercises"])),
        ("Equipment", _equipment_summary(plan)),
        ("Working around", _limitations_summary(plan)),
    ]
    stat_html = "".join(
        f'<div class="stat"><div class="k">{escape(k)}</div>'
        f'<div class="v">{escape(v)}</div></div>'
        for k, v in stats
    )

    blocks_html = "".join(
        f"<li><strong>Weeks {b.first_week}–{b.last_week} · {escape(b.name)}</strong> — "
        f"{escape(b.focus)}</li>"
        for b in plan.blocks
    )
    notes_html = "".join(f"<li>{escape(n)}</li>" for n in plan.notes)

    week_sections = []
    for week, days in _weeks(plan):
        heading = _week_heading(plan, week)
        badge = ""
        if is_deload(week):
            badge = '<span class="badge deload">deload</span>'
        elif week == PEAK_WEEK:
            badge = '<span class="badge peak">retest</span>'
        body = "".join(
            _html_rest(d) if d.kind == "rest" else _html_session(d) for d in days
        )
        week_sections.append(
            f'<h2 id="week-{week}">{escape(heading)}{badge}</h2>{body}'
        )

    toc = "".join(
        f'<div><a href="#week-{w}">{escape(_week_heading(plan, w))}</a></div>'
        for w, _ in _weeks(plan)
    )

    body = f"""<div class="wrap">
  <h1>90-Day Training Plan — {escape(intake.name)}</h1>
  <p class="sub">{escape(s['split'])}</p>
  <div class="grid">{stat_html}</div>

  <h2>How the 90 days are structured</h2>
  <ul class="list">{blocks_html}</ul>

  <h2>Rules that make this work</h2>
  <ul class="list">{notes_html}</ul>

  <h2>Jump to a week</h2>
  <div class="toc">{toc}</div>

  {''.join(week_sections)}

  <footer>{escape(DISCLAIMER)}</footer>
</div>"""

    if not standalone:
        return body

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>90-Day Plan — {escape(intake.name)}</title>
<style>{_CSS}</style>
</head>
<body>{body}</body>
</html>"""
