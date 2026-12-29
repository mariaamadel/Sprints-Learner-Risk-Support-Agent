"""Train and evaluate the Sprint 3 LSTM.

Two tasks share one encoder:
  regression on the final project score, masked to learners who actually have
  a project score, and classification of dropout from the final hidden state.

The gate analysis at the end is what the report leans on when it has to explain
what the forget gate did. It reads the mean forget activation per timestep and
splits it by whether the week was observed, which shows whether the cell
learned to hold on to early weeks or to drop them.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import (
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from ..config import (
    RANDOM_SEED,
    SEQUENCE_METRICS,
    SEQUENCE_MODEL,
    TARGET_COLUMN,
    WEEK_COLUMNS,
    seed_everything,
)
from . import datasets, sequence_model
from .features import build_all


def _evaluate_regression(model, split_frame: pd.DataFrame) -> dict:
    seq, project, mask = datasets.sequence_tensors(split_frame)
    model.eval()
    with torch.no_grad():
        prediction = model(seq, seq[:, :, 1])["project_score"]
    observed = mask.squeeze(1).bool()
    y_true = (project.squeeze(1) * 100.0)[observed].numpy()
    y_pred = (prediction * 100.0)[observed].numpy()
    if len(y_true) == 0:
        return {"n": 0}
    return {
        "n": int(len(y_true)),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mean_error": round(float(np.mean(y_pred - y_true)), 3),
    }


def _evaluate_classification(model, split_frame: pd.DataFrame, threshold: float) -> dict:
    seq, _, mask = datasets.sequence_tensors(split_frame)
    model.eval()
    with torch.no_grad():
        logits = model(seq, seq[:, :, 1])["risk_logit"]
        probabilities = torch.sigmoid(logits).numpy()
    labels = split_frame[TARGET_COLUMN].to_numpy(int)
    predictions = (probabilities >= threshold).astype(int)
    return {
        "threshold": round(threshold, 3),
        "f1_high_risk": round(float(f1_score(labels, predictions, zero_division=0)), 4),
        "precision_high_risk": round(float(precision_score(labels, predictions, zero_division=0)), 4),
        "recall_high_risk": round(float(recall_score(labels, predictions, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(labels, probabilities)), 4),
    }


def _gate_analysis(model, frame: pd.DataFrame) -> dict:
    """Mean gate activation per timestep, split by observed and unobserved weeks."""
    seq, _, mask = datasets.sequence_tensors(frame)
    model.eval()
    with torch.no_grad():
        out = model(seq, seq[:, :, 1], return_gates=True)
    gates = {k: v.numpy() for k, v in out["gates"].items()}
    observed = seq[:, :, 1].numpy().astype(bool)

    per_step = []
    for step in range(seq.shape[1]):
        seen = observed[:, step]
        per_step.append(
            {
                "week": step + 1,
                "mean_forget_all": round(float(gates["forget"][:, step, :].mean()), 4),
                "mean_forget_observed": round(float(gates["forget"][seen, step, :].mean()), 4) if seen.any() else None,
                "mean_forget_unobserved": round(float(gates["forget"][~seen, step, :].mean()), 4) if (~seen).any() else None,
                "mean_input_gate": round(float(gates["input"][:, step, :].mean()), 4),
                "mean_output_gate": round(float(gates["output"][:, step, :].mean()), 4),
                "observed_learners": int(seen.sum()),
            }
        )
    return {"per_week": per_step, "gate_traces": gates}


def run(write: bool = True) -> dict:
    seed_everything()
    datasets.set_torch_threads(2)
    cleaned, _ = build_all(write=False)
    split = datasets.split_frame(cleaned)

    seq_train, project_train, mask_train = datasets.sequence_tensors(split.train)
    seq_val, project_val, mask_val = datasets.sequence_tensors(split.val)
    y_train = torch.tensor(split.train[TARGET_COLUMN].to_numpy(np.float32))
    y_val = torch.tensor(split.val[TARGET_COLUMN].to_numpy(np.float32))

    seed_everything()
    model = sequence_model.build(hidden_size=32, dropout=0.2)
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-3, weight_decay=1e-3)
    regression_loss = nn.MSELoss(reduction="none")
    classification_loss = nn.BCEWithLogitsLoss(
        pos_weight=torch.tensor([datasets.class_weights(split.train)])
    )

    best_state, best_val, best_epoch, stale = None, float("inf"), 0, 0
    history: list[dict] = []
    for epoch in range(1, 401):
        model.train()
        optimizer.zero_grad()
        out = model(seq_train, seq_train[:, :, 1])
        project_penalty = (
            regression_loss(out["project_score"], project_train.squeeze(1)) * mask_train.squeeze(1)
        ).sum() / mask_train.sum().clamp(min=1.0)
        risk_penalty = classification_loss(out["risk_logit"], y_train)
        loss = project_penalty + risk_penalty
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        model.eval()
        with torch.no_grad():
            val_out = model(seq_val, seq_val[:, :, 1])
            val_project = (
                regression_loss(val_out["project_score"], project_val.squeeze(1)) * mask_val.squeeze(1)
            ).sum() / mask_val.sum().clamp(min=1.0)
            val_loss = float(val_project + classification_loss(val_out["risk_logit"], y_val))
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(float(loss.detach()), 5),
                "val_loss": round(val_loss, 5),
                "train_project_mse": round(float(project_penalty.detach()), 5),
                "train_risk_bce": round(float(risk_penalty.detach()), 5),
            }
        )
        if val_loss < best_val - 1e-5:
            best_val, best_epoch, stale = val_loss, epoch, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= 40:
                break

    model.load_state_dict(best_state)

    val_probabilities = torch.sigmoid(
        model(seq_val, seq_val[:, :, 1])["risk_logit"].detach()
    ).numpy()
    threshold, _ = datasets.best_threshold(val_probabilities, split.val[TARGET_COLUMN].to_numpy(int))

    gates = _gate_analysis(model, cleaned)
    payload = {
        "architecture": {
            "cell": "hand written LSTM cell, gates exposed",
            "hidden_size": 32,
            "timesteps": 5,
            "inputs_per_step": ["normalised quiz score", "observed flag"],
            "heads": ["project score regression", "dropout classification"],
        },
        "training": {
            "best_epoch": best_epoch,
            "epochs_run": len(history),
            "best_val_loss": round(best_val, 5),
            "history": history,
        },
        "regression_project_score": {
            "validation": _evaluate_regression(model, split.val),
            "test": _evaluate_regression(model, split.test),
        },
        "classification_dropout": {
            "validation": _evaluate_classification(model, split.val, threshold),
            "test": _evaluate_classification(model, split.test, threshold),
        },
        "gate_analysis": {"per_week": gates["per_week"]},
        "note_on_project_regression": (
            "The regression is scored only on learners who sat the project. 414 of 2000 "
            "rows have no project score and 87.7 percent of those learners dropped out, so "
            "the test subset is the surviving cohort and its error is optimistic for the "
            "population the model would face in production."
        ),
    }

    if write:
        torch.save(model.state_dict(), SEQUENCE_MODEL)
        SEQUENCE_METRICS.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        np.savez(
            SEQUENCE_METRICS.parent.parent / "docs" / "figures" / "gate_traces.npz",
            **gates["gate_traces"],
        )
    return payload


if __name__ == "__main__":
    result = run()
    print(json.dumps(
        {
            "training": {k: v for k, v in result["training"].items() if k != "history"},
            "regression_test": result["regression_project_score"]["test"],
            "classification_test": result["classification_dropout"]["test"],
        },
        indent=2,
    ))
    print("\nforget gate by week:")
    for row in result["gate_analysis"]["per_week"]:
        print(
            f"  week {row['week']}: all={row['mean_forget_all']:.3f} "
            f"observed={row['mean_forget_observed']} unobserved={row['mean_forget_unobserved']} "
            f"n_observed={row['observed_learners']}"
        )
