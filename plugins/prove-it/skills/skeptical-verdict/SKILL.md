---
name: skeptical-verdict
description: >-
  Adjudicate a findings report written by another agent, an earlier session, or an automated
  scanner. Every finding is an accusation to be proven, not a fact to be acted on. Use when
  you receive a list of bugs, vulnerabilities, review comments, or audit findings and must
  decide which are real before writing fixes or opening issues; when a report cites file paths
  and line numbers you have not verified yourself; and when the report may have been written
  against an older commit than the current tree. Do not use to search for new problems — this
  skill rules on the findings presented, it does not hunt for more.
license: MIT
---

# Skeptical Verdict

A findings report is not a list of defects. It is a list of accusations, written by someone who
is no longer in the room, against a tree that has since moved. Some accusations are true. Some
describe code that was deleted before the report was finished. Some are true in structure and
harmless in fact. Acting on the list as though it were a defect log spends real effort on
findings that were never real, and — worse — buries the two that were.

This skill rules on each accusation in turn and produces a document that says which survived
and why.

## Standing

You are the judge, not a second reviewer. You do not go looking for problems the report missed.
You do not extend a finding into a bigger one you find more interesting. You rule on what was
presented, in the words it was presented in.

Ruling and hunting in the same pass corrupts both. The hunter wants findings to be real, because
a finding is a result and an empty report feels like failure; that appetite is exactly the bias
a judge exists to counter. If the report is thin and you are certain something else is wrong,
finish the verdict first, then open a separate investigation under a separate heading. Never
let a discovery of your own enter the verdict as though the report had contained it.

## First move: anchor the report in time

Always, before reading a single finding on its merits: **against which revision was this written?**

```bash
git log --oneline -12              # what has landed recently
git rev-parse HEAD                 # the tree you are judging
git log -S'parseOffset' --oneline  # when the cited symbol last moved
git log --diff-filter=D --name-only --oneline -20   # what was deleted, and when
```

If the report names a revision, diff it against `HEAD` and read that diff before anything else.
If it does not, infer the window from the report's own citations: fetch two or three of the
quoted line numbers and see whether the quoted text is there.

```bash
sed -n '138,146p' src/ingest/receiver.py   # does the cited code still exist, verbatim?
```

Staleness is the largest single category of noise in agent-written reports, and it is the
cheapest to eliminate. A report written twenty minutes before a refactor can be ninety percent
noise without a single dishonest sentence in it. Anchoring first also protects you from the
opposite error: assuming a finding is stale because the line number moved, when the defect
simply migrated to a new line.

## Standard of proof

A finding survives only when all three hold:

1. **The code at `HEAD` is quoted literally.** Not paraphrased, not reconstructed from the
   report. Read the file yourself and paste what is actually there.
2. **A concrete failure path exists.** Named inputs, named state, and the wrong output or crash
   they produce. "Could theoretically race" is not a failure path; "two workers with the same
   dedupe key, both past the SELECT before either INSERT" is.
3. **It was executed, where the environment permits.** A test that reproduces it, a script, a
   request. Where execution is impossible, say so under `UNPROVABLE IN THIS ENVIRONMENT`
   rather than promoting reasoning to evidence.

Plausible is not proven. A finding that reads convincingly and cannot be demonstrated is a
hypothesis, and hypotheses go in the discarded pile with the reason attached — not into the
survivors because refuting them was inconvenient.

The bar rises with the severity claimed. Details per finding class in
[./references/evidence-standards.md](./references/evidence-standards.md).

## The seven verdicts

Full test, worked example, and common misuse for each in
[./references/rejection-taxonomy.md](./references/rejection-taxonomy.md).

- **SURVIVES** — proven at `HEAD`, with a reachable failure path.
- **CITED CODE DOES NOT EXIST** — the quoted code is not in the tree, at that path or any other.
- **ALREADY FIXED AT HEAD** — the defect was real and the tree already corrects it.
- **REFUTED BY ITS OWN SCENARIO** — the report's own reproduction steps disprove the claim.
- **REAL BUT NO REACHABLE CONSEQUENCE** — structurally true; no caller can reach the failure.
- **SCOPE IMPRECISION, NOT A DEFECT** — a comment, name, or doc is inaccurate; behavior is correct.
- **UNPROVABLE IN THIS ENVIRONMENT** — the probe requires something this environment lacks.

The two most confused are `CITED CODE DOES NOT EXIST` and `ALREADY FIXED AT HEAD`, and the
distinction decides whether anyone needs to act: the first means the report was wrong or stale
about the code, the second means the report was right and someone got there first.

`REAL BUT NO REACHABLE CONSEQUENCE` is the label a lazy judge reaches for to dismiss a hard
finding. Using it obliges you to demonstrate the absence of a reachable path — enumerate the
callers — not merely to assert it.

## Declare what you could not test

A verdict that hides what it failed to check is itself a false green. It buys the same
unearned confidence as a gate that cannot fail, and it does it in prose, where nobody can grep
for it.

State the limits in the header, before the findings, in plain terms: no network egress, so the
webhook path was read and not exercised; no database, so the migration was reasoned about and
not run; the headless environment never painted a frame, so nothing that depends on rendering
could be judged. Then mark every finding those limits touch as `UNPROVABLE IN THIS ENVIRONMENT`
and say which limit blocked it.

Findings you could not test do not become false by being untestable. They stay open.

## The judge changes nothing

No fixes. No commits. No formatting, no import sorting, no "while I was in there". A tree that
moves during adjudication makes every verdict after that point unreproducible, and the next
reader cannot tell which state you were describing.

```bash
git status --porcelain    # run at the end; paste the output into the verdict
```

Confirm the tree is intact and record that confirmation in the document. If probing required
touching a file, revert it and say so explicitly. Fixes are a separate pass with a separate
author, and they start from the survivors.

## Output

A verdict document: header with the report under judgment, the revision it was written against,
`HEAD`, and the declared environment limits; a summary table of finding to verdict; a
`SURVIVORS` section with proof per finding; a `DISCARDED` section with the taxonomy label and
the reason it was established; and a closing environment-integrity note. Template and a fully
worked example in [./references/verdict-template.md](./references/verdict-template.md).

Report the count honestly. Six findings in, two out is a good outcome, not a thin one — the
value delivered is the four that nobody now has to chase.

## See also

`honest-gates` is the mirror skill: it distrusts the gate that says everything is fine, where
this one distrusts the finding that says everything is wrong. Switch to it when what you are
holding is a green pipeline rather than a report.
