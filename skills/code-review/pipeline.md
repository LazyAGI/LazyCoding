# Run a review in Codex

Codex reads the code, evaluates candidates and writes the review. The [Python helper](scripts/review.py)
uses Python 3.9+ and Git for comparison, indexing and checkpoints. Run it from the target checkout
or a configured project root. Check the returned scope before reading or recording a unit.
Resolve `skill` to the directory containing this skill's `SKILL.md`. For a user installation, for example,

```sh
skill="$HOME/.agents/skills/code-review"
if [ ! -f "$skill/scripts/review.py" ]; then
    skill="$HOME/.codex/skills/code-review"
fi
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

For an independent cycle, add `--new-cycle TASK N` to the chosen scope and supply each
`--basis FILE` and `--require ID` from the plan. Read the [cycle workflow](references/review-cycle.md)
before preparing. It extends each step below. Use the same options with `--resume-cycle TASK N`
for interruptions and the final input check. A new cycle isolates notes, progress and history.
Previous ordinary runs still use the original cache and flags.

Use the returned repository `run` path as `$run` below. For a [joint review](#joint-review), take
each member's own `run` from `repos`. Retain these paths for handoff. Check `metadata` for binary files,
renames and mode changes needing separate inspection. Review units carry original old and new line
numbers, with a dash for an absent side. The header names the source hunk. Use the row numbers for
comments. A unit packs up to 30 hunks of one file and layer within `--budget` (default 60,000 characters).
Oversized hunks use windows of at most 1,200 rows with up to 30 rows of overlap. An indivisible long line gets its
own window. Count raw ranges before splitting. In a cycle, read `show "$run" checklist` and start
`scan "$run"` on a matching checkout. Keep the tool logs with the inventory. Reduce the budget when tool output would be truncated.

The private local cache lives under `$XDG_CACHE_HOME/lazycoding/code-review/v1` or
`~/.cache/lazycoding/code-review/v1`. It contains numbered diff excerpts, context, feedback and review
notes. With read-only permissions or a request for no persistence, add `--read-only` to print the units
directly and keep the review in memory. For large outputs add `--unit 1`, then increase the number
through `unit_count`. Recheck the diff digests between calls.
If Git objects or Python are unavailable, use the raw diff and document the coverage limit.

## Select the cache

Use the nearest ancestor's `.lazycoding/project.json` at the workspace root or pass
`--project DIR` or `--project FILE`. Read the manifest and verify the requested scope and member
roots before reviewing. Each path is relative to the workspace root, or to the containing directory
for a standalone JSON file. A repository outside the membership uses single-repository mode.
Membership is explicit. A directory containing several Git checkouts alone supplies no project ID.

```json
{
  "id": "shop",
  "repos": {
    "catalog": "catalog",
    "client": {"path": "client", "depends_on": ["catalog"]},
    "orders": {"path": "orders", "depends_on": ["client"]}
  }
}
```

Choose a stable, unique project ID. `projects/<id>/` holds the resolved project map, repository
caches, project context and joint reviews. With no matching project the root is `v1/`. Under either
root, `repos/<hash of repo_id>/` holds the baseline indexes, repository notes and snapshot runs.
The public DeepWiki cache and remote identity map are reusable across projects.

### Forks

Use `repo_id` for shared knowledge. Use `source`, `pr`, `head_repo` and the pinned revisions for the
actual review. HTTPS and SSH forms of a remote resolve to the same host and namespace. A checkout
without a usable remote falls back to its Git common directory. Same-named repositories under
different owners have separate identities unless their fork relationship is known.

For private mirrors or offline use, set a member's `upstream` to a canonical `host/owner/repo`,
or set `git config --local lazycoding.upstream host/owner/repo` in the fork. Otherwise the helper uses
the Git `upstream` remote when present, then `origin`. It resolves GitHub fork roots via `gh` and
GitLab parent chains on `gitlab.*` via `glab`. Successful resolutions are cached for a day. When
metadata is unavailable, check the cached mapping or the selected remote against the intended
upstream. A sibling fork with the same identity can fill the declared checkout's role when invoked
from the fork. [GitHub repository metadata](https://docs.github.com/en/rest/repos/repos#get-a-repository)
[GitLab project metadata](https://docs.gitlab.com/api/projects/)

## Joint review

From the project root or any member use `prepare` for all local changes or `prepare --staged` for
all indexes. For a request limited to one member, select `--member NAME`. A branch, commit or PR
comparison applies to the current member, or to `--member NAME` from the workspace root. Pin
additional comparisons with repeated `--compare MEMBER BASE HEAD`. Remaining members supply
committed HEAD context. Read their source at the recorded SHA, including when they have zero units.

```sh
python3 -B "$review" prepare --member catalog --pr 'team/catalog#42'
python3 -B "$review" prepare --compare catalog main HEAD --compare client origin/main HEAD
```

1. Keep the top-level `run` as `$joint`. For every entry in `repos`, verify its checkout, scope,
   base, merge base, head and diff digests. Follow the repository steps below using that member's
   `$run`. Read the relevant guidance and inspect callers in each checkout.
2. Read `show "$joint" arch`, `contracts` and `rules`. A missing note returns the member map.
   Pipe the project architecture, interface contracts and shared review rules to
   `record "$joint" arch`, `record "$joint" contracts` and `record "$joint" rules` respectively.
   Cite concrete providers, consumers, types, defaults and evidence paths. Keep baseline knowledge
   separate from proposed edits. Architecture and contracts follow the baseline revisions. Shared
   rules follow the membership and dependency graph.
3. Finish each [member review](#finish-the-review), including baseline context for unchanged members.
   Read `show "$joint" findings` for the notes, member evidence and design assessments. Trace each
   changed contract through direct and transitive consumers, including unchanged callers, serialization
   and version skew. Apply the same six dimensions at the affected boundaries. Record the cross-repository
   findings or the checks that cleared them with `record "$joint" cross`. This requires all three
   project notes and every member's review, including cycle coverage for unchanged consumers. Check `status "$joint"` for `complete: true`. Resolve
   `missing_context`, `incomplete_members` and `cross_pending` as indicated. Use the final `checkpoint`
   path for handoff. In read-only mode perform these checks in memory. `--unit N` numbers units
   across members in manifest order.
4. Repeat the same preparation before delivery. A changed provider snapshot reopens units in its
   declared consumers. Any changed member snapshot, evidence or context reopens the joint pass.
   Name the member and relative path for every finding. Render each requested PR from its member
   checkout and run, using its own report, actual target and the matching `--joint "$joint"`.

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
   For GitHub forks sample merged PRs from the canonical upstream. Exclude the current PR only
   when its repository also matches. Each PR refreshes on its update timestamp. Local reviews
   reuse the latest saved synthesis in the same scope. Set `--history 0` to skip history.
   For a PR, fetch the discussion separately. Delay this until the independent pass has been archived
   when using cycles. In a blind replay keep the discussion out of the assessment.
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
with `gh`. For a fork it checks both repositories and queries the public upstream.
A configured DeepWiki MCP connection can also supply `read_wiki_contents` and
`ask_wiki_question` (legacy `ask_question`). The adapter caches successful overviews for 90 days and
exact questions for 30 days. Excerpts are limited to 20,000 characters for overviews and 4,000 for
answers. Use `--refresh` to recheck a stale answer. If unavailable, continue with
local code and mention any remaining uncertainty. [DeepWiki MCP](https://docs.devin.ai/work-with-devin/deepwiki-mcp)

## Inspect, checkpoint and consolidate

Resolve `missing_context` before recording unit evidence. The helper requires `arch` for each
repository and `rules` when a history sample exists. For an empty baseline, document the absence
of prior code and the scope inspected. For each pending number, read the unit, relevant baseline
signatures and saved context. The first 40 signatures are hints. Inspect `related_omitted` and
`skipped_large_sources`, search for private and indirect references on both revisions and trace
unchanged callers. Check the actual results of each changed function, including deleted definitions.
Record the candidates, their counterexamples and remaining questions, or the checks that found none. Use a quoted heredoc for literal notes. For example, for a hypothetical first unit,

```sh
python3 -B "$review" show "$run" 1
python3 -B "$review" record "$run" 1 <<'NOTE'
src/items.py RIGHT 42. A zero limit still returns one item. The caller documents an empty result.
Test list_items(limit=0). Check the limit before appending.
NOTE
python3 -B "$review" status "$run"
python3 -B "$review" show "$run" findings
```

## Finish the review

1. When `pending` is empty, check `design_pending`. If true, apply the
   [architecture review](references/architecture-review.md) across the entire change and record
   `design` using its JSON example. Include metadata-only changes such as a rename. An unchanged
   checkout supplies context only. Use `show "$run" findings` to read back the evidence and assessment.
2. Reconcile all [review passes](SKILL.md#review-passes). For cycles, finish the omission check,
   retain candidates before filtering, inspect the scan and `record "$run" coverage` using the
   [evidence template](references/review-cycle.md#record-evidence). Only then check earlier feedback.
   Verify `review_complete` on members and the joint run. For ordinary reviews check threads and run `status "$run"`. A repository is complete when the required notes,
   units and applicable design assessment are present. Projects additionally require the
   [joint review](#joint-review). A completed record can still contain findings and limitations.
3. Repeat preparation after interruption or before delivery. Revisions, diff contents, review budget
   and history sample select the ordinary run. A changed input invalidates cycle recovery. A new
   independent cycle repeats every pass on the full comparison. Changed baseline notes reopen affected units. Editing unit
   evidence reopens the design assessment. Changed member evidence or assessments reopen the joint
   pass. Resume the returned run, including older reviews that still need `design`. Report any
   outstanding checks and the limits they impose. For in-memory reviews apply the same criteria.

For GitHub use [the draft renderer](pr-review.md#publish-requested-feedback).
