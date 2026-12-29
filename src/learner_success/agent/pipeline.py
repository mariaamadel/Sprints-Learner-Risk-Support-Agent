"""The end to end agent request path.

This is the code the n8n workflow calls at each hop, and it is also what the
latency benchmark times. Keeping one implementation means the number in the
report is the number the workflow would see, not a separate script written to
look fast.
"""
from __future__ import annotations

import time
import uuid

from ..db.connection import fetch_one
from ..nlp import ner, sentiment
from . import generator, router
from .retriever import get_retriever


def learner_context(learner_id: str | None) -> dict | None:
    if not learner_id:
        return None
    row = fetch_one(
        """
        SELECT l.learner_id, l.display_city, l.status, l.churn_week,
               (SELECT COUNT(*) FROM support_tickets t WHERE t.learner_id = l.learner_id
                 AND t.routed_to = 'human_operator') AS escalations
        FROM learners l WHERE l.learner_id = ?
        """,
        (learner_id,),
    )
    if not row:
        return None
    scores = fetch_one(
        """
        SELECT COUNT(g.score) AS graded, ROUND(AVG(g.score), 2) AS mean_score
        FROM grades g JOIN assessments a ON a.assessment_id = g.assessment_id
        WHERE g.learner_id = ? AND a.kind = 'quiz'
        """,
        (learner_id,),
    )
    row.update(scores or {})
    row["last_observed_week"] = row.get("churn_week")
    row["at_risk"] = bool(row.get("escalations")) or row.get("status") == "dropped"
    return row


def extract(query: str) -> dict:
    return {
        "entities": ner.extract(query),
        "sentiment": sentiment.analyse(query).as_dict(),
    }


def retrieve(query: str, module_hint: str | None = None) -> dict:
    hits = get_retriever().search(query, k=3, module_hint=module_hint)
    return {"hits": [h.__dict__ for h in hits]}


def generate(query: str, hits: list[dict], entities: dict, context: dict | None) -> dict:
    return generator.compose(query, hits, entities, context)


def route(sentiment_payload: dict, entities: dict, context: dict | None) -> dict:
    return router.decide(sentiment_payload, entities, context).as_dict()


def handle(query: str, learner_id: str | None = None, ticket_id: str | None = None) -> dict:
    """Full pipeline in one call. Used by the service and the benchmark."""
    started = time.perf_counter()
    marks: dict[str, float] = {}

    context = learner_context(learner_id)
    marks["context"] = time.perf_counter()

    extraction = extract(query)
    marks["nlp"] = time.perf_counter()

    entities = extraction["entities"]
    module_hint = (entities.get("module_names") or [None])[0]
    retrieval = retrieve(query, module_hint=module_hint)
    marks["retrieval"] = time.perf_counter()

    generation = generate(query, retrieval["hits"], entities, context)
    marks["generation"] = time.perf_counter()

    decision = route(extraction["sentiment"], entities, context)
    marks["routing"] = time.perf_counter()

    timings = {}
    previous = started
    for key, value in marks.items():
        timings[key] = round((value - previous) * 1000, 2)
        previous = value
    timings["total_ms"] = round((marks["routing"] - started) * 1000, 2)

    return {
        "ticket_id": ticket_id or f"TCK-{uuid.uuid4().hex[:8].upper()}",
        "learner_id": learner_id,
        "query": query,
        "entities": {
            "modules": entities["module_names"],
            "dates": entities["date_strings"],
            "all": entities["other_entities"],
        },
        "sentiment": extraction["sentiment"],
        "retrieved": retrieval["hits"],
        "answer": generation,
        "route": decision,
        "learner_context": context,
        "timings_ms": timings,
    }
