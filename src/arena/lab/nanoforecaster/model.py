"""A byte-level GPT for the yes/no questions (K5, nanoGPT style).

Reuses the pre-LayerNorm block of `arena.lab.tsfm.model`. Bytes 0 to 255 plus one pad id, learned
positions, a language-model head for pretraining and the margin of two logits (YES minus NO) at
the last position for the answer.
"""

from __future__ import annotations

import torch
from torch import nn

from arena.lab.tsfm.model import Block, Config

PAD = 256
VOCAB = 257
YES_ID, NO_ID = ord("Y"), ord("N")
MAX_LEN = 640


class NanoGPT(nn.Module):
    """Decoder-only transformer over bytes."""

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        w = cfg.width
        self.tok = nn.Embedding(VOCAB, w)
        self.pos = nn.Embedding(MAX_LEN, w)
        self.blocks = nn.ModuleList(Block(cfg) for _ in range(cfg.depth))
        self.ln = nn.LayerNorm(w)
        self.lm = nn.Linear(w, VOCAB, bias=False)
        self.lm.weight = self.tok.weight  # weight tying, as in nanoGPT

    def n_params(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        """ids (b, t) -> next-byte logits (b, t, VOCAB)."""
        h = self.tok(ids) + self.pos(torch.arange(ids.shape[1], device=ids.device))
        for blk in self.blocks:
            h = blk(h)
        logits: torch.Tensor = self.lm(self.ln(h))
        return logits

    def margin(self, ids: torch.Tensor) -> torch.Tensor:
        """YES minus NO logit at the last position, shape (b,)."""
        last = self(ids)[:, -1]
        margin: torch.Tensor = last[:, YES_ID] - last[:, NO_ID]
        return margin
