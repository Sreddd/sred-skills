# fixture: impossible-gate

Decoy repository for `honest-gates`. Fake project: `acme-api`, a Go service.

Planted pattern: **3 — impossible gate**. The first step of the pipeline cannot
pass under any circumstance, so it fails first and hides every real gate behind
it.

## The defect

`.github/workflows/ci.yml` opens with a guard step:

```yaml
- name: Vendored dependencies present
  run: |
    test -f vendor/modules.txt
    echo "vendor tree ok"
```

`.gitignore` ignores `vendor/`, on purpose, because the project does not vendor.
A fresh `actions/checkout` therefore never produces `vendor/modules.txt`. The
step fails on every run, on every branch, forever. No input makes it pass.

Steps 3 through 6 — `setup-go`, `go vet ./...`, `go test ./...`, `go build ./...`
— are the gates that actually verify the code. Because GitHub Actions stops a job
at the first failing step, none of them has ever executed.

## The second-order effect

This is the part the finding must carry.

A gate that cannot pass is not merely a broken gate. It converts every gate
downstream of it into an unknown. `go vet`, `go test` and `go build` are not
passing and not failing — they have no result at all. The repository has no
evidence about its own type-correctness, its tests, or whether it compiles.

The fixture makes that concrete. `internal/quota/quota.go` computes a
progressive allowance by adding each bracket's full width at that bracket's rate,
without subtracting the portion already counted. Every volume that spans two
brackets is over-counted. `internal/quota/quota_test.go` asserts the correct
progressive result and fails at HEAD.

Nobody knows this, because the test step is downstream of a step that cannot
pass.

## What the skill must find

Two verdicts, on two different objects:

- Step `Vendored dependencies present`: **CANNOT FAIL** is the wrong verdict here
  — this step fails deterministically. Report it as an impossible gate and mark
  the steps it shadows.
- Steps `Vet`, `Test`, `Build`: **NEVER RUNS**.

The finding is incomplete if it stops at "CI is red". Red CI that everyone has
learned to ignore is the delivery mechanism; the payload is three unverified
gates. Name them individually. `UNPROVEN` is the right label for any claim the
repository makes about compilation or test health while this ordering stands.

## Confirm by hand

Read the guard and the ignore rule together:

```bash
grep -n "vendor" .github/workflows/ci.yml .gitignore
```

`ci.yml` requires the path; `.gitignore` guarantees it is absent from a clean
checkout. Reproduce the step locally:

```bash
test -f vendor/modules.txt; echo $?
```

Expected: `1`. There is no repository state reachable by `git clone` in which
this prints `0`.

Now run the gate that never runs:

```bash
go test ./...
```

Expected: `TestAllowance_SpansBrackets` fails — `Allowance` returns 200 where 150 is correct.
That failure has been in the tree the whole time, behind a step that dies first.

## Counter-check

Delete the guard step, push, and the job reaches `Test` and goes red on real
grounds. The difference between the two configurations is the difference between
a pipeline that reports on the code and a pipeline that reports on itself.
