"""Deliberative routing.

The word "deliberative" in the brief means the agent does not just score
sentiment and branch. It weighs the sentiment against what it recognised and
against the learner's own record, and it records the reason for its decision so
a human can audit the queue.

Decision order, highest first:
  1. churn language            -> human operator, urgent
  2. strongly negative text    -> human operator, high
  3. negative and blocked      -> human operator, high
  4. module recognised         -> teaching assistant queue, normal
  5. nothing recognised        -> self serve, low

Step 4 before 5 is deliberate. A neutral question with a module name is the
repetitive curriculum traffic the client wants off the human desk, so it must
not fall through to self serve just because sentiment was flat.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class RouteDecision:
    destination: str
    priority: str
    reason: str
    human_review_required: bool

    def as_dict(self) -> dict:
        return asdict(self)


def decide(sentiment: dict, entities: dict, learner_context: dict | None = None) -> RouteDecision:
    polarity = float(sentiment.get("polarity", 0.0))
    churn = sentiment.get("churn_markers") or []
    blocked = sentiment.get("blocked_markers") or []
    module = (entities.get("module_names") or [None])[0]

    if churn:
        return RouteDecision(
            "human_operator", "urgent", f"churn_signal:{churn[0]}", True
        )

    if polarity <= -0.35:
        return RouteDecision(
            "human_operator", "high", "strongly_negative_sentiment", True
        )

    if polarity <= -0.1 and blocked:
        return RouteDecision(
            "human_operator", "high", f"negative_and_blocked:{blocked[0]}", True
        )

    if learner_context and learner_context.get("at_risk") and polarity < 0:
        return RouteDecision(
            "human_operator", "high", "at_risk_learner_with_negative_query", True
        )

    if module:
        return RouteDecision(
            "ta_queue", "normal", f"curriculum_question:{module}", False
        )

    return RouteDecision("self_serve", "low", "no_module_recognised", False)
