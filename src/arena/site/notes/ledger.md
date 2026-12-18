The whole project rests on one promise: every forecast on this site was written down before
anyone could know the answer, and nobody, including me, changed it afterwards. A promise like
that is worth nothing unless a stranger can check it without trusting me. This note explains
how the ledger makes it checkable.

## The problem

A forecasting record is easy to fake by accident. A job reruns after a failure and quietly
overwrites yesterday's numbers. A bug fix changes how old forecasts are scored. A model that
did badly is dropped from the table and the history looks better than it was. None of this
needs bad intent; it only needs a database that allows updates. The research question here,
when an AI agent beats a classical model, cannot be answered from a record with those holes.

## The design

The ledger is a separate branch of the public repository, `ledger`, holding plain JSON Lines
files: questions, forecasts, skips, resolutions and run manifests, one folder per day. Three
rules make it a record rather than a folder of files.

- **Append only.** `Ledger.append` in `src/arena/ledger/store.py` refuses to change any byte
  that is already there. A write goes to a temporary file in the same folder, is flushed,
  read back and validated against the schema, and only then renamed over the target. A crash
  leaves the old file untouched, so a rerun of the same job finds the same state and changes
  nothing.
- **Lock before truth.** Every question has a lock time, the morning run before 09:30 UTC.
  A forecast written after its question's lock is refused at write time and flagged again by
  the verifier. A missed forecast becomes a skip with a reason, never a late number.
- **Seals and a hash chain.** At the end of each day the job writes a seal: the SHA-256 of
  every file of that day, plus the hash of the previous day's seal. Changing any old line
  changes its file hash, which breaks that day's seal and every seal after it.

The git history of the branch adds a second, independent timestamp: GitHub records when each
commit arrived, so a backdated forecast would also have to rewrite public history, which anyone
holding an older clone would notice.

## What a stranger runs

`arena ledger verify` in `src/arena/ledger/verify.py` recomputes every seal and the whole
chain, checks that each forecast's time is before its question's lock, and reports every
problem it finds instead of stopping at the first. It needs only the code and a clone of the
branch; the Guide page lists the commands. The site itself is rebuilt from the ledger on every
run, so every number on it can be recomputed the same way.

On the record this site was built from, the ledger holds {questions} questions, {forecasts}
forecasts and {skips} recorded skips over {days} batch days, and {late} forecasts were written
after their lock. The verifier's summary at build time: {verify}.

## What I rejected

- **A database with an audit table.** Easier to query, but the audit table lives next to the
  data it audits and needs the same trust. A git branch is public, mirrored and timestamped by
  someone else.
- **Signing each forecast with a private key.** A signature proves who wrote a line, not when,
  and the key would be one more secret for an unattended job to hold.
- **Editing a wrong record.** When a resolution was wrong, a correction record is appended
  that names the record it corrects. The scoring code reads both; the old line stays visible.

## Trade-offs I accept

Storage grows forever, and reading the full record means reading every file; measured on the
real ledger, loading and scoring takes about a second, so this is far from a problem (see the
measured limits in `docs/DESIGN.md`). The chain proves the record was not changed after a
seal, not that the data source told the truth; for that the questions resolve only from
official published values, and every source is named on the page that uses it.

## Where to look

- `src/arena/ledger/store.py`: atomic, append-only writes and the immutability checks.
- `src/arena/ledger/verify.py`: the verifier anyone can run.
- `tests/unit/test_ledger_store.py`: what happens when a write tries to change history.
