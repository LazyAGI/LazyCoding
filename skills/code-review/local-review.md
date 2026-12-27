# Local review

Check for a [project manifest](pipeline.md#select-the-cache) from the requested directory.
For each participating checkout, record its root, branch (or detached HEAD), HEAD SHA and dirty
paths before choosing the comparison.

```sh
git rev-parse --show-toplevel
git branch --show-current
git rev-parse --verify HEAD
git status --short --untracked-files=all
```

## Choose the snapshot

Use the user's base or the verified target branch, usually `origin/main` or `main`. For a branch review
resolve the base and HEAD to commits and compute their common ancestor with `git merge-base "$base" "$head"`.
Use the resulting SHA as `$fork`. If the target is ambiguous or history is missing, resolve that before
claiming branch coverage. An uncommitted-only review needs no target branch.

| Scope | Evidence |
| --- | --- |
| Local changes against a base (default for a branch with local edits) | `git diff --find-renames "$fork" --` plus untracked files. Inspect the index separately for staged changes masked by later edits. |
| Committed branch changes only | `git diff --find-renames "$fork" "$head" --`. Read source and tests at the pinned HEAD. |
| Uncommitted changes only | `git diff --cached --` and `git diff --` plus untracked files. Reconcile the index with the working copy. |
| Staged changes only | `git diff --cached --`. Read index content with `git show ":$path"`. |
| One commit | `git show --format=fuller --find-renames --diff-merges=first-parent "$commit" --`. Inspect the named commit and its parent, using the first parent for a merge unless specified. |
| Supplied patch | Read all provided hunks. State which revision and caller context can be verified. |

For scopes that include the working tree, read relevant untracked files listed by
`git ls-files --others --exclude-standard -z` as additions.
Keep staged and worktree locations distinct when their contents differ. In an unborn repository use
the index and working tree against an empty starting state. For committed snapshots use
`git show "$head:$path"` and `git grep` at that revision to avoid mixing in unrelated edits.
Preserve the index and worktree. Check that selected contents still match before reporting.

For multiple cycles pin the same base SHA. Check that the resolved `fork_sha` matches the
requested starting point. If it differs, establish the intended comparison before counting coverage.
For uncommitted fixes include the working tree on the next full review. Preserve an external
[recoverable snapshot](references/review-cycle.md#measure-results) before edits when commits are prohibited.

Prepare the selected comparison with the [review pipeline](pipeline.md) and run the
[review passes](SKILL.md#review-passes) directly in the current Codex session. If the user supplies
a standalone CLI review, verify its findings against the selected snapshot.

## Standalone CLI examples

From a terminal, choose one command for a native Codex review of uncommitted edits, a branch or a commit.

```sh
codex review --uncommitted
codex review --base main
codex review --commit HEAD
```

The scope flags and a custom review prompt are mutually exclusive. To invoke the full skill from a script,
use the `codex exec` example below. [Codex CLI reference](https://developers.openai.com/codex/cli/reference/)

## Structured output

For a requested `review.json`, use the [JSON schema](assets/review.schema.json). Return the object directly
when the caller captures the final message, or write it to the requested path outside the diff being reviewed.
A plain chat review can return findings directly. For a project, use a separate report per reviewed
member. Keep repository-relative anchors and identify other affected members in the evidence.

- Copy `base_sha` and `head_sha` from preparation into `pr_info`. Record the branch, comparison base,
  scope and change summary. Identify dirty snapshots in the scope. Use `null` for unavailable revisions.
  Summarize verified paths and relevant architecture checks in `checks`, and missing evidence in
  `limitations`, even on a clean review. Keep the internal six-dimension record in its checkpoint.
- Keep the raw candidate IDs and their dispositions in the [task ledger](fix_bug.md#collect-and-track-every-item).
  Reconcile every confirmed ID with the report, including issues without a valid inline position.
- Assign a unique integer `id` to each issue. Use the repository-relative `file` from the review unit.
  Set `line` to the one-based final line, `side` to `RIGHT` for additions or `LEFT` for deletions.
  For a range use the first line as `start_line`. Use `null` for a single line's `start_line` and for
  all three position fields on a general issue.
- Give a concrete, human-readable `suggestion` for every issue. For an exact, self-contained change on
  the right, set `replacement` to an object with the selected lines in `original` and the full corrected
  lines in `code`. Preserve indentation and internal newlines. Omit the final line terminator, diff
  prefixes, line numbers and Markdown fences. Use `null` when verification requires a broader edit,
  when the issue targets a deletion or when an exact replacement is uncertain.
- Use the severity definitions in the skill. Derive `stats` from the final `issues` array.
  A clean review has an empty array and zero counts. A partial review identifies the missing evidence in
  `limitations`.

With the skill installed in the user skill directory, run this from the target repository.
Choose a fresh report path. The CLI writes the final message on behalf of the read-only session.

```sh
skill_dir="$HOME/.agents/skills/code-review"
if [ ! -f "$skill_dir/assets/review.schema.json" ]; then
    skill_dir="$HOME/.codex/skills/code-review"
fi
codex exec --sandbox read-only \
  --output-schema "$skill_dir/assets/review.schema.json" \
  --output-last-message ../review.json \
  'Use $code-review to review only uncommitted changes. Return the structured review as JSON.'
```

Use `codex exec` for schema output. The CLI's `--json` option streams execution events.
[Structured output with Codex](https://developers.openai.com/codex/noninteractive/)

For a subsequent request to fix findings, pass the report to [review follow-up](fix_bug.md).
