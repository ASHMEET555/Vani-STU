"""Width-matched causal GRU baseline (IMPLEMENTATION_PLAN Phase 3 Step 4)."""

import torch.nn as nn


class VaniGRU(nn.Module):
    def __init__(self, in_dim: int = 43, hidden: int = 102, n_classes: int = 4):
        super().__init__()
        self.gru = nn.GRU(in_dim, hidden, batch_first=True)  # unidirectional = causal
        self.head = nn.Linear(hidden, n_classes)

    def forward(self, x):  # (B, L, 43) -> (B, L, 4)
        y, _ = self.gru(x)
        return self.head(y)
