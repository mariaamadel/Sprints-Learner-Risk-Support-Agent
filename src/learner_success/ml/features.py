"""Sprint 1 work that the models depend on: cleaning, imputation, features.

The starter file has 2,000 rows and 10 columns. Every repair below is
something the data actually needed; the audit function records the counts so
the notebook and the report can quote real numbers instead of adjectives.

One decision drives the whole modelling result. Missing quiz scores are not
missing at random. A learner with two missing weekly quizzes drops out 78% of
the time, and a learner with all six assessments missing always does. So the
imputation has to be paired with missingness indicators, or the imputation
throws away the strongest signal in the file. The ablation in
scripts/train_pytorch.py measures exactly that.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import joblib
import numpy as np
import pandas as pd

from ..config import (
    CLEAN_DATA,
    FEATURES_CSV,
    PREPROCESSOR,
    RAW_DATA,
    SCORE_COLUMNS,
    TARGET_COLUMN,
    WEEK_COLUMNS,
)

CITY_FIXES = {
    "cairo": "Cairo",
    "giza": "Giza",
    "alexandria": "Alexandria",
    "mansoura": "Mansoura",
    "assiut": "Assiut",
    "asyut": "Assiut",
    "tanta": "Tanta",
    "suez": "Suez",
    "minya": "Minya",
    "zagazig": "Zagazig",
    "port said": "Port Said",
    "fayoum": "Fayoum",
    "faiyum": "Fayoum",
    "ismailia": "Ismailia",
    "beni suef": "Beni Suef",
    "sohag": "Sohag",
    "aswan": "Aswan",
    "damietta": "Damietta",
    "luxor": "Luxor",
    "damanhur": "Damanhur",
}

# city -> governorate. Public administrative fact, used only for the
# governorate level charts the brief asks for.
CITY_GOVERNORATE = {
    "Cairo": "Cairo",
    "Giza": "Giza",
    "Alexandria": "Alexandria",
    "Mansoura": "Dakahlia",
    "Assiut": "Assiut",
    "Tanta": "Gharbia",
    "Suez": "Suez",
    "Minya": "Minya",
    "Zagazig": "Sharqia",
    "Port Said": "Port Said",
    "Fayoum": "Fayoum",
    "Ismailia": "Ismailia",
    "Beni Suef": "Beni Suef",
    "Sohag": "Sohag",
    "Aswan": "Aswan",
    "Damietta": "Damietta",
    "Luxor": "Luxor",
    "Damanhur": "Beheira",
}


def load_raw(path=RAW_DATA) -> pd.DataFrame:
    return pd.read_csv(path)


def audit(df: pd.DataFrame) -> dict:
    """Everything wrong with the file, counted before any repair."""
    missing = {c: int(df[c].isna().sum()) for c in SCORE_COLUMNS}
    out_of_range = {
        c: int(((df[c] < 0) | (df[c] > 100)).sum()) for c in SCORE_COLUMNS
    }
    city_raw = df["cohort_city"].astype(str)
    unrecognised = sorted(
        {c for c in city_raw.unique() if c.strip().lower() not in CITY_FIXES}
    )
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "duplicate_learner_ids": int(df["learner_id"].duplicated().sum()),
        "duplicate_full_rows": int(df.duplicated().sum()),
        "missing_by_column": missing,
        "missing_total": int(sum(missing.values())),
        "out_of_range_by_column": out_of_range,
        "out_of_range_total": int(sum(out_of_range.values())),
        "blank_feedback_rows": int((df["forum_feedback_text"].fillna("").str.strip() == "").sum()),
        "cities_raw": int(city_raw.nunique()),
        "cities_unrecognised": unrecognised,
        "target_balance": {
            "dropped": int(df[TARGET_COLUMN].sum()),
            "retained": int((~df[TARGET_COLUMN].astype(bool)).sum()),
            "dropped_rate": round(float(df[TARGET_COLUMN].mean()), 4),
        },
        "missing_not_at_random": _missingness_vs_target(df),
    }


def _missingness_vs_target(df: pd.DataFrame) -> dict:
    """Dropout rate by how many of the six assessments are missing."""
    n_missing = df[SCORE_COLUMNS].isna().sum(axis=1)
    table = (
        pd.DataFrame({"n_missing": n_missing, "dropped": df[TARGET_COLUMN].astype(int)})
        .groupby("n_missing")["dropped"]
        .agg(["mean", "count"])
        .round(3)
    )
    return {
        str(int(idx)): {"dropout_rate": float(row["mean"]), "learners": int(row["count"])}
        for idx, row in table.iterrows()
    }


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministic repairs. Nothing here learns from the data."""
    out = df.copy()

    out["learner_id"] = out["learner_id"].astype(str).str.strip()
    out = out.drop_duplicates(subset=["learner_id"], keep="first")

    city = out["cohort_city"].astype(str).str.strip()
    out["cohort_city"] = city.map(lambda c: CITY_FIXES.get(c.lower(), c.title()))
    out["governorate"] = out["cohort_city"].map(CITY_GOVERNORATE)

    for column in SCORE_COLUMNS:
        out[column] = pd.to_numeric(out[column], errors="coerce")
        # A score outside 0 to 100 is a keying error, not a very good student.
        out[column] = out[column].clip(lower=0, upper=100)

    out[TARGET_COLUMN] = out[TARGET_COLUMN].astype(str).str.lower().isin(
        ["true", "1", "yes", "dropped"]
    )

    out["forum_feedback_text"] = (
        out["forum_feedback_text"].fillna("").astype(str).str.strip()
    )
    out["feedback_word_count"] = out["forum_feedback_text"].str.split().str.len()

    out["n_missing_assessments"] = out[SCORE_COLUMNS].isna().sum(axis=1)
    out["last_observed_week"] = _last_observed_week(out)
    return out.reset_index(drop=True)


def _last_observed_week(df: pd.DataFrame) -> pd.Series:
    """The last week a learner has a quiz score for. 0 means none at all."""
    weeks = df[WEEK_COLUMNS].notna().to_numpy()
    last = np.zeros(len(df), dtype=int)
    for i in range(weeks.shape[1]):
        last = np.where(weeks[:, i], i + 1, last)
    return pd.Series(last, index=df.index)


@dataclass
class FeatureBuilder:
    """Fit-on-train feature builder.

    Median imputation is learned from the training rows only, per city and per
    assessment, so the validation and test rows never inform a value they are
    then scored on.
    """

    use_missing_indicators: bool = True
    use_trend_features: bool = True
    city_medians: dict = field(default_factory=dict)
    global_medians: dict = field(default_factory=dict)
    score_mean: dict = field(default_factory=dict)
    score_std: dict = field(default_factory=dict)
    cities: list = field(default_factory=list)
    feature_names: list = field(default_factory=list)

    def fit(self, df: pd.DataFrame) -> "FeatureBuilder":
        self.global_medians = {c: float(df[c].median()) for c in SCORE_COLUMNS}
        self.city_medians = {}
        for city, group in df.groupby("cohort_city"):
            self.city_medians[city] = {
                c: float(group[c].median()) if group[c].notna().any() else self.global_medians[c]
                for c in SCORE_COLUMNS
            }
        imputed = self._impute(df)
        for column in SCORE_COLUMNS:
            self.score_mean[column] = float(imputed[column].mean())
            std = float(imputed[column].std(ddof=0))
            self.score_std[column] = std if std > 1e-9 else 1.0
        self.cities = sorted(df["cohort_city"].unique())
        self.feature_names = list(self.transform(df).columns)
        return self

    def _impute(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df[SCORE_COLUMNS].copy()
        for city, group in out.groupby(df["cohort_city"]):
            medians = self.city_medians.get(city, self.global_medians)
            out.loc[group.index] = group.fillna(medians)
        return out.fillna(self.global_medians)

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        imputed = self._impute(df)
        frame = pd.DataFrame(index=df.index)

        for column in SCORE_COLUMNS:
            frame[column] = (imputed[column] - self.score_mean[column]) / self.score_std[column]

        if self.use_trend_features:
            weekly = imputed[WEEK_COLUMNS]
            frame["weekly_mean"] = weekly.mean(axis=1)
            frame["weekly_std"] = weekly.std(axis=1, ddof=0)
            frame["weekly_min"] = weekly.min(axis=1)
            frame["weekly_slope"] = _slope(weekly.to_numpy())
            frame["week5_minus_week1"] = weekly["week_5_quiz"] - weekly["week_1_quiz"]
            frame["project_minus_weekly"] = (
                imputed["project_score"] - weekly.mean(axis=1)
            )

        if self.use_missing_indicators:
            for column in SCORE_COLUMNS:
                frame[f"missing_{column}"] = df[column].isna().astype(float)
            frame["n_missing_assessments"] = df[SCORE_COLUMNS].isna().sum(axis=1).astype(float)
            frame["last_observed_week"] = df["last_observed_week"].astype(float)

        frame["feedback_word_count"] = df["feedback_word_count"].astype(float)

        city_dummies = pd.get_dummies(df["cohort_city"], prefix="city").astype(float)
        for city in self.cities:
            column = f"city_{city}"
            if column not in city_dummies:
                city_dummies[column] = 0.0
        frame = pd.concat([frame, city_dummies[[f"city_{c}" for c in self.cities]]], axis=1)
        return frame

    def save(self, path=PREPROCESSOR) -> None:
        joblib.dump(self, path)

    @staticmethod
    def load(path=PREPROCESSOR) -> "FeatureBuilder":
        return joblib.load(path)


def _slope(matrix: np.ndarray) -> np.ndarray:
    """Least squares slope of each row against week index 1 to 5."""
    x = np.arange(1, matrix.shape[1] + 1, dtype=float)
    x_centred = x - x.mean()
    denom = float((x_centred ** 2).sum())
    y_centred = matrix - matrix.mean(axis=1, keepdims=True)
    return (y_centred * x_centred).sum(axis=1) / denom


def build_all(write: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = load_raw()
    report = audit(raw)
    cleaned = clean(raw)
    builder = FeatureBuilder().fit(cleaned)
    features = builder.transform(cleaned)

    if write:
        cleaned.to_csv(CLEAN_DATA, index=False)
        features_out = features.copy()
        features_out.insert(0, "learner_id", cleaned["learner_id"].values)
        features_out[TARGET_COLUMN] = cleaned[TARGET_COLUMN].values
        features_out.to_csv(FEATURES_CSV, index=False)
        builder.save()
        (CLEAN_DATA.parent / "cleaning_report.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
    return cleaned, features


if __name__ == "__main__":
    cleaned_df, feature_df = build_all()
    print(f"cleaned rows: {len(cleaned_df)}")
    print(f"feature matrix: {feature_df.shape[0]} rows x {feature_df.shape[1]} columns")
    report = json.loads((CLEAN_DATA.parent / "cleaning_report.json").read_text())
    print(json.dumps({k: report[k] for k in ("missing_total", "duplicate_learner_ids", "target_balance")}, indent=2))
