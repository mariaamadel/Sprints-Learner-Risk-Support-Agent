"""Single source of paths and constants.

Every other module imports from here so a path never gets re-typed.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA = DATA_DIR / "raw" / "sprints_learner_data.csv"
CLEAN_DATA = DATA_DIR / "sprints_learner_clean.csv"
FEATURES_CSV = DATA_DIR / "learner_features.csv"
EMBEDDINGS_BIN = DATA_DIR / "processed_embeddings.bin"
LEXICON_JSON = DATA_DIR / "module_lexicon.json"
CURRICULUM_CORPUS = DATA_DIR / "curriculum_corpus.txt"

DB_DIR = PROJECT_ROOT / "database"
DB_PATH = DB_DIR / "sprints.db"
SCHEMA_SQL = DB_DIR / "schema.sql"

MODEL_DIR = PROJECT_ROOT / "models"
RISK_MODEL = MODEL_DIR / "risk_classifier.pth"
SEQUENCE_MODEL = MODEL_DIR / "sequence_predictor.pth"
WORD2VEC_MODEL = MODEL_DIR / "word2vec.model"
FASTTEXT_MODEL = MODEL_DIR / "fasttext.model"
PREPROCESSOR = MODEL_DIR / "preprocessor.joblib"
RISK_METRICS = MODEL_DIR / "risk_metrics.json"
SEQUENCE_METRICS = MODEL_DIR / "sequence_metrics.json"

DOCS_DIR = PROJECT_ROOT / "docs"
FIGURES_DIR = DOCS_DIR / "figures"
REPORTS_DIR = DOCS_DIR

WEEK_COLUMNS = [f"week_{i}_quiz" for i in range(1, 6)]
SCORE_COLUMNS = WEEK_COLUMNS + ["project_score"]
TARGET_COLUMN = "dropped_out"

RANDOM_SEED = 42
TEST_SIZE = 0.15
VAL_SIZE = 0.15

# Bar set by the client deck on slide 5.
TARGET_F1 = 0.82
TARGET_LATENCY_SECONDS = 3.5

FIGURES_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def seed_everything(seed: int = RANDOM_SEED) -> None:
    """Make runs repeatable across numpy, torch and python random."""
    import random

    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(False)
    os.environ["PYTHONHASHSEED"] = str(seed)
