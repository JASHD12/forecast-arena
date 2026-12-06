"""T515: Newton-Schulz orthogonalisation and the hybrid optimiser."""

from __future__ import annotations

import torch

from arena.lab.tsfm.model import Config, TSModel
from arena.lab.tsfm.muon import Hybrid, orthogonalise


def test_orthogonalise_gives_near_orthogonal_rows() -> None:
    torch.manual_seed(0)
    g = torch.randn(6, 10)
    o = orthogonalise(g)
    s = torch.linalg.svdvals(o)
    assert o.shape == g.shape
    assert float(s.max()) < 1.5 and float(s.min()) > 0.4  # singular values pushed towards 1


def test_hybrid_steps_the_matrices_and_the_rest() -> None:
    torch.manual_seed(0)
    m = TSModel(Config(depth=1))
    opt = Hybrid(m, lr=1e-3, weight_decay=0.0)
    before = {n: p.detach().clone() for n, p in m.named_parameters()}
    out = m(torch.rand(2, 5, 24) * 100)
    out.mean().backward()
    opt.step()
    moved = [n for n, p in m.named_parameters() if not torch.equal(p, before[n])]
    assert any(n.startswith("blocks.") and n.endswith("weight") for n in moved)
    assert "embed.weight" in moved
