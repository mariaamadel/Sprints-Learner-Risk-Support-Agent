"""Tensor construction for both models.

The risk classifier takes the tabular feature matrix. The sequence model takes
the raw five week quiz history as (score, observed) pairs so it can learn what
a missing week means instead of being handed an imputed value.

There is no date column in the starter file, so a time based split is not
possible. The split here is stratified on the target, which keeps the 21%
dropout rate identical in all three partitions, and the seed is fixed.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import train_test_split

from ..config import RANDOM_SEED, SCORE_COLUMNS, TARGET_COLUMN, TEST_SIZE, VAL_SIZE, WEEK_COLUMNS


@dataclass
class Split:
    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame

    def summary(self) -> dict:
        return {
            "train": {"rows": len(self.train), "dropout_rate": round(float(self.train[TARGET_COLUMN].mean()), 4)},
            "val": {"rows": len(self.val), "dropout_rate": round(float(self.val[TARGET_COLUMN].mean()), 4)},
            "test": {"rows": len(self.test), "dropout_rate": round(float(self.test[TARGET_COLUMN].mean()), 4)},
        }


def split_frame(df: pd.DataFrame, seed: int = RANDOM_SEED) -> Split:
    """Stratified 70/15/15 split. Fixed seed, no shuffling surprises."""
    labels = df[TARGET_COLUMN].astype(int)
    train_idx, holdout_idx = train_test_split(
        df.index, test_size=VAL_SIZE + TEST_SIZE, stratify=labels, random_state=seed
    )
    relative_test = TEST_SIZE / (VAL_SIZE + TEST_SIZE)
    val_idx, test_idx = train_test_split(
        holdout_idx,
        test_size=relative_test,
        stratify=labels.loc[holdout_idx],
        random_state=seed,
    )
    return Split(df.loc[train_idx], df.loc[val_idx], df.loc[test_idx])


def to_tensors(
    features: pd.DataFrame, labels: pd.Series
) -> tuple[torch.Tensor, torch.Tensor]:
    """Feature frame plus the label column, kept separate so the feature
    builder never has to carry the target through a transform."""
    x = torch.tensor(features.to_numpy(dtype=np.float32))
    y = torch.tensor(labels.to_numpy(dtype=np.float32)).unsqueeze(1)
    return x, y


def sequence_tensors(frame: pd.DataFrame) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Build (batch, 5, 2) sequences of normalised score and observed flag.

    A missing week is encoded as score 0 with observed 0. The mask is what
    lets the LSTM skip the step rather than treat it as a zero score, which is
    the difference between "scored nothing" and "did not sit the quiz".
    """
    scores = frame[WEEK_COLUMNS].to_numpy(dtype=np.float32)
    observed = (~np.isnan(scores)).astype(np.float32)
    filled = np.nan_to_num(scores, nan=0.0) / 100.0
    seq = np.stack([filled, observed], axis=2)

    project = frame["project_score"].to_numpy(dtype=np.float32)
    project_mask = (~np.isnan(project)).astype(np.float32)
    project_filled = np.nan_to_num(project, nan=0.0) / 100.0

    return (
        torch.tensor(seq),
        torch.tensor(project_filled).unsqueeze(1),
        torch.tensor(project_mask).unsqueeze(1),
    )


def class_weights(frame: pd.DataFrame) -> float:
    """pos_weight for BCEWithLogitsLoss: negatives divided by positives."""
    positives = float(frame[TARGET_COLUMN].sum())
    negatives = float(len(frame) - positives)
    return negatives / max(positives, 1.0)


def best_threshold(probabilities: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    """Pick the decision threshold that maximises F1 for the High Risk class.

    Chosen on validation data only. The test set is scored once, with whatever
    threshold came out of validation.
    """
    from sklearn.metrics import f1_score

    candidates = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(labels, (probabilities >= t).astype(int), zero_division=0) for t in candidates]
    best = int(np.argmax(scores))
    return float(candidates[best]), float(scores[best])


def set_torch_threads(n: int = 2) -> None:
    torch.set_num_threads(n)
    torch.set_num_interop_threads(1) if torch.get_num_interop_threads() != 1 else None


__all__ = [
    "Split",
    "split_frame",
    "to_tensors",
    "sequence_tensors",
    "class_weights",
    "best_threshold",
    "SCORE_COLUMNS",
]
