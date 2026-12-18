# Exercises for the owner (T519)

Three short exercises that build the ideas under `src/arena/lab/tsfm/` by hand. The agent wrote only the stubs and the tests. The
tests fail until you implement the stubs; they are not part of `make check`.

```bash
.venv/bin/pytest exercises -q
```

1. `micrograd_value.py`: a scalar autograd `Value` (add, mul, tanh, backward). Check: gradients match hand calculation and PyTorch.
2. `causal_attention.py`: single-head causal self-attention in NumPy. Check: equals the attention of `arena.lab.tsfm.model`.
3. `bpe_step.py`: count byte pairs and merge the most common one. Check: the worked example of the BPE article.

When all three pass, write your name and the date under "Done" in `docs/owner/learning-path.md`.
