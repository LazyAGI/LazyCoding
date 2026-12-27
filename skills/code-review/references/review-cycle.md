# Independent review cycles

Use this procedure with the [seven review passes](../SKILL.md#review-passes) for high recall,
multiple independent assessments or explicit coverage targets. Keep ordinary reviews lightweight.
The reviewer checks the code. The coordinator owns the task ledger, the final decision and acceptance.
Use different reviewer and fixer contexts when requested. Record the actual model, isolation,
constraints, versions and time budget available. State any unmet requirement.

## Pin the scope

Choose the comparison from the [pipeline](../pipeline.md#prepare-the-comparison). Each cycle starts
at the same verified development base and includes all changes through that cycle's starting version.
Use an immutable checkout for committed comparisons. With local fixes include `--worktree`.
Use task names unique in the cache. Replace the example IDs with the requirements due now.
Omit absent inputs. Include plans, relevant rules and tool configuration as repeatable basis files.

```sh
python3 -B "$review" prepare --base "$base" --new-cycle "$task" 1 --basis "$plan" --require S1
python3 -B "$review" show "$run" checklist > "$scratch/checklist.json"
```

Save the returned `run` outside the checkout. On interruption and before delivery change only
`--new-cycle` to `--resume-cycle`. Changed inputs require a fresh assessment. Freeze the first
batch before any edits. Follow-up batches recheck affected code and dependencies on the latest
version. The next independent cycle starts from zero, including when the previous cycle made no
edits. Keep earlier candidates and decisions out of the reviewer's context until pass 7.
For supplied patches or prohibited caching apply the checks in memory and list any missing evidence.

## Static checks

Start project checks on the actual target first. Verify executable versions and build flags.
When permitted, install missing tools in an isolated environment. Run once per independent snapshot,
then on the final version when cleanup or rescanning is required. Select applicable options.

```sh
python3 -B "$review" scan "$run"
python3 -B "$review" scan "$run" --full --compdb "$build/compile_commands.json" --cpd
```

By default each changed language triggers a repository-wide scan for that language. Use
`--full` on the final checkout to include all supported languages. Supply a compilation database for
C/C++ and add `--cpd` only when duplicate detection is applicable.
The scan writes commands, versions, source lists, output logs and exit results to a fresh directory.
Inspect `complete` and each log. A failed or incomplete scan blocks coverage until corrected.
The latest attempt replaces the scan pointer. Keep earlier results for comparisons. Use separate
runs for different build targets and record all required configurations in the evidence.
For additional languages or tools run the project checks explicitly and include results in `tools`.

- Python changes trigger Vulture at 60% on production and the combined tree when they differ.
  Inspect 100% leads first, then lower confidence. Check Ruff F401 and F841. Compare both scans and
  the base. Inspect tests, tools, command entry points, exports, decorators, registration, string
  lookups, imports with side effects, and assignments whose right side performs work. Review the
  file list for project-specific production or test layouts. The references log searches changed
  Python function names across the current tree. Trace aliases, deleted callers and the base separately.
- For C/C++ use the actual compilation database for the entire target. Compare its files, defines,
  includes and flags with the build. Check headers in their consumers. Run Cppcheck unusedFunction
  serially, and Clang-Tidy unused parameters and dead stores. Check exported symbols, virtual
  methods, callbacks, extension bindings, test objects in production packages and other platforms.
- For duplication use project tooling or optional PMD CPD per language at 100 tokens. Examine
  shorter shared rules, similar algorithms with different spelling and repeated test setup manually.
  Check independent reference implementations, public compatibility and input validation before
  sharing code. Compare the simpler local fix with reuse, including dependency and memory costs.

Review raw warnings against the change and unchanged definitions that lost their last caller.
Account for each warning by log location or a reproducible group with the same disposition. Preserve
raw warnings, investigate plausible causes individually and record retained uses and missing checks.
A required but unconnected feature needs wiring. Delete only confirmed obsolete code within scope.
Verify builds, imports, public entry points and targeted regressions. Report scan failures, exclusions,
pending cases, justified retention and verified removals separately. Claim cleanup only when the
required coverage is complete and no unresolved or confirmed obsolete items remain.

## Record evidence

Use the `template` from `show "$run" checklist`. Keep its exact keys. Fill it during the review
and archive leads as soon as observed. Record `arch`, all units and the six-dimension `design` as
in the pipeline. For metadata-only changes inspect paths and modes. For unchanged project members
record applicable dependencies and justify any inapplicable checks. Supply JSON for `coverage`.

- `files` and `metadata` cover each numbered entry including both sides, deleted lines and moves.
  `functions` maps every changed function to caller conditions and an observable result. For
  `manual` list objects with `name` and `evidence` for missed definitions or parser gaps. Use an
  empty list only after explaining the absence of functions in the file entry.
- `requirements` maps each due ID to the entry point, implementation, evidence and gaps. Check
  normal and failure or boundary cases for each high-risk requirement. Capture omissions with
  no diff. Use `flows` for cross-file inputs, outputs, failures, retries, races and consumers.
- For communication paths fill `participants` when present. The listed lines are name matches.
  In `decisions` trace each branch to every participating group, including indirect calls.
  In `mixed_inputs` keep shared inputs fixed and vary one participant's local input, configuration,
  empty work or error. Compare the next calls by group, order, operation and shape. In `evidence`
  identify the guard before the first mismatch, or the concrete failure. Check live and prepared
  inputs independently. Explain false name matches and trace missed aliases under `flows`.
- Fill each entry in `guards` independently. For each term, hold the other conditions at values
  that make this term decisive. Compare what happens if only one participant sees the opposite
  result. Trace that input back to its producer and record the first divergent call or the guard
  that prevents it. Keep each distinct trigger in the candidate evidence even when several
  triggers share a fix. The Python syntax tree suggests conditions for changed calls and
  simple local assignments. Check reassignments, indirect calls, other languages and early exits
  manually. Explain any term that cannot vary within the group.
- `probes` is an array of distinct objects with `case` (input, risk and location), `expected`
  and `evidence` (observed behavior or trace and verdict). Per module or end-to-end path aim for
  at least `max(ceil(L/100), ceil(F/5))` distinct checks. Assign shared code once. The script
  enforces the minimum per repository, counting nonblank added and deleted lines before window
  overlap and changed functions including manual entries. Reconcile moves and generated files.
- `second_pass` records the targeted omission search and what it added. Compare independent
  candidate counts against any requested target after deduplication across batches. Low counts
  trigger deeper checks of truncation, untested variants, sibling code and old callers. Continue
  while new evidence could change the decision. Record the actual shortfall. Never split findings
  or count raw warnings to meet a target.
- `reuse`, `tests`, `tools` and `independence` contain the corresponding evidence, including
  actual limitations. Reviewers check its substance. The helper validates presence and consistency.
- `candidates` is an uncapped array of raw leads including those later rejected. Use a unique
  positive integer `id`, `problem` and `evidence` per lead. Include the remaining
  [issue fields](../assets/review.schema.json) when available, especially path and line.
  Use an empty array when the checks found none.

```sh
python3 -B "$review" record "$run" coverage < "$scratch/evidence.json"
python3 -B "$review" status "$run"
```

Inspect `complete` for conventional checkpoints and `review_complete` for cycle evidence.
A changed note, assessment or scan reopens dependent checks. For a joint review finish each
member first, then record the cross-repository evidence and any additional candidate report.
A historical status describes its pinned snapshot. Repeat preparation to verify live inputs.

## Process a round

Use [review follow-up](../fix_bug.md) when triaging or fixing. The task's single writer keeps one
private JSON ledger outside the checkout. Archive every batch before deciding. Import a completed
cycle run for the first batch. For a project use the joint run with `--cross FILE` containing the
cross-repository report. For later batches or older reports use `--report FILE --cycle N --revision ID`
instead of `--run`. Give the full snapshot identifier including dirty contents. Empty batches count.

```sh
ledger="$skill/scripts/review_ledger.py"
python3 -B "$ledger" "$scratch/task.json" ingest --run "$run" --round 1
python3 -B "$ledger" "$scratch/task.json" apply < "$scratch/decisions.json"
python3 -B "$ledger" "$scratch/task.json" status
python3 -B "$ledger" "$scratch/task.json" export "$scratch/results" --cycle 1 --round 1
```

Use `status --cycle N --target COUNT` after triage to check the user's investigation target
across rounds. Review the returned IDs for independent triggers and impact. The count excludes
linked duplicates, rejected items and suggestions. Report confirmed defects separately.
Use the IDs from status. Submit a JSON array of events. Each has `id`, `action`, `revision` and
`evidence`. Use `investigate` for open evidence. For `confirm` or `reject` add `counterevidence`
covering the strongest objection and why the verdict follows. Add `decision` for tradeoffs or
rejected alternatives. For a `duplicate` add `related` pointing to the original ID. A `fix` requires
`patch` and the latest input revision in `before`. A `verify` or `failed` event cites the actual
result at the fixed revision. To verify the same patch after a failed run, add `retry_reason`
and evidence from the successful retry. Use `reopen` with `new_evidence` when prior conclusions are invalid.
Recheck prior tests and every linked location. Keep decisions and patch identifiers stable on retry.
Export writes the complete progress table, reports for the selected batch and an ID map. Complete
missing legacy issue details in the confirmation's `issue` object for validated export.

Only `round_complete` allows closing a repair batch. For each cycle record regression, affected
acceptance and final patch checks. After the last cycle include full acceptance and required scans
on the delivered version. Refer to actual logs in the evidence fields.

```sh
python3 -B "$ledger" "$scratch/task.json" finish --cycle 1 --revision "$rev" --regression "$tests" --checks "$checks" --patch-review "$patch_review"
python3 -B "$ledger" "$scratch/task.json" accept --cycles 1 --revision "$rev" --acceptance "$acceptance" --scans "$scans"
```

## Measure results

Use the same file classification before and after repairs. Save a private snapshot outside the
repository before editing. Verify its manifest and index patch in a separate directory for recovery.
Start with a clean isolated checkout of the recorded HEAD. Apply the saved `index.patch` to the
index only with `git apply --cached --binary` when the patch is nonempty. Restore the saved
`files/` tree including symlinks and modes. Omit files absent from the manifest. Compare hashes,
untracked files, index and working diffs with the original. Capture submodules and any required
ignored inputs separately.
Never overwrite the user's working tree during recovery. Repeat per repository.

```sh
measure="$skill/scripts/review_measure.py"
python3 -B "$measure" snapshot "$scratch/start"
python3 -B "$measure" snapshot "$scratch/end"
python3 -B "$measure" compare "$scratch/start" "$scratch/end"
python3 -B "$measure" score "$scratch/labels.json"
```

Recompute additions, deletions and net lines from each pair of endpoints. Compare fixed base to
cycle start, cycle start to end, first start to final and base to final. Report production and tests
by language, moves and other files separately. Correct project-specific classification with the
same optional `--roles FILE` path-to-role JSON map for both snapshots. Explain net growth, reuse,
removed implementations, test coverage and performance. Preserve valid behavior over a size target.

Freeze labels before viewing reports. Use positive and negative ID arrays, optional `cases` and
`groups` mapping names to IDs, and `runs` mapping run names to `hits`, `false_alarms` and `unknown`
arrays. For incomplete checks list every unjudged control in `unknown`. An optional `stages` object
contains `candidates`, `confirmed` and `visible` arrays of positive IDs in order. The scorer tracks
losses between stages. Match by trigger, effect and location after human adjudication. Compare
paired lost and gained IDs, per-case rates and severity.
Keep unlabeled discoveries separate. Count missing positives in the denominator and report missing
negative judgments. For repeated runs compare unions of distinct hits after 1, 2, 3 and 5 runs.
Report failures, time, token cost when available, and where each loss occurred (input, investigation,
rejection, merge, display or verification). Track recurrence and new defects separately after edits.
