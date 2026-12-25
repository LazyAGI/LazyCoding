# 来源与设计选择

## 方案写作

- [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/)：借鉴在实现之前讨论高层策略、上下文、实质性备选和取舍的做法，强调为决策服务而非模板化写作。这是公开工程实践文章，不宣称是 Google 官方强制模板。
- [arc42 架构模板](https://arc42.org/overview/) 与 [开源仓库](https://github.com/arc42/arc42-template)：参考目标、约束、方案策略、模块结构、部署、架构决策、质量和风险。
- [arc42 Runtime View](https://docs.arc42.org/section-6/)：用少数有代表性的运行场景解释结构如何协作，包含关键错误场景。
- [C4 Model — Diagrams](https://c4model.com/diagrams)：借鉴从系统上下文到必要组件的逐层推进，按任务选用静态结构、动态交互或部署图，不要求四级齐全。
- [Michael Nygard — Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)：用短小记录解释一个重要决策的背景、选择和后果。
- [OpenAI — Build skills](https://developers.openai.com/codex/skills)：Skill 采用 SKILL.md + 按需读取的资源目录，按公开的 Codex 本地发现路径安装。

已有系统的改造借鉴以下做法。实际设计按需求选用。

- 逐项描述功能如何变化，移除功能时说明原因和替代方法。[OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/schemas/spec-driven/schema.yaml)
- 比较移除抽象后调用方要承担的工作，评估重构前后的维护成本。[codebase-design](https://github.com/mattpocock/skills/blob/main/skills/engineering/codebase-design/SKILL.md)
  [improve-codebase-architecture](https://github.com/mattpocock/skills/blob/main/skills/engineering/improve-codebase-architecture/SKILL.md)
- 按可独立验证的业务场景安排交付，按需求反查任务。涉及大量调用点时按影响范围迁移。[to-tickets](https://github.com/mattpocock/skills/blob/main/skills/engineering/to-tickets/SKILL.md)
  [Spec Kit](https://github.com/github/spec-kit/blob/main/templates/tasks-template.md)
  [writing-plans](https://github.com/obra/superpowers/blob/main/skills/writing-plans/SKILL.md)
- 根据新功能调整必要结构，跨版本改动时检查兼容、升级、中断和恢复。[准备性重构](https://martinfowler.com/articles/preparatory-refactoring-example.html)
  [并行变更](https://martinfowler.com/bliki/ParallelChange.html)
  [Go 提案](https://github.com/golang/proposal/blob/master/design/TEMPLATE.md)
  [Kubernetes KEP](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md)

本 Skill 约定调研、设计、成文依次进行，先给出总体架构，再用图和接口说明展开关键路径。AI Infra 和 Agent 专项内容、事实与提议的区分、技术设计与实施计划的分工均按本地约定执行。

## 架构审阅与同行评审

以下资料用于设计审阅方法。实际盲审仅使用送审材料，无需打开这些外部链接。

- 参考初步设计评审（PDR）与关键设计评审（CDR）对设计成熟度的区分。概要稿评估路线与约束，细稿评估实施、集成和验证准备程度。两阶段分别隔离上下文是本技能采用的审阅方式。[NASA NPR 7123.1C · 附录 G.6、G.7](https://nodis3.gsfc.nasa.gov/displayCA.cfm?Internal_ID=N_PR_7123_001C_&page_name=AppendixG)
- 依据目标构造有刺激条件和响应的质量场景，再追踪架构风险、敏感参数和不同质量目标之间的取舍。[CMU SEI · ATAM](https://www.sei.cmu.edu/library/architecture-tradeoff-analysis-method-collection/)
- 审查架构描述中的概念、关系与架构视点，并将这项检查落实到正文和图表之间的对应关系。此处参考标准的公开范围说明。[ISO/IEC/IEEE 42010:2022](https://www.iso.org/standard/74393.html)
- 借鉴需求明确性、一致性、可行性、双向追溯和可验证性检查，将目标、机制和验收证据逐项对应。[NASA Systems Engineering Handbook · 附录 C、D](https://www.nasa.gov/reference/system-engineering-handbook-appendix/)
- 借鉴按不同角色审读、就绪和完成条件、审查结果记录与整改跟踪。[NASA NPR 7150.2D · 第 5.3 节](https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7150_002D_&page_name=Chapter5)
- 针对实际工作负载记录审阅依据、范围与架构取舍。涉及上线时核查依赖、容量、监测、变更和应急处置。[AWS Well-Architected Review](https://docs.aws.amazon.com/wellarchitected/latest/userguide/running-a-wafr.html)
  [Google SRE · Production Readiness Review](https://sre.google/sre-book/evolving-sre-engagement-model/)
- 借用工程评审中说明原因、提供具体指导、区分必要修改和可选建议的反馈原则。[Google Engineering Practices · Review Comments](https://google.github.io/eng-practices/review/reviewer/comments.html)

本 Skill 约定隔离历史上下文，分别审查技术和语言，标明证据状态并汇总报告。审阅结论限定在实际送审材料和核查范围内。
