"""One command to rebuild every derived artefact from the raw csv."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("mine the module lexicon", ["scripts/mine_lexicon.py"]),
    ("curate and merge the lexicon", ["scripts/build_lexicon.py"]),
    ("clean, impute and build features", ["-m", "learner_success.ml.features"]),
    ("build the database", ["-m", "learner_success.db.build"]),
    ("train the risk classifier", ["-m", "learner_success.ml.train_risk"]),
    ("train the LSTM", ["-m", "learner_success.ml.train_sequence"]),
    ("train Word2Vec and FastText", ["-m", "learner_success.nlp.embeddings"]),
    ("generate the n8n workflow", ["scripts/build_n8n_workflow.py"]),
    ("run the SQL queries", ["scripts/run_sql_queries.py"]),
    ("benchmark latency", ["scripts/benchmark_latency.py"]),
]


def main() -> None:
    env = {"PYTHONPATH": str(ROOT / "src")}
    for label, args in STEPS:
        print(f"\n=== {label}")
        command = [sys.executable] + args
        result = subprocess.run(command, cwd=ROOT, env={**__import__("os").environ, **env})
        if result.returncode != 0:
            raise SystemExit(f"step failed: {label}")
    print("\nall steps finished")


if __name__ == "__main__":
    main()
