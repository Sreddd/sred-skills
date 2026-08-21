---
name: honest-gates
description: >-
  Audit verification gates that pass without verifying anything. A gate that cannot fail is
  not a gate. Use when a test suite, CI pipeline, lint step, coverage threshold, or pre-commit
  hook reports success and you need to know whether it actually checked anything; when a bug
  reached production despite a green pipeline; when coverage looks suspiciously high or
  suspiciously stable; when writing or reviewing a CI workflow; and before reporting a task
  complete on the strength of a passing gate. Do not use to write new tests or to raise
  coverage numbers — this skill judges gates, it does not build them.
license: MIT
---

# Honest Gates

A gate is any step that claims to verify something: a test suite, a lint run, a type check, a
coverage threshold, a CI job, a pre-commit hook. Each one answers two questions that almost no
repository has ever asked of it. **Can this fail?** Is there any state of the code that turns
this step red. **Did it run?** On this commit, over these files, did the step execute at all.
A green square that cannot answer both is not evidence about the code. It is evidence about
nothing. This skill interrogates gates one at a time and reports which ones bite.

## The falsification move

For every gate, build the smallest break that *must* turn it red, apply it, run the gate,
revert. That is the method. Three probes, three ecosystems:

```go
// widget-service: gut the function the suite claims to cover.
func ParseAmount(s string) (int64, error) {
	return 0, nil // was: real parsing
}
```

```bash
go test ./... && echo "GATE DID NOT BITE"
```

```python
# beacon-ingest: make the module unimportable. Coverage thresholds should collapse.
raise NotImplementedError("probe")
```

```bash
pytest --cov=ingest --cov-fail-under=85; echo "exit=$?"
```

```bash
# acme-api: prove the linter's glob descends into nested directories.
printf 'const x=;\n' > src/internal/deep/probe.ts
npx eslint . ; echo "exit=$?"   # exit 0 means the glob never reached this file
rm src/internal/deep/probe.ts
```

If nothing you break turns the gate red, the gate is decoration — regardless of how long it
has been green. The nine patterns below are where to look first, not the method. The method is
falsification. A gate you have not broken is a gate you have not tested.

## Inventory the gates first

You cannot audit what you have not listed. Collect four sources:

- **Manifest scripts** — `package.json` scripts, `Makefile` targets, `[tool.*]` in `pyproject.toml`,
  `Cargo.toml` aliases, Maven plugin bindings in `pom.xml`.
- **CI steps** — every `run:` and every `uses:` in `.github/workflows/`.
- **Hooks** — `.pre-commit-config.yaml`, `.husky/`, `core.hooksPath`.
- **Thresholds** — coverage minimums, lint severities, type-checker strict flags.

```bash
rg -n '^\s*(run|uses|if):' .github/workflows/
rg -n 'continue-on-error|--if-present|\|\| true|-DskipTests|--no-verify' .
```

One row per gate. Anything that claims to verify goes on the list, including the ones everybody
assumes are fine.

## Nine ways a gate lies

Full diagnosis and repair for each in [./references/catalogue.md](./references/catalogue.md);
ecosystem-specific commands in [./references/by-ecosystem.md](./references/by-ecosystem.md).

1. **Empty match passes** — the runner exits 0 with zero files matched; the glob never descends.
2. **Absent script passes** — `--if-present`, `|| true`, `continue-on-error: true`.
3. **Impossible gate** — a step that cannot pass under any condition, failing first and hiding
   every real gate behind it.
4. **Missing gate** — the rule exists only in documentation; no step executes it.
5. **Test asserts against its own copy** — the test declares its own copy of the logic; deleting
   the whole module leaves the suite green.
6. **Promise never exercised** — minimum version, browser matrix, locale: declared in the
   manifest, never run.
7. **Unpinned tool** — the runner downloads the latest version each run; the config schema
   drifts; the build is unreproducible.
8. **Silently blocked resource** — CSP, permission, or CORS blocks it and nothing throws.
9. **Ordering hides the real gates** — the expensive gate sits behind the flaky one.

## Probe procedure

1. **Inventory.** Enumerate every gate from the four sources. Do not filter yet.
2. **Ask *did it run?*** Read the run log, not the badge. Count files processed, tests collected,
   rules evaluated. `pytest` collecting 0 items, `go vet ./...` over an empty package set, and
   `mvn -q test` with `skipTests` inherited from a parent POM all exit 0.
3. **Ask *can this fail?*** Choose the smallest mutation that the gate's own stated purpose
   forbids. One file, one line, no reformatting.
4. **Apply and observe.** Run the gate exactly as CI runs it — same command, same working
   directory, same flags. Record the exit code.
5. **Revert.** `git checkout --` the probed file. Never leave a probe in the tree.
6. **Record the proof.** Verdict without proof is opinion. Store the mutation, the command, and
   the exit code, in that order.

## Output

Emit one table. Columns: `gate | verdict | proof`. Verdicts are exactly four:
**BITES**, **CANNOT FAIL**, **NEVER RUNS**, **UNPROVEN**. Template in
[./references/report-template.md](./references/report-template.md).

| gate | verdict | proof |
|---|---|---|
| `cargo test` (widget-service) | BITES | Stubbed `retry_policy()` to return `None`; exit 101, 3 failures. |
| `npm run lint` (acme-api) | NEVER RUNS | Workflow calls `npm run lint --if-present`; no `lint` script in `package.json`. Exit 0, zero files read. |
| coverage ≥ 85% (beacon-ingest) | CANNOT FAIL | Threshold declared in `pyproject.toml` but CI runs bare `pytest`; deleting all of `ingest/replay.py` kept exit 0. |
| browser matrix (acme-api) | UNPROVEN | Matrix declared in manifest; runner has no browser installed and skips silently. Cannot mutate to observe. |

Use UNPROVEN when the environment blocks the probe. Never promote it to BITES on the strength
of a green history.

## Boundaries

This skill judges gates. It does not rewrite the test suite, does not add tests, does not raise
a coverage number, does not silence or delete a failing gate, and does not hunt for product
bugs — a bug found while probing is a separate report. The deliverable is the verdict table plus,
for each dishonest gate, the smallest change that would make it bite: one flag removed, one glob
corrected, one step reordered. Proposing that change is in scope. Applying a broad refactor to
achieve it is not.

## See also

`skeptical-verdict` is the mirror skill: it distrusts the finding that says everything is wrong,
where this one distrusts the gate that says everything is fine. Switch to it when what you are
holding is another agent's findings report rather than a gate.
