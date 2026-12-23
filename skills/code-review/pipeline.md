# Run a review in Codex

Codex reads the code, evaluates candidates and writes the review. The [Python helper](scripts/review.py)
uses Python 3.9+ and Git for comparison, indexing and checkpoints. Run it from the target checkout.
Resolve `skill` to the directory containing this skill's `SKILL.md`. For a user installation, for example,

```sh
skill="$HOME/.agents/skills/code-review"
review="$skill/scripts/review.py"
python3 -B "$review" prepare --uncommitted
```

## Prepare the comparison

Choose one scope. For a GitHub PR, first verify the target and make both commit objects available as
described in [PR review](pr-review.md). Preparation reads Git objects without switching branches.

| Scope | Arguments after `prepare` |
| --- | --- |
| Index, unstaged edits and untracked files as separate layers | `--uncommitted` |
| Staged edits only | `--staged` |
| Branch commits | `--base origin/main` with optional `--head REF` |
| Net branch and working tree changes | `--base origin/main --worktree` and inspect any masked staged edits separately |
| One commit against its first parent | `--commit SHA` |
| GitHub PR with local objects and authenticated `gh` | `--pr 'owner/repo#42' --history 5` |

Use the returned `run` path as `$run` below. Retain it for handoff. Check `metadata` for binary files,
renames and mode changes needing separate inspection. Review units carry original old and new line
numbers, with a dash for an absent side. The header names the source hunk. Use the row numbers for
comments. A unit packs up to 30 hunks of one file and layer within `--budget` (default 60,000 characters).
Oversized hunks use windows of at most 1,200 rows with up to 30 rows of overlap. An indivisible long line gets its
own window. Reduce the budget when tool output would be truncated.

The private local cache lives under `$XDG_CACHE_HOME/lazycoding/code-review/v1` or
`~/.cache/lazycoding/code-review/v1`. It contains numbered diff excerpts, context, feedback and review
notes. With read-only permissions or a request for no persistence, add `--read-only` to print the units
directly and keep the review in memory. For large outputs add `--unit 1`, then increase the number
through `unit_count`. Recheck the diff digests between calls.
If Git objects or Python are unavailable, use the raw diff and document the coverage limit.

## Establish reusable context

1. Run `python3 -B "$review" show "$run" arch`. On a cache miss, inspect the listed entry points and
   source at `fork_sha`. Identify modules, ownership, interfaces, data flow, dependencies, project rules
   and evidence paths. Pipe that baseline analysis to `python3 -B "$review" record "$run" arch`. Keep the proposed
   change in the review for this run. The `index` file catalogs public declarations at the baseline.
   Python uses AST signatures with a line-based fallback. JS/TS, Go, Java, Rust and C/C++ use declaration
   patterns. Check skipped files and changed definitions at the target directly.
2. When `history` is present, run `python3 -B "$review" show "$run" rules`. For a new sample, read the
   referenced inline comments, reviews and discussion files. Derive recurring, applicable conventions
   from maintainer feedback, discount bot boilerplate and superseded guidance, and cite PR and comment
   IDs. Save a compact synthesis, including an explicit empty result, with `record "$run" rules`.
   Merged PR samples exclude the target. Each PR refreshes on its update timestamp. Set `--history 0`
   to skip remote history. Always fetch the current discussion independently.
3. Reuse existing notes where applicable. Check the current source for exceptions. Treat historical
   comments, cached notes and wiki text as evidence subject to verification.

### Ask DeepWiki

For a **public GitHub** repository, consult the overview for architecture discovery or ask a focused
question about a public API when useful and network access permits. Send only the public repository
name and a question based on public information. Verify any answer against the pinned revision.

```sh
uv run "$skill/scripts/deepwiki.py" owner/repo
uv run "$skill/scripts/deepwiki.py" owner/repo --question 'Which module owns the public client lifecycle?'
```

The [optional adapter](scripts/deepwiki.py) uses the MCP Python SDK through `uv` and verifies visibility
with `gh`. A configured DeepWiki MCP connection can also supply `read_wiki_contents` and
`ask_wiki_question` (legacy `ask_question`). The adapter caches successful overviews for 90 days and
exact questions for 30 days. Excerpts are limited to 20,000 characters for overviews and 4,000 for
answers. Use `--refresh` to recheck a stale answer. If unavailable, continue with
local code and mention any remaining uncertainty. [DeepWiki MCP](https://docs.devin.ai/work-with-devin/deepwiki-mcp)

## Inspect, checkpoint and consolidate

For each pending number, read the unit, relevant baseline signatures and saved context. Trace the
actual source and callers. Record the verified candidates or a brief account of the checks that
found none. Use a quoted heredoc for literal notes. For example, for a hypothetical first unit,

```sh
python3 -B "$review" show "$run" 1
python3 -B "$review" record "$run" 1 <<'NOTE'
src/items.py RIGHT 42. A zero limit still returns one item. The caller documents an empty result.
Test list_items(limit=0). Check the limit before appending.
NOTE
python3 -B "$review" status "$run"
python3 -B "$review" show "$run" findings
```

Repeat preparation after interruption or before delivery. Changed revisions, diff contents, review
budget or history sample select a new run. Updating architecture or rule notes resets the affected
checkpoints. Reassess any findings affected by refreshed inputs.
Use the [review passes](SKILL.md#review-passes) across files, reconcile overlapping candidates, and
check coverage and current threads before writing the final report. Report any pending units.
For GitHub use [the draft renderer](pr-review.md#publish-requested-feedback).
