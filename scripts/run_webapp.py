#!/usr/bin/env python3
"""Serve the questionnaire and plan builder locally.

    python scripts/run_webapp.py            # http://127.0.0.1:5000
    python scripts/run_webapp.py --port 8080 --host 0.0.0.0
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.webapp import create_app


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the 90-day plan builder.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    print(f"Questionnaire running at http://{args.host}:{args.port}")
    create_app().run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
