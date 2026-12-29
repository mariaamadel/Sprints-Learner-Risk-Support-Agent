"""Turn the mined candidates plus the curated list into data/module_lexicon.json.

The curated list is data/curated_modules.txt. Every name in it must appear in
the mined candidate set, so the lexicon cannot contain a module the corpus does
not actually mention. Each kept module also carries the sprint it belongs to,
the week it is taught, the delivery noun learners used for it, and the date
learners most often attached to it.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learner_success.config import DATA_DIR, DOCS_DIR, LEXICON_JSON, RAW_DATA  # noqa: E402
from learner_success.nlp.corpus import load_posts  # noqa: E402

CURATED = DATA_DIR / "curated_modules.txt"
CANDIDATES = DOCS_DIR / "lexicon_candidates.json"
MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"

# Sprint assignment follows the Scope of Work tags in the brief: it labels each
# technology with the sprint that teaches it.
SPRINT_ANCHORS = [
    (1, ("sql", "pandas", "matplotlib")),
    (2, ("pytorch", "gradient", "feed-forward", "backpropagation")),
    (3, ("lstm", "rnn")),
]


def sprint_for(name: str) -> int:
    low = name.lower()
    for sprint_no, anchors in SPRINT_ANCHORS:
        if any(anchor in low for anchor in anchors):
            return sprint_no
    return 4


def modality_for(posts: list[str], name: str) -> str:
    counts: collections.Counter[str] = collections.Counter()
    low_name = name.lower()
    for post in posts:
        low = post.lower()
        if low_name not in low:
            continue
        tail = low.split(low_name, 1)[1][:24].strip()
        for suffix in ("session", "module", "lecture", "workshop", "week"):
            if tail.startswith(suffix):
                counts[suffix] += 1
    return counts.most_common(1)[0][0] if counts else "topic"


def main() -> None:
    posts = load_posts(RAW_DATA)
    candidates = {c["candidate"]: c for c in json.loads(CANDIDATES.read_text(encoding="utf-8"))}
    curated = [line.strip() for line in CURATED.read_text(encoding="utf-8").splitlines() if line.strip()]

    missing = [name for name in curated if name not in candidates]
    if missing:
        raise SystemExit(f"curated names absent from the mined candidates: {missing}")

    modules = []
    for name in curated:
        date_counts: collections.Counter[str] = collections.Counter()
        mentions = 0
        for post in posts:
            if name.lower() in post.lower():
                mentions += 1
                for date in re.findall(rf"\b(?:{MONTHS})[a-z]* \d{{1,2}}(?:st|nd|rd|th)?\b", post):
                    date_counts[re.sub(r"(st|nd|rd|th)$", "", date)] += 1
        modules.append(
            {
                "module_name": name,
                "sprint_no": sprint_for(name),
                "modality": modality_for(posts, name),
                "mentioning_posts": mentions,
                "mining_rank": candidates[name]["rank"],
                "most_mentioned_date": date_counts.most_common(1)[0][0] if date_counts else None,
                "date_mentions": dict(date_counts.most_common(6)),
            }
        )

    sprint_one = [m for m in modules if m["sprint_no"] == 1]
    for position, module in enumerate(sprint_one):
        module["week_no"] = 1 if position < 2 else 2
    for module in modules:
        if module["sprint_no"] > 1:
            module["week_no"] = module["sprint_no"] + 1

    modules.sort(key=lambda m: (m["week_no"], -m["mentioning_posts"], m["module_name"].lower()))
    for index, module in enumerate(modules, start=1):
        module["module_id"] = index

    payload = {
        "source": "forum_feedback_text column of sprints_learner_data.csv",
        "method": "n-gram mining (scripts/mine_lexicon.py) then curation (data/curated_modules.txt)",
        "module_count": len(modules),
        "modules": modules,
    }
    LEXICON_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"{len(modules)} modules written to {LEXICON_JSON}\n")
    for module in modules:
        print(
            f"  {module['module_id']:2d} S{module['sprint_no']} W{module['week_no']} "
            f"{module['modality']:9s} {module['mentioning_posts']:4d} posts  "
            f"{str(module['most_mentioned_date']):7s} {module['module_name']}"
        )


if __name__ == "__main__":
    main()
