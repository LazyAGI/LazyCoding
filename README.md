# LazyCoding

Agent skills for planning work, writing technical designs, implementing changes, and reviewing code.

## Skills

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

### Code Review (`skills/code-review/`)

AI-powered code review and bug fixing using the `lazyllm review` CLI.

| Skill | Description |
|-------|-------------|
| [SKILL.md](skills/code-review/SKILL.md) | Entry point — installation, model config, and all scenarios |
| [local-review.md](skills/code-review/local-review.md) | Review your own local changes before pushing (`lazyllm review-local`) |
| [pr-review.md](skills/code-review/pr-review.md) | Run multi-round AI review on a remote PR and post comments back to GitHub/GitLab/Gitee |
| [fix_bug.md](skills/code-review/fix_bug.md) | Fix bugs from review results — supports both local `review.json` and online PR comments |

## Philosophy

- **Write better code**: guide the AI to produce professional, clean, and minimal implementations
- **Review strictly**: catch real issues with multi-round LLM review, not just style linting
- **Fix systematically**: triage every review comment, apply reliable fixes, reject false positives with reasoning
