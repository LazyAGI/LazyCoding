---
name: coding
description: >-
  Implement an agreed technical design or plan, apply LazyCoding coding standards and check the
  implementation before handoff. 适用于按方案或任务书开发、修复、重构、在迁移中增加功能，以及提交前自查。
---

# High-Quality Code Development Skill

Use the latest explicit user instructions and the parts of the design or plan that still apply.
Carry over requirement IDs, allowed edits, read-only consumers and acceptance checks. Classify
each behavior in mixed work so preserved behavior and intended changes can be checked separately.
When the user requests a review of the result, give `$code-review` the actual comparison, affected
callers and verification results. For independent assessments keep prior verdicts with the
coordinator until the reviewer has archived the new candidates. For fixes, take each confirmed ID
back to its implementation step. Check its current trigger, record the patch and verify every
affected caller before marking it resolved. Keep disproofs and failed checks available for handoff.

For Chinese documents, including user guides, release notes and handoffs, first read
[中文文档写作规范](references/chinese-writing.md). Reread the complete document before delivery.
Check instructions from the reader’s starting point and preserve exact identifiers and constraints.

> This skill applies to all coding tasks: new features, bug fixes, refactoring, performance
> optimization, and technical debt. It is organized into four modules, each in a separate file.
> Modules A and C are phase-specific (read when entering that phase).
> **Module B should be loaded in full** at the start of coding — it contains all quality rules
> that apply continuously.

---

## Module Index

| Module | File | When to Read |
|--------|------|-------------|
| A. Task Kickoff | [a-task-kickoff.md](./a-task-kickoff.md) | **Before starting any task** — requirement confirmation, design, task breakdown |
| B. Coding Standards | [b-coding-standards.md](./b-coding-standards.md) | **During coding** — core quality rules with Bad/Good examples |
| C. Pre-Commit Checklist | [c-pre-commit.md](./c-pre-commit.md) | **Before committing** — self-review, testing, doc sync, version control |
| D. Large Task | [d-large-task.md](./d-large-task.md) | Multi-session, PR-scoped or cross-module changes and staged migrations |

---

## How to Use

1. **Starting a task** → read `a-task-kickoff.md`. Confirm requirements and design before writing code.
2. **Writing code** → read `b-coding-standards.md` **in full**. All sections apply
   continuously throughout coding — load once, refer back as needed.
3. **Ready to hand off** → read `c-pre-commit.md` and verify the final patch even for local-only work.
4. **Multi-session or staged work** → read `d-large-task.md`. Reuse the current plan and handoff,
   track revisions and recheck affected results when requirements change.
