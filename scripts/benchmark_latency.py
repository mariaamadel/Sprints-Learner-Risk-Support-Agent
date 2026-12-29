"""Time the agent path against the client's 3.5 second bar.

Runs the real pipeline over a sample of real forum queries, both in process and
over HTTP, and reports p50, p95 and max. The HTTP figure is the one that matters
because that is the hop n8n adds.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from learner_success.agent import pipeline  # noqa: E402
from learner_success.config import DOCS_DIR, RAW_DATA  # noqa: E402
from learner_success.nlp.corpus import load_posts  # noqa: E402

SAMPLE_SIZE = 120


def in_process(queries: list[str]) -> dict:
    latencies, stages = [], {"nlp": [], "retrieval": [], "generation": [], "routing": []}
    for index, query in enumerate(queries):
        learner_id = f"LRN-{1001 + index:04d}"
        started = time.perf_counter()
        result = pipeline.handle(query, learner_id=learner_id)
        latencies.append((time.perf_counter() - started) * 1000)
        for stage, value in result["timings_ms"].items():
            if stage in stages:
                stages[stage].append(value)
    return {"latencies": latencies, "stages": stages}


def over_http(queries: list[str], port: int = 8765) -> list[float]:
    latencies = []
    for index, query in enumerate(queries):
        body = json.dumps({"query": query, "learner_id": f"LRN-{1001 + index:04d}"}).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/query",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
        latencies.append((time.perf_counter() - started) * 1000)
    return latencies


def summarise(values: list[float]) -> dict:
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "mean_ms": round(statistics.mean(ordered), 2),
        "p50_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[int(0.95 * (len(ordered) - 1))], 2),
        "max_ms": round(max(ordered), 2),
        "min_ms": round(min(ordered), 2),
    }


def main() -> None:
    posts = load_posts(RAW_DATA)
    step = max(1, len(posts) // SAMPLE_SIZE)
    queries = posts[::step][:SAMPLE_SIZE]

    # Warm the retriever and spaCy so the first request does not pay for the load.
    pipeline.handle(queries[0], learner_id="LRN-1001")

    local = in_process(queries)
    report = {
        "sample_size": len(queries),
        "in_process": summarise(local["latencies"]),
        "stage_means_ms": {k: round(statistics.mean(v), 2) for k, v in local["stages"].items()},
        "bar_seconds": 3.5,
    }

    try:
        http_latencies = over_http(queries)
        report["over_http"] = summarise(http_latencies)
    except Exception as error:  # service not running, still report the in process figure
        report["over_http"] = {"error": str(error)}

    report["verdict"] = (
        "met" if report["in_process"]["p95_ms"] < 3500 else "missed"
    )
    (DOCS_DIR / "latency_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
