"""Word2Vec and FastText on the curriculum corpus, plus the comparison.

Both models get the same corpus, the same window, the same vector size and the
same number of epochs. The comparison that matters for this project is out of
vocabulary behaviour: the support desk sees typos and truncated words
("word2vec", "pytorch tensor", "matplot"), and a model without subword
information simply has nothing to say about them.

The document vectors saved to data/processed_embeddings.bin are mean pooled
word vectors, which is what the retrieval step in the agent uses.
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
from gensim.models import FastText, Word2Vec

from ..config import (
    CURRICULUM_CORPUS,
    EMBEDDINGS_BIN,
    FASTTEXT_MODEL,
    MODEL_DIR,
    RANDOM_SEED,
    WORD2VEC_MODEL,
)
from .corpus import load_posts, sentence_tokenize, write_corpus

VECTOR_SIZE = 100
WINDOW = 5
MIN_COUNT = 1
EPOCHS = 60
SG = 1

PROBE_TERMS = [
    "pytorch",
    "lstm",
    "spacy",
    "word2vec",
    "n8n",
    "backpropagation",
    "sql",
    "pandas",
]


def train_models(write: bool = True) -> dict:
    if not CURRICULUM_CORPUS.exists():
        write_corpus()
    text = CURRICULUM_CORPUS.read_text(encoding="utf-8")
    sentences = sentence_tokenize(text)

    w2v = Word2Vec(
        sentences=sentences,
        vector_size=VECTOR_SIZE,
        window=WINDOW,
        min_count=MIN_COUNT,
        workers=2,
        sg=SG,
        seed=RANDOM_SEED,
        epochs=EPOCHS,
    )
    ft = FastText(
        sentences=sentences,
        vector_size=VECTOR_SIZE,
        window=WINDOW,
        min_count=MIN_COUNT,
        workers=2,
        sg=SG,
        seed=RANDOM_SEED,
        epochs=EPOCHS,
        min_n=3,
        max_n=6,
        bucket=20000,
    )
    if write:
        w2v.save(str(WORD2VEC_MODEL))
        ft.save(str(FASTTEXT_MODEL))

    corpus_vocab = set(w2v.wv.key_to_index)
    oov_terms = [
        "pytorchs",
        "lstms",
        "spacys",
        "backprop",
        "matplot",
        "retreival",
        "sentimentanalysis",
        "wordtwovec",
    ]
    # The right test is whether a vector can be produced at all, not whether the
    # word is in the vocabulary. Word2Vec raises KeyError for an unseen word;
    # FastText composes one from the character n-grams.
    w2v_oov = [t for t in oov_terms if t not in corpus_vocab]
    ft_oov = []
    for term in oov_terms:
        try:
            ft.wv[term]
        except KeyError:
            ft_oov.append(term)

    neighbours = {}
    for term in PROBE_TERMS:
        if term in w2v.wv.key_to_index:
            neighbours[term] = {
                "word2vec": [w for w, _ in w2v.wv.most_similar(term, topn=5)],
                "fasttext": [w for w, _ in ft.wv.most_similar(term, topn=5)],
            }

    oov_neighbours = {}
    for term in w2v_oov[:4]:
        try:
            oov_neighbours[term] = [w for w, _ in ft.wv.most_similar(term, topn=5)]
        except KeyError:
            oov_neighbours[term] = []

    return {
        "corpus": {
            "sentences": len(sentences),
            "tokens": int(sum(len(s) for s in sentences)),
            "unique_tokens": int(len(set(t for s in sentences for t in s))),
        },
        "hyperparameters": {
            "vector_size": VECTOR_SIZE,
            "window": WINDOW,
            "min_count": MIN_COUNT,
            "epochs": EPOCHS,
            "sg": SG,
            "fasttext_ngrams": "3 to 6",
            "fasttext_buckets": 20000,
        },
        "vocabulary": {
            "word2vec": int(len(w2v.wv.key_to_index)),
            "fasttext": int(len(ft.wv.key_to_index)),
        },
        "oov_probe": {
            "terms_tested": oov_terms,
            "word2vec_has": [t for t in oov_terms if t not in w2v_oov],
            "word2vec_missing": w2v_oov,
            "fasttext_has": [t for t in oov_terms if t not in ft_oov],
            "fasttext_missing": ft_oov,
            "note": "word2vec_missing means wv[term] raises KeyError. fasttext_missing means the "
                    "same lookup failed after subword composition.",
            "fasttext_neighbours_for_word2vec_oov": oov_neighbours,
        },
        "neighbours": neighbours,
        "models": {"word2vec": str(WORD2VEC_MODEL), "fasttext": str(FASTTEXT_MODEL)},
    }


def document_vectors(lexicon_modules: list[str], write: bool = True) -> dict:
    """Mean pooled vectors for every forum post plus every module name."""
    w2v = Word2Vec.load(str(WORD2VEC_MODEL))
    posts = load_posts()
    vectors, keys = [], []
    for index, post in enumerate(posts):
        tokens = sentence_tokenize(post)
        words = [w for sentence in tokens for w in sentence if w in w2v.wv.key_to_index]
        if not words:
            continue
        vectors.append(np.mean([w2v.wv[w] for w in words], axis=0))
        keys.append(f"post:{index}")

    for name in lexicon_modules:
        tokens = sentence_tokenize(name)
        words = [w for sentence in tokens for w in sentence if w in w2v.wv.key_to_index]
        if not words:
            continue
        vectors.append(np.mean([w2v.wv[w] for w in words], axis=0))
        keys.append(f"module:{name}")

    matrix = np.vstack(vectors).astype(np.float32)
    if write:
        np.savez(EMBEDDINGS_BIN, vectors=matrix, keys=np.array(keys))
    return {"documents": len(keys), "dimensions": int(matrix.shape[1]), "path": str(EMBEDDINGS_BIN)}


def run(write: bool = True) -> dict:
    import json as _json

    from ..config import LEXICON_JSON

    report = train_models(write=write)
    modules = [m["module_name"] for m in _json.loads(LEXICON_JSON.read_text(encoding="utf-8"))["modules"]]
    report["document_vectors"] = document_vectors(modules, write=write)
    if write:
        (MODEL_DIR / "embedding_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    out = run()
    print(json.dumps({k: out[k] for k in ("corpus", "vocabulary", "oov_probe", "document_vectors")}, indent=2)[:2500])
