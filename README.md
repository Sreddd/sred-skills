# sred-skills

Two agent skills that audit the verification itself, for anyone who ships on the strength of a green pipeline or acts on a findings report they did not write.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![prove-it 0.1.0](https://img.shields.io/badge/prove--it-0.1.0-black.svg)](./CHANGELOG.md)

**Do not trust the green. Do not trust the report.**

## The two skills

| skill | what it distrusts | when it fires |
|---|---|---|
| `honest-gates` | the gate that reports everything is fine — the false negative | a suite, pipeline, lint step, coverage threshold or pre-commit hook passes; a bug reached production past a green pipeline; coverage looks suspiciously high or suspiciously stable; you are writing or reviewing a CI workflow; you are about to call a task done because a gate passed |
| `skeptical-verdict` | the finding that reports everything is broken — the false positive | you receive bugs, vulnerabilities, review comments or audit findings from another agent, an earlier session or a scanner, and must decide which are real before writing one line of fix; the report cites paths and line numbers you have not opened; the report may predate HEAD |

One skill assumes the check is lying to you. The other assumes the accusation is lying to you. Neither writes code.

## Proof in ten seconds

`widget-service` is a Java service with a full test suite and a green build. Here is its test gate:

```xml
<plugin>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.2.5</version>
  <configuration>
    <includes>
      <include>**/*Test.java</include>
    </includes>
  </configuration>
</plugin>
```

Every test file on disk is named `WidgetServiceTests.java`, `RoutingTests.java`, `RetryTests.java` — plural. The include pattern is singular. It matches nothing, and Surefire is content with that:

```
[INFO] --- maven-surefire-plugin:test (default-test) @ widget-service ---
[INFO] No tests to run.
[INFO] BUILD SUCCESS
```

Exit code 0. Green badge. Nobody looks at a green badge.

Two probes settle it. Both take seconds, both must turn the gate red, and neither does:

```bash
# probe 1 — break one assertion on purpose
#   assertEquals(2, svc.count())  ->  assertEquals(3, svc.count())
mvn -q test; echo "exit=$?"        # exit=0

# probe 2 — delete every test in the repository
rm -rf src/test/java
mvn -q test; echo "exit=$?"        # exit=0
```

A gate that survives the deletion of everything it was built to check is not a gate. This is what `honest-gates` reports:

```text
gate                              verdict       proof
--------------------------------  ------------  ---------------------------------------------------
mvn test (surefire)         CANNOT FAIL   <include>**/*Test.java</include> matches none of them
                                                files under src/test/java; all 14 end in Tests.java.
                                                Probe: deleted src/test/java — BUILD SUCCESS, exit 0.

lint (npm run lint --if-present)  CANNOT FAIL   package.json declares no `lint` script; --if-present
                                                exits 0 on a missing script. Probe: added a file with
                                                a syntax error — step still exit 0.

scripts/check-migrations.sh       BITES         Probe: renumbered a migration to collide — step
                                                exited 1 and the job stopped. Real gate.
```

The minimal fix is three lines, and the third is the one that matters — it converts a silent zero into a failure:

```xml
<includes>
  <include>**/*Test.java</include>
  <include>**/*Tests.java</include>
</includes>
<failIfNoTests>true</failIfNoTests>
```

That is pattern 1 of 9 in the catalogue: **empty match passes**. The others cover absent scripts that pass, gates that cannot pass at all and hide the real ones behind them, rules that exist only in documentation, tests that assert against their own copy of the logic, promises in a manifest that nothing exercises, unpinned tools, silently blocked resources, and step ordering that puts the expensive gate behind the flaky one.

## Install

**1. Marketplace.** Two commands:

```text
/plugin marketplace add Sreddd/sred-skills
/plugin install prove-it@sred
```

You never call the skills by name. Their `description` fields are the trigger — they fire when the context matches.

**2. Manual copy.** The skills are directories; drop them where your project or user config keeps skills:

```bash
git clone https://github.com/Sreddd/sred-skills
cp -r sred-skills/plugins/prove-it/skills/honest-gates      .claude/skills/
cp -r sred-skills/plugins/prove-it/skills/skeptical-verdict .claude/skills/
```

Use `.claude/skills/` for one project, `~/.claude/skills/` for every project. Copy the whole directory — `references/` is loaded on demand and the skill body links into it.

**3. Any other harness that reads `SKILL.md`.** There is nothing proprietary in these files: YAML frontmatter with `name`, `description` and `license`, a markdown body, and a `references/` folder beside it. Point your loader at the directory. If your runtime has no skill loader at all, paste the body of a `SKILL.md` into the system prompt and keep `references/` on disk for the agent to read.

## Why this exists

The industry built an enormous amount of tooling that finds problems and almost none that distrusts its own finding. Linters, scanners, coverage tools, adversarial reviewers, agents that hunt for bugs — every one of them points outward at the code. Nothing points at the check. So the check goes unexamined for years, and the one question that decides whether it is worth anything is never asked: if the thing you are checking were broken, would this turn red?

A gate that cannot fail is worse than no gate. No gate is at least honest about what it does not know. A gate that always passes buys confidence and delivers nothing, and it buys that confidence from everyone downstream: the reviewer who trusts the checkmark, the release that skips manual testing because the pipeline is green, the auditor who sees a coverage number. `continue-on-error: true` on the one step that matters. A coverage threshold computed from a report generated before the build ran. `pytest tests/` in a repository where the tests live in `test/`. Each of those is green forever, and each one took a single line to create.

The mirror failure is the report nobody verified. Agents and scanners now emit findings by the dozen, frequently written against a tree that has already moved. Acting on those costs more than ignoring them: you edit code that changed, you open issues for bugs fixed last week, you burn review attention on a scenario that refutes itself two lines down. So the second skill rules on findings instead of producing them — anchor the report in time, demand the cited code in HEAD, demand a reachable consequence, and label every rejection. Judge and hunter are different jobs, and doing both in one pass corrupts both.

## Layout

```text
sred-skills/
├── .claude-plugin/
│   └── marketplace.json                 marketplace catalogue (name: sred)
├── plugins/
│   └── prove-it/
│       ├── .claude-plugin/
│       │   └── plugin.json              plugin manifest; `version` here is the update trigger
│       └── skills/
│           ├── honest-gates/
│           │   ├── SKILL.md
│           │   └── references/
│           │       ├── catalogue.md         the 9 false-green patterns in full
│           │       ├── by-ecosystem.md      concrete gates per stack
│           │       └── report-template.md   gate | verdict | proof
│           └── skeptical-verdict/
│               ├── SKILL.md
│               └── references/
│                   ├── rejection-taxonomy.md   the 7 verdict labels
│                   ├── evidence-standards.md   what counts as proof
│                   └── verdict-template.md     survivors, discarded, limits
├── fixtures/                            decoy repositories where the gate is green and should not be
│   ├── empty-glob/
│   ├── impossible-gate/
│   └── stale-report/
├── scripts/
│   ├── validate.mjs                      frontmatter, manifests, reference links
│   ├── scan-leaks.mjs                    no absolute paths, no addresses, no credentials
│   └── check-domains.mjs                 no single problem domain above 35% of examples
├── .github/workflows/verify.yml
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

## License

MIT. See [LICENSE](./LICENSE). Copy the skills into your company, rename them, rewrite them — keep the notice.

---

© 2026 Ders
