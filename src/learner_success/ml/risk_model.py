"""Sprint 2 model: supervised feed-forward classifier for High Risk / Low Risk.

Deliberately small. The file has 2,000 rows and 39 engineered features, so a
network with more capacity than this would fit the training split and lose the
test split. Two hidden layers with dropout and batch norm is the size the
validation curve supports; the report shows the depth comparison.
"""
from __future__ import annotations

import torch
import torch.nn as nn


class RiskClassifier(nn.Module):
    def __init__(
        self,
        n_features: int,
        hidden_dims: tuple[int, ...] = (64, 32),
        dropout: float = 0.3,
    ) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        previous = n_features
        for width in hidden_dims:
            layers += [
                nn.Linear(previous, width),
                nn.BatchNorm1d(width),
                nn.ReLU(),
                nn.Dropout(dropout),
            ]
            previous = width
        self.backbone = nn.Sequential(*layers)
        self.head = nn.Linear(previous, 1)
        self.hidden_dim = previous

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.backbone(x))

    def embed(self, x: torch.Tensor) -> torch.Tensor:
        """Penultimate activations, used for the latent space analysis."""
        return self.backbone(x)

    def predict_proba(self, x: torch.Tensor) -> torch.Tensor:
        self.eval()
        with torch.no_grad():
            return torch.sigmoid(self.forward(x)).squeeze(1)


def build(n_features: int, hidden_dims: tuple[int, ...] = (64, 32), dropout: float = 0.3) -> RiskClassifier:
    return RiskClassifier(n_features=n_features, hidden_dims=hidden_dims, dropout=dropout)
