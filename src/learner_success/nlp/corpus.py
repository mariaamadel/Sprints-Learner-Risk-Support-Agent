"""Build the curriculum corpus used to train Word2Vec and FastText.

What goes in, and why each part is defensible as "the Sprints curriculum
corpus":

1. The 2,000 learner forum posts from the starter dataset. These are the only
   real curriculum language in the assets, and they name 16 modules.
2. The module names themselves, repeated with their sprint context, so a
   module name is never a single occurrence and Word2Vec has a chance to place
   it next to the words learners use around it.
3. The Scope of Work text from the assignment brief, which is the client's own
   description of what each sprint covers.

There is no official Sprints syllabus document in the starter assets, so the
corpus is assembled from these three sources rather than downloaded. The
report says so in the limitations section.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from ..config import CURRICULUM_CORPUS, LEXICON_JSON, RAW_DATA

# Scope of Work lines from the brief, one per sprint. Paraphrased into plain
# sentences rather than pasted, because the corpus should read like course
# material, not like a rubric.
SPRINT_DESCRIPTIONS = {
    1: [
        "Sprint one covers practical data analytics with SQL and Python.",
        "Learners write relational queries, join tables and aggregate grades.",
        "The pandas data cleaning module teaches handling of missing values and type repair.",
        "Matplotlib visualization session turns learner records into dropout charts.",
        "SQL Advanced joins covers inner, left and self joins across learner tables.",
    ],
    2: [
        "Sprint two introduces machine learning with PyTorch tensors.",
        "The gradient descent module walks through loss surfaces and learning rates.",
        "Feed-forward neural networks classify learners by engagement features.",
        "The backpropagation lecture derives gradients through the chain rule.",
        "Learners train supervised classifiers and read precision and recall.",
    ],
    3: [
        "Sprint three covers deep learning sequences.",
        "The LSTM forget gates lecture explains how a cell keeps or discards history.",
        "The RNN sequence modeling week builds recurrent networks over quiz histories.",
        "Sequence models predict final project outcomes from weekly quiz scores.",
    ],
    4: [
        "Sprint four covers natural language processing and generative AI.",
        "The NLTK preprocessing module covers tokenization, stop words and stemming.",
        "spaCy Named Entity Recognition pulls module names and dates out of feedback.",
        "Gensim Word2Vec trains dense word embeddings on the curriculum text.",
        "TextBlob sentiment analysis scores learner feedback for escalation.",
        "The n8n automation workshop builds an event driven workflow over HTTP.",
        "Prompt engineering covers retrieval grounded answers and refusal behaviour.",
        "The Retrieval-Augmented Generation session wires retrieval into generation.",
    ],
}


def load_posts(path: Path = RAW_DATA) -> list[str]:
    df = pd.read_csv(path)
    return [str(t) for t in df["forum_feedback_text"].dropna()]


def load_lexicon(path: Path = LEXICON_JSON) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_corpus_text() -> str:
    """Return the full corpus as one document, one sentence per line."""
    lexicon = load_lexicon()
    lines: list[str] = []

    for sprint_no in sorted(SPRINT_DESCRIPTIONS):
        lines.extend(SPRINT_DESCRIPTIONS[sprint_no])

    for module in lexicon["modules"]:
        name = module["module_name"]
        sprint_no = module["sprint_no"]
        lines.append(
            f"{name} sits in sprint {sprint_no} of the AI and Machine Learning track."
        )
        lines.append(
            f"Learners raise questions about {name} in the forum during week {module['week_no']}."
        )

    lines.extend(load_posts())
    return "\n".join(lines)


def write_corpus(path: Path = CURRICULUM_CORPUS) -> Path:
    text = build_corpus_text()
    path.write_text(text, encoding="utf-8")
    return path


def sentence_tokenize(text: str) -> list[list[str]]:
    """Lowercase word tokenizer used by both embedding models.

    Kept deliberately simple: letters, digits and hyphens survive, everything
    else splits. Word2Vec and FastText both want a list of token lists.
    """
    sentences: list[list[str]] = []
    for raw_line in text.splitlines():
        for chunk in re.split(r"(?<=[.!?])\s+", raw_line.strip()):
            if not chunk:
                continue
            tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", chunk.lower())
            if len(tokens) >= 3:
                sentences.append(tokens)
    return sentences


if __name__ == "__main__":
    out = write_corpus()
    n = len(sentence_tokenize(out.read_text(encoding="utf-8")))
    print(f"wrote {out} with {n} sentences")
