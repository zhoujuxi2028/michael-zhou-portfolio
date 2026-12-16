# Dual Agent Dev Review Demo

## 项目说明

用 **Writer** 与 **Reviewer** 两个上下文隔离的 Agent 完成「写 → 提交 → 审 → 修 → 复审」闭环：Writer 按冻结 spec 实现代码与测试，Reviewer 独立复跑测试并产出 md（人读）+ json（机器读）双报告，编排者只按 JSON 做机械决策。个人演示项目（#1070）。

**要证明的事**：AI 的产出必须被独立验证才能进主干——权限隔离可用 `git` 复查，审查结论可用规则判定，而不是听 Agent 自述。

## Phase 规划

| 阶段 | 内容 | 状态 |
|------|------|------|
| 1 需求 | 需求、可行性、初始风险 | 已完成（2026-12-16 评审通过；LIM-DAR-002/007/008 顺延第 2 阶段） |
| 2 设计 | 架构、测试计划、实施计划 | 已完成（2026-12-16 评审通过；D6–D8 挂起后续处理） |
| 3 开发 | 被测应用、工作流规范、决策器、预跑 | 未开始 |
| 4 测试 | 单元测试、schema 校验、CI、报红验证 | 未开始 |
| 5 收尾 | 复用文档、root 注册、Wiki | 未开始 |

## 本地验证

> 命令在第 3 阶段落地后生效（见 [实施计划](docs/project-management/implementation-plan.md)）；应用使用 Node.js 内置模块，零运行时依赖。

```bash
npm test                  # 全部单元测试（任务 1 + 任务 2 + 决策器，node --test）
npm start                 # 启动用户管理应用（默认端口 3035）
node --test demo/test/    # 任务 1（Todo 模块）单测
node scripts/decide.mjs   # 决策器（PASS / PASS_WITH_NOTES / FAIL）
```

## 边界声明

- CI **不调用任何模型**，只跑确定性校验：业务测试、`review-report.json` schema、双报告结论一致性、决策器单测（DAR-13）。
- 权限隔离靠子代理工具授权 + 每轮 `git status --porcelain` / `git diff --stat` 事后校验，属"可发现"而非进程级强制；仓库外访问不在范围内（见 [RSK-DAR-001](docs/project-management/risks.md)）。
- 双模型异构按"规范声明 + 平台实际能力"如实表述，不宣称强制路由（[RSK-DAR-002](docs/project-management/risks.md)）。
- 预跑产物（commit 链 + 成对报告）入库，演示默认讲预跑结果；现场实跑为可选加分项。

## 文档

| 文档 | 路径 |
|------|------|
| 需求（冻结 spec 1：Todo 存储） | [docs/project-management/task-spec.md](docs/project-management/task-spec.md) |
| 需求（冻结 spec 2：用户管理页面） | [docs/project-management/task-user-spec.md](docs/project-management/task-user-spec.md) |
| 背景（REQ-DAR-001） | [docs/project-management/requirements.md](docs/project-management/requirements.md) |
| 风险 | [docs/project-management/risks.md](docs/project-management/risks.md) |
| 实现限制 | [docs/project-management/limitations.md](docs/project-management/limitations.md) |
| 工作流规范 | [docs/architecture/agent-dev-review-workflow.md](docs/architecture/agent-dev-review-workflow.md) |
| 架构设计 | [docs/architecture/architecture.md](docs/architecture/architecture.md) |
| 报告 Schema | [docs/architecture/review-report.schema.json](docs/architecture/review-report.schema.json) |
| 演示脚本 | [docs/demo/meeting-demo-script.md](docs/demo/meeting-demo-script.md) |
| 测试计划 | [docs/qa/test-plan.md](docs/qa/test-plan.md) |
| 实施计划 | [docs/project-management/implementation-plan.md](docs/project-management/implementation-plan.md) |
