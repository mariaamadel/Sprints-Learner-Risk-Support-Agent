"""spaCy NER for module names and dates in learner feedback.

The stock en_core_web_sm model knows DATE, ORG and PRODUCT but has never seen
"Sprint 4" or "LSTM forget gates". So the pipeline is the stock model plus an
EntityRuler loaded with the mined curriculum lexicon, added before the NER
component so the ruler's spans win.

Evaluation is in scripts/evaluate_ner.py. There is no human labelled gold set
in the starter assets, so the numbers there come from a silver standard built
from the corpus itself, and the report says so.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

import spacy
from spacy.pipeline import EntityRuler

from ..config import LEXICON_JSON

CURRICULUM_LABEL = "CURRICULUM_MODULE"

# Dates in this feed come as "Oct 12", "Nov 22nd" and as bare weekdays.
DATE_PATTERN = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
WEEKDAY_PATTERN = re.compile(
    r"\b(?:last\s+|next\s+)?(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
    re.IGNORECASE,
)


def module_names() -> list[str]:
    payload = json.loads(LEXICON_JSON.read_text(encoding="utf-8"))
    return [m["module_name"] for m in payload["modules"]]


@lru_cache(maxsize=1)
def load_pipeline(model_name: str = "en_core_web_sm", use_ruler: bool = True):
    nlp = spacy.load(model_name)
    if use_ruler:
        # phrase_matcher_attr="LOWER" makes the ruler case insensitive. A literal
        # pattern matched only the exact casing in the lexicon, which missed
        # "Feed-forward neural networks" when a sentence starts with it.
        ruler = nlp.add_pipe(
            "entity_ruler",
            before="ner",
            config={"overwrite_ents": True, "phrase_matcher_attr": "LOWER"},
        )
        patterns = [
            {"label": CURRICULUM_LABEL, "pattern": name, "id": name}
            for name in module_names()
        ]
        # Shorter aliases learners use instead of the full module name.
        aliases = {
            "word2vec": "Gensim Word2Vec",
            "fasttext": "Gensim Word2Vec",
            "retrieval augmented generation": "Retrieval-Augmented Generation",
            "rag": "Retrieval-Augmented Generation",
            "ner": "spaCy Named Entity Recognition",
            "spacy": "spaCy Named Entity Recognition",
            "textblob": "TextBlob sentiment analysis",
            "n8n": "n8n automation",
            "pytorch": "PyTorch tensors",
            "lstm": "LSTM forget gates",
            "matplotlib": "Matplotlib visualization",
            "gensim": "Gensim Word2Vec",
            "nltk": "NLTK preprocessing",
            "pandas": "pandas data cleaning",
        }
        for alias, canonical in aliases.items():
            patterns.append(
                {"label": CURRICULUM_LABEL, "pattern": alias, "id": canonical}
            )
        ruler.add_patterns(patterns)
    return nlp


def extract(text: str, use_ruler: bool = True) -> dict:
    """Return module spans, date spans and every other entity the model found."""
    nlp = load_pipeline(use_ruler=use_ruler)
    doc = nlp(text)

    modules: list[dict] = []
    dates: list[dict] = []
    other: list[dict] = []
    for ent in doc.ents:
        record = {
            "text": ent.text,
            "label": ent.label_,
            "start": ent.start_char,
            "end": ent.end_char,
        }
        if ent.label_ == CURRICULUM_LABEL:
            canonical = ent.ent_id_ or ent.text
            record["canonical"] = canonical
            modules.append(record)
        elif ent.label_ == "DATE":
            dates.append(record)
        else:
            other.append(record)

    # The stock model misses bare month-day strings often enough that a regex
    # pass is worth running as a backstop. Anything it adds is marked so the
    # evaluation can tell the two sources apart.
    seen = {d["start"] for d in dates}
    for match in DATE_PATTERN.finditer(text):
        if match.start() not in seen:
            dates.append(
                {
                    "text": match.group(0),
                    "label": "DATE",
                    "start": match.start(),
                    "end": match.end(),
                    "source": "regex_backstop",
                }
            )
    for match in WEEKDAY_PATTERN.finditer(text):
        if match.start() not in {d["start"] for d in dates}:
            dates.append(
                {
                    "text": match.group(0),
                    "label": "DATE",
                    "start": match.start(),
                    "end": match.end(),
                    "source": "weekday_regex",
                }
            )

    dates.sort(key=lambda d: d["start"])
    return {
        "modules": modules,
        "dates": dates,
        "other_entities": other,
        "module_names": sorted({m["canonical"] for m in modules}),
        "date_strings": [d["text"] for d in dates],
    }


if __name__ == "__main__":
    sample = (
        "Can someone share the slides for SQL Advanced joins from Oct 12? "
        "I also missed the LSTM forget gates session last Tuesday."
    )
    print(json.dumps(extract(sample), indent=2))
