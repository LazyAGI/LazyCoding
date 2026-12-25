# D. Large Task & Cross-Session Workflow

> Read this module for staged migrations and tasks that span multiple sessions, use a dedicated
> PR or branch, or touch more than three modules. See D.1 for all applicable cases.
>
> For mixed changes, apply D.7 to the parts being refactored.

---

## D.1 When This Module Applies

Use this workflow when **any** of the following is true:

- The task is tracked as a dedicated PR or branch
- The active plan, handoff or session log shows previous work on this task
- The task touches more than 3 modules or involves interface changes across the codebase
- The task involves a staged migration or an ongoing refactor where new and old paths coexist

For small tasks that meet none of these conditions, this module is optional.

---

## D.2 Session Tracking File

Reuse the active plan and handoff when they already track the branch, version, decisions and
verification. Use the existing project location. The fallback log below applies when the task
needs cross-session tracking and has no such record in use. Keep a single current plan.

### Format

```json
{
  "feature/my-branch": [
    {
      "timestamp": "2026-05-08T10:23:00",
      "summary": "Added _Processor base class, removed algo_id from signature"
    },
    {
      "timestamp": "2026-05-08T14:05:00",
      "summary": "Updated all callers of _enqueue_task, fixed lint errors"
    }
  ]
}
```

### Rules for the fallback log

- **On session start**: for the fallback log, read `.cursor/session-log.json`. Check if the current branch already
  has entries. If the branch has ≥1 existing entry, this is a multi-session task — follow D.3.
- **On session end**: append a new entry for the current branch with the current timestamp
  and a one-sentence summary of what was done.
- If the file does not exist, create it with an empty object `{}` and add the first entry.
- The `summary` field should be one sentence describing the main change made in this session.
  It is used to orient the next session quickly — write it for the next AI, not for the user.

---

## D.3 Multi-Session Task: Plan File

By the second session, read the active plan before coding. Reuse an agreed task document,
including one provided by `$plan-and-orchestrate`. If there is no plan, use the project convention
or `.cursor/plans/<branch-name>.md` and reconstruct progress from the handoff and verified code.
An existing plan may express the following information in its own format.

### Required sections

```markdown
## Goal
[One sentence: what this PR/branch achieves when merged]

## Core Constraints
[Current decisions, their source and scope. Include required behavior and explicit exclusions.]
- The original client must run without modification. Verify it at the supported revision.
- New clients use `xxxs`. Remove the old spelling once the last supported caller migrates.

## Key Concepts / Glossary
[Define terms whose meaning is non-obvious or project-specific]
- "global": shared across all instances via a class-level registry, not per-instance

## Current State
[Update the current stage, baseline, completed checks and remaining work at each handoff.]
- [x] R1: Route both public entry points through the shared parser. A1: old inputs verified.
- [ ] R2: Verify the new optional argument on the production entry point.

## Out of Scope
[What is explicitly excluded from this PR]
```

### Rules for maintaining the plan file

- **Read first**: at the start of every session on this branch, read the plan file before
  writing any code.
- **Update last**: at the end of every session, update "Current State" to reflect what was done.
- **Keep constraints current**: record which decision supersedes an older one and which
  requirements remain in force. Preserve the original scope and strength of each constraint.
- **Glossary for ambiguous terms**: if a term has a project-specific meaning that differs from
  its common meaning (e.g. "global", "singleton"), define it with a code reference or example.

---

## D.4 Resolve changes in requirements

Use the user's latest explicit instruction for the affected scope. Retain applicable earlier decisions
and the agreed plan elsewhere. Session summaries provide context. Read the actual checkout to
establish what exists, including temporary adapters and incomplete work.

When requirements change, find affected callers, steps and checks by requirement ID. Update the
plan or handoff and any design material in scope, including impacted cleanup and compatibility
conditions. Retain prior results with their revision. Mark invalidated checks as pending for the
new version, reverify affected paths and carry forward still-valid evidence. Resolve discrepancies
from available material first. Ask only about unresolved decisions that materially affect the result.

---

## D.5 Session Start Checklist

```text
[ ] Read the current handoff or fallback log and verify the branch and revision.
[ ] Check any active plan against the current scope and latest explicit instructions as in D.4.
[ ] Verify current progress against the actual code, including temporary paths.
[ ] Identify which results still apply before resuming work.
```

---

## D.6 Session End Checklist

```text
[ ] Record the session in the existing handoff or fallback log.
[ ] Update the current stage with changes, actual checks, limitations and remaining work.
[ ] Record new decisions, affected steps and evidence to replace.
[ ] Identify pending questions and dependencies for the next session.
```

---

## D.7 Refactoring within a delivery

- For preserved behavior, compare the same inputs, defaults, externally visible errors and side
  effects on known versions. Confirm that the intended module now makes the decision.
- For each requested addition or fix, use its own acceptance criteria. Preserve the old failing
  input for a correction, and check the new result against an independent expectation.
  Verify interactions through the shipped entry point. Follow [A.4](a-task-kickoff.md#a4-task-breakdown)
  when an existing test fails.
- At the agreed cutover, migrate real callers and remove obsolete logic and internal tests.
  Document remaining adapters, callers and removal conditions. In a comparison-only stage,
  run both decisions on the same input and keep side effects on the designated path alone.
  Verify supported combinations and recovery before declaring the stage complete.
- A pure refactor permits no change in observable behavior. Record unexpected bugs separately.
  For additional work apply [C.3](c-pre-commit.md#c3-review-diff-baseline) and the task's scope
  and budget rules. Keep evidence for each change even if they must ship together.

---

## D.8 Constraint Promotion at PR Close

When a PR is ready to merge (tests pass, lint clean, review approved), suggest to the user
that constraints discovered during this PR be promoted to project-level rules.

**Trigger**: after a successful push that passes CI, or when the user says the PR is done.

**Action**: output a suggestion in this format:

```markdown
## Constraint Promotion Suggestion

The following constraints were added to this PR's plan file and may be worth
promoting to the project's permanent coding standards:

1. [Constraint text] → suggested location: `coding-standards.mdc` / `AGENTS.md`
   Reason: [why this is general enough to apply beyond this PR]

2. ...

To promote: add them to `.cursor/rules/coding-standards.mdc` or the project's `AGENTS.md`.
Skip any that are specific to this PR's context and unlikely to recur.
```

Only suggest promotion for constraints that are:

- General enough to apply to future PRs
- Not already covered by existing rules
- Derived from a real mistake or ambiguity encountered during this PR (not speculative)
