"""Sprint 3 model: LSTM over the five week quiz history.

Two design choices worth stating plainly.

1. The LSTM cell is written out by hand instead of using nn.LSTM. PyTorch's
   fused LSTM does not expose gate activations, and the report has to show
   what the forget gate actually learned. Writing the cell means the gates are
   tensors we can read.
2. Missing weeks are masked. A week with no quiz contributes nothing to the
   cell state and nothing to the loss. That is the honest reading of "did not
   sit the quiz", and it is what the mask tensor is for.

The model has two heads: a regression head for the final project score and a
classification head for dropout, so one sequence encoder answers both the
Sprint 3 question (project outcome) and gives a comparable risk signal.
"""
from __future__ import annotations

import torch
import torch.nn as nn


class InspectableLSTMCell(nn.Module):
    """One LSTM step with the four gates visible as separate tensors."""

    def __init__(self, input_size: int, hidden_size: int) -> None:
        super().__init__()
        self.hidden_size = hidden_size
        self.linear = nn.Linear(input_size + hidden_size, 4 * hidden_size)

    def forward(
        self, x: torch.Tensor, state: tuple[torch.Tensor, torch.Tensor]
    ) -> tuple[torch.Tensor, torch.Tensor, dict[str, torch.Tensor]]:
        h_prev, c_prev = state
        gates = self.linear(torch.cat([x, h_prev], dim=1))
        i, f, g, o = gates.chunk(4, dim=1)
        i = torch.sigmoid(i)
        f = torch.sigmoid(f)
        g = torch.tanh(g)
        o = torch.sigmoid(o)
        c = f * c_prev + i * g
        h = o * torch.tanh(c)
        return h, c, {"input": i, "forget": f, "cell": g, "output": o}


class SequenceOutcomeModel(nn.Module):
    def __init__(self, input_size: int = 2, hidden_size: int = 32, dropout: float = 0.2) -> None:
        super().__init__()
        self.cell = InspectableLSTMCell(input_size, hidden_size)
        self.hidden_size = hidden_size
        self.dropout = nn.Dropout(dropout)
        self.regression_head = nn.Linear(hidden_size, 1)
        self.classification_head = nn.Linear(hidden_size, 1)

    def forward(
        self, sequence: torch.Tensor, mask: torch.Tensor, return_gates: bool = False
    ) -> dict[str, torch.Tensor]:
        batch, steps, _ = sequence.shape
        h = torch.zeros(batch, self.hidden_size, dtype=sequence.dtype)
        c = torch.zeros(batch, self.hidden_size, dtype=sequence.dtype)
        gate_trace: dict[str, list[torch.Tensor]] = {"input": [], "forget": [], "output": []}
        step_masks: list[torch.Tensor] = []

        for t in range(steps):
            step_mask = mask[:, t : t + 1]
            h_new, c_new, gates = self.cell(sequence[:, t, :], (h, c))
            # Where the week is unobserved, keep the previous state untouched.
            h = step_mask * h_new + (1.0 - step_mask) * h
            c = step_mask * c_new + (1.0 - step_mask) * c
            step_masks.append(step_mask)
            for key in gate_trace:
                gate_trace[key].append(gates[key])

        pooled = self.dropout(h)
        out = {
            "project_score": self.regression_head(pooled).squeeze(1),
            "risk_logit": self.classification_head(pooled).squeeze(1),
            "hidden": h,
        }
        if return_gates:
            out["gates"] = {
                key: torch.stack(value, dim=1) for key, value in gate_trace.items()
            }
            out["step_mask"] = torch.stack(step_masks, dim=1).squeeze(2)
        return out


def build(input_size: int = 2, hidden_size: int = 32, dropout: float = 0.2) -> SequenceOutcomeModel:
    return SequenceOutcomeModel(input_size=input_size, hidden_size=hidden_size, dropout=dropout)
