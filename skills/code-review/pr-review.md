# Pull request review

Use Codex for the review and the host for revision data, discussions and requested publication.
Identify the host, base repository and PR or MR number from the request or verified remote.
Use a connected integration or authenticated CLI. For GitLab, Gitee or GitCode use the corresponding
host's changed files, revisions, discussions and diff-position APIs.

## Pin the comparison

On GitHub, set `repo` to the verified `owner/name` and `pr` to the number. Read the description, target
and source refs, both SHAs and the expected file count. The source may belong to a fork.

```sh
gh api "repos/$repo/pulls/$pr" \
  --jq '{title,body,state,base:.base.ref,base_sha:.base.sha,source:.head.repo.full_name,head:.head.ref,head_sha:.head.sha,changed_files}'
gh api --paginate "repos/$repo/pulls/$pr/files?per_page=100" \
  --jq '.[] | [.status, .previous_filename, .filename] | @tsv'
gh pr diff "$pr" --repo "$repo" --color never
```

Check that the revisions still match after collection. Compare the file list and patch with the expected
count. Use the pinned commits in a verified local repository or an isolated checkout. If needed, fetch
the base and PR head refs from the verified base repository and confirm both object IDs. For GitHub,
run the [review pipeline](pipeline.md) with `prepare --pr "$repo#$pr"`. For other hosts use
`prepare --base "$base_sha" --head "$head_sha"`. Compare from the merge base to the PR head.
For a project, complete the [joint review](pipeline.md#joint-review) and take `$run` from the
target member. Keep `$repo` and `$pr` bound to the requested PR throughout. Verify the draft's
`pr` against them even when `repo_id` names a shared fork upstream.

```sh
git diff --find-renames "$base_sha...$head_sha" --
git show "$head_sha:$path"
```

Inspect the PR head's source, callers, tests and relevant CI results. A local checkout can be on a different
branch or include unrelated changes. Read the base version for disputed behavior. Check renamed paths,
deletions, binaries and submodule updates explicitly. If material is inaccessible, report the gap.

## Read discussions and review

For independent reviews, collect the following discussions only after recording each fresh
assessment. Keep a blind evaluation separate from historical labels and later repairs.
Use the integration's paginated review threads or fetch all pages with the API. Include inline comments
and replies, overall reviews and relevant conversation comments. Use thread metadata for resolved or
outdated status when available. The rendered PR page can hide older conversations.

```sh
gh api --paginate "repos/$repo/pulls/$pr/comments?per_page=100"
gh api --paginate "repos/$repo/pulls/$pr/reviews?per_page=100"
gh api --paginate "repos/$repo/issues/$pr/comments?per_page=100"
```

Run the [review passes](SKILL.md#review-passes). Check existing feedback against the current patch.
Mark findings already covered by a thread and retain any new evidence. Return the review locally by default.
When the request is to handle received feedback, use [review follow-up](fix_bug.md).

## Publish requested feedback

1. Confirm the user requested publication on this target. Refresh base, head, diff anchors and discussions.
   If revisions moved, re-review affected code. If another review already covers a point, omit the duplicate.
2. Anchor additions on the right and deletions on the left using the host's diff and line numbering.
   Put unanchored issues and cross-file findings in the review body. Keep each inline comment independently
   actionable. Use the requested review action, defaulting to a comment when asked to post feedback.
3. For a GitHub preview or submission, build the [structured report](local-review.md#structured-output)
   and render drafts from the completed comparison. For a project, pass the joint run alongside
   the member run. The helper checks review completion, verifies both revisions and the diff,
   checks the selected lines against the unsplit hunks and moves invalid anchors to the review body.
   It retains prose suggestions and adds a GitHub `suggestion` block only for a matching right-side
   original and a concrete replacement. The first draft includes report checks and limitations.
   Check `placements` against every report ID. Verify page and comment numbers, body entries and
   any exact duplicates. Inspect the original evidence when two items have the same location.
   Inspect all text for suitability for the target audience, warnings and indentation before delivery.

   ```sh
   python3 -B "$review" render "$run" "$report" > "$drafts"
   ```

   For a project member use this command instead.

   ```sh
   python3 -B "$review" render "$run" "$report" --joint "$joint" > "$drafts"
   ```

4. For an authorized submission, check the current head, conversations and host diff again before each
   batch. Submit only the requested items. Each element of `payloads` is one GitHub review with up to
   30 inline comments. The first carries the summary and general comments. Use a JSON serializer to write
   one approved element to `$payload`. With only API access, construct the same fields directly from
   the live diff. [GitHub review API](https://docs.github.com/en/rest/pulls/reviews)

   ```sh
   gh api --method POST "repos/$repo/pulls/$pr/reviews" --input "$payload"
   ```

5. Record returned IDs and URLs. For a timeout, partial success or invalid position, re-read the server's
   reviews and threads before retrying. Submit only missing items at valid positions. Report how many
   findings were published, already covered or left as drafts, with any failures.
