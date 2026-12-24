# A. Task Kickoff

> Read this module **before starting any task**. It ensures requirements are clear, design is
> agreed upon, and work is broken into testable units.

---

## A.1 Identify the Task Type

Before writing any code, identify the task type:

| Type | Criteria | Key Risk |
|------|----------|----------|
| New Feature | Adds user-visible capability | Misunderstood requirements, incompatible interface design |
| Bug Fix | Corrects known incorrect behavior | Fix introduces new bugs, no regression test |
| Refactor | Changes code structure without changing behavior | Breaks existing functionality, tests not updated |
| Enhancement | Extends or improves existing functionality | Coupling with existing logic, compatibility breakage |
| Performance | Improves speed / memory / concurrency | Premature optimization, added complexity |
| Tech Debt | Cleans up redundant or non-standard code | Scope creep, destabilizes system |

---

## A.2 Requirement Confirmation (mandatory — do not skip)

Reuse an agreed design or task handoff as confirmation of the points it covers. When confirmation
is still needed, summarize the unresolved scope or decision using the relevant fields below.

```
## Task Confirmation

- Task type:        [New Feature / Bug Fix / Refactor / Enhancement / Performance / Tech Debt]
- Goal:             [One sentence describing what needs to be done]
- Scope:            [Which files / modules / interfaces will be modified]
- Out of scope:     [What is explicitly excluded — prevents scope creep]
- Acceptance criteria: [How to determine the task is done and correct]
- Prerequisites:    [Dependencies on other PRs / branches / external services]
```

> Resolve missing details from the repository and existing requirements. Ask the user when a
> material scope or acceptance decision remains open.

---

## A.3 Technical Design (for non-trivial tasks)

For tasks that touch more than 2 files or involve interface changes, reuse the applicable design
or summarize the decisions needed before coding.

```
## Design Summary

- Approach:         [2-3 sentences describing the implementation strategy]
- Interface changes: [Public functions / classes / parameters added, modified, or removed]
- Data flow:        [How data flows, and how it differs from the current flow]
- Risk areas:       [Where things could go wrong]
- Alternatives:     [Approaches considered but rejected, and why]
```

> Resolve changes to agreed requirements or design constraints before implementing them.

---

## A.4 Task Breakdown

Break the task into independent sub-tasks, each of which:
- Has a clear completion criterion
- Can be tested independently
- Covers no more than one logical unit (one function, one class, one module)

**Refactoring special rule**: confirm that existing tests correctly describe the behavior of
the code being changed before touching anything. Never modify tests just to make them pass.

**Test failure triage rule**: when a test fails after a refactor, determine the cause before
acting:
- If the test is **outdated** (it was testing the old design that is intentionally being
  replaced), update the test to match the new design.
- If the test is **correct** and the refactor broke real behavior, fix the code.
- **Never revert a correct refactor just to make a test pass.** Reverting to satisfy a
  stale test undoes the design work and reintroduces the problem being solved.
