"""Build the retrieval knowledge base.

Every document in here is assembled from something that exists: the module
lexicon mined from the feed, the grade and ticket tables, and the Scope of Work
lines from the brief. Nothing is a paraphrase of a syllabus we do not have.

There is no Sprints syllabus document in the starter assets. That is a real gap
for a retrieval system, and the report lists it under limitations. What the
agent can do with what exists is answer questions about a named module, its
sprint, when it was taught, how the cohort performed on that week, and what
learners complain about, which covers the repetitive curriculum questions the
client described.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict

from ..config import DB_PATH, LEXICON_JSON
from ..db.connection import fetch_all


@dataclass
class Document:
    doc_id: str
    module_name: str | None
    sprint_no: int | None
    week_no: int | None
    text: str

    def as_dict(self) -> dict:
        return asdict(self)


def build_documents() -> list[Document]:
    lexicon = json.loads(LEXICON_JSON.read_text(encoding="utf-8"))
    modules = lexicon["modules"]

    module_stats = {
        row["module_name"]: row
        for row in fetch_all(
            """
            SELECT m.module_name,
                   COUNT(p.post_id) AS posts,
                   ROUND(AVG(t.sentiment_polarity), 3) AS mean_polarity,
                   SUM(CASE WHEN t.routed_to = 'human_operator' THEN 1 ELSE 0 END) AS escalations
            FROM modules m
            LEFT JOIN forum_posts p ON p.mentioned_module = m.module_name
            LEFT JOIN support_tickets t ON t.learner_id = p.learner_id AND t.raw_text = p.body
            GROUP BY m.module_name
            """,
            path=DB_PATH,
        )
    }
    week_scores = {
        row["week_no"]: row
        for row in fetch_all(
            """
            SELECT a.week_no, COUNT(g.score) AS graded, ROUND(AVG(g.score), 2) AS mean_score,
                   ROUND(MIN(g.score), 1) AS min_score, ROUND(MAX(g.score), 1) AS max_score
            FROM grades g JOIN assessments a ON a.assessment_id = g.assessment_id
            WHERE a.kind = 'quiz' GROUP BY a.week_no
            """,
            path=DB_PATH,
        )
    }

    documents: list[Document] = []
    for module in modules:
        stats = module_stats.get(module["module_name"], {})
        scores = week_scores.get(module["week_no"], {})
        text = (
            f"{module['module_name']} is taught in sprint {module['sprint_no']}, week {module['week_no']}, "
            f"as a {module['modality']}. "
            f"The session most often referenced by learners is dated {module['most_mentioned_date']}. "
            f"It appears in {stats.get('posts', 0)} forum posts with a mean sentiment of "
            f"{stats.get('mean_polarity', 0)} and {stats.get('escalations', 0)} escalations to a human operator. "
            f"The week {module['week_no']} quiz was sat by {scores.get('graded', 0)} learners, "
            f"mean score {scores.get('mean_score')}, range {scores.get('min_score')} to {scores.get('max_score')}."
        )
        documents.append(
            Document(
                doc_id=f"module:{module['module_name']}",
                module_name=module["module_name"],
                sprint_no=module["sprint_no"],
                week_no=module["week_no"],
                text=text,
            )
        )

    documents.append(
        Document(
            doc_id="policy:escalation",
            module_name=None,
            sprint_no=None,
            week_no=None,
            text=(
                "Escalation policy. A query goes to a human operator when the learner uses language that "
                "signals leaving, when sentiment is strongly negative, or when a negative query also reports "
                "a blocked task. Everything else with a named module goes to the teaching assistant queue. "
                "A query with no module and neutral sentiment is answered from the self serve knowledge base."
            ),
        )
    )
    documents.append(
        Document(
            doc_id="policy:assessment",
            module_name=None,
            sprint_no=None,
            week_no=None,
            text=(
                "Assessment policy. Each weekly quiz carries 100 points and is graded out of 100. "
                "The final project closes the track in week 5. A missing quiz score means the learner did "
                "not sit that quiz, and it is not treated as a zero when risk is scored."
            ),
        )
    )
    return documents


def write_knowledge_base(path=None) -> list[Document]:
    from ..config import DATA_DIR

    documents = build_documents()
    target = path or (DATA_DIR / "knowledge_base.json")
    target.write_text(
        json.dumps([d.as_dict() for d in documents], indent=2), encoding="utf-8"
    )
    return documents
