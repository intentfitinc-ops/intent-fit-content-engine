import csv
import io
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.plan_export import to_csv, to_html, to_json, to_markdown
from src.plan_generator import generate_plan
from src.programming import TOTAL_DAYS
from src.questionnaire import parse_intake

ANSWERS = {
    "name": "Export Tester",
    "age": 41,
    "goal": "fat_loss",
    "experience": 2,
    "days_per_week": 4,
    "session_minutes": 50,
    "equipment": "home_gym",
    "limitations": ["knee"],
    "start_date": "2026-02-02",
}


@pytest.fixture(scope="module")
def plan():
    return generate_plan(parse_intake(ANSWERS))


def test_json_is_valid_and_carries_every_day(plan):
    data = json.loads(to_json(plan))
    assert len(data["days"]) == TOTAL_DAYS
    assert data["intake"]["goal"] == "fat_loss"
    assert data["summary"]["training_sessions"] > 0
    assert len(data["blocks"]) == 4
    session = next(d["session"] for d in data["days"] if d["session"])
    assert session["exercises"][0]["exercise_id"]
    assert session["exercises"][0]["detail"]


def test_json_is_reusable_as_questionnaire_answers(plan):
    """The exported intake must be able to regenerate the same plan."""
    data = json.loads(to_json(plan))
    assert generate_plan(parse_intake(data["intake"])).to_dict() == plan.to_dict()


def test_markdown_covers_all_ninety_days_and_thirteen_weeks(plan):
    text = to_markdown(plan)
    for day in range(1, TOTAL_DAYS + 1):
        assert re.search(rf"Day {day} ·", text), f"day {day} missing"
    for week in range(1, 14):
        assert f"## Week {week} —" in text, f"week {week} missing"
    assert "(deload)" in text
    assert "(retest)" in text
    assert "not medical advice" in text


def test_markdown_tables_are_well_formed(plan):
    for line in to_markdown(plan).splitlines():
        if line.startswith("| ") and "---" not in line and line.count("|") > 2:
            assert line.rstrip().endswith("|"), line


def test_csv_has_one_row_per_exercise_plus_rest_days(plan):
    rows = list(csv.DictReader(io.StringIO(to_csv(plan))))
    expected = sum(
        len(d.session.exercises) if d.kind == "training" else 1 for d in plan.days
    )
    assert len(rows) == expected
    assert {r["day"] for r in rows} == {str(i) for i in range(1, TOTAL_DAYS + 1)}
    working = [r for r in rows if r["day_type"] == "training" and r["sets"]]
    assert working
    for row in working:
        assert int(row["sets"]) >= 1
        assert int(row["rep_low"]) <= int(row["rep_high"])
        assert row["prescription"]


def test_html_is_a_complete_standalone_document(plan):
    html = to_html(plan)
    assert html.startswith("<!doctype html>")
    assert html.rstrip().endswith("</html>")
    assert "<style>" in html and "http://" not in html and "https://" not in html
    assert html.count("<section") == html.count("</section>")
    assert "Export Tester" in html


def test_html_fragment_mode_omits_the_page_shell(plan):
    fragment = to_html(plan, standalone=False)
    assert not fragment.startswith("<!doctype")
    assert "<style>" not in fragment
    assert 'class="wrap"' in fragment


def test_html_escapes_anything_the_person_typed():
    hostile = generate_plan(parse_intake(
        ANSWERS | {"name": '<script>alert("xss")</script>'}
    ))
    html = to_html(hostile)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_every_prescribed_exercise_reaches_all_four_formats(plan):
    day = next(d for d in plan.training_days)
    names = [e.name for e in day.session.exercises]
    markdown, html, csv_text, js = (
        to_markdown(plan), to_html(plan), to_csv(plan), to_json(plan)
    )
    for name in names:
        assert name in markdown, name
        assert name in csv_text, name
        assert name in js, name
        assert name in html or name.replace("'", "&#x27;") in html, name


def test_supersets_are_labelled_for_the_reader(plan):
    paired = [
        e for d in plan.training_days for e in d.session.exercises
        if e.superset_group is not None
    ]
    if not paired:
        pytest.skip("this profile's sessions fit without supersets")
    assert "Superset with" in to_markdown(plan)
    assert "Superset with" in to_html(plan)
