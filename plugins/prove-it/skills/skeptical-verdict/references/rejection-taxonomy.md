# Rejection taxonomy

Seven labels. One per finding. Pick the label the evidence establishes, not the one that
sounds right. Every label below requires a test you ran.

## SURVIVES

**Means** — the defect is real, present in the code at HEAD, and a reachable input
produces the wrong behavior.

**Test that establishes it** — read the cited file at HEAD (`git show HEAD:pkg/cache/lru.go`),
confirm the construct is there, then walk one concrete input from a public entry point to the
wrong result. Where you can run it, write the failing case and watch it fail first.

**Worked example** — report: "`SessionStore.evict` in `pkg/cache/lru.go` removes the entry
from the map but not from the intrusive list." At HEAD the method does exactly that. A ten-line
Go test inserting 1000 keys past capacity reads `len(store.order)` as 1000, not the cap.
Unbounded growth on a path every request reaches. SURVIVES.

**Common misuse** — chosen because the report reads fluently. Fluency is not evidence. If you
cannot name the input and the wrong output, use UNPROVABLE IN THIS ENVIRONMENT and say what
you could not run.

## CITED CODE DOES NOT EXIST

**Means** — the construct the report reasons about is not in the tree at HEAD, and there is
no evidence it ever was.

**Test that establishes it** — grep the whole tree, not the cited file
(`rg -n 'validateToken' --hidden`), then check history
(`git log --oneline -S'validateToken' -- .`). Zero in both means the report invented it.

**Worked example** — report: "`atlas-index/src/reindex.ts` line 88 calls `parseOffset(raw)`
without a try/catch, so a malformed body throws a 500." `rg -n 'parseOffset' atlas-index/`
and `git log -S'parseAmount'` both return nothing, and the file has 61 lines. Function, call,
and line number are fabricated. CITED CODE DOES NOT EXIST.

**Common misuse** — applied when the code merely moved. A rename or a file split is not
non-existence: if `rg` finds the same logic under a new path, the finding may still be live.
Follow the move (`git log --follow -- old/path.py`) and judge the real code.

## ALREADY FIXED AT HEAD

**Means** — the defect described was real, and a commit in history corrected it before HEAD.

**Test that establishes it** — find the commit that changed the cited lines:
`git log -p -L '/def apply_offset/,/^$/:scheduler/window.py'`, or
`git log -S'<buggy expression>' -- scheduler/window.py`. Read the diff. Confirm the old side
matches the report and the new side does not, then confirm HEAD carries the new side.

**Worked example** — report: "`scheduler/window.py` applies the timezone offset before the
DST correction, so the correction lands on the shifted timestamp and the job fires an hour early." `git log -S'apply_offset'
-- scheduler/window.py` surfaces a commit that moves the offset call below the DST correction and
adds `test_dst_precedes_offset`. HEAD has the corrected order and the test passes. The
report describes the code as it was. ALREADY FIXED AT HEAD.

### The distinction most judges get wrong

These two are not interchangeable, and the difference is the *history*, not the tree. Both
end with "the code is not there now."

- CITED CODE DOES NOT EXIST is an **anchoring** failure. The line moved, was renamed, or was
  never written. History shows no matching defect. Nothing was ever wrong.
- ALREADY FIXED AT HEAD is a **staleness** failure. History shows the exact defect and the
  commit that removed it. The finding was correct against an older tree.

One command separates them: search history for the buggy construct.

```bash
git log --oneline -S'<buggy expression>' -- <path>
# empty          -> CITED CODE DOES NOT EXIST
# commits + fix  -> ALREADY FIXED AT HEAD
```

Getting this backwards costs in both directions. Calling a stale finding "does not exist" tells
the reporter their analysis was fabricated when it was merely late. Calling a fabricated finding
"already fixed" credits a phantom defect and invites a test for behavior never broken.

## REFUTED BY ITS OWN SCENARIO

**Means** — take the report's stated inputs, follow the report's stated path, and the outcome
the report predicts does not occur.

**Test that establishes it** — do not build a better scenario. Execute the one you were given,
literally, and record the result.

**Worked example** — report: "`acme-api` rejects valid uploads: `POST /v1/assets` with
`Content-Length: 5242880` hits the 5 MB limit and returns 413, because the check is `>=`."
The handler reads `if size > maxBytes`. Send exactly 5242880 bytes; the server returns 201.
The scenario as stated produces the opposite of the prediction.
REFUTED BY ITS OWN SCENARIO.

**Common misuse** — used when the scenario is *slightly* off but the defect is real under a
neighboring input. If `5242881` fails incorrectly for a different reason, that is a live
finding with a corrected scenario. Refutation requires the mechanism, not just the arithmetic,
to fail.

## REAL BUT NO REACHABLE CONSEQUENCE

**Means** — the code is exactly as described and is locally wrong, but no input from any entry
point reaches it in a state where the wrongness changes an observable outcome.

**Test that establishes it** — *demonstrate* unreachability, do not assert it. Enumerate every
caller (`rg -n 'unsafeParse\(' --type rust`, plus reflection and dynamic-dispatch sites), and
for each show the guard that makes the bad state impossible: a type that cannot hold the value,
a validated invariant upstream, no reachable call edge. Write the chain into the verdict.

**This label is the most dangerous one in the taxonomy.** It is what a lazy judge reaches for
when the finding is hard: the reasoning is long, the call graph is wide, and "probably
unreachable" ends the work. Every false green that shipped was once somebody's "no reachable
consequence." Treat an unsupported use of this label as a defect in the review itself.

**Worked example** — report: "`internal/retry/backoff.go` overflows `int64` when
`attempt > 63`, producing a negative sleep." The overflow is real. Every caller passes a
`Config` whose `MaxAttempts` is validated in `NewConfig` to `1..10`; the field is unexported
with no setter, and `rg -n 'MaxAttempts'` shows three sites, all in-package, all after
validation. The loop cannot reach 64. REAL BUT NO REACHABLE CONSEQUENCE, noting the
constructor is the load-bearing guard and should carry a test.

**Common misuse** — "this is internal, so it is unreachable." Internal is not unreachable; it
means the callers are in the repo, where you can enumerate them. If you cannot enumerate them,
use UNPROVABLE IN THIS ENVIRONMENT.

## SCOPE IMPRECISION, NOT A DEFECT

**Means** — the behavior is intentional or merely broader/narrower than a doc string suggests;
nothing computes a wrong answer and nothing fails.

**Test that establishes it** — find the intent in a test, a pre-existing comment, or a config
default, and confirm the behavior matches. The gap is between prose and code, not between code
and correctness.

**Worked example** — report: "`widget-service` `pom.xml` sets `<maven.compiler.release>17`
while the README says Java 21, so the build is misconfigured." The build runs, the artifact
targets 17, and 17 is a deliberate floor for a consumer on an older runtime; the README
sentence is about the developer toolchain. SCOPE IMPRECISION, NOT A DEFECT — fix the README.

**Common misuse** — used to wave off a documented-but-unenforced rule. A rule that lives only
in documentation and is never executed is a *missing gate*, which is a real finding. If the
README promises Java 21 and no step checks the toolchain, that gate is UNPROVEN and belongs
in the gate audit.

## UNPROVABLE IN THIS ENVIRONMENT

**Means** — the finding might be real, but this environment cannot supply the evidence that
would settle it.

**Test that establishes it** — name the missing capability and show you tried: no network egress
to the endpoint the code calls; no GPU for the kernel; two nodes needed and one available;
credentials absent by design. Record the command and the exact failure.

**Worked example** — report: "the `deploy` job in `.github/workflows/release.yml` publishes
before the integration suite finishes, because `needs:` omits `integration`." The `needs:`
omission is provable by reading the file, and that half SURVIVES as a missing dependency edge.
The claimed runtime interleaving under the hosted runner cannot be executed here and is
UNPROVABLE IN THIS ENVIRONMENT. Split the finding and label each half.

**Common misuse** — a polite decline when the check is merely tedious. Reading forty call
sites is tedious, not impossible. This label is for capability gaps, and the verdict must name
the capability and what would settle it.
