"""Muon optimiser for the 2-D weight matrices (T515).

Muon (Keller Jordan, 2024; used by Karpathy's nanochat and autoresearch, MIT) replaces the
momentum update of a weight matrix by its nearest orthogonal matrix, computed with a few
Newton-Schulz iterations. This is our own small implementation of the published algorithm, with
the published quintic coefficients; nothing is copied from those repositories. Parameters that
are not 2-D matrices (embeddings, biases, norms, the head) are left to AdamW by `build`.
"""

from __future__ import annotations

from collections.abc import Iterable

import torch

NS_COEFFS = (3.4445, -4.7750, 2.0315)


def orthogonalise(g: torch.Tensor, steps: int = 5) -> torch.Tensor:
    """Approximate the nearest semi-orthogonal matrix of `g` (Newton-Schulz, quintic)."""
    a, b, c = NS_COEFFS
    x = g / (g.norm() + 1e-7)
    flip = x.shape[0] > x.shape[1]
    if flip:
        x = x.T
    for _ in range(steps):
        m = x @ x.T
        x = a * x + (b * m + c * m @ m) @ x
    out: torch.Tensor = x.T if flip else x
    return out


class Muon(torch.optim.Optimizer):
    """Muon with Nesterov momentum for a list of 2-D parameters."""

    def __init__(
        self, params: Iterable[torch.nn.Parameter], lr: float = 0.02, momentum: float = 0.95
    ) -> None:
        super().__init__(params, {"lr": lr, "momentum": momentum})

    @torch.no_grad()
    def step(self, closure: object = None) -> None:  # type: ignore[override]  # the training loop never passes a closure
        for group in self.param_groups:
            for p in group["params"]:
                if p.grad is None:
                    continue
                st = self.state[p]
                buf = st.get("buf")
                if buf is None:
                    buf = st["buf"] = torch.zeros_like(p)
                buf.mul_(group["momentum"]).add_(p.grad)
                upd = p.grad.add(buf, alpha=group["momentum"])  # Nesterov
                upd = orthogonalise(upd)
                scale = max(1.0, p.shape[0] / p.shape[1]) ** 0.5
                p.add_(upd, alpha=-group["lr"] * scale)


class Hybrid:
    """Muon for matrices inside the transformer blocks, AdamW for everything else."""

    def __init__(self, model: torch.nn.Module, lr: float, weight_decay: float) -> None:
        mats = [p for n, p in model.named_parameters() if n.startswith("blocks.") and p.ndim == 2]
        ids = {id(p) for p in mats}
        rest = [p for p in model.parameters() if id(p) not in ids]
        self.opts = [
            Muon(mats, lr=lr * 20),  # Muon's usual rate is about 20x AdamW's
            torch.optim.AdamW(rest, lr=lr, weight_decay=weight_decay),
        ]

    def zero_grad(self) -> None:
        for o in self.opts:
            o.zero_grad()

    def step(self) -> None:
        for o in self.opts:
            o.step()
