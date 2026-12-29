"""Mine candidate curriculum module names out of the real forum feed.

Why mine instead of typing a list: the brief asks the NER step to pull
"specific curriculum module names" out of learner feedback, and the only place
those names exist in the starter assets is that feedback. So the vocabulary is
derived from the corpus and the derivation is reproducible.

Steps
1. Strip date, weekday, week-number and sprint-number tokens, so a sentence
   template does not look like a module name.
2. Count every 2 to 4 word n-gram, recording how many distinct posts contain
   it. Distinct posts, not raw hits, because one post can repeat a phrase.
3. Keep n-grams seen in at least MIN_POSTS distinct posts.
4. Strip a trailing delivery noun (session, module, lecture, workshop, week,
   lab) so "gradient descent module" and "gradient descent" collapse.
5. Drop a candidate that is a substring of a longer kept candidate.

The miner cannot tell a module name from a sentence fragment that is also
frequent ("very clear", "helped a lot"). Those survive step 5 by design,
because a rule that removes them would also remove real module names. The
selection of the final set is therefore a deliberate curation step, recorded
in data/curated_modules.txt, and build_lexicon.py checks every curated name
against this candidate list so nothing can be introduced that the corpus does
not actually contain.

Outputs
  docs/lexicon_candidates.json  every candidate with its post support
  docs/lexicon_mining.txt       the same list, readable
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learner_success.config import DOCS_DIR, RAW_DATA  # noqa: E402
from learner_success.nlp.corpus import load_posts  # noqa: E402

MIN_POSTS = 80
SUFFIXES = {"session", "module", "lecture", "workshop", "week", "lab"}
STOPWORDS = set(
    """the a an and or but if is are was were be been being of to in on for with
    from at by as it its this that these those i we you they my our your their
    me us them not no can could should would will shall may might do does did
    have has had how many what when where which who why any tips thanks thank
    please someone share slides quiz assignment project due opens submitted
    ticket""".split()
)
MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
WEEKDAYS = "Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"


def strip_time_tokens(text: str) -> str:
    text = re.sub(rf"\b(?:{MONTHS})[a-z]* \d{{1,2}}(?:st|nd|rd|th)?\b", " ", text)
    text = re.sub(rf"\b(?:last |next )?(?:{WEEKDAYS})\b", " ", text)
    text = re.sub(r"\byesterday\b|\btoday\b", " ", text)
    text = re.sub(r"\bWeek \d\b|\bSprint \d\b", " ", text)
    return text


def tokens(text: str) -> list[str]:
    return re.sub(r"[^A-Za-z0-9\- ]", " ", strip_time_tokens(text)).split()


def canonical(gram: str) -> str:
    parts = gram.split()
    while len(parts) > 1 and parts[-1].lower() in SUFFIXES:
        parts = parts[:-1]
    return " ".join(parts)


def mine(posts: list[str]) -> list[tuple[str, int]]:
    posts_per_ngram: dict[str, set[int]] = collections.defaultdict(set)
    for idx, post in enumerate(posts):
        tk = tokens(post)
        for n in (2, 3, 4):
            for start in range(len(tk) - n + 1):
                gram = " ".join(tk[start : start + n])
                if gram.split()[0].lower() in STOPWORDS:
                    continue
                posts_per_ngram[gram].add(idx)

    grouped: dict[str, set[int]] = collections.defaultdict(set)
    for gram, docset in posts_per_ngram.items():
        if len(docset) >= MIN_POSTS:
            grouped[canonical(gram)] |= docset

    ranked = sorted(grouped.items(), key=lambda kv: (-len(kv[1]), -len(kv[0])))
    kept: list[str] = []
    for name, _ in ranked:
        low = name.lower()
        if any(low != other.lower() and low in other.lower() for other in kept):
            continue
        kept.append(name)
    return [(name, len(grouped[name])) for name in kept]


def main() -> None:
    posts = load_posts(RAW_DATA)
    candidates = mine(posts)
    payload = [
        {"rank": i, "candidate": name, "supporting_posts": count}
        for i, (name, count) in enumerate(candidates, start=1)
    ]
    (DOCS_DIR / "lexicon_candidates.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    lines = [
        "Ranked candidate phrases mined from the forum feed.",
        f"Minimum support: {MIN_POSTS} distinct posts.",
        "Support column is the number of distinct posts containing the phrase.",
        "",
    ]
    lines += [f"{c['supporting_posts']:5d}  {c['candidate']}" for c in payload]
    (DOCS_DIR / "lexicon_mining.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(candidates)} candidates written; top 20:")
    for c in payload[:20]:
        print(f"  {c['supporting_posts']:5d}  {c['candidate']}")


if __name__ == "__main__":
    main()
