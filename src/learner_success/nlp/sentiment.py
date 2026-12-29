"""TextBlob sentiment, plus the escalation rule the agent routes on.

TextBlob's pattern analyser returns polarity in [-1, 1] and subjectivity in
[0, 1]. Polarity alone is a blunt instrument on short support text: "I cannot
keep up since the gradient descent module" scores mildly negative, and so does
"the wifi dropped". So the router combines polarity with a small list of
phrases that mark a learner who is about to leave. That list is written out
below so it can be reviewed and changed.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from textblob import TextBlob

# Phrases that mark a learner at the edge of leaving, taken from the vocabulary
# learners actually used in the feed. Matched case-insensitively as substrings.
CHURN_MARKERS = (
    "thinking of quitting",
    "dropping out",
    "completely lost",
    "cannot keep up",
    "can't keep up",
    "not for me",
    "none of the code",
    "support has not answered",
    "lost my laptop",
    "worst experience",
    "failed the quiz",
    "too fast",
)

# Phrases that mark a blocked learner who still wants to continue.
BLOCKED_MARKERS = (
    "is there a recording",
    "missed",
    "submission link",
    "how many attempts",
    "extension",
    "crashed",
    "not working",
    "failing",
)

NEGATIVE_THRESHOLD = -0.1


@dataclass
class SentimentResult:
    polarity: float
    subjectivity: float
    label: str
    churn_markers: list[str]
    blocked_markers: list[str]

    def as_dict(self) -> dict:
        return asdict(self)


def analyse(text: str) -> SentimentResult:
    blob = TextBlob(text)
    polarity = round(float(blob.sentiment.polarity), 4)
    subjectivity = round(float(blob.sentiment.subjectivity), 4)
    low = text.lower()
    churn = [m for m in CHURN_MARKERS if m in low]
    blocked = [m for m in BLOCKED_MARKERS if m in low]
    if polarity <= NEGATIVE_THRESHOLD:
        label = "negative"
    elif polarity >= 0.1:
        label = "positive"
    else:
        label = "neutral"
    return SentimentResult(polarity, subjectivity, label, churn, blocked)


def needs_human(result: SentimentResult) -> tuple[bool, str | None]:
    """The escalation decision. Returns (escalate, reason)."""
    if result.churn_markers:
        return True, "churn_signal:" + result.churn_markers[0]
    if result.label == "negative" and result.polarity <= -0.35:
        return True, "strongly_negative_sentiment"
    if result.label == "negative" and result.blocked_markers:
        return True, "negative_and_blocked"
    return False, None
