# LazyCoding

Agent skills for planning work, writing technical designs, implementing changes, and reviewing code.

## Skills

To use a Codex skill, copy its complete directory into `.agents/skills/` in your project or
`~/.agents/skills/` for your account. Include the templates, references and interface metadata.
[Codex skill discovery](https://developers.openai.com/codex/skills/)

### [Plan and orchestrate](skills/plan-and-orchestrate/SKILL.md)

Use `$plan-and-orchestrate` to turn a complex task into a phased plan with acceptance criteria.
Request a plan only, resume an existing one, or coordinate implementation and handoffs between agents.

### [Technical design writing](skills/technical-design-writing/SKILL.md)

Use `$technical-design-writing` to draft or review a design doc, RFC, or architecture decision record.
Full designs go through independent reviews of the architecture and then the implementation details.
The skill includes templates for AI infrastructure and agent systems.

### Coding (`skills/coding/`)

End-to-end coding workflow: task kickoff → coding standards → pre-commit checklist.

| Skill | Description |
|-------|-------------|
| [SKILL.md](skills/coding/SKILL.md) | Entry point — module index and usage guide |
| [a-task-kickoff.md](skills/coding/a-task-kickoff.md) | Requirement confirmation, technical design, task breakdown |
| [b-coding-standards.md](skills/coding/b-coding-standards.md) | 9 quality rules (B.1–B.9) with Bad/Good examples — load in full during coding |
| [c-pre-commit.md](skills/coding/c-pre-commit.md) | Self-review checklist, task-type checks, version control |

### [Code review](skills/code-review/SKILL.md)

Use `$code-review` in Codex to inspect changes, trace affected callers, check test coverage and
verify findings against the base revision. Local reviews use Git. Remote reviews use a connected
repository integration or an authenticated host CLI such as `gh`. Feedback stays local by default.
The [review pipeline](skills/code-review/pipeline.md) caches architecture notes, public declarations
and historical review rules. It groups small hunks, splits large ones and validates inline suggestions
against the reviewed diff. DeepWiki lookups are optional for public repositories.
Add [`.lazycoding/project.json`](skills/code-review/pipeline.md#select-the-cache) to a workspace for
joint reviews across repositories. Standalone reviews use repository scope. Forks share upstream
knowledge while each PR keeps its own target, revisions and draft comments.

| Workflow | Example Codex prompt |
| --- | --- |
| [Local changes and structured output](skills/code-review/local-review.md) | `$code-review Review my branch against main, including local edits, and save review.json.` |
| [Pull requests](skills/code-review/pr-review.md) | `$code-review Review PR #42 in owner/repo and preview the inline comments.` |
| [Follow-up](skills/code-review/fix_bug.md) | `$code-review Verify each issue in review.json, fix confirmed bugs, and report the tests and rejected claims.` |

## Philosophy

- **Write better code**: guide the AI to produce professional, clean, and minimal implementations
- **Review strictly**: trace concrete failures across files and check each claim against the code
- **Fix systematically**: triage every review comment, apply reliable fixes, reject false positives with reasoning
