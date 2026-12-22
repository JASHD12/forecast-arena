"""A small decoder-only transformer over day patches (T514).

Written in the style of Karpathy's nanoGPT `model.py` (MIT; the structure, not the code, is
borrowed): pre-LayerNorm blocks, causal self-attention, a GELU MLP, one size dial `depth`
(nanochat). A patch is the 24 hourly prices of one day; the output at position t is the
24 x 13 quantiles of day t+1. Prices are scaled by the running mean and standard deviation of
the window so far, so position t never sees anything after day t.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import torch
from torch import nn

from arena.decision.value import LEVELS

PATCH = 24
N_LEVELS = len(LEVELS)
MAX_CTX = 28
MIN_POS = 3  # positions before this have too little history for a stable scale


@dataclass(frozen=True)
class Config:
    """Model size from one dial: width = 64 x depth, heads = depth."""

    depth: int = 2
    dropout: float = 0.0

    @property
    def width(self) -> int:
        return 64 * self.depth


class Attention(nn.Module):
    """Multi-head causal self-attention."""

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.heads = cfg.depth
        self.qkv = nn.Linear(cfg.width, 3 * cfg.width)
        self.proj = nn.Linear(cfg.width, cfg.width)
        self.drop = nn.Dropout(cfg.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, t, c = x.shape
        q, k, v = self.qkv(x).split(c, dim=2)
        q, k, v = (z.view(b, t, self.heads, c // self.heads).transpose(1, 2) for z in (q, k, v))
        att = (q @ k.transpose(-2, -1)) / math.sqrt(k.shape[-1])
        mask = torch.triu(torch.ones(t, t, dtype=torch.bool, device=x.device), diagonal=1)
        att = att.masked_fill(mask, float("-inf")).softmax(dim=-1)
        y = (att @ v).transpose(1, 2).reshape(b, t, c)
        out: torch.Tensor = self.drop(self.proj(y))
        return out


class Block(nn.Module):
    """Pre-LayerNorm transformer block."""

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.ln1 = nn.LayerNorm(cfg.width)
        self.attn = Attention(cfg)
        self.ln2 = nn.LayerNorm(cfg.width)
        self.mlp = nn.Sequential(
            nn.Linear(cfg.width, 4 * cfg.width),
            nn.GELU(),
            nn.Linear(4 * cfg.width, cfg.width),
            nn.Dropout(cfg.dropout),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.ln1(x))
        out: torch.Tensor = x + self.mlp(self.ln2(x))
        return out


def running_scale(x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Causal mean and standard deviation per position of a (b, t, 24) window."""
    n = (torch.arange(x.shape[1], device=x.device, dtype=x.dtype) + 1) * PATCH
    s1 = x.sum(-1).cumsum(1)
    s2 = (x * x).sum(-1).cumsum(1)
    mu = s1 / n
    var = (s2 / n - mu * mu).clamp_min(0.0)
    return mu, var.sqrt().clamp_min(1.0)


class TSModel(nn.Module):
    """Prices of days 0..t in, quantiles of day t+1 out (in EUR/MWh)."""

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        w = cfg.width
        self.embed = nn.Linear(PATCH, w)
        self.pos = nn.Embedding(MAX_CTX, w)
        # calendar of the predicted day; zero-initialised, so mid-training starts from
        # the pretrained function
        self.weekday = nn.Embedding(7, w)
        self.month = nn.Embedding(12, w)
        self.holiday = nn.Embedding(2, w)
        for e in (self.weekday, self.month, self.holiday):
            nn.init.zeros_(e.weight)
        self.blocks = nn.ModuleList(Block(cfg) for _ in range(cfg.depth))
        self.ln = nn.LayerNorm(w)
        self.head = nn.Linear(w, PATCH * N_LEVELS)
        self.use_calendar = False

    def n_params(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(self, x: torch.Tensor, cal: torch.Tensor | None = None) -> torch.Tensor:
        """x: (b, t, 24) prices; cal: (b, t, 3) long (weekday, month-1, holiday) of day i+1.
        Returns (b, t, 24, 13) quantiles of day i+1 for every position i, sorted per hour."""
        b, t, _ = x.shape
        mu, sd = running_scale(x)
        z = (x - mu[..., None]) / sd[..., None]
        h = self.embed(z) + self.pos(torch.arange(t, device=x.device))
        if self.use_calendar and cal is not None:
            h = h + self.weekday(cal[..., 0]) + self.month(cal[..., 1]) + self.holiday(cal[..., 2])
        for blk in self.blocks:
            h = blk(h)
        out = self.head(self.ln(h)).view(b, t, PATCH, N_LEVELS)
        out = out * sd[..., None, None] + mu[..., None, None]
        return torch.sort(out, dim=-1).values  # quantiles never cross


def pinball(pred: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    """Pinball loss per element over the last (level) axis; pred (..., 13), y (...,)."""
    tau = torch.tensor(LEVELS, dtype=pred.dtype, device=pred.device)
    d = y[..., None] - pred
    return torch.maximum(tau * d, (tau - 1) * d).mean(-1)


def state_hash(model: nn.Module) -> str:
    """sha256 of the weights (determinism tests and the report)."""
    import hashlib

    h = hashlib.sha256()
    for k, v in sorted(model.state_dict().items()):
        h.update(k.encode())
        h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()


def extra(model: TSModel) -> dict[str, Any]:
    """Size facts for the report."""
    return {"depth": model.cfg.depth, "width": model.cfg.width, "params": model.n_params()}
