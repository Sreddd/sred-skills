# Contributing

This repository publishes skills that call out gates which pass without checking anything. It applies the same standard to itself: a claim here is accepted when a command proves it, not when it sounds right.

## Proposing a new false-green pattern

The catalogue in `plugins/prove-it/skills/honest-gates/references/catalogue.md` holds nine patterns. To add a tenth, you need a reproduction, not an argument.

**The requirement: a minimal repository where the gate is green and should not be.** It goes in `fixtures/<pattern-slug>/`, and it is part of the pull request, not a link to something elsewhere.

Minimal means: one language, one gate, no dependency that has to be fetched beyond the toolchain itself, and a full run in under a minute on a cold machine. Strip everything that is not required to make the gate lie.

```text
fixtures/build-tag-excludes-everything/
├── README.md            symptom, gate command, probe, expected verdict
├── go.mod
├── widget.go
└── widget_test.go       guarded by //go:build integration
```

The fixture `README.md` carries five things, in this order:

1. **The gate as configured**, pasted verbatim from the config that a real project would have — `pyproject.toml`, `pom.xml`, `Cargo.toml`, a workflow YAML, a `Makefile` target.
2. **The gate command and its real output**, including the exit code:

   ```bash
   $ go test ./...
   ?   acme/widget   [no test files]
   $ echo $?
   0
   ```

3. **The mutation probe** — the smallest break that any honest version of this gate must catch, and the evidence that this one does not. Deleting the test directory, inverting one assertion, or introducing a syntax error are all acceptable probes. Reporting the probe without its exit code is not.
4. **The minimal fix**, plus the same probe run again, now red. A pattern with no fix is a complaint.
5. **Why this is not one of the nine.** Read the catalogue first. A variation on an existing pattern is a patch to that entry, not a new entry — and that is a fine pull request, just a smaller one.

Patterns are rejected when they depend on a bug in one specific tool version that upstream has already fixed, when the green only happens under a configuration nobody would write on purpose, or when the reproduction requires network access to prove.

The same shape applies to `skeptical-verdict`. A new rejection label needs a synthetic report where an existing label would misclassify the finding, and the label must be disjoint from the seven already in `rejection-taxonomy.md`.

## Version policy

Read this section before you touch a `SKILL.md`. It is the one rule here whose violation is invisible in review and total in effect.

`version` in `plugins/prove-it/.claude-plugin/plugin.json` pins the plugin. An installed user receives an update **only when that string changes**. Push a corrected `SKILL.md` without touching `version`, and the fix exists in this repository and on no machine that has the plugin installed. The commit log says fixed. Every user is still running the old text.

That is a false green of distribution, and it is the exact failure the plugin was written to catch. So:

**Any change a user can observe bumps `version` in the same commit. No exception.**

| change | bump |
|---|---|
| prose edit in any `SKILL.md` | patch — `0.1.0` → `0.1.1` |
| correction or rewording inside `references/` | patch |
| new pattern in `catalogue.md`, new stack in `by-ecosystem.md` | minor — `0.1.1` → `0.2.0` |
| new label in `rejection-taxonomy.md` | minor |
| the output table gains, loses or renames a column | major — `0.2.0` → `1.0.0` |
| a verdict or label string changes spelling | major |
| the `description` trigger is rewritten so the skill fires in different situations | major |

Semver applies to the **behavior contract**, not to the diff size. A three-word edit to a `description` that makes the skill stop firing on CI review is a major bump. A 400-line rewrite of `catalogue.md` that adds no pattern and changes no output format is a patch.

Changes a user cannot observe do not bump: the CI workflow, `scripts/validate.mjs`, `scripts/scan-leaks.mjs`, anything under `fixtures/`, this file, the README.

Every bump gets a `CHANGELOG.md` entry in the same commit. The changelog is the only way an installed user learns what moved.

**This rule is not gated, and saying so is the point.** No script compares the diff against
`version`; `scripts/validate.mjs` checks that a version is present and well formed, nothing
more. The bump is enforced by review, which means it is enforced by someone remembering.

That gap is left open deliberately and named here rather than papered over. A repository whose
product is finding rules that no gate enforces does not get to claim a gate it does not have —
that would be pattern 4 of its own catalogue, committed in its own contributor guide. If you
want to close it, a check that reads the merge base and fails when a skill file moved without
the version moving is a welcome pull request.

## Running the local gates

Two scripts, no dependencies, Node 22 or newer — the floor CI actually exercises. Both scripts
declare `Node 22+` in their headers and the matrix runs 22 and 24; claiming a lower floor that
no job ever runs is a promise nobody tests. Run both before opening a pull request.

```bash
node scripts/validate.mjs
node scripts/scan-leaks.mjs
```

`validate.mjs` checks the frontmatter of every `SKILL.md` (`name` lowercase and hyphenated, length limits, no XML tags, no reserved words), parses `marketplace.json` and `plugin.json`, and confirms every relative link into `references/` resolves to a file on disk. It checks that a `version` is present and well formed; it does **not** check that the version moved when a skill did. That gap is named above and left open rather than claimed.

`scan-leaks.mjs` checks for three things that have no business in a published repository:
absolute filesystem paths, credential-shaped strings, and e-mail addresses. It exits non-zero on
the first hit and names the file and line.

All three are generic shapes, and that is the whole design. A scanner that carries a list of
specific words has to store those words, and a public repository is the worst possible place to
store anything. Vocabulary that must not appear is handled by not writing it.

Neither script is allowed to grow a dependency. A validator that pulls an unpinned tool from a registry is pattern 7 of the catalogue, and shipping it inside this repository would be embarrassing.

## Style rules

**Spread examples across ecosystems.** A catalogue written entirely in one stack teaches one
stack, and the reader working in another has to translate every line before they can use it.

**Spread the problem domains too.** Rotate examples across unrelated problem spaces — log
ingestion, scheduling, unit conversion, document indexing, access control. A catalogue whose
examples all share one domain reads as a catalogue about that domain, and these patterns are
about gates. `scripts/check-domains.mjs` enforces this; it is not a style preference. Before adding an example, look at the two entries next to it: if they use `npm`, write yours in `pytest`, `cargo`, Maven, `go test`, or GitHub Actions YAML. Every pattern should be recognizable to someone who has never opened a `package.json`.

**Projects in examples are fictional and generic** — `acme-api`, `widget-service`, `atlas-index`. No real repository names, no issue numbers, no commit hashes, no absolute paths, no host names, no ports.

**Verdict and label strings are used verbatim, never paraphrased.** The gate verdicts are `BITES`, `CANNOT FAIL`, `NEVER RUNS`, `UNPROVEN`. The judgment labels are `SURVIVES`, `CITED CODE DOES NOT EXIST`, `ALREADY FIXED AT HEAD`, `REFUTED BY ITS OWN SCENARIO`, `REAL BUT NO REACHABLE CONSEQUENCE`, `SCOPE IMPRECISION, NOT A DEFECT`, `UNPROVABLE IN THIS ENVIRONMENT`. Downstream tooling matches on these strings. A synonym is a breaking change.

**Prose is English, declarative, and short.** No emoji, no exclamation marks, no marketing. Every assertion carries a command, a config snippet, or an output block. If a paragraph cannot be backed by something a reader can run, cut it.

## Pull requests

One pattern, one fixture, one pull request. The body states which of the two skills changes behavior, which files a user can observe, and the version bump applied. A pull request that edits a `SKILL.md` and reports no bump is closed with a pointer to the version policy above.

---

© 2026 Ders
