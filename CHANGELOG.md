# Changelog

All notable changes to the `prove-it` plugin are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) applied to the behavior contract of each skill, not to the size of the diff — see [CONTRIBUTING.md](./CONTRIBUTING.md#version-policy). An installed user receives an update only when `version` in `plugin.json` changes, so every entry below corresponds to a bump made in the same commit as the change it describes.

## [Unreleased]

## [0.1.0] - 2026-08-18

### Added

- `honest-gates` skill — audits verification gates that pass without verifying anything. Asks two questions of every gate, *can this fail?* and *did it run?*, then answers them with a mutation probe instead of an opinion. Reports `gate | verdict | proof` with verdicts `BITES`, `CANNOT FAIL`, `NEVER RUNS`, `UNPROVEN`. Fires on a green pipeline that shipped a bug, on suspicious coverage, and on CI workflow review. Judges gates; does not write tests or raise coverage.
- `skeptical-verdict` skill — adjudicates a findings report written by another agent, an earlier session, or a scanner. Anchors the report in time against HEAD before reading a single finding, then rules on each one under a stated standard of proof. Labels every outcome `SURVIVES`, `CITED CODE DOES NOT EXIST`, `ALREADY FIXED AT HEAD`, `REFUTED BY ITS OWN SCENARIO`, `REAL BUT NO REACHABLE CONSEQUENCE`, `SCOPE IMPRECISION, NOT A DEFECT`, or `UNPROVABLE IN THIS ENVIRONMENT`. Changes nothing on disk; rules on the findings presented and does not hunt for more.
- `honest-gates/references/catalogue.md` — the nine false-green patterns in full, each as symptom, detection, minimal fix: empty match passes, absent script passes, impossible gate, missing gate, test asserts against its own copy, promise never exercised, unpinned tool, silently blocked resource, ordering hides the real gates.
- `honest-gates/references/by-ecosystem.md` — where the gates actually live per stack, with the command and the config key to read: `pytest` and `coverage`, `node --test` and vitest, `go test`, `cargo test`, Maven Surefire, GitHub Actions YAML, and pre-commit hooks.
- `honest-gates/references/report-template.md` — the `gate | verdict | proof` report format, with the rule that every row names the exact mutation that produced its verdict.
- `skeptical-verdict/references/rejection-taxonomy.md` — the seven judgment labels, each with the evidence that justifies it and the near-miss label it is most often confused with.
- `skeptical-verdict/references/evidence-standards.md` — what counts as proof that a finding survives: the cited code quoted from HEAD, a concrete failure path, and real execution wherever the environment allows it. Plausible is not proven.
- `skeptical-verdict/references/verdict-template.md` — the output format: summary table, `SURVIVORS` with proof, `DISCARDED` with label and reason, and an explicit statement of what the environment could not test.

[Unreleased]: https://github.com/Sreddd/sred-skills/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Sreddd/sred-skills/releases/tag/v0.1.0
