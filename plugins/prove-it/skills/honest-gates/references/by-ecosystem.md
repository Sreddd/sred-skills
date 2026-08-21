# Where gates lie, by ecosystem

The nine false-green patterns are language-neutral. Their hiding places are not. Every probe below
answers one question: does this command still exit non-zero when the thing it guards is broken?
If yes, the gate BITES. If it exits 0 on a rigged repository, it CANNOT FAIL. If nothing invokes
it, it NEVER RUNS. If the environment blocks the probe, say UNPROVEN and stop.

---

# Node.js / npm

**Where the gates live.** `package.json` → `scripts` and `engines`. Runner config in
`vitest.config.ts` or `jest.config.js` (`testMatch`, `coverageThreshold`), or the `node --test`
glob in the script itself. Lint rules in `eslint.config.js`. Types in `tsconfig.json` (`include`,
`strict`, `skipLibCheck`).

**Known silent passes.**
- `npm run lint --if-present` exits 0 when the `lint` script does not exist. So does a body ending
  in `|| true`.
- `jest --passWithNoTests` and `vitest run --passWithNoTests` turn "collected nothing" into green.
- A glob that does not descend: `node --test test/*.test.js` sees nothing under `test/unit/`, and
  the runner reports `tests 0` with exit 0.
- `it.skip`, `describe.skip`, `it.todo` keep the suite green with the assertion off. `it.only`
  silently drops every sibling test in that file.
- `eslint` defaults to unlimited warnings; a rule set to `"warn"` prints and exits 0. Absent
  `coverageThreshold` makes coverage a log line, not a gate.

**Commands to probe.**
```bash
npm pkg get scripts                      # what is declared, verbatim
npm run typecheck; echo "exit=$?"        # 0 with no output means nothing ran
npx jest --listTests | wc -l             # compare against: git ls-files '*.test.ts' | wc -l
grep -rn '\.skip(\|\.only(\|\.todo(' test/ src/
```
Then mutate: delete the module under test and rerun. Green means the test asserts against its own copy.

**Config that makes it bite.**
```json
{
  "scripts": {
    "lint": "eslint . --max-warnings 0",
    "typecheck": "tsc --noEmit",
    "test": "vitest run --coverage",
    "verify": "npm run lint && npm run typecheck && npm test"
  }
}
```
Drop `--if-present` from CI, and set `coverageThreshold.global` to a number you will defend.

---

# Python / pytest

**Where the gates live.** `pyproject.toml` → `[tool.pytest.ini_options]` (`testpaths`, `addopts`,
`markers`), `[tool.coverage.report]` (`fail_under`, `omit`), `[tool.mypy]`, `[tool.ruff]`. Legacy
equivalents in `pytest.ini`, `setup.cfg`, `tox.ini`, `noxfile.py`.

**Known silent passes.**
- pytest exits **5** when it collects nothing. A wrapper that only tests `!= 1`, or a Makefile
  line ending in `|| true`, turns that into success. `testpaths` aimed at a renamed directory
  produces exactly this.
- `@pytest.mark.skipif(sys.platform == "win32", ...)` and its mirror: a test that never executes
  on any machine you own.
- `xfail` without `xfail_strict` reports XPASS as green. The test can no longer fail either way.
- `--continue-on-collection-errors` swallows import errors, so a module that does not even parse
  still yields a passing run.
- `fail_under = 0`, or an `omit` entry covering the package under test, leaves coverage decorative.
- mypy narrowed by `follow_imports = skip` or `ignore_errors = true` checks syntax and nothing else.

**Commands to probe.**
```bash
pytest --collect-only -q | tail -3       # how many tests the run will contain
pytest -q; echo "exit=$?"                # 5 means zero collected
pytest -rsxX                             # reasons for every skip, xfail and xpass
python -m mypy src | tail -1             # "no issues found in N source files" — check N
```
Compare `N` against `git ls-files '*.py' | wc -l`. A large gap is the real finding.

**Config that makes it bite.**
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--strict-markers --strict-config -ra"
xfail_strict = true

[tool.coverage.report]
fail_under = 85
```
In CI, treat exit code 5 as failure explicitly, never as "nothing to do".

---

# Go

**Where the gates live.** The CI or `Makefile` invocation of `go test`, `go vet`, and
`golangci-lint run`; `.golangci.yml` for enabled linters and exclusions; `//go:build` lines atop
`_test.go` files.

**Known silent passes.**
- `go test ./...` prints `?  example.com/acme-api/store  [no test files]` and exits 0. In the exit
  code, a package with no tests is indistinguishable from a passing one.
- `go test -run TestSchedule ./...` against a renamed test prints
  `testing: warning: no tests to run`, reports `PASS`, and exits 0.
- `//go:build integration` keeps the file out of the default build. Without `-tags integration`
  in some job, those tests never compile, let alone run.
- `t.Skip()` and `if testing.Short() { t.Skip() }` paired with `go test -short` in CI.
- `go test -cover` has no threshold flag. Coverage without a follow-up assertion is a log line.
- `golangci-lint run` with every linter disabled by config exits 0 instantly.

**Commands to probe.**
```bash
go test ./... 2>&1 | grep -c 'no test files'
go test ./... -run 'ZZZ_NOMATCH'; echo "exit=$?"     # demonstrates the 0
grep -rn '//go:build\|t.Skip' --include='*_test.go' .
```

**Config that makes it bite.**
```makefile
verify:
	go vet ./...
	go test -race -coverprofile=cover.out ./...
	go tool cover -func=cover.out | awk '/^total:/ {if ($$3+0 < 80) exit 1}'
	go test -tags integration ./...
	golangci-lint run
```

---

# Rust / cargo

**Where the gates live.** `Cargo.toml` (`[features]`, `[workspace] members` and `default-members`,
`[lib] doctest`), `rust-toolchain.toml`, `clippy.toml`, and the exact cargo invocation in CI.

**Known silent passes.**
- `cargo clippy` without `-- -D warnings` emits every lint as a warning and exits 0 — the most
  common non-biting gate in the ecosystem.
- `#[ignore]` tests are skipped unless a job passes `-- --ignored`.
- `cargo test --all-targets` **excludes doctests**, so a crate documented by example loses that
  coverage while looking more thorough.
- Tests behind `#[cfg(feature = "slow")]` are compiled out of the default build.
- `#![allow(warnings)]` at crate root, or `default-members` excluding a crate, removes code from
  every gate at once.
- `channel = "stable"` re-resolves on every run: new lints appear without a commit, old builds
  stop reproducing.

**Commands to probe.**
```bash
cargo test -- --list | tail -5           # ignored tests are marked here
cargo test -- --ignored                  # what the normal run never touched
cargo clippy --all-targets --all-features 2>&1 | tail -3; echo "exit=$?"
cargo fmt --all -- --check; echo "exit=$?"
grep -rn '#\[ignore\]\|allow(warnings)' src tests
```

**Config that makes it bite.**
```toml
# rust-toolchain.toml
[toolchain]
channel = "1.83.0"
components = ["clippy", "rustfmt"]
```
```bash
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo test --workspace            # keeps doctests
cargo test --workspace -- --ignored
```

---

# Java / Maven

**Where the gates live.** `pom.xml`: `maven-surefire-plugin` (`includes`, `excludes`, `skipTests`,
`testFailureIgnore`), `maven-failsafe-plugin` (`integration-test` **and** `verify` goals),
`jacoco-maven-plugin` (`check` goal and its `rules`), `maven-enforcer-plugin`, plus any `profiles`
block that redefines them.

**Known silent passes.**
- Surefire runs only `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` by default. A
  class named `ScheduleSpec` or `ScheduleIT` is never executed by `mvn test`.
- Failsafe records integration failures during `integration-test` and only *asserts* them in the
  `verify` goal. Bind `integration-test` alone and every IT failure is green.
- `-DskipTests`, `-Dmaven.test.skip=true`, or `<skipTests>true</skipTests>` in a profile the CI
  runner happens to activate. `<testFailureIgnore>true</testFailureIgnore>` prints and passes.
- A surefire version too old for the JUnit platform in use runs zero tests and reports success.
- `jacoco:report` without `jacoco:check`: coverage reported, never enforced.
- `@Disabled` and a false `Assumptions.assumeTrue(...)` both land in the skipped column.

**Commands to probe.**
```bash
mvn -q test | grep 'Tests run'
ls target/surefire-reports/*.txt | wc -l          # compare with the test class count
mvn help:effective-pom | grep -n -A8 'surefire\|failsafe\|jacoco'
```

**Config that makes it bite.**
```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.2.5</version>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```
Bind `jacoco:check` to `verify` with a real `limit`, pin plugin versions, and run `mvn verify`.

---

# GitHub Actions

**Where the gates live.** `.github/workflows/*.yml`: `on` (with `paths` / `paths-ignore`),
`jobs.<id>.if`, `steps[*].run`, `continue-on-error`, `strategy.matrix`, `needs` — plus the
branch-protection required-check list, which lives in repository settings, not in the file.

**Known silent passes.**
- `continue-on-error: true` on the step or job: the command fails, the check is green. Legitimate
  on reporting steps, never on gates.
- `if: always()` on a step that also carries `continue-on-error` — it runs, it fails, nothing
  happens. Check `if:` conditions too: `github.event_name == 'push'` in a repository where every
  change arrives as a pull request is a gate that NEVER RUNS.
- A step with `uses:` and no effective `run`, or a placeholder such as `run: echo "tests ok"`.
- `paths-ignore` filters that skip the workflow on the changes that matter. Confirm how branch
  protection treats a skipped required check before assuming it blocks anything.
- A matrix listing `node-version: [20, 22]` while the manifest declares support from 18: the
  declared minimum is never exercised.
- A cache keyed only on the runner OS restores `node_modules` and lets the install step succeed
  against a lockfile that no longer resolves.
- Unpinned actions (`@main`) and floating tool versions (`go-version: stable`).
- Ordering: an expensive real gate behind a flaky one is never reached on a red run.

**Commands to probe.**
```bash
grep -rn 'continue-on-error\|if: always()\||| true\|--if-present' .github/workflows/
grep -rn 'uses: .*@\(main\|master\)' .github/workflows/
gh run view --log-failed
```
Then run the mutation probe: push a branch with a deliberate type error and confirm the run
goes red. A workflow that stays green under a planted defect CANNOT FAIL.

**Config that makes it bite.**
```yaml
- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}
- run: npm ci            # always runs; the cache only speeds it up
- run: npm run verify
```

---

# pre-commit hooks

**Where the gates live.** `.pre-commit-config.yaml`: `repos[].rev`, `hooks[].id`, `files`,
`exclude`, `stages`, `pass_filenames`, `always_run`. The executable half lives in `.git/hooks/` —
untracked, per-machine, absent from every clone — and redirectable via `core.hooksPath`.

**Known silent passes.**
- **The hook is not installed.** The config is committed, `pre-commit install` was never run on
  that machine, and every commit skips every hook in silence. Nothing in the repository shows it.
  `git commit --no-verify` does the same, per commit.
- **Only staged files are seen.** `pre-commit` passes the staged file list to each hook, so a rule
  violated across the rest of the repository stays invisible until someone touches those files.
- A `files:` regex anchored wrong, or aimed at a renamed directory, yields
  `(no files to check) Skipped` with exit 0.
- `stages: [manual]` removes the hook from the commit path.
- `rev:` pointing at a branch or `HEAD` re-resolves the tool on every install.

**Commands to probe.**
```bash
ls -l .git/hooks/pre-commit; git config --get core.hooksPath
pre-commit validate-config
pre-commit run --all-files --verbose 2>&1 | grep -i 'skipped\|no files'
pre-commit run --all-files; echo "exit=$?"
```
The gap between `pre-commit run` and `pre-commit run --all-files` is the size of what the local
hook never checked.

**Config that makes it bite.**
```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9          # immutable tag, never a branch
    hooks:
      - id: ruff
        args: [--exit-non-zero-on-fix]
```
Then stop relying on the local hook as the gate. Run the same config server-side:
```yaml
- run: pipx run pre-commit run --all-files --show-diff-on-failure
```
Local hooks are feedback. The gate is the run nobody can skip.
