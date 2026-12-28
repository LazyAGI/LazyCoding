# C. Verification and handoff

Keep the assertions that protect supported behavior. Choose what to run for the current edit
separately from what must pass on the delivery version. Mandatory checks, safety requirements
and user-specified repetition take priority.

## Choose checks

Pick checks that can expose the likely failure. Levels describe the kind of check. Select them
directly or combine them. A level alone tells the reader little about which cases will run.

| Level | Check | When it helps |
| --- | --- | --- |
| L0 | Syntax, compile, import, startup smoke | Quick feedback on build and wiring |
| L1 | Focused unit test, minimal counterexample, local comparison | Fix a specific defect or verify one decision |
| L2 | Small integration through real callers | Check data flow, module interaction and user-visible effects early |
| L3 | Full regression and representative real scenarios | Major cutover, broad or uncertain impact, agreed delivery checkpoint |
| L4 | Scale, stress, endurance or formal performance tests | A specific risk, scale-dependent failure or required certification |

Start with the cheapest discriminating case. Use enough scale to reproduce a scale-dependent
failure. For high-cost runs, identify the decision, expected duration, resource needs and pass
criteria first. Schedule full suites at meaningful milestones. Run every required check at the
agreed point, even when a cheaper test passed.

Use the plan’s names for user-visible behaviors. For a small change a sentence is enough.
When choices differ, show development and pre-delivery coverage side by side. A full run covers
the agreed cases, configurations, scales and repetitions within the named scope. For a focused
run, say what stays, what is omitted, why, what could go wrong and what triggers a wider run.
Label reused, deferred and untested cases explicitly. Explain changes to the plan and their
consequences before reducing coverage. Get the user's decision before relaxing a required check.

## Recheck what changed

- When a check fails, compare its inputs and expected result with the requirement. Locate the
  first mismatch. For [verification-only tasks](#verification-only-tasks), leave the original
  checkout unchanged. When the task includes a repair, reproduce the failure, fix the cause
  and rerun the failing case and affected callers.
- Retry when new evidence, a changed condition or a required sampling protocol justifies it.
- Follow dependencies in both directions. For example, a local formatting fix may need a focused
  output check. A change to a shared parser’s default also needs old inputs, omitted arguments,
  error paths and dependent entry points. Widen regression for core semantics, public interfaces,
  shared fixtures, build settings or dependencies with broad or uncertain effects.
- Reuse a previous result only if allowed and its evidence still covers the claim. Compare relevant
  source and build inputs, dependencies, test logic, data, configuration, environment and criteria.
  Keep the original version and reason for reuse. Rerun affected or uncertain checks and anything
  requiring a fresh run, independent judgment or final-version measurement.
- When replacing tests, map old inputs and assertions to equivalent coverage or a documented
  retirement. Verify actual discovery, filters and skips. Preserve independent expectations,
  boundary cases and failure checks. A slow or failing test alone gives no reason to delete it.

## Verification-only tasks

Keep the version under test unchanged. Record the revision, input, expected result and first
mismatch. Check the environment, configuration, harness and expectations against the requirements.
Never weaken an assertion or skip a failing check to get a pass.

- **Setup or harness error.** Within scope, fix the environment, configuration or external
  harness unless it is itself under test. Record what changed and why. Check for similar
  setup errors, then rerun the original check and record the outcome.
- **Implementation defect.** Record the defect and the checks it blocks. Continue independent
  checks on the original version.
- **Blocked verification.** If a code change is the only way forward and permission covers it,
  apply a minimal patch in an isolated copy. Record the base revision, patch and rerun results.
  Keep the original failure or blocker visible. A pass on the copy applies only to that copy.
  Leave the patch out of the delivery unless separately requested.

## Check the final change

Review the complete in-scope diff against the agreed baseline, including local and untracked
deliverables. Trace each due requirement to an implementation, real consumer and result, even
if an expected file has no diff. Separate pre-existing issues from introduced or worsened ones.

Check the relevant outcomes before handoff.

- For preserved behavior, compare supported old inputs, defaults, errors and side effects.
  For fixes and additions, verify the independently expected change and interaction with old use.
- Check partial failure, cleanup, retries and concurrency where relevant. For persisted data,
  verify creation and update paths, constraints and compatibility with existing records.
- For performance claims, compare the [complete operation](b-coding-standards.md#b7-performance)
  under equivalent conditions. Explain material tradeoffs and unmet targets.
- For size limits, compare the agreed endpoints. Include features and fixes delivered together.
  Report additions, deletions and net changes by language and purpose as requested. Identify moves
  and explain necessary growth.
- Run applicable project checks, including required lint. Update affected documentation and
  check public examples and commands against actual behavior.

Compare the promised scope with actual discovery, filters, skips and valid runs per configuration
and scale. Report missing combinations or repetitions and their user impact first. Show fresh
results separately from reused evidence. Resolve outstanding mandatory checks before declaring
success. Link supporting logs.

Commit and push only as authorized, following project conventions and the agreed delivery unit.
Verify each requested delivery action. If delivery fails, resume at the failed operation and
recheck any inputs that changed.
