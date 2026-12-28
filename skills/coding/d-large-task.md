# D. Staged work and handoff

Use the relevant section for staged changes, review fixes, concurrent work or handoffs. Reuse
the current plan or handoff, including one supplied by `$plan-and-orchestrate`.

## Work through an assigned outcome

Check the latest scope, current revision, local edits, active writers and evidence that still
applies. Own implementation, testing, diagnosis, repair and rechecks through the agreed stop.
Handle reversible decisions locally. Flag a material conflict with the expected cost, impact
and a workable alternative early enough to change course. Continue independent work in scope.

Keep concurrent edits and build outputs separate. Protect inputs used by running tests. Schedule
independent work during waits only when it will not interfere with measurements or create more
integration work than it saves. Recheck affected behavior after integration.

## Migrate without losing behavior

Move a decision with a real caller. In a comparison phase, run both decisions on equivalent
inputs and allow only the designated path to publish effects. At cutover, verify the new owner
through the shipped entry point. Cover supported version combinations, persisted data and recovery.

When adding features during migration, distinguish preserved, corrected and new behavior. Test
the combination. Retire old logic and tests when the last supported use ends and equivalent
coverage exists. Document remaining adapters, their users and removal conditions.

## Handle review fixes

For each confirmed ID, check the latest trigger before editing, including whether a previous fix
already resolved it. Record the patch and [targeted results](c-pre-commit.md#recheck-what-changed)
at every linked site. Keep contrary evidence and failed attempts available. Keep a failed verification
open and require new evidence to reopen a prior decision. Honor the agreed regression checks,
acceptance scope and reviewer independence.

## Resume with minimal context

Use search, diffs and relevant log excerpts. Keep large outputs in files and prefer completion
events over frequent polling. Update one existing record at a handoff, material change or blocker.
A short note usually suffices.

- Identify the active goal, revision, owner, local changes and next permitted action.
- Summarize what changed, key timings, remaining budget, valid checks and evidence locations.
- Note unresolved decisions, excluded causes, running jobs and what needs verification next.

If requirements or inputs change, update affected decisions, callers, steps and checks. Retain
prior results with their original version. Mark affected checks pending on the current version
until [reverified or shown reusable](c-pre-commit.md#recheck-what-changed). Before taking over
writes, confirm the previous owner stopped and verify the actual checkout.
