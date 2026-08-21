# Verdict template

A report claims defects. This template records what survived contact with the
code at HEAD. Every finding gets a verdict. No finding is accepted because it
sounds plausible.

---

## Header

```markdown
# Verdict on <report name>

- Report judged: <path or identifier of the report>
- Report written against: <commit sha the reporter saw>
- Current HEAD: <commit sha judged against>
- Date: <YYYY-MM-DD>
- Environment limits: <what cannot be executed or observed here>
```

State the limits before the first verdict. A finding you could not execute is
`UNPROVABLE IN THIS ENVIRONMENT`; the reader needs to know why up front.

## Summary table

```markdown
| # | Finding as received | Verdict |
|---|---|---|
| 1 | <the reporter's own words, trimmed> | SURVIVES |
```

Labels, used verbatim:

- `SURVIVES`
- `CITED CODE DOES NOT EXIST`
- `ALREADY FIXED AT HEAD`
- `REFUTED BY ITS OWN SCENARIO`
- `REAL BUT NO REACHABLE CONSEQUENCE`
- `SCOPE IMPRECISION, NOT A DEFECT`
- `UNPROVABLE IN THIS ENVIRONMENT`

## SURVIVORS

One block per surviving finding.

```markdown
### <n>. <short title>

Code at HEAD, `<path>:<line range>`:

<verbatim excerpt, copied not paraphrased>

- Failure path: <inputs or state -> the wrong result>
- Severity: <what breaks, for whom, how often>
- Reproduce: <exact command and expected output>
```

Quote the code literally. A paraphrase cannot be checked.

## DISCARDED

One block per discarded finding: the label, then the proof that earned it.

```markdown
### <n>. <short title> — <LABEL>

- Claimed: <the assertion>
- Checked: <command run, file read, line numbers>
- Proof: <what the check showed>
```

## Environment integrity

Close with the three facts that make the verdict trustworthy:

- Nothing was fixed.
- Nothing was committed.
- The working tree was verified intact.

---

# Example: filled verdict

```markdown
# Verdict on external-review-atlas-index

- Report judged: reviews/atlas-index-audit.md (6 findings)
- Report written against: <sha-b>
- Current HEAD: <sha-c>
- Date: 2031-06-02
- Environment limits: no network egress, so no live index-server calls; no ARM
  runner, so alignment claims on 32-bit targets cannot be executed.

| # | Finding as received | Verdict |
|---|---|---|
| 1 | Rounding in the shard split drops one token per document | SURVIVES |
| 2 | Retry loop resubmits a committed segment on timeout | SURVIVES |
| 3 | `ShardRouter.selectShard` ignores document locale | CITED CODE DOES NOT EXIST |
| 4 | Callback signature compared with `==`, timing attack | ALREADY FIXED AT HEAD |
| 5 | Concurrent counter update loses a document | REFUTED BY ITS OWN SCENARIO |
| 6 | Unbounded map in the dedupe cache leaks memory | REAL BUT NO REACHABLE CONSEQUENCE |

## SURVIVORS

### 1. Shard split drops a token

Code at HEAD, `src/shard/split.rs:44-49`:

```rust
let per_shard = total_tokens / shards.len() as i64;
for shard in shards {
    out.push(Segment { tokens: per_shard, shard: shard.id });
}
```

- Failure path: `total_tokens = 1000`, three shards. Each gets 333. The manifest
  records 999 tokens for a document that has 1000, and the reader rejects the
  manifest as inconsistent with the document it describes.
- Severity: silent loss of the trailing tokens of a document, so its last term
  is unsearchable, plus a manifest rejection that forces a full reindex.
- Reproduce: `cargo test shard::split::remainder_is_distributed` — currently
  absent; add it and it fails at the assertion `sum == total_tokens`.

### 2. Retry resubmits a committed segment

Code at HEAD, `atlas/client.py:118-127`:

```python
for attempt in range(3):
    try:
        return self._post("/v1/segments", body)
    except TimeoutError:
        continue
raise SegmentRejected(body["doc_id"])
```

- Failure path: the index server commits the segment, then the response times
  out. `body` carries no submission id, so attempt two commits a second copy.
  The document is returned twice by every query, and the library reports
  failure for both attempts.
- Severity: duplicate index entries on any request slower than the client read
  timeout.
- Reproduce: `pytest tests/atlas/test_retry.py -k timeout` against the local
  fake server configured to answer only after that timeout expires; the fake
  records two POSTs to `/v1/segments`.

## DISCARDED

### 3. Shard selection ignores document locale — CITED CODE DOES NOT EXIST

- Claimed: `ShardRouter.selectShard` picks by document count and never reads the
  locale field, per `src/main/java/atlas/ShardRouter.java:210`.
- Checked: `git grep -n "selectShard" -- '*.java'` at <sha-c>; also searched the
  full history with `git log -S selectShard --oneline`.
- Proof: no match at HEAD and no match in any commit. The file
  `ShardRouter.java` has 96 lines; there is no line 210. The finding describes
  code this repository never had.

### 4. Callback signature compared with `==` — ALREADY FIXED AT HEAD

- Claimed: `verify_signature` uses `==`, allowing a timing oracle.
- Checked: `git log -1 --format=%h -- callbacks/verify.go` returns `<sha-d>`,
  merged before <sha-c>.
- Proof: HEAD reads `if !hmac.Equal(expected, got) { return ErrSignature }`.
  The `==` comparison existed at <sha-b>, the revision the reporter read. Real
  then, gone now.

### 5. Concurrent counter update loses a document — REFUTED BY ITS OWN SCENARIO

- Claimed: two goroutines calling `Index.Apply` interleave a read-modify-write
  and lose an update. The report supplies the scenario: goroutine A reads the
  indexed count 100, B reads 100, both write 150.
- Checked: ran the report's own scenario as a test with `go test -race -run
  ApplyConcurrent -count 200`.
- Proof: `Index.Apply` takes `i.mu.Lock()` on entry (`index/apply.go:31`) and
  holds it through the write. The scenario as written cannot occur: B blocks
  until A releases. Race detector clean over 200 runs. The scenario the report
  chose is the one that disproves it.

### 6. Unbounded dedupe cache — REAL BUT NO REACHABLE CONSEQUENCE

- Claimed: `map[string]DocMeta` in `dedupe/store.go` grows without bound.
- Checked: read `store.go` in full; traced every caller of `Put`.
- Proof: the map is genuinely unbounded, so the observation is accurate. Its
  only constructor is `NewRequestStore`, called per request handler and dropped
  on return, so its lifetime is one request, bounded by the 64-entry batch cap
  at `api/batch.go:22`. Worth a comment, not a defect.

## Environment integrity

- Nothing was fixed. No source file was edited.
- Nothing was committed. No branch, no tag, no stash.
- Working tree verified intact: `git status --porcelain` is empty and
  `git rev-parse HEAD` still returns <sha-c>.
- Two findings survive; four fall. Findings 3 through 6 need no code change.
```

---

## Rules for filling this out

1. Judge against HEAD, not the revision the reporter saw.
2. One label per finding. If two fit, the stronger proof wins.
3. `UNPROVABLE IN THIS ENVIRONMENT` is a verdict, not a dodge: name the missing
   capability precisely enough that someone with it can finish.
4. Do not fix anything. Editing moves the evidence under the next verdict.
5. Quote code. A `SURVIVES` block that paraphrases is a false positive waiting.
