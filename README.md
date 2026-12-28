# LazyCoding

Agent skills for understanding code, designing and planning changes, implementing them and reviewing the result.

Start with the task the user requested. Each skill is usable on its own.

| Task | Skill | Evidence to carry forward |
| --- | --- | --- |
| Explain or critique a running system | [code-understanding](skills/code-understanding/SKILL.md) | Source version, existing behavior, callers and coverage gaps |
| Design a new system, refactor or extension | [technical-design-writing](skills/technical-design-writing/SKILL.md) | Responsibilities, behavior to preserve or change, migration and acceptance criteria |
| Plan delivery | [plan-and-orchestrate](skills/plan-and-orchestrate/SKILL.md) | Independently verifiable milestones, dependencies and cleanup |
| Implement an agreed change | [coding](skills/coding/SKILL.md) | Actual diff, affected callers, regression and feature checks |
| Review the diff or PR | [code-review](skills/code-review/SKILL.md) | Verified findings, missed requirements and checks to repeat |

The three architecture workflows share [six review dimensions](skills/code-review/references/architecture-rubric.md).
The existing system, a proposal and a patch each have their own evidence and scope.

## Skills

To use a Codex skill, copy its complete directory into `.agents/skills/` in your project or
`~/.agents/skills/` for your account. Include its references, templates and interface metadata.
[Codex skill discovery](https://developers.openai.com/codex/skills/)

Each skill bundles the guides it needs for standalone installation. Update the architecture guides
in `skills/code-review/references/` and the [Chinese writing guide](skills/technical-design-writing/references/chinese-writing.md)
in `technical-design-writing`. Copy updated guides to the matching paths in the other skills.
Run `python3 -B -m unittest discover -s tests` to check the packaged copies and review helper.

### [Code understanding](skills/code-understanding/SKILL.md)

Use `$code-understanding` to trace an existing subsystem from its entry point through callers,
state transitions and failure paths. Ask for a critique to include design tradeoffs and existing
debt. For architecture diagrams, generate an image from verified relationships and check the
labels and arrows against the evidence.

### [Plan and orchestrate](skills/plan-and-orchestrate/SKILL.md)

Use `$plan-and-orchestrate` to estimate the critical path, choose stage checks and coordinate delivery.
Request a plan only, resume existing work or adjust the schedule as actual costs become clear.

### [Technical design writing](skills/technical-design-writing/SKILL.md)

Use `$technical-design-writing` to draft or review a design doc, RFC, or architecture decision record.
Full designs go through independent reviews of the architecture and then the implementation details.
The skill includes templates for AI infrastructure and agent systems.

For Chinese notices, meeting minutes, reports and how-to guides, the same skill follows the
[Chinese writing guide](skills/technical-design-writing/references/chinese-writing.md) directly.
All five skills apply it when writing or revising Chinese documents.

### Coding (`skills/coding/`)

Use `$coding` to implement a change and verify the affected behavior. Read relevant sections as needed.

| Skill | Description |
|-------|-------------|
| [SKILL.md](skills/coding/SKILL.md) | Scope, workflow and guide selection |
| [a-task-kickoff.md](skills/coding/a-task-kickoff.md) | Baselines, first checks and experiment costs |
| [b-coding-standards.md](skills/coding/b-coding-standards.md) | Implementation choices, reuse and performance priorities |
| [c-pre-commit.md](skills/coding/c-pre-commit.md) | Test levels, evidence reuse and final checks |
| [d-large-task.md](skills/coding/d-large-task.md) | Staged migrations, review fixes and short handoffs |

### [Code review](skills/code-review/SKILL.md)

Use `$code-review` in Codex to inspect changes, trace affected callers, check test coverage and
verify findings against the base revision. Local reviews use Git. Remote reviews use a connected
repository integration or an authenticated host CLI such as `gh`. Feedback stays local by default.
The [review pipeline](skills/code-review/pipeline.md) caches baseline architecture notes, public
declarations and historical review rules. It records a separate [design assessment](skills/code-review/references/architecture-review.md)
for each changed repository. Check `complete` for all applicable review steps. Replacing unit evidence
reopens the assessment, and project drafts require the completed joint review. DeepWiki lookups are
optional for public repositories.
Add [`.lazycoding/project.json`](skills/code-review/pipeline.md#select-the-cache) to a workspace for
joint reviews across repositories. Standalone reviews use repository scope. Forks share upstream
knowledge while each PR keeps its own target, revisions and draft comments.

| Workflow | Example Codex prompt |
| --- | --- |
| [Local changes and structured output](skills/code-review/local-review.md) | `$code-review Review my branch against main, including local edits, and save review.json.` |
| [Pull requests](skills/code-review/pr-review.md) | `$code-review Review PR #42 in owner/repo and preview the inline comments.` |
| [Follow-up](skills/code-review/fix_bug.md) | `$code-review Verify each issue in review.json, fix confirmed bugs, and report the tests and rejected claims.` |

## Optional project guidance

Teams that use `AGENTS.md` can adapt these rules to their repository.

```markdown
- Before proposing a fix or design, check relevant upstream work against the version we use.
- Ground failure cases in a reachable path, an interface guarantee or a prior incident.
- When a check fails, locate the first mismatch before changing code or expectations.
- During verification, record setup fixes and keep the version under test intact.
  Report results from a patched copy separately.
```

## Philosophy

- **Write better code**: guide the AI to produce professional, clean, and minimal implementations
- **Review strictly**: trace concrete failures across files and check each claim against the code
- **Fix systematically**: triage every review comment, apply reliable fixes, reject false positives with reasoning

## License

LazyCoding uses the [MIT + No Capture License (MITNC-1.1)](LICENSE).
When copying an individual skill, include the full license in the destination directory.
