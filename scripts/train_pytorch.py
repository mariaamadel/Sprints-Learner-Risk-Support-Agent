"""Train both PyTorch models and print the metrics that matter.

Thin wrapper so the acceptance criteria's "scripts/train_pytorch.py" exists and
does the obvious thing, while the logic stays in the ml package.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from learner_success.ml import train_risk, train_sequence  # noqa: E402


def main() -> None:
    print("=== risk classifier")
    risk = train_risk.run(write=True)
    for row in risk["ablation"]:
        print(f"  {row['name']:20s} F1={row['test_f1_high_risk']:.3f} "
              f"P={row['test_precision_high_risk']:.3f} R={row['test_recall_high_risk']:.3f}")
    print(f"  selected: {risk['selected_model']}")

    print("=== sequence model")
    sequence = train_sequence.run(write=True)
    print("  project score regression, test:", json.dumps(sequence["regression_project_score"]["test"]))
    print("  dropout classification, test:", json.dumps(sequence["classification_dropout"]["test"]))
    for row in sequence["gate_analysis"]["per_week"]:
        print(f"  week {row['week']} mean forget gate {row['mean_forget_all']}")


if __name__ == "__main__":
    main()
