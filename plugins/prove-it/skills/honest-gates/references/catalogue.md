# Catalogue of false greens

A green check is a claim, not a proof. Each pattern below is a way a gate reports success without having verified anything.
Every entry gives the symptom, the exact mechanism, a command that exposes it, the mutation that should turn the gate red, and the smallest fix that changes the verdict to BITES.

## 1. Empty match passes

**Symptom** — The suite is green and unusually fast, and the reported test count does not move when you add a test file.

**Why it passes** — Runners report success when a path pattern matches nothing. `go test` prints `[no test files]` for a package with no `_test.go` and exits 0. A single `*` matches one directory level only: `./services/*` covers `services/ingest` but not `services/ingest/internal/decoder`. Packages one level down are never compiled into a test binary, and the exit code carries no signal that they were skipped. The same hole exists wherever a glob is written by hand instead of a recursive pattern.

**Detect**

```bash
go test ./services/* 2>&1 | grep -c '^ok'   # packages that actually ran
go list ./... | wc -l                       # packages that exist
```

Two different numbers mean the command under CI is not covering the tree.

**Smallest proof** — Put `panic("unreachable")` on the first line of a test in `services/ingest/internal/decoder`. Run the CI command verbatim. It stays green: the file was never compiled. Verdict: NEVER RUNS.

**Fix** — Use the recursive pattern, and fail loudly on packages that contribute no tests.

```bash
set -e
go test ./...
if go list -f '{{if and (not .TestGoFiles) (not .XTestGoFiles)}}{{.ImportPath}}{{end}}' ./... | grep .; then
  echo "packages above have no tests"
  exit 1
fi
```

## 2. Absent script passes

**Symptom** — CI shows a step named "Lint" that succeeds in a checkout where no linter is configured at all.

**Why it passes** — Three switches convert a missing or failing command into a success. `npm run lint --if-present` exits 0 when the `lint` key is absent from `package.json`. `|| true` discards whatever exit code the tool produced. `continue-on-error: true` marks the step failed in the UI while the job concludes green, and branch protection reads the job. Renaming a script during a refactor disarms the gate with a diff that looks harmless.

**Detect**

```bash
grep -rn -- "--if-present\|continue-on-error\|| true" .github/workflows package.json
node -e "const s=require('./package.json').scripts||{};for(const k of ['lint','typecheck','test'])if(!s[k])console.log('missing script:',k)"
```

**Smallest proof** — In `acme-api/package.json`, rename `"lint"` to `"lint:all"`. Push. The step still reports success, and no lint rule is enforced from that commit onward. Verdict: CANNOT FAIL.

**Fix** — Assert the script exists, then call it without an escape hatch.

```yaml
- name: Lint
  run: |
    node -e "process.exit(require('./package.json').scripts.lint ? 0 : 1)" \
      || { echo "package.json declares no lint script"; exit 1; }
    npm run lint
```

## 3. Impossible gate

**Symptom** — One job has been red for weeks. Everybody reads the failure as "known, unrelated to my change" and merges.

**Why it passes** — It does not pass, and that is the defect. A step invoking a binary absent from the runner image exits 127 on every run, on every branch, for every commit. Steps in a job run in order, and the job stops at the first failing step. Every gate declared after it never executes. The job's red is constant, so it stops carrying information, and the tests, the audit, and the type check behind it stop being observed. A repository can sit in that state for months with the whole pipeline uncovered, while the badge looks like an ordinary flaky-CI complaint.

**Detect**

```bash
gh run list --workflow=ci.yml --limit 50 --json conclusion \
  --jq '[.[].conclusion] | group_by(.) | map({(.[0]): length}) | add'
```

A job with zero `success` entries across fifty runs is not flaky. It has never passed. Read the workflow next and list every gate that sits below the failing step.

**Smallest proof** — Delete the entire test directory and push. The job is still red, at the same step, for the same reason, and the observable behavior of CI does not change at all. Verdict for the broken step: CANNOT FAIL. Verdict for every gate behind it: NEVER RUNS.

**Fix** — Install the tool at a pinned version, and stop letting one step gate unrelated ones. Separate jobs fail independently.

```yaml
jobs:
  lint:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - run: pipx install widgetlint==2.3.1
      - run: widgetlint src
  test:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - run: make test
```

## 4. Missing gate

**Symptom** — A written rule ("no class above 400 lines", "every public API carries javadoc") is violated in merged code, and nobody remembers approving an exception.

**Why it passes** — The rule lives only in prose. The plugin that would enforce it is declared under `<pluginManagement>`, which configures a plugin without binding it, or is declared with no `<executions>` block, so no lifecycle phase invokes it. `mvn verify` runs, reports success, and never loads the checker.

**Detect**

```bash
mvn -q help:effective-pom | grep -A6 maven-checkstyle-plugin   # bound to a phase, or not
mvn -q verify | grep -ci checkstyle                            # 0 means never invoked
```

**Smallest proof** — Commit a class with a deliberate, unambiguous violation of the documented rule. Run `mvn verify` in `harbor-sync`. Green. Verdict: NEVER RUNS.

**Fix** — Bind the plugin to a phase, and make a violation fatal.

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-checkstyle-plugin</artifactId>
  <version>3.6.0</version>
  <executions>
    <execution>
      <id>checkstyle-verify</id>
      <phase>verify</phase>
      <goals><goal>check</goal></goals>
      <configuration>
        <violationSeverity>warning</violationSeverity>
        <failOnViolation>true</failOnViolation>
      </configuration>
    </execution>
  </executions>
</plugin>
```

## 5. Test asserts against its own copy

**Symptom** — The module has tests, the tests are green, and deleting the production module changes nothing.

**Why it passes** — The test file declares its own implementation of the logic and asserts against that. The import of the production symbol is missing, shadowed by a local `def`, or replaced by a fixture returning a hand-written stub. Every assertion is a true statement about the test file. The production module is never exercised, so its behavior is unconstrained.

**Detect**

```bash
python - <<'PY'
import ast, pathlib
for p in pathlib.Path("tests").rglob("test_*.py"):
    tree = ast.parse(p.read_text())
    if not any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in tree.body):
        print("no imports at all:", p)
PY
grep -rn "^def \|^class " tests/ | grep -v "def test_"
```

**Smallest proof** — This file passes with the production source deleted.

```python
# tests/test_normalize.py  -- the false green
def normalize(code: str) -> str:               # local copy of the production logic
    return code.strip().upper().replace(" ", "")

def test_normalize():
    assert normalize(" ab cd ") == "ABCD"
```

Run `rm src/quill_parser/normalize.py && pytest -q`. Still green, and the suite reports the same number of passing tests as before. Verdict: CANNOT FAIL.

**Fix** — Import the symbol under test at module scope, so the import is the first thing that breaks.

```python
from quill_parser.normalize import normalize

def test_normalize_strips_and_uppercases():
    assert normalize(" ab cd ") == "ABCD"
```

## 6. Promise never exercised

**Symptom** — A user on the documented minimum toolchain hits a compile error that CI has never produced.

**Why it passes** — The promise is metadata. `rust-version = "1.74"` in `Cargo.toml` declares a minimum supported version; the pipeline installs one toolchain, usually the newest stable, and compiles against that. Nothing ever builds against the declared floor. The same shape covers `engines` fields, browser support matrices, declared locales, and declared operating systems: stated in a manifest, never run.

**Detect**

```bash
grep -n 'rust-version' Cargo.toml
grep -rn 'toolchain\|rustup' .github/workflows/   # versions actually installed
```

**Smallest proof** — Add a call to an API stabilized after the declared floor, such as `std::sync::LazyLock` (stable since 1.80), to a crate declaring `rust-version = "1.74"`. CI on stable compiles it and reports success. The declared floor cannot build the crate at all. Verdict: UNPROVEN.

**Fix** — Add a job that installs exactly the promised version and compiles against it.

```yaml
  msrv:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - run: rustup toolchain install 1.74.0 --profile minimal
      - run: cargo +1.74.0 check --locked --all-targets
```

## 7. Unpinned tool

**Symptom** — A build that passed yesterday fails today with no commit in between, or a rule stops being enforced with no commit in between.

**Why it passes** — `pip install ruff` resolves to whatever version was published most recently. When the tool renames or removes a rule code, the stale code in the config is ignored or merely warned about, the process exits 0, and the check keeps reporting success while enforcing strictly less. Nothing in the repository records which version produced the last green, so a green from last week says nothing about the code today.

**Detect**

```bash
grep -rn "pip install" .github/workflows/ | grep -v "=="
pip freeze | grep -iE 'ruff|pytest|mypy'   # what actually ran in the last build
```

**Smallest proof** — Pin the tool to the release that was current six months ago and run it unchanged against HEAD. If the finding count differs from the current run, the strength of the gate has been floating with the upstream release schedule, and no commit records the change. Verdict: UNPROVEN.

**Fix** — Pin the tool and its config together, and install from the pinned file.

```
# requirements-dev.txt
ruff==0.6.9
pytest==8.3.3
mypy==1.11.2
```

```yaml
- run: pip install -r requirements-dev.txt
- run: ruff check --no-cache src tests
```

## 8. Silently blocked resource

**Symptom** — The feature is visibly broken in a browser, and the end-to-end test covering it is green.

**Why it passes** — A Content-Security-Policy directive, a denied permission, or a CORS rejection stops the request inside the browser. The block surfaces as a console error and a failed network request, not as an exception thrown in page code. Assertions on the URL, the document title, or an HTTP status still hold, so the runner observes success while the script that renders the feature never executed.

**Detect**

```js
// widget-service/e2e/no-blocked-resources.spec.js
const { test, expect } = require('@playwright/test');

test('help page loads with nothing blocked', async ({ page }) => {
  const violations = [];
  page.on('console', m => { if (m.type() === 'error') violations.push(m.text()); });
  page.on('requestfailed', r => violations.push(`${r.url()} ${r.failure().errorText}`));
  await page.goto('/help');
  expect(violations).toEqual([]);
});
```

**Smallest proof** — Serve the help page with `Content-Security-Policy: script-src 'self'` while it loads its article-search script from a third-party origin. The existing test, which asserts only the heading text, stays green. The search box never populates. Verdict: CANNOT FAIL.

**Fix** — Promote the listener above into a shared fixture applied to every page test, and assert on an element that exists only after the remote code runs.

```js
await expect(page.getByTestId('help-search-ready')).toBeVisible();
```

## 9. Ordering hides the real gates

**Symptom** — The build fails on an unstable integration test, someone reruns it, it goes green, and the dependency audit is never discussed.

**Why it passes** — The build aborts at the first failing phase. Maven runs lifecycle phases in order, so a plugin bound to `verify` runs only after `integration-test` has succeeded. Every time the unstable test fires, the audit NEVER RUNS. Reruns eventually produce a green that exercises the audit exactly once, on the attempt where the flake happened not to trigger, and the team learns to read red as noise. The expensive, deterministic, high-value gate sits behind the cheap, unstable, low-value one, and inherits its reliability.

**Detect**

```bash
mvn -q verify | grep -n -- "--- .*maven-.*-plugin"   # the order plugins actually ran in
grep -n "<phase>" pom.xml
```

**Smallest proof** — Add a dependency with a known published advisory, and make the unstable integration test fail deterministically by shortening its timeout. Run `mvn verify`. The report names the integration test. The vulnerable dependency appears nowhere in the output. Verdict: NEVER RUNS.

**Fix** — Move deterministic gates ahead of unstable ones so a flake cannot mask them, and run the unstable suite as a separate job.

```xml
<execution>
  <id>dependency-audit</id>
  <phase>validate</phase>
  <goals><goal>check</goal></goals>
  <configuration><failBuildOnCVSS>7</failBuildOnCVSS></configuration>
</execution>
```

Quarantine an unstable test instead of wrapping it in a retry. A retry loop around a flaky gate turns every gate behind it into UNPROVEN.
