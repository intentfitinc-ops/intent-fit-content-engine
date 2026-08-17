import json
import os
import sys
from urllib.parse import parse_qs, urlparse

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.questionnaire import ALL_EQUIPMENT, QUESTIONS
from src.webapp import create_app

FORM = {
    "name": "Web Tester",
    "age": "29",
    "goal": "fat_loss",
    "experience": "1",
    "days_per_week": "3",
    "session_minutes": "45",
    "equipment": ["dumbbells", "bench"],
    "limitations": ["knee"],
    "start_date": "2026-09-01",
}


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_the_form_renders_every_question(client):
    body = client.get("/").get_data(as_text=True)
    assert client.get("/").status_code == 200
    for question in QUESTIONS:
        assert question.prompt in body, question.key
        assert f'name="{question.key}"' in body, question.key


def test_the_form_offers_every_equipment_option(client):
    body = client.get("/").get_data(as_text=True)
    for tag in ALL_EQUIPMENT:
        assert f'value="{tag}"' in body, tag


def test_submitting_the_form_redirects_to_a_shareable_plan_url(client):
    response = client.post("/", data=FORM)
    assert response.status_code == 302
    location = response.headers["Location"]
    assert urlparse(location).path == "/plan"
    query = parse_qs(urlparse(location).query)
    assert query["goal"] == ["fat_loss"]
    assert sorted(query["equipment"]) == ["bench", "dumbbells"]


def test_the_plan_page_renders_the_whole_programme(client):
    location = client.post("/", data=FORM).headers["Location"]
    body = client.get(location).get_data(as_text=True)
    assert "Web Tester" in body
    assert "Week 1 — Foundation" in body
    assert "Week 13 — Peak &amp; Retest (retest)" in body
    assert "Download .md" in body


def test_bad_answers_come_back_to_the_form_with_field_errors(client):
    response = client.post("/", data={**FORM, "age": "4", "days_per_week": "9"})
    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "must be between 13 and 99" in body
    assert "must be between 2 and 6" in body
    # The answers the person did get right are preserved.
    assert 'value="Web Tester"' in body


def test_visiting_the_plan_url_with_junk_shows_the_form_not_a_crash(client):
    response = client.get("/plan?age=abc&goal=nope")
    assert response.status_code == 400
    assert "need fixing" in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "fmt,mimetype",
    [("md", "text/markdown"), ("json", "application/json"),
     ("csv", "text/csv"), ("html", "text/html")],
)
def test_each_download_returns_a_named_attachment(client, fmt, mimetype):
    query = urlparse(client.post("/", data=FORM).headers["Location"]).query
    response = client.get(f"/plan.{fmt}?{query}")
    assert response.status_code == 200
    assert response.mimetype == mimetype
    disposition = response.headers["Content-Disposition"]
    assert "attachment" in disposition
    assert f"web-tester-90-day-2026-09-01.{fmt}" in disposition
    assert len(response.get_data()) > 1000


def test_the_json_download_is_parseable(client):
    query = urlparse(client.post("/", data=FORM).headers["Location"]).query
    data = json.loads(client.get(f"/plan.json?{query}").get_data(as_text=True))
    assert len(data["days"]) == 90


def test_the_same_url_always_returns_the_same_plan(client):
    query = urlparse(client.post("/", data=FORM).headers["Location"]).query
    first = client.get(f"/plan.json?{query}").get_data()
    second = client.get(f"/plan.json?{query}").get_data()
    assert first == second


def test_unknown_download_format_is_a_404(client):
    assert client.get("/plan.docx?age=30").status_code == 404


def test_health_check(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}
