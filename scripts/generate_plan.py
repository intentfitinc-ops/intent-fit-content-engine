#!/usr/bin/env python3
"""Generate a customised 90-day training plan from the command line.

    # Answer the questions interactively, write every format to ./plans
    python scripts/generate_plan.py

    # Non-interactive, from a saved answer file
    python scripts/generate_plan.py --answers examples/intake_example.json \
        --format html --out plans

    # Print Markdown to stdout
    python scripts/generate_plan.py --answers answers.json --format md --stdout
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.plan_export import to_csv, to_html, to_json, to_markdown
from src.plan_generator import generate_plan
from src.questionnaire import (
    EQUIPMENT_PRESETS,
    QUESTIONS,
    Question,
    ValidationError,
    parse_intake,
)

FORMATS = {
    "md": ("md", to_markdown),
    "html": ("html", to_html),
    "json": ("json", to_json),
    "csv": ("csv", to_csv),
}


def _prompt(question: Question) -> str:
    """Ask one question until the answer is at least the right shape."""
    print(f"\n{question.prompt}")
    if question.help_text:
        print(f"  ({question.help_text})")

    if question.kind == "choice":
        for value, label in question.choices:
            print(f"  [{value}] {label}")
    elif question.kind == "multi":
        for value, label in question.choices:
            print(f"  - {value}: {label}")
        presets = ", ".join(EQUIPMENT_PRESETS) if question.key == "equipment" else ""
        if presets:
            print(f"  Shortcuts: {presets}")
        print("  Enter a comma-separated list, or blank for none.")
    elif question.kind == "bool":
        print("  y / n")

    suffix = f" [{question.default}]" if question.default else ""
    answer = input(f"> {suffix} ".rstrip() + " ").strip()
    if not answer and question.default:
        return question.default
    return answer


def collect_answers_interactively() -> dict:
    print("=" * 66)
    print(" 90-DAY PLAN BUILDER — answer 11 questions, get a full programme")
    print("=" * 66)
    answers: dict = {}
    for question in QUESTIONS:
        while True:
            answers[question.key] = _prompt(question)
            try:
                parse_intake(answers)  # full validation once everything is in
                break
            except ValidationError as error:
                if question.key in error.errors:
                    print(f"  !! {question.prompt} {error.errors[question.key]}")
                    continue
                break  # a later question is still unanswered; keep going
    return answers


def _write(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    print(f"  wrote {path}  ({len(content):,} chars)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a customised 90-day training plan.",
    )
    parser.add_argument(
        "--answers", type=Path,
        help="JSON file of questionnaire answers. Omit to answer interactively.",
    )
    parser.add_argument(
        "--format", choices=[*FORMATS, "all"], default="all",
        help="Output format (default: all four).",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("plans"),
        help="Directory to write the plan into (default: ./plans).",
    )
    parser.add_argument(
        "--stdout", action="store_true",
        help="Print to stdout instead of writing files. Requires a single --format.",
    )
    args = parser.parse_args()

    if args.answers:
        try:
            raw = json.loads(args.answers.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            print(f"Could not read answers from {args.answers}: {error}", file=sys.stderr)
            return 2
    else:
        raw = collect_answers_interactively()

    try:
        intake = parse_intake(raw)
    except ValidationError as error:
        print("Those answers can't be used yet:", file=sys.stderr)
        for field, message in error.errors.items():
            print(f"  - {field}: {message}", file=sys.stderr)
        return 2

    plan = generate_plan(intake)

    if args.stdout:
        if args.format == "all":
            print("--stdout needs a single --format (md, html, json, or csv).",
                  file=sys.stderr)
            return 2
        try:
            print(FORMATS[args.format][1](plan))
        except BrokenPipeError:
            # Someone piped us into `head` or `less` and closed the pipe early.
            # Redirect stdout to devnull so the interpreter's flush at exit
            # doesn't print a second error on the way out.
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0

    formats = list(FORMATS) if args.format == "all" else [args.format]
    args.out.mkdir(parents=True, exist_ok=True)
    slug = "".join(
        c if c.isalnum() else "-" for c in intake.name.lower()
    ).strip("-") or "plan"
    stem = f"{slug}-90-day-{intake.start_date.isoformat()}"

    s = plan.summary
    print(f"\n90-day plan for {intake.name}: {s['goal']}")
    print(f"  {s['split']}")
    print(f"  {s['training_sessions']} sessions · {s['rest_days']} rest days · "
          f"~{s['avg_session_minutes']} min each · {s['distinct_exercises']} exercises")
    print(f"  {s['start_date']} → {s['end_date']}\n")

    for key in formats:
        extension, render = FORMATS[key]
        _write(args.out / f"{stem}.{extension}", render(plan))

    print("\nOpen the .html file in a browser to read or print it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
