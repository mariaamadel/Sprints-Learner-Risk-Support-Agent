"""Answer composition for the RAG step.

There is no OpenAI key in this build, and the brief does not supply one. Rather
than fake a model call, the generator here is extractive and deterministic: it
takes the top retrieved passage, the recognised entities and the learner's own
record, and assembles an answer from them. Every response carries
`generator: "deterministic_extractive_stand_in"` so nobody can mistake it for a
language model output.

What that costs: the answer cannot paraphrase, cannot ask a follow-up and
cannot handle a question the knowledge base does not cover. The escalation
path exists partly to cover that gap. The report says so in the limitations.
"""
from __future__ import annotations

GENERATOR_ID = "deterministic_extractive_stand_in"


def compose(
    query: str,
    hits: list[dict],
    entities: dict,
    learner_context: dict | None = None,
) -> dict:
    module = (entities.get("module_names") or [None])[0]
    dates = entities.get("date_strings") or []
    top = hits[0]["text"] if hits else ""

    opening = "Here is what the curriculum record says."
    if module:
        opening = f"About {module}:"

    parts = [opening]
    if top:
        parts.append(top)

    if dates:
        parts.append(f"You mentioned {', '.join(dates)}. The dates in the feed for this module are listed above.")

    if learner_context and learner_context.get("last_observed_week") is not None:
        parts.append(
            "Your record shows your last graded quiz is week "
            f"{learner_context['last_observed_week']} of 5."
        )

    parts.append(
        "If this does not answer it, reply and the ticket moves to a teaching assistant."
    )

    answer = " ".join(parts)
    grounding = [h["doc_id"] for h in hits[:2]]
    return {
        "answer": answer,
        "generator": GENERATOR_ID,
        "grounding_documents": grounding,
        "confidence": round(min(1.0, sum(h["score"] for h in hits[:2])), 4) if hits else 0.0,
    }
