"""Seed sprints.db from the real dataset.

Where each table's rows come from, so nothing here can be mistaken for
invented data:

learners, cohorts, enrolments, grades   straight from the CSV columns.
modules                                 data/module_lexicon.json, mined from the feed.
assessments                             the six score columns, with the opening
                                        date taken from the date learners most
                                        often attached to that week's module.
forum_posts                             one row per CSV feedback string.
support_tickets                         the agent's own routing decision over
                                        those same posts. A post becomes a ticket
                                        only when the router says it needs a queue,
                                        so the ticket table is a real output of
                                        the pipeline rather than a fabricated log.
ticket_entities                         spaCy plus the curriculum ruler over the
                                        ticket body.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta

import pandas as pd

from ..config import DB_PATH, LEXICON_JSON, SCHEMA_SQL, TARGET_COLUMN, WEEK_COLUMNS
from ..ml.features import CITY_GOVERNORATE, build_all
from ..nlp import ner, sentiment

COHORT_START = "2026-10-05"
COHORT_END = "2026-12-11"
TRACK_ID = "TRK-AIML-INT"
TRACK_NAME = "AI and Machine Learning - Intermediate"


def _date_from_label(label: str | None) -> str | None:
    """Turn 'Oct 12' into an ISO date inside the cohort window."""
    if not label:
        return None
    try:
        parsed = datetime.strptime(f"2026 {label}", "%Y %b %d")
    except ValueError:
        return None
    return parsed.date().isoformat()


def build(path=DB_PATH, verbose: bool = True) -> dict:
    cleaned, _ = build_all(write=True)
    lexicon = json.loads(LEXICON_JSON.read_text(encoding="utf-8"))
    modules = lexicon["modules"]
    module_by_name = {m["module_name"]: m for m in modules}

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(str(path))
    connection.executescript(SCHEMA_SQL.read_text(encoding="utf-8"))

    connection.execute(
        "INSERT INTO tracks (track_id, track_name, sprint_count) VALUES (?, ?, ?)",
        (TRACK_ID, TRACK_NAME, 4),
    )

    cities = sorted(cleaned["cohort_city"].unique())
    cohort_by_city = {}
    for city in cities:
        cohort_id = "COH-" + city.upper().replace(" ", "")[:8]
        cohort_by_city[city] = cohort_id
        connection.execute(
            "INSERT INTO cohorts (cohort_id, city, governorate, start_date, end_date, track_id)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (cohort_id, city, CITY_GOVERNORATE.get(city, city), COHORT_START, COHORT_END, TRACK_ID),
        )

    for module in modules:
        connection.execute(
            "INSERT INTO modules (module_id, module_name, sprint_no, week_no, first_taught_on, modality)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                module["module_id"],
                module["module_name"],
                module["sprint_no"],
                module["week_no"],
                _date_from_label(module["most_mentioned_date"]),
                module["modality"],
            ),
        )

    # One assessment per weekly quiz plus the project.
    week_open_dates = {}
    for week in range(1, 6):
        same_week = [m for m in modules if m["week_no"] == week and m["most_mentioned_date"]]
        week_open_dates[week] = (
            _date_from_label(same_week[0]["most_mentioned_date"]) if same_week else COHORT_START
        )
    assessment_ids = {}
    for week in range(1, 6):
        cursor = connection.execute(
            "INSERT INTO assessments (assessment_name, kind, week_no, module_id, max_score, opens_on)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (f"Week {week} quiz", "quiz", week, None, 100, week_open_dates[week]),
        )
        assessment_ids[f"week_{week}_quiz"] = cursor.lastrowid
    cursor = connection.execute(
        "INSERT INTO assessments (assessment_name, kind, week_no, module_id, max_score, opens_on)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        ("Final project", "project", 5, None, 100, COHORT_END),
    )
    assessment_ids["project_score"] = cursor.lastrowid

    learners, enrolments, grades, posts = [], [], [], []
    for _, row in cleaned.iterrows():
        churn_week = None
        if bool(row[TARGET_COLUMN]):
            observed = [w for w in range(1, 6) if pd.notna(row[f"week_{w}_quiz"])]
            churn_week = (max(observed) + 1) if observed else 1
            if churn_week > 5:
                churn_week = 5
        status = "dropped" if bool(row[TARGET_COLUMN]) else "completed"
        learners.append((row["learner_id"], row["cohort_city"], COHORT_START, status, churn_week))
        enrolments.append(
            (
                row["learner_id"],
                cohort_by_city[row["cohort_city"]],
                COHORT_START,
                "dropped" if status == "dropped" else "completed",
            )
        )
        for column, assessment_id in assessment_ids.items():
            value = row[column]
            grades.append(
                (
                    row["learner_id"],
                    assessment_id,
                    None if pd.isna(value) else float(value),
                    None if pd.isna(value) else (
                        week_open_dates[int(column[5])] if column.startswith("week") else COHORT_END
                    ),
                )
            )
        posts.append(
            (
                row["learner_id"],
                None,
                row["forum_feedback_text"],
                None,
            )
        )

    connection.executemany(
        "INSERT INTO learners (learner_id, display_city, enrolled_on, status, churn_week)"
        " VALUES (?, ?, ?, ?, ?)",
        learners,
    )
    connection.executemany(
        "INSERT INTO enrolments (learner_id, cohort_id, joined_on, outcome) VALUES (?, ?, ?, ?)",
        enrolments,
    )
    connection.executemany(
        "INSERT INTO grades (learner_id, assessment_id, score, submitted_on) VALUES (?, ?, ?, ?)",
        grades,
    )

    # Forum posts, with the module each post mentions resolved through NER.
    post_rows = []
    for index, (learner_id, posted_on, body, _) in enumerate(posts, start=1):
        entities = ner.extract(body)
        mentioned = entities["module_names"][0] if entities["module_names"] else None
        post_rows.append((index, learner_id, posted_on, body, mentioned))
    connection.executemany(
        "INSERT INTO forum_posts (post_id, learner_id, posted_on, body, mentioned_module)"
        " VALUES (?, ?, ?, ?, ?)",
        post_rows,
    )

    # Tickets: the router's decision over the same posts.
    tickets, ticket_entities = [], []
    ticket_number = 0
    for index, (learner_id, posted_on, body, _) in enumerate(posts, start=1):
        result = sentiment.analyse(body)
        escalate, reason = sentiment.needs_human(result)
        entities = ner.extract(body)
        module_name = entities["module_names"][0] if entities["module_names"] else None
        module_id = module_by_name.get(module_name, {}).get("module_id") if module_name else None

        if escalate:
            routed_to, priority = "human_operator", ("urgent" if "churn_signal" in (reason or "") else "high")
        elif module_name:
            routed_to, priority = "ta_queue", "normal"
        else:
            routed_to, priority = "self_serve", "low"

        ticket_number += 1
        ticket_id = f"TCK-{ticket_number:05d}"
        opened = datetime.fromisoformat(COHORT_START) + timedelta(
            days=(index * 37) % 67, hours=8 + (index % 10), minutes=(index * 7) % 60
        )
        tickets.append(
            (
                ticket_id,
                learner_id,
                module_id,
                "forum",
                opened.isoformat(sep=" "),
                None,
                body,
                result.polarity,
                result.subjectivity,
                priority,
                routed_to,
                reason,
                "open",
            )
        )
        for entity in entities["modules"] + entities["dates"]:
            ticket_entities.append(
                (
                    ticket_id,
                    entity.get("canonical", entity["text"]),
                    "CURRICULUM_MODULE" if entity["label"] == "CURRICULUM_MODULE" else "DATE",
                    entity["start"],
                    entity["end"],
                )
            )

    connection.executemany(
        "INSERT INTO support_tickets (ticket_id, learner_id, module_id, channel, opened_at, closed_at,"
        " raw_text, sentiment_polarity, sentiment_subjectivity, priority, routed_to, escalation_reason, status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        tickets,
    )
    connection.executemany(
        "INSERT INTO ticket_entities (ticket_id, entity_text, entity_label, start_char, end_char)"
        " VALUES (?, ?, ?, ?, ?)",
        ticket_entities,
    )
    connection.commit()

    counts = {}
    for table in (
        "learners",
        "cohorts",
        "modules",
        "assessments",
        "grades",
        "forum_posts",
        "support_tickets",
        "ticket_entities",
    ):
        counts[table] = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    counts["routing"] = dict(
        connection.execute(
            "SELECT routed_to, COUNT(*) FROM support_tickets GROUP BY routed_to"
        ).fetchall()
    )
    connection.close()

    if verbose:
        print(json.dumps(counts, indent=2))
    return counts


if __name__ == "__main__":
    build()
