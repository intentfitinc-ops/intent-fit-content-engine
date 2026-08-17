"""Web front end: a questionnaire form that returns a full 90-day plan.

The form is rendered from `questionnaire.QUESTIONS`, so the web and CLI front
ends always ask the same things. Submitted answers are redirected into the
plan URL as query parameters, which means a generated plan has a stable,
shareable link and downloads need no server-side session state — the generator
is deterministic, so the same URL always rebuilds the same plan.

    python scripts/run_webapp.py         # then open http://127.0.0.1:5000
"""

from html import escape
from urllib.parse import urlencode

from flask import Flask, Response, redirect, request, url_for

from src.plan_export import _CSS, to_csv, to_html, to_json, to_markdown
from src.plan_generator import generate_plan
from src.questionnaire import (
    EQUIPMENT_PRESETS,
    QUESTIONS,
    Question,
    ValidationError,
    parse_intake,
)

MULTI_KEYS = frozenset({"equipment", "limitations"})

DOWNLOADS = {
    "md": ("text/markdown; charset=utf-8", "md", to_markdown),
    "json": ("application/json; charset=utf-8", "json", to_json),
    "csv": ("text/csv; charset=utf-8", "csv", to_csv),
    "html": ("text/html; charset=utf-8", "html", to_html),
}

_FORM_CSS = """
form { max-width: 44rem; }
fieldset { border: 1px solid var(--line); border-radius: .7rem; margin: 0 0 1rem;
  padding: 1rem 1.1rem; }
legend { font-weight: 600; padding: 0 .4rem; }
.help { color: var(--muted); font-size: .85rem; margin: .1rem 0 .7rem; }
input[type=text], input[type=number], input[type=date] {
  font: inherit; padding: .5rem .6rem; border: 1px solid var(--line);
  border-radius: .4rem; background: var(--bg); color: var(--fg); width: 14rem; }
.opts { display: grid; gap: .35rem; }
.opt { display: flex; gap: .55rem; align-items: flex-start; font-size: .95rem; }
.opt input { margin-top: .25rem; }
button { font: inherit; font-weight: 600; padding: .7rem 1.4rem; border: none;
  border-radius: .5rem; background: var(--accent); color: #fff; cursor: pointer; }
button.ghost { background: transparent; color: var(--accent);
  border: 1px solid var(--accent); padding: .45rem .9rem; font-size: .9rem; }
.err { color: #c0392b; font-size: .87rem; margin: .3rem 0 0; font-weight: 600; }
.presets { display: flex; flex-wrap: wrap; gap: .4rem; margin-bottom: .7rem; }
.presets button { background: var(--card); color: var(--fg);
  border: 1px solid var(--line); padding: .3rem .7rem; font-size: .82rem;
  font-weight: 500; }
.actions { display: flex; flex-wrap: wrap; gap: .6rem; align-items: center;
  margin: 1.5rem 0; }
.actions a { text-decoration: none; }
@media print { .actions, .backlink { display: none; } }
"""

_PRESET_SCRIPT = """
function applyPreset(name) {
  var presets = %s;
  var boxes = document.querySelectorAll('input[name="equipment"]');
  for (var i = 0; i < boxes.length; i++) {
    boxes[i].checked = presets[name].indexOf(boxes[i].value) !== -1;
  }
}
"""


def _page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>{_CSS}{_FORM_CSS}</style>
</head>
<body><div class="wrap">{body}</div></body>
</html>"""


def _render_field(question: Question, values: dict, errors: dict) -> str:
    key = question.key
    current = values.get(key, question.default)
    error = errors.get(key)
    parts = [f"<fieldset><legend>{escape(question.prompt)}</legend>"]
    if question.help_text:
        parts.append(f'<p class="help">{escape(question.help_text)}</p>')

    if question.kind in ("text", "date"):
        input_type = "date" if question.kind == "date" else "text"
        parts.append(
            f'<input type="{input_type}" name="{key}" '
            f'value="{escape(str(current or ""))}">'
        )
    elif question.kind == "int":
        bounds = ""
        if question.min_value is not None:
            bounds += f' min="{question.min_value}"'
        if question.max_value is not None:
            bounds += f' max="{question.max_value}"'
        parts.append(
            f'<input type="number" name="{key}"{bounds} '
            f'value="{escape(str(current or ""))}">'
        )
    elif question.kind == "bool":
        checked = " checked" if str(current).lower() in {"1", "true", "yes", "on"} else ""
        parts.append(
            f'<label class="opt"><input type="checkbox" name="{key}" value="yes"'
            f"{checked}> Yes, keep everything low-impact</label>"
        )
    elif question.kind == "choice":
        options = []
        for value, label in question.choices:
            checked = " checked" if str(current) == value else ""
            options.append(
                f'<label class="opt"><input type="radio" name="{key}" '
                f'value="{escape(value)}"{checked}> {escape(label)}</label>'
            )
        parts.append(f'<div class="opts">{"".join(options)}</div>')
    elif question.kind == "multi":
        selected = set(values.get(key) or [])
        if key == "equipment":
            buttons = "".join(
                f'<button type="button" onclick="applyPreset(\'{name}\')">'
                f"{escape(name.replace('_', ' ').title())}</button>"
                for name in EQUIPMENT_PRESETS
            )
            parts.append(f'<div class="presets">{buttons}</div>')
        options = []
        for value, label in question.choices:
            checked = " checked" if value in selected else ""
            options.append(
                f'<label class="opt"><input type="checkbox" name="{key}" '
                f'value="{escape(value)}"{checked}> {escape(label)}</label>'
            )
        parts.append(f'<div class="opts">{"".join(options)}</div>')

    if error:
        parts.append(f'<p class="err">{escape(error)}</p>')
    parts.append("</fieldset>")
    return "".join(parts)


def _form_page(values: dict, errors: dict) -> str:
    import json as _json

    fields = "".join(_render_field(q, values, errors) for q in QUESTIONS)
    banner = ""
    if errors:
        banner = (
            '<p class="err">Some answers need fixing — see the highlighted '
            "questions below.</p>"
        )
    body = f"""
<h1>Build your 90-day plan</h1>
<p class="sub">Eleven questions. You get a complete 13-week programme —
every session, every set, every rep — built around your goal, your schedule,
your equipment, and anything you need to train around.</p>
{banner}
<form method="post" action="{url_for('submit')}">
  {fields}
  <div class="actions"><button type="submit">Generate my 90-day plan</button></div>
</form>
<script>{_PRESET_SCRIPT % _json.dumps(EQUIPMENT_PRESETS)}</script>
"""
    return _page("Build your 90-day plan", body)


def _collect(source) -> dict:
    """Pull questionnaire answers out of a form or query string."""
    values: dict = {}
    for question in QUESTIONS:
        if question.key in MULTI_KEYS:
            values[question.key] = source.getlist(question.key)
        else:
            values[question.key] = source.get(question.key, "")
    return values


def _query(values: dict) -> str:
    pairs = []
    for key, value in values.items():
        if isinstance(value, list):
            pairs.extend((key, v) for v in value)
        elif value not in (None, ""):
            pairs.append((key, value))
    return urlencode(pairs)


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        return _form_page(_collect(request.args), {})

    @app.post("/")
    def submit():
        values = _collect(request.form)
        try:
            parse_intake(values)
        except ValidationError as error:
            return _form_page(values, error.errors), 400
        return redirect(f"{url_for('plan')}?{_query(values)}")

    @app.get("/plan")
    def plan():
        values = _collect(request.args)
        try:
            intake = parse_intake(values)
        except ValidationError as error:
            return _form_page(values, error.errors), 400

        built = generate_plan(intake)
        query = _query(values)
        buttons = "".join(
            f'<a href="{url_for("download", fmt=fmt)}?{query}">'
            f'<button class="ghost" type="button">Download .{fmt}</button></a>'
            for fmt in DOWNLOADS
        )
        body = f"""
<p class="backlink"><a href="{url_for('index')}?{query}">&larr; Change my answers</a></p>
<div class="actions">{buttons}
  <button class="ghost" type="button" onclick="window.print()">Print</button>
</div>
{to_html(built, standalone=False)}
"""
        return _page(f"90-Day Plan — {intake.name}", body)

    @app.get("/plan.<fmt>")
    def download(fmt: str):
        if fmt not in DOWNLOADS:
            return _page("Not found", "<h1>Unknown format</h1>"), 404
        values = _collect(request.args)
        try:
            intake = parse_intake(values)
        except ValidationError as error:
            return _form_page(values, error.errors), 400

        mimetype, extension, render = DOWNLOADS[fmt]
        slug = "".join(
            c if c.isalnum() else "-" for c in intake.name.lower()
        ).strip("-") or "plan"
        filename = f"{slug}-90-day-{intake.start_date.isoformat()}.{extension}"
        return Response(
            render(generate_plan(intake)),
            mimetype=mimetype,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    app.run(host="127.0.0.1", port=5000, debug=True)
