# C. Pre-Commit Checklist

> Read this module **before committing**. Walk through each section to catch issues early.

---

## C.1 Self-Review Checklist

Confirm each item before committing:

```text
## Pre-Commit Self-Review

Code quality:
[ ] No broad except Exception (unless explicitly justified)
[ ] No dead code (unused functions, constants, imports)
[ ] No magic numbers (extracted as named constants)
[ ] Shared rules reuse one implementation where appropriate. Independent checks have a reason.
[ ] Static warnings traced to real callers, retained uses or verified removals
[ ] Comments explain "why", not "what"

Conciseness and readability:
[ ] No deeply nested if-else (used early return where possible)
[ ] Similar conditional branches merged into a single path
[ ] Functions are ≤20 lines (complex logic extracted into helpers)
[ ] No function has more than 4 positional parameters without grouping

Concurrency safety:
[ ] Shared objects are constructed independently per thread
[ ] Timeout values are NOT multiplied by worker count

Interface and architecture:
[ ] All supported callers work, including unchanged consumers and required version combinations
[ ] Interchangeable implementations honor the same caller-visible contract
[ ] Every change can answer "why does this need to change here?"

Testing:
[ ] New / modified public functions have corresponding test cases
[ ] Preserved behavior is still covered. Replaced or deleted tests have a reason and any necessary successor assertions
[ ] Edge cases and error paths are covered
[ ] Database operations: NOT NULL constraints, unique indexes, and default values are
    satisfied for all code paths (including newly created rows, not just updates)

Documentation:
[ ] Core flow / interface / return-value changes are reflected in docs
[ ] Function names and parameter names in docs match the implementation
[ ] Chinese documents have been reread for clarity, consistent terminology, formatting and accuracy
[ ] Documented steps, arguments, expected results and error recovery match the behavior checked
```

---

## C.2 Task-Type-Specific Checks

Apply each relevant check. Trace every requirement due now to its implementation, actual consumer
and acceptance result. Look for omitted work even when the expected file has no diff. For mixed
changes, also verify the combined path and recheck affected defaults. Record missing evidence
separately. A plan or POC alone cannot demonstrate the behavior of the shipped implementation.

### Bug fix

- Does the fix change only what is necessary, with no unrelated modifications?
- Is there a regression test that covers the bug scenario?
- Does the patch remove the root cause at every linked location? Recheck the latest revision
  before each edit. Reproduce the old failure, verify adjacent paths and inspect the final diff.
  Reopen any previously verified issue that fails again.

### Refactor

- Do supported old inputs, error paths and side effects still match the verified baseline?
- For a planned cutover, has the real caller switched? Is the old decision removed or delegated
  for a known caller with a retirement condition? Are the old tests' useful assertions still covered?
- For removed or parameterized tests, map old inputs and assertions to retained coverage.
  Verify discovery, skips, failure cases and the independent expected result.
- What duplication, dependencies or maintenance cost did the change remove? Verify each agreed
  size limit from its original baseline to the specified milestone. Count all in-scope changes,
  including features and fixes shipped together, even when reporting their cost separately.
  Compute additions, deletions and net lines between endpoints per language and purpose.
  Check untracked files and moves. Keep meaningful tests and readable formatting. Explain any
  growth against an optimization goal and flag unmet hard limits.

### Performance optimization

- Is there profiling data justifying the optimization?
- Is there benchmark data showing the improvement?
- Does the optimization introduce new complexity or maintenance burden?

### New feature or enhancement

- Does the shipped entry point exercise the change under its intended configuration? Check it
  against an independent expectation, including interactions with existing functionality.
- Are edge cases and error paths handled?
- Is the new feature consistent in style with the existing codebase?

---

## C.3 Review Diff Baseline

- Review the complete diff against the agreed target. Also check the stage delta when the
  handoff specifies a separate starting point.
- Limit patch findings to introduced, worsened or newly reachable issues. Record unrelated
  existing problems separately when relevant.
- Fix an incidental issue only within the agreed scope and applicable decision rules. Verify it
  as a separate fix. A pure refactor must preserve behavior. A small diff alone never authorizes
  a change to defaults, public behavior or a read-only dependency.

---

## C.4 Version Control

- Commit and push only as authorized. For local-only work preserve a recoverable external copy
  of the starting state including index differences and untracked files before cleanup.
- Each commit addresses one specific concern.
- Commit message format: `type(scope): short description`
  where `type` is one of `feat` / `fix` / `refactor` / `perf` / `docs` / `test` / `chore`.
- Run lint before committing (`make lint-only-diff` or equivalent) and ensure no new lint
  errors are introduced.

---

*Goal: every commit passes the core review checklist on the first round, minimizing back-and-forth.*
