# Evidence standards by finding class

The bar rises with the severity claimed. A style note needs a diff. A crash needs a
reproduction. A remote-code-execution claim needs a demonstrated path from attacker-controlled
input to the sink. Claiming high severity takes on the matching burden of proof; if the evidence
only supports a lower class, judge the finding at the class the evidence reaches and say so.

Two rules apply everywhere below. Verify against HEAD, never against the snippet in the report.
And run the cheap test before writing the long argument: a five-line reproduction settles what a
page of reasoning only suggests.

## Crash

**What the report must show** — the entry point, the input, the faulting frame, and the signal
or exception type. "Can panic" is not a finding; "panics on an empty slice from `/v2/batch` with
`[]` as the body" is.

**What you must verify yourself** — that the faulting construct is at HEAD and that the input
can arrive in that shape. Trace back through the deserializer or validator. A `slice[0]` is
only a crash if something upstream lets an empty slice through.

**What is NOT sufficient** — an unchecked index, an `unwrap()`, a raw `dict[key]`, or a nil
dereference spotted by pattern. Those are shapes, not crashes. Rust code is full of `unwrap()`
on values proven non-empty three lines above.

**How to test it cheaply** — feed the input directly to the smallest unit that owns the fault.

```python
def test_empty_batch_does_not_crash():
    with pytest.raises(IndexError):
        summarize_batch([])   # if this passes, the crash is real; if it errors cleanly, it is not
```

For a compiled target, one case beats reading the call graph:
`cargo test --lib parser::tests::empty_input -- --nocapture`.

## Data loss

**What the report must show** — which durable state is destroyed or corrupted, the operation
that does it, and whether recovery is possible. Separate "recoverable from a backup" from "gone."

**What you must verify yourself** — the write path end to end, including transaction boundaries.
Check whether the destructive step sits inside the same transaction as the rollback that would
undo it. Read the migration, not the model.

**What is NOT sufficient** — a `DELETE` or `TRUNCATE` in a migration file. Migrations delete on
purpose. The finding needs deletion outliving intent: a partial write committed, a retry
re-applying a non-idempotent mutation, a cascade nobody declared.

**How to test it cheaply** — run the operation against a scratch database and read the rows back.
If the claim is about partial application, open a transaction, issue the destructive statement,
kill the connection mid-flight, then `SELECT` the row: unchanged means the boundary holds. For a
migration tool, run forward-then-backward on a throwaway schema and compare row counts at each end.

## Security

**The bar is highest here, and it is a demonstrated exploitation path — not a suspicious
pattern.** Three links, all of them shown: an input an attacker controls, an uninterrupted path
from that input to the dangerous sink, and an outcome that crosses a trust boundary. Missing any
link, it is not a security finding; it may still be a correctness finding, judged as one.

**What the report must show** — the source (parameter, header, filename, message field), the
sink (`exec`, template render, SQL string, deserializer, path join), every hop between, and the
concrete effect: read a file the caller may not read, run a command, forge a session.

**What you must verify yourself** — the sanitizers on the path, which frameworks insert
silently. Does the ORM parameterize, does the template engine autoescape, is the path normalized
before the join? Confirm the source is attacker-controlled, not an operator-set config value.

**What is NOT sufficient** — string concatenation near a query; `eval` or `child_process.exec`
present in the file; a dependency CVE the code does not exercise; "user input flows into the
database." None of those crosses a trust boundary on its own.

**How to test it cheaply** — send the payload and read the response. For injection, a
distinguishable side effect beats an error message.

```bash
curl -s 'https://staging.example.test/search?q=%27%20OR%201%3D1%20--' | jq '.results | length'
```

A count matching the unfiltered table size demonstrates the path; zero rows for a literal
`' OR 1=1 --` means the pattern was cosmetic. For traversal, request `../../etc/hostname`
through the real handler and see whether bytes come back. For deserialization, build the payload
and observe which constructor runs — do not argue from the library's reputation.

## Concurrency

**What the report must show** — the operations that interleave, the shared state, the specific
interleaving, and which invariant it breaks. "Not thread-safe" is a claim, not a finding.

**What you must verify yourself** — whether a lock, channel, single-threaded executor, or
immutable copy already prevents the interleaving. Many "races" are on state confined to one
goroutine or one event-loop tick.

**What is NOT sufficient** — a shared map without a mutex, a check-then-act shape, an
`AtomicInteger` covering two fields. Those are candidates. A passing run does not settle the
other direction either: a race that survives ten runs is not disproved.

**How to test it cheaply** — use the detector the toolchain ships: `go test -race ./internal/...`,
or a thread sanitizer build. Where none exists, force the interleaving with a barrier, an
injected sleep, or a stubbed clock. If you can do neither, the finding is unprovable here —
label it, do not guess.

## Performance

**What the report must show** — the complexity claim or measured cost, the input size at which
it matters, and the path that reaches it with that size. A regression claim needs a before and
an after measured the same way.

**What you must verify yourself** — the realistic input size. An O(n²) loop over a list the
schema bounds to 12 elements costs nothing. Find the bound before accepting the severity, and
confirm the hot path is hot.

**What is NOT sufficient** — a nested loop; a query inside a `for`; "this allocates." N+1
claims need the query count, not the code shape — a prefetch or a dataloader may already
collapse them.

**How to test it cheaply** — measure two input sizes and compare the ratio to the claim.

```bash
hyperfine --warmup 3 './widget-service --fixture small.json' './widget-service --fixture large.json'
```

On the JVM, one JMH `@Benchmark` over the same two fixtures serves the same purpose. Ten-times
the input for roughly ten-times the time refutes a quadratic claim; a hundred-times the time
confirms it. For query counts, turn on statement logging and count.

## Correctness

**What the report must show** — the input, the expected output with a reason it is right (a spec
line, a test, a documented contract), and the actual output.

**What you must verify yourself** — that the expectation has a source outside the report. Half
of correctness findings are preference dressed as a rule. Find the authority: an RFC, a schema,
an existing test asserting the opposite, a comment stating the invariant.

**What is NOT sufficient** — "this looks wrong"; a comparison against how another module does
it; a rounding or timezone complaint with no expected value stated.

**How to test it cheaply** — write the assertion the report implies and run it.

```javascript
test('a daily job rolls over at midnight in the configured timezone, not UTC', () => {
  expect(scheduledDay('2031-06-10T04:30:00Z', 'America/Chicago')).toBe('2031-06-09');
});
```

A failing test proves the finding. A passing one ends the discussion faster than code reading.

## Style and convention

**What the report must show** — the rule and where it is written down. A convention that exists
only in the reporter's head is not a finding.

**What you must verify yourself** — whether a configured tool already enforces it, and whether
that tool runs in the pipeline. A lint rule defined but never executed is a missing gate, the
more interesting finding.

**What is NOT sufficient** — personal preference, formatting the formatter does not flag, naming
opinions, "this file is too long." Severity here is the lowest available and cannot be inflated
by invoking maintenance cost.

**How to test it cheaply** — run the linter (`ruff check src/telemetry/sampler.py`), then confirm
the rule is enforced rather than merely configured.

```yaml
- name: lint
  run: ruff check .        # not: ruff check . || true
```

If the tool is silent on a rule the report insists on, the rule is unwritten. Either propose
adding it to the config, which turns an opinion into an enforced gate, or drop the finding.
