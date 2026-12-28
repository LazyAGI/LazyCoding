# A. Start the task

Use the existing request, design or handoff. Keep a small change local. For mixed work, identify
the outcomes that must stay equivalent, the defects to correct and the features to add. Retain
requirement IDs and explicit exclusions when provided.

## Find the shortest useful path

Check the current version and local edits. If cleanup or repairs could overwrite local work, first
save a recoverable copy of the affected staged changes, working files and untracked files outside
the checkout. Reuse a verified snapshot if available. Undo only your own changes.

Find the public entry point, its callers, the decision being changed, existing helpers and the
assertions that protect it. Read the relevant definitions and diff. Expand the search for dynamic
registrations, other versions or hidden consumers when the change could affect them.

Before proposing a fix, look for similar symptoms in recent community issues and discussions,
even if you suspect a local configuration error or incorrect API usage. Use only public details
in external searches. Compare maintainer guidance and working examples with the local trigger
and version. Check whether any linked fix shipped in that version. Cite the relevant sources
or state what you could not verify.

Use focused searches and short excerpts. Capture large command output once in a file and inspect
the first failure, relevant metrics and exit status. Reuse unchanged material across turns.

Work from observable results.

| Change | First useful check |
| --- | --- |
| Fix | Reproduce the first wrong result with the smallest input that still triggers it. Establish the expected result independently. |
| Refactor | Capture comparable outputs, defaults, failures and side effects on the old path, including supported data and read-only callers. |
| Feature | Exercise a real caller with an independently expected result and a meaningful boundary or failure case. |
| Performance | Time a representative user operation from start to usable output. Compare identical work and verify correctness. |

For a feature built on a refactor, verify the existing behavior through the new interface and
check the combination. Use [staged delivery](d-large-task.md) when versions must coexist.
If the design leaves a material gap, trace the proposed data flow, public interface and failure
handling before choosing an approach. Resolve reversible details locally. Ask only about material
choices that remain open.

## Bound the next experiment

Before an expensive build or test matrix, check prior timings or run a small representative case
within scope. Include setup, compilation, waiting, repetitions, fixes and required final checks
in the estimate. Reserve time for mandatory acceptance. If costs diverge, revise the remaining
estimate and [locate the bottleneck](b-coding-standards.md#b7-performance) before scaling up.
If the work no longer fits a hard limit, report the gap and a cheaper option promptly. Continue
independent work while any decision to change the requirements is pending.

Use an existing command, fixture or direct comparison first. Decide which result would change
the implementation and when to stop an optional experiment. A one-off check rarely needs a new
runner, tracking database or recovery protocol. Add durable tooling only for a concrete need
such as repeated use, costly interruption or a required deliverable. Keep checks independent
enough to detect an incorrect implementation.

Choose [checks for this change](c-pre-commit.md#choose-checks) before editing so the baseline
and post-change results answer the same question.
