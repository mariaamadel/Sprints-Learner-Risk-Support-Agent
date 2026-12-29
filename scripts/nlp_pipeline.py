"""Run the Sprint 4 NLP stack over a query or over the whole feed.

    python scripts/nlp_pipeline.py --query "slides for SQL Advanced joins from Oct 12"
    python scripts/nlp_pipeline.py --all
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learner_success.agent import pipeline  # noqa: E402
from learner_success.nlp.corpus import load_posts  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default=None)
    parser.add_argument("--learner-id", default=None)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if args.all:
        posts = load_posts()
        counts: dict[str, int] = {}
        for post in posts:
            decision = pipeline.route(
                pipeline.extract(post)["sentiment"],
                pipeline.extract(post)["entities"],
                None,
            )
            counts[decision["destination"]] = counts.get(decision["destination"], 0) + 1
        print(json.dumps(counts, indent=2))
        return

    query = args.query or (
        "I missed the LSTM forget gates session on Nov 9 and I cannot keep up. "
        "Is there a recording?"
    )
    print(json.dumps(pipeline.handle(query, learner_id=args.learner_id), indent=2, default=str))


if __name__ == "__main__":
    main()
