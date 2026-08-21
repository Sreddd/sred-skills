# Gate audit report template

Copy this structure verbatim. Fill every field. A field you cannot fill is a
finding, not a blank.

---

## Header

```markdown
# Gate audit: <repository or subtree>

- Scope audited: <paths, jobs, or workflows actually probed>
- Revision: <commit sha the audit ran against>
- Date: <YYYY-MM-DD>
- Runner: <local shell | CI job name | both>
```

## Main table

One row per gate. A gate is any step that claims to be able to fail the build:
a test command, a linter, a type check, a coverage threshold, a schema
validation, a license check.

```markdown
| Gate | Where | Verdict | Proof |
|---|---|---|---|
| <command> | <file:step> | BITES | <mutation -> observed failure> |
```

Verdicts, used verbatim, no synonyms:

- `BITES` — a mutation was applied, the gate failed, the mutation was reverted.
- `CANNOT FAIL` — a mutation that should have failed the gate was applied and
  the gate still exited 0.
- `NEVER RUNS` — the step is not reached: wrong trigger, wrong branch filter,
  wrong path filter, or it sits behind a step that always fails first.
- `UNPROVEN` — not probed. This is not a pass. It is an admission.

## Gates that cannot fail

One block per `CANNOT FAIL` and per `NEVER RUNS` finding.

```markdown
### <gate name>

- Gate: <exact command and where it is declared>
- Mutation: <the edit made to break it>
- Observed: <exit code, output line, job conclusion>
- Pattern: <one of the nine false-green patterns>
- Minimal fix: <smallest change that makes the gate bite>
```

The mutation must be concrete and reversible. "Broke a test" is not a mutation.
"Changed `assert total == 7` to `assert total == 8` in `tests/test_totals.py`"
is a mutation.

## Gates not probed

List every gate you did not mutate, and why. Time, environment, cost, missing
credentials — say which.

Omitting this section makes the report itself a false green. A reader who sees
five `BITES` rows and no omission list concludes the pipeline is sound. If four
more gates went untouched, that conclusion is wrong and the report caused it.

---

# Example: filled report

```markdown
# Gate audit: widget-service

- Scope audited: .github/workflows/ci.yml, Makefile, tox.ini
- Revision: <sha-a>
- Date: 2031-03-14
- Runner: local shell + GitHub Actions (pull_request)

| Gate | Where | Verdict | Proof |
|---|---|---|---|
| `pytest -q` | ci.yml:test | BITES | flipped an assertion -> exit 1, job red |
| `mypy src/` | ci.yml:types | BITES | added `x: int = "s"` -> exit 1 |
| `cargo clippy -D warnings` | ci.yml:lint | BITES | unused import -> exit 101 |
| `pytest --cov --cov-fail-under=80` | tox.ini:[testenv:cov] | CANNOT FAIL | emptied a covered module -> exit 0 |
| `go test ./integration/...` | ci.yml:integration | NEVER RUNS | zero packages matched, exit 0 |

## Gates that cannot fail

### Coverage threshold

- Gate: `pytest --cov=src --cov-fail-under=80` in `tox.ini`, env `cov`
- Mutation: deleted the body of `src/notify/throttle.py` and replaced it with
  `raise NotImplementedError`.
- Observed: `Required test coverage of 80% reached. Total coverage: 94%`,
  exit 0. Coverage rose, because the deleted lines left the denominator too.
  The suite never imported the module, so no test broke either.
- Pattern: test asserts against its own copy — `tests/test_throttle.py`
  declares a local `def next_window(...)` fixture and asserts against that,
  not against `src.notify.throttle`.
- Minimal fix: delete the local fixture; import the real symbol:

    from src.notify.throttle import next_window

  Then the coverage number and the assertions both point at shipped code.

### Integration suite

- Gate: `go test ./integration/...` in `.github/workflows/ci.yml`, step
  `integration`.
- Mutation: added `func TestMustFail(t *testing.T) { t.Fatal("probe") }` under
  `integration/smoke/`.
- Observed: `no Go files in .../integration`, exit 0, job green. The tests live
  in `test/integration/`, one directory deeper than the pattern reaches, and
  the module path in `go.mod` does not include the `integration` prefix at all.
- Pattern: empty match passes.
- Minimal fix: point the pattern at the real tree and fail on an empty match:

    - name: integration
      run: |
        test -n "$(go list ./test/integration/... 2>/dev/null)" || { echo "no packages matched"; exit 1; }
        go test ./test/integration/...

## Gates not probed

- `npm run lint:css` (ci.yml:styles) — UNPROVEN. The step runs a tool fetched at
  job start with no version pin, so today's binary is not tomorrow's; no local
  Node toolchain here to mutate a stylesheet and observe the exit code.
- `mvn verify -Plicense` (ci.yml:license) — UNPROVEN. Requires the internal
  artifact mirror; no credentials available. The step is also declared with
  `continue-on-error: true`, which is the absent-script pattern in disguise;
  treat as suspect until probed.
- Browser matrix in `playwright.config.ts` (`firefox`, `webkit`) — UNPROVEN.
  The CI job passes `--project=chromium` only, so the other two entries are a
  promise never exercised. Probing needs the full browser set installed.
- Deploy job `release` — not probed by design. It runs only on tags; mutating
  it means pushing a tag, which this audit does not do.

Three gates bite. One coverage gate is decorative. One integration suite has
never executed a single test. Four more gates are unproven and must not be
counted as passing.
```

---

## Rules for filling this out

1. Revert every mutation. The audit leaves the tree byte-identical. State that
   you verified it.
2. Never record `BITES` from reading the config. Reading proves intent; only a
   mutation proves behavior.
3. A gate that fails for the wrong reason is not `BITES`. If your mutation
   crashed the runner before the assertion ran, that is `UNPROVEN`.
4. Order matters. If an unstable step sits ahead of an expensive one, note it
   even when both bite — ordering hides the real gates, and the cheap red masks
   what the slow gate would have said.
5. Watch for the impossible gate: a step that cannot pass under any input fails
   first every run and buries every honest gate behind it. It looks like a red
   build, so nobody looks further.
6. Count the verdicts in a summary line. Three numbers: gates that bite, gates
   that cannot, gates unproven. A reader who stops after one line should still
   get the shape of the pipeline.
7. A resource the runtime blocks silently — a stylesheet a policy rejects, a
   script a sandbox attribute blocks, a request CORS drops — throws nothing and
   turns green. If a gate depends on a fetched resource, prove the fetch happened.
