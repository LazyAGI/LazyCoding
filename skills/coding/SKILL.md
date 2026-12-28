---
name: coding
description: >-
  Implement or verify features, fixes, refactors and performance changes. 适用于按需求或计划开发、迁移时新增功能、定位性能瓶颈、增量验证、交付前自查和独立验收。
---

# Implement and verify a change

Use the latest instructions, applicable design and actual checkout. Keep the agreed scope,
read-only callers, safety limits, deadlines and mandatory checks. For a small, clear task, go
straight to the relevant code and the check that can expose the failure.

Use these guides as needed. Read only relevant sections and revisit changed material.

- [Start the task](a-task-kickoff.md) to check upstream fixes, establish a baseline or budget costly work.
- [Coding standards](b-coding-standards.md) cover interfaces, concurrency, reuse and performance.
  Follow existing patterns and keep the implementation as simple as the required behavior allows.
- [Choose checks](c-pre-commit.md#choose-checks) before running tests. Start with a small reproducer
  and exercise the real entry point early. When one run is unexpectedly slow,
  [measure the whole path](b-coding-standards.md#b7-performance) before scaling up.
  Explain which behaviors get full or focused testing during development and before delivery.
  Expand checks with risk and honor required fresh runs. If a check fails,
  [diagnose it](c-pre-commit.md#diagnose-a-failed-check) before editing the implementation or test.
- [Staged work](d-large-task.md) covers migration, parallel work and handoffs. Reuse the active
  plan and continue through implementation, diagnosis, repair and verification within scope.
- For [review fixes](d-large-task.md#handle-review-fixes), track each confirmed issue through
  verification, even for a single local patch. Before cleanup or repairs, protect any
  [uncommitted work](a-task-kickoff.md#find-the-shortest-useful-path) at risk.

Before handoff, [check the final change](c-pre-commit.md#check-the-final-change) even for local work.
Report what actually ran, what was reused and any gaps against the plan. Keep large logs in files.
For a requested review, give `$code-review` the actual comparison and affected callers. For independent
rounds, keep prior findings and decisions with the coordinator until new candidates are archived.

For Chinese documents, follow [中文文档写作规范](references/chinese-writing.md) and reread the
complete document before delivery.
