# Core exercises: rebuild the heart of the project by hand (T551)

The code of Forecast Arena was written by AI coding agents (see `docs/HOW_THIS_WAS_BUILT.md`). These
three exercises are how you prove, to yourself and in an interview, that you can write and defend
its core without help. The agent wrote only the specs (in each file's docstring) and the tests.

| File | What you build | The project's version (read it after) |
|---|---|---|
| `ledger_chain.py` | a hash-chained append-only log with verify | `src/arena/ledger/` |
| `scoring.py` | Brier score, paired day-block bootstrap, reliability table | `src/arena/scoring/` |
| `asof.py` | an as-of store that never shows data from the future | SPEC 7.0, `src/arena/sources/` |

```bash
.venv/bin/pytest exercises/core -q
```

Rules: write it yourself, no AI assistant, about 60 to 90 minutes each; commit each one under your
own name (`git commit` from your machine) so the history shows it. When a file no longer raises
`NotImplementedError`, `scripts/authorship_stats.py` lists it on the "How this was built" page.
Then explain it out loud in five minutes, as if to an interviewer, using the "Interview angle"
questions in its docstring.
