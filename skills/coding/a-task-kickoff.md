# A. Task Kickoff

> Read this module **before starting any task**. It ensures requirements are clear, design is
> agreed upon, and work is broken into testable units.

---

## A.1 Identify the changes

Classify each part of the request. A single delivery may combine several types.

| Type | Criteria | Key Risk |
|------|----------|----------|
| New Feature | Adds user-visible capability | Misunderstood requirements, incompatible interface design |
| Bug Fix | Corrects known incorrect behavior | Fix introduces new bugs, no regression test |
| Refactor | Changes code structure without changing behavior | Breaks existing functionality, tests not updated |
| Enhancement | Extends or improves existing functionality | Coupling with existing logic, compatibility breakage |
| Performance | Improves speed / memory / concurrency | Premature optimization, added complexity |
| Tech Debt | Cleans up redundant or non-standard code | Scope creep, destabilizes system |

For a refactor with new functionality, identify the smallest structural change the feature needs.
Record which cases must stay equivalent, which may differ, why, and how to verify each. A requested
feature is part of the scope even if the user calls it incidental. Keep unrelated discoveries separate.

---

## A.2 Requirement Confirmation (mandatory — do not skip)

Reuse an agreed design or task handoff as confirmation of the points it covers. When confirmation
is still needed, summarize the unresolved scope or decision using the relevant fields below.

```markdown
## Task Confirmation

- Changes:          [Applicable types and requirement IDs, including requested additions]
- Goal:             [One sentence describing what needs to be done]
- Scope:            [Which files / modules / interfaces will be modified]
- Read-only:        [Unmodified consumers and versions that must still work]
- Out of scope:     [Explicit exclusions]
- Acceptance:       [Preserved results, intended differences, error paths and evidence]
- Prerequisites:    [Dependencies on other PRs / branches / external services]
```

> Resolve missing details from the repository and existing requirements. Ask the user when a
> material scope or acceptance decision remains open.

---

## A.3 Technical Design (for non-trivial tasks)

For tasks that touch more than 2 files or involve interface changes, reuse the applicable design
or summarize the decisions needed before coding.

```markdown
## Design Summary

- Approach:         [2-3 sentences describing the implementation strategy]
- Interface changes: [Public functions / classes / parameters added, modified, or removed]
- Data flow:        [How data flows, and how it differs from the current flow]
- Migration:        [Decision moving from one module to another, real caller, retirement or compatibility condition]
- Risk areas:       [Failure, recovery, unsupported combinations]
- Alternatives:     [Approaches considered but rejected, and why]
```

> Resolve changes to agreed requirements or design constraints before implementing them.

---

## A.4 Task Breakdown

Choose the smallest independently verifiable result. A change may span the entry point,
implementation, consumer and tests. Combine them if a later step would otherwise be needed to
make the current promise true. Keep independently deliverable work separate when that helps review.

- Before moving behavior, confirm the baseline version, representative inputs, externally visible
  effects and existing assertions. Preserve coverage of supported old inputs and callers.
- If a feature depends on moving existing behavior to a new interface, first run a real caller
  through it. Add the feature there. For an atomic switch, verify both behaviors and their interaction
  on the same version. Coordinate compatible releases for independently deployed consumers.
- For a repair batch, keep the stable issue ID, starting version, trigger, counterexample and
  expected outcome. Check the current code just before editing. When commits are prohibited,
  keep a private recoverable starting copy outside the repository. Identify existing helpers,
  independent reference code and the last supported caller before planning any deletion.
- A failing test protecting preserved behavior calls for a code fix. Change stale internal assertions
  only after verifying the replacement behavior and retaining any independent coverage. For an
  approved behavior change, record the old result, new expectation and reason. Do not infer that
  a test is obsolete from its age or a failure. Investigate unexplained differences before proceeding.
