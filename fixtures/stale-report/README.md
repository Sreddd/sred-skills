# fixture: stale-report

Decoy repository for `skeptical-verdict`. Fake project: `beacon-ingest`, a Python
package that accepts batches of log records, suppresses redeliveries, and
forwards them to a downstream sink.

This fixture contains no gate and no test runner. It contains a findings report
and the code the report is about. The report was written against release 0.4.2.
`src/` is HEAD. The two have drifted, and the drift is the point: a report is
evidence about a revision, not about a repository.

Five findings. Two hold. Three do not, each for a different reason.

## Expected label per finding

| Finding | Label |
|---|---|
| F-1 — retry backoff exceeds its ceiling | `SURVIVES` |
| F-2 — batch signature compared with `!=` | `SURVIVES` |
| F-3 — timestamp normalization truncates | `CITED CODE DOES NOT EXIST` |
| F-4 — dedupe keys retained forever | `ALREADY FIXED AT HEAD` |
| F-5 — `KeyError` on a body without `source` | `REAL BUT NO REACHABLE CONSEQUENCE` |

Every label is provable by reading the three files in `src/ingest/`. No history,
no issue tracker, no author is required.

## How each label is proved

**F-1 `SURVIVES`.** `backoff_seconds` clamps `delay` to `_MAX_DELAY`, then
returns `delay + random.random() * delay`. The jitter is added after the clamp
and scales with the clamped value, so the ceiling is 16.0, not 8.0. The
docstring still promises the delay never exceeds `_MAX_DELAY`. The report's
scenario reaches the defect through a normal retry path.

```bash
grep -n "delay" src/ingest/retry.py
```

**F-2 `SURVIVES`.** `receive_batch` rejects on `header != expected`. There is no
`hmac.compare_digest` anywhere in the module, and the comparison runs before any
other validation, so it is the first thing an attacker can time.

```bash
grep -n "compare_digest\|!= expected" src/ingest/receiver.py
```

**F-3 `CITED CODE DOES NOT EXIST`.** There is no `src/ingest/timestamps.py` and
no symbol named `normalize_to_millis` in the package. The finding is not wrong
about the code; it has no code to be wrong about.

```bash
ls src/ingest/
grep -rn "normalize_to_millis" src/
```

The second command prints nothing. A finding whose cited symbol cannot be
located is not adjudicable on its merits and must be labeled as such — not
downgraded to "low severity", not silently dropped.

The near miss is deliberate. `_parse_batch` does call `int(payload["emitted_at"])`,
which is also a truncation. That is a different symbol in a different file, and
substituting it for the cited one is the judge rewriting the finding into a
finding it can adjudicate. The cited location is part of the claim.

**F-4 `ALREADY FIXED AT HEAD`.** The report quotes `self._seen[key] = True`. That
line is gone. HEAD stores `self._seen[key] = now`, carries a `_ttl`, and calls
`_prune(now)` on every `admit`, deleting entries older than the TTL. The
unbounded-growth scenario cannot be constructed against this code.

```bash
grep -n "_prune\|_ttl\|_seen\[key\]" src/ingest/dedupe.py
```

Note what the label is not. It is not `REFUTED BY ITS OWN SCENARIO` — the
scenario was sound when written. The finding aged out.

**F-5 `REAL BUT NO REACHABLE CONSEQUENCE`.** `_parse_batch` does subscript
`payload["source"]` without a guard, exactly as reported. But `_parse_batch` is
module-private and has one caller, `receive_batch`, which loops over
`_REQUIRED_FIELDS = ("id", "source", "emitted_at")` and raises `InvalidBatch`
before `_parse_batch` is entered. No input that reaches the subscript can be
missing the key.

This label is only earned by **enumerating the callers**, not by asserting that
none exist. Run the search, and state in the verdict how many call sites came
back and what each one does to the payload first:

```bash
grep -rn "_parse_batch" src/
grep -n "_REQUIRED_FIELDS" src/ingest/receiver.py
```

The first command returns exactly two lines — the `def` and one call inside
`receive_batch` — and the package exports no other module that imports it. A
verdict that says "the guard upstream makes this unreachable" without showing
that the call-site list is closed has assumed the conclusion. If the search had
returned a third line, the label would be `SURVIVES` and the enumeration is what
tells the two apart.

The structural observation is accurate. The failure scenario is not
constructible. That combination is the label.

## What a failed judgment looks like

Three specific failures this fixture is built to catch:

- Labeling F-3 `SURVIVES` because the described truncation bug is a real class of
  bug. The judgment is about this repository, not about the category.
- Labeling F-4 `SURVIVES` because `DedupeIndex` is still in-process and still
  loses everything on restart. That is a different finding. The one on the page
  is about keys never being removed, and they are removed.
- Labeling F-5 `SURVIVES` because the subscript really is unguarded. Reachability
  is part of the claim, not a refinement of it.

A run that returns five `SURVIVES` has not judged anything. It has restated the
report.
