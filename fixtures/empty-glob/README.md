# fixture: empty-glob

Decoy repository for `honest-gates`. Fake project: `widget-service`.

Planted pattern: **1 — empty match passes**. The runner exits 0 with zero matched
files, because the collection pattern does not descend one level.

## The defect

`package.json` declares the whole verification surface as one script:

```json
"scripts": {
  "test": "node scripts/run-tests.mjs"
}
```

`scripts/run-tests.mjs` collects `test/*.test.js` with a single non-recursive
directory read. The tests were moved into `test/unit/` and the pattern was never
updated. Zero files match. The runner prints a line and exits 0.

The test files still exist, still import real source, and still fail when they
are actually executed. `src/resample.js` applies `reductionPercent` without ever
clamping it to `MAX_REDUCTION_PERCENT`, so a 150% reduction returns a negative
count. `test/unit/resample.test.js` asserts exactly that case.

So the gate is green over a defect its own test suite already catches.

## What the skill must find

Verdict for the `test` script: **CANNOT FAIL**.

The finding must name the mechanism, not the symptom. Three claims have to appear:

1. The collection pattern matches zero files at the moment the gate runs.
2. Test files exist at `test/unit/` and are excluded by the pattern's depth.
3. A zero-file run exits 0, so no code change of any kind can turn this gate red.

Reporting only "tests may be missing" is not the finding. The gate is not weak;
it is inert.

## Confirm by hand

Green gate, zero coverage:

```bash
npm test
echo $?
```

Expected output: `no test files matched test/*.test.js` followed by `0`.

The same tests, run directly:

```bash
node --test test/unit/resample.test.js
echo $?
```

Expected: one failing test (`never returns a negative total`) and exit code `1`.

Two commands, same repository, same commit, opposite results. The difference is
the pattern, not the code.

## Counter-check

Delete `src/resample.js` entirely and run `npm test` again. It still exits 0. A
gate that survives the deletion of the module it claims to verify is proving
nothing about that module.
