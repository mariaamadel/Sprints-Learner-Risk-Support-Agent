"""TF-IDF retrieval over the curriculum knowledge base.

TF-IDF rather than the Word2Vec document vectors, for two reasons: the corpus
is 18 documents, where a lexical model is easier to audit than a 100 dimension
mean pooled vector, and it keeps the agent's hot path free of a gensim load.
The Word2Vec vectors are still the answer to the Sprint 4 embedding
requirement, and the report compares the two.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..config import DATA_DIR
from .knowledge import build_documents


@dataclass
class Hit:
    doc_id: str
    module_name: str | None
    score: float
    text: str


class Retriever:
    def __init__(self, documents=None) -> None:
        self.documents = documents or build_documents()
        self.vectorizer = TfidfVectorizer(
            lowercase=True, ngram_range=(1, 2), sublinear_tf=True, min_df=1
        )
        self.matrix = self.vectorizer.fit_transform([d.text for d in self.documents])

    def search(self, query: str, k: int = 3, module_hint: str | None = None) -> list[Hit]:
        vector = self.vectorizer.transform([query])
        scores = cosine_similarity(vector, self.matrix)[0]
        order = scores.argsort()[::-1]

        hits: list[Hit] = []
        for index in order[:k]:
            doc = self.documents[int(index)]
            boost = 0.15 if module_hint and doc.module_name == module_hint else 0.0
            hits.append(
                Hit(
                    doc_id=doc.doc_id,
                    module_name=doc.module_name,
                    score=round(float(scores[index]) + boost, 4),
                    text=doc.text,
                )
            )
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()


def dump_knowledge_base() -> dict:
    documents = build_documents()
    target = DATA_DIR / "knowledge_base.json"
    target.write_text(json.dumps([d.as_dict() for d in documents], indent=2), encoding="utf-8")
    return {"documents": len(documents), "path": str(target)}
