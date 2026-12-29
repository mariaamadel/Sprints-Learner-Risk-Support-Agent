"""Execute every query in database/setup_and_queries.sql and print the results.

Split on the Q-number comment headers so each query can be reported separately.
Results are also written to docs/sql_query_results.md so the report and the
demo can quote real output rather than a description of it.
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from learner_success.config import DB_PATH, DOCS_DIR  # noqa: E402

SQL_FILE = ROOT / "database" / "setup_and_queries.sql"


def split_queries(text: str) -> list[tuple[str, str]]:
    blocks = re.split(r"\n-- (Q\d+\.[^\n]*)", text)
    queries = []
    for i in range(1, len(blocks), 2):
        title = blocks[i].strip()
        body = blocks[i + 1]
        statement = body.split(";")[0].strip()
        if statement:
            queries.append((title, statement))
    return queries


def main() -> None:
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    queries = split_queries(SQL_FILE.read_text(encoding="utf-8"))
    lines = ["# SQL query results", "", f"Database: database/sprints.db, {len(queries)} queries.", ""]
    for title, statement in queries:
        rows = connection.execute(statement).fetchall()
        lines.append(f"## {title}")
        lines.append("")
        if not rows:
            lines.append("_no rows_")
            lines.append("")
            continue
        headers = rows[0].keys()
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join("---" for _ in headers) + "|")
        for row in rows[:12]:
            lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
        if len(rows) > 12:
            lines.append(f"\n_{len(rows)} rows, first 12 shown._")
        lines.append("")
        print(f"{title}  ->  {len(rows)} rows")
    (DOCS_DIR / "sql_query_results.md").write_text("\n".join(lines), encoding="utf-8")
    connection.close()
    print(f"written to {DOCS_DIR / 'sql_query_results.md'}")


if __name__ == "__main__":
    main()
