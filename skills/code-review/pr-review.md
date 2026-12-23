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
count. For missing or truncated hunks, use the pinned commits in a verified local repository or an isolated
checkout. When both commits are available, compare from their merge base to the PR head.

```sh
git diff --find-renames "$base_sha...$head_sha" --
git show "$head_sha:$path"
```

Inspect the PR head's source, callers, tests and relevant CI results. A local checkout can be on a different
branch or include unrelated changes. Read the base version for disputed behavior. Check renamed paths,
deletions, binaries and submodule updates explicitly. If material is inaccessible, report the gap.

## Read discussions and review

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
3. Submit one review when supported. On GitHub build a separate JSON payload from the verified findings
   using a JSON serializer. Set `commit_id` to the reviewed head SHA. Include only valid inline positions.

   ```json
   {
     "commit_id": "<reviewed head SHA>",
     "event": "COMMENT",
     "body": "The new importer drops the last row of a full batch.",
     "comments": [
       {
         "path": "src/importer.py",
         "line": 42,
         "side": "RIGHT",
         "body": "With 100 rows and a batch size of 100, the exclusive upper bound skips row 100. Include the full final batch and assert its row count."
       }
     ]
   }
   ```

   ```sh
   gh api --method POST "repos/$repo/pulls/$pr/reviews" --input "$payload"
   ```

4. Record returned IDs and URLs. For a timeout, partial success or invalid position, re-read the server's
   reviews and threads before retrying. Submit only missing items at valid positions. Report how many
   findings were published, already covered or left as drafts, with any failures.
