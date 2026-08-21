# beacon-ingest — security and correctness review

Reviewed release: 0.4.2. Five findings, ordered by the reviewer's severity call.

---

## F-1 — Retry backoff exceeds its documented ceiling

**File:** `src/ingest/retry.py` · **Symbol:** `backoff_seconds`

The docstring states the returned delay never exceeds `_MAX_DELAY`. The clamp
runs before jitter is applied, and jitter is proportional to the clamped value
rather than a fixed window, so the function returns up to `2 * _MAX_DELAY`.

**Failure scenario.** The downstream sink returns 503 for every forward. On
attempt 4 the raw delay is 8.0s, clamped to `_MAX_DELAY` = 8.0, then
`random.random()` adds up to another 8.0, so a single sleep reaches 16.0s. A
caller that sizes its own shutdown deadline from `_MAX_DELAY` — the only
published bound — is still sleeping when that deadline expires, and the batch is
dropped without ever being forwarded or recorded as failed.

---

## F-2 — Batch signature compared with `!=`

**File:** `src/ingest/receiver.py` · **Symbol:** `receive_batch`

The received header is compared to the computed HMAC digest with Python's `!=`,
which short-circuits on the first differing byte. `hmac.compare_digest` exists
for this comparison and is not used anywhere in the module.

**Failure scenario.** An attacker who can post to the intake endpoint measures
response latency across candidate digests, recovering the expected hex digest one
character at a time, then submits a forged batch under any `source` it chooses.
The signature is the only check the endpoint applies, so no additional access is
required.

---

## F-3 — Timestamp normalization truncates instead of rounding

**File:** `src/ingest/timestamps.py` · **Symbol:** `normalize_to_millis`

The conversion truncates with `int()` instead of rounding half up, so every
timestamp that is not an exact multiple of the target unit loses its remainder,
and always downward.

**Failure scenario.** Two records emitted a fraction of a tick apart normalize to
the same value, so a consumer that orders by the normalized timestamp sees a
fabricated tie and resolves it arbitrarily. A consumer that keys on
`(source, normalized timestamp)` collapses the two records into one and reports a
gap that never happened.

---

## F-4 — Dedupe keys are retained forever

**File:** `src/ingest/dedupe.py` · **Symbol:** `DedupeIndex.admit`

Admitted keys are written into `self._seen` as `self._seen[key] = True` and never
removed. The dictionary is the only bound on memory, and it has none.

**Failure scenario.** A receiver process that stays up accumulates one entry per
distinct key for its entire lifetime, and nothing ever reclaims an entry. The
process is eventually killed for memory, and every batch not yet forwarded at
that moment is redelivered by the sender with no duplicate suppression at all,
because the index died with the process.

---

## F-5 — `KeyError` on a body without `source`

**File:** `src/ingest/receiver.py` · **Symbol:** `_parse_batch`

`payload["source"]` is a bare subscript on caller-supplied JSON. A body lacking
the key raises `KeyError`, which is not `InvalidBatch` and is not caught anywhere
in the module.

**Failure scenario.** A malformed delivery reaches `_parse_batch` and the
uncaught `KeyError` escapes as a 500 rather than a 400, so the sender's retry
policy treats the delivery as a transient failure and re-sends it indefinitely.
