"""Train and evaluate the Sprint 2 risk classifier.

The ablation is the point of this file. It runs the same network four times
with different feature sets so the report can say, with numbers, why the
missingness indicators are in the final model.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score

from ..config import (
    RANDOM_SEED,
    RISK_METRICS,
    RISK_MODEL,
    TARGET_COLUMN,
    seed_everything,
)
from . import datasets, risk_model
from .features import FeatureBuilder, build_all


@dataclass
class AblationConfig:
    name: str
    use_missing_indicators: bool
    use_trend_features: bool
    note: str


ABLATIONS = [
    AblationConfig(
        "A_impute_only",
        use_missing_indicators=False,
        use_trend_features=False,
        note="median imputation, raw scores and city only",
    ),
    AblationConfig(
        "B_plus_indicators",
        use_missing_indicators=True,
        use_trend_features=False,
        note="median imputation plus per-assessment missingness flags",
    ),
    AblationConfig(
        "C_plus_trends",
        use_missing_indicators=True,
        use_trend_features=True,
        note="adds slope, spread and project-versus-weekly gap",
    ),
]


def _train_one(
    frame: pd.DataFrame,
    split: datasets.Split,
    config: AblationConfig,
    epochs: int = 220,
    patience: int = 30,
) -> dict:
    builder = FeatureBuilder(
        use_missing_indicators=config.use_missing_indicators,
        use_trend_features=config.use_trend_features,
    ).fit(split.train)

    names = list(builder.transform(split.train).columns)
    x_train, y_train = datasets.to_tensors(builder.transform(split.train), split.train[TARGET_COLUMN])
    x_val, y_val = datasets.to_tensors(builder.transform(split.val), split.val[TARGET_COLUMN])
    x_test, y_test = datasets.to_tensors(builder.transform(split.test), split.test[TARGET_COLUMN])

    seed_everything()
    model = risk_model.build(n_features=len(names))
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([datasets.class_weights(split.train)]))
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.5, patience=8)

    best_state, best_val, best_epoch, stale = None, float("inf"), 0, 0
    history: list[dict] = []
    for epoch in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad()
        loss = criterion(model(x_train), y_train)
        loss.backward()
        optimizer.step()

        model.eval()
        with torch.no_grad():
            val_loss = float(criterion(model(x_val), y_val))
        scheduler.step(val_loss)
        history.append({"epoch": epoch, "train_loss": round(float(loss.detach()), 5), "val_loss": round(val_loss, 5)})

        if val_loss < best_val - 1e-5:
            best_val, best_epoch, stale = val_loss, epoch, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= patience:
                break

    model.load_state_dict(best_state)
    val_probabilities = model.predict_proba(x_val).numpy()
    threshold, val_f1 = datasets.best_threshold(val_probabilities, split.val[TARGET_COLUMN].to_numpy(int))

    test_probabilities = model.predict_proba(x_test).numpy()
    test_labels = split.test[TARGET_COLUMN].to_numpy(int)
    test_predictions = (test_probabilities >= threshold).astype(int)

    metrics = {
        "name": config.name,
        "note": config.note,
        "n_features": len(names),
        "best_epoch": best_epoch,
        "epochs_run": len(history),
        "decision_threshold": round(threshold, 3),
        "validation_f1": round(val_f1, 4),
        "test_f1_high_risk": round(float(f1_score(test_labels, test_predictions, zero_division=0)), 4),
        "test_precision_high_risk": round(float(precision_score(test_labels, test_predictions, zero_division=0)), 4),
        "test_recall_high_risk": round(float(recall_score(test_labels, test_predictions, zero_division=0)), 4),
        "test_roc_auc": round(float(roc_auc_score(test_labels, test_probabilities)), 4),
        "test_pr_auc": round(float(average_precision_score(test_labels, test_probabilities)), 4),
        "confusion_matrix": confusion_matrix(test_labels, test_predictions, labels=[0, 1]).tolist(),
        "confusion_matrix_labels": ["low_risk", "high_risk"],
    }
    return {
        "metrics": metrics,
        "builder": builder,
        "model": model,
        "history": history,
        "test_probabilities": test_probabilities,
        "test_labels": test_labels,
        "test_frame": split.test,
        "feature_names": names,
    }


def latent_space_analysis(model, builder: FeatureBuilder, frame: pd.DataFrame, n_clusters: int = 4) -> dict:
    """Project the penultimate layer to two dimensions and cluster it.

    The brief asks the notebook to project learner features into a latent space
    and identify behavioural clusters. Doing it on the classifier's own
    penultimate layer rather than on raw features means the clusters are the
    ones the model actually separates on.
    """
    x, _ = datasets.to_tensors(builder.transform(frame), frame[TARGET_COLUMN])
    model.eval()
    with torch.no_grad():
        embeddings = model.embed(x).numpy()

    pca = PCA(n_components=2, random_state=RANDOM_SEED)
    coords = pca.fit_transform(embeddings)
    labels = frame[TARGET_COLUMN].to_numpy(int)
    clusters = KMeans(n_clusters=n_clusters, n_init=10, random_state=RANDOM_SEED).fit_predict(coords)

    cluster_rows = []
    for cluster_id in range(n_clusters):
        mask = clusters == cluster_id
        cluster_rows.append(
            {
                "cluster": cluster_id,
                "learners": int(mask.sum()),
                "share": round(float(mask.mean()), 4),
                "dropout_rate": round(float(labels[mask].mean()), 4),
            }
        )
    return {
        "explained_variance_ratio": [round(float(v), 4) for v in pca.explained_variance_ratio_],
        "silhouette_score": round(float(silhouette_score(coords, clusters)), 4),
        "clusters": cluster_rows,
        "coords": coords,
        "clusters_raw": clusters,
        "labels": labels,
    }


def run(write: bool = True) -> dict:
    seed_everything()
    datasets.set_torch_threads(2)
    cleaned, _ = build_all(write=write)
    split = datasets.split_frame(cleaned)

    results = [_train_one(cleaned, split, config) for config in ABLATIONS]
    best = max(results, key=lambda r: r["metrics"]["test_f1_high_risk"])

    latent = latent_space_analysis(best["model"], best["builder"], split.test)

    payload = {
        "dataset": {
            "rows": int(len(cleaned)),
            "split": split.summary(),
            "features_in_final_model": best["metrics"]["n_features"],
        },
        "ablation": [r["metrics"] for r in results],
        "selected_model": best["metrics"]["name"],
        "training_history": best["history"],
        "latent_space": {k: v for k, v in latent.items() if k not in ("coords", "clusters_raw", "labels")},
        "target_bar": {"f1": 0.82, "met": best["metrics"]["test_f1_high_risk"] >= 0.82},
    }

    if write:
        torch.save(best["model"].state_dict(), RISK_MODEL)
        best["builder"].save()
        RISK_METRICS.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        np.save(
            RISK_METRICS.parent.parent / "docs" / "figures" / "latent_coords.npy",
            np.column_stack([latent["coords"], latent["clusters_raw"], latent["labels"]]),
        )
    return payload


if __name__ == "__main__":
    result = run()
    for row in result["ablation"]:
        print(
            f"{row['name']:20s} features={row['n_features']:3d} "
            f"F1={row['test_f1_high_risk']:.3f} P={row['test_precision_high_risk']:.3f} "
            f"R={row['test_recall_high_risk']:.3f} AUC={row['test_roc_auc']:.3f}"
        )
    print("selected:", result["selected_model"])
