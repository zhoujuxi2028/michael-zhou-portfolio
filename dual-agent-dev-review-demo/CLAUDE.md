# Dual Agent Dev Review Demo — CLAUDE.md

Writer / Reviewer 双 Agent 开发-审查闭环演示（Node.js，零运行时依赖；仅本地执行 Agent，CI 不调 AI）。

## 约定

- **spec 冻结**：`spec.md` 编号需求由人编写，Writer 与 Reviewer 均不得修改；需求变更由人决策后重开一轮
- **权限**：Writer 只写任务 spec 声明的目标目录（任务 1：`demo/src/`、`demo/test/`；任务 2：`src/`、`tests/`）；Reviewer 对二者只读，仅可写 `review-report.md` / `review-report.json`；每轮编排者用 `git status --porcelain` + `git diff --stat` 校验越权，越权即中止该轮并回滚
- **隔离**：Writer 的变更说明、测试摘要、self-review 不得进入 Reviewer 上下文；传给 Reviewer 的 diff 剔除 commit message
- **一轮一 commit**，commit message 只写轮次与变更范围（subject ≤ 72，conventional commits）
- **报告**：md 与 json 结论必须一致；`conclusion` ∈ `PASS` / `PASS_WITH_NOTES` / `FAIL`，`issues[].severity` ∈ `blocker` / `major` / `minor`，`requirements[].status` ∈ `PASS` / `FAIL` / `UNCOVERED`
- **规则不可放宽**：修复循环 ≤ 3 轮，超限升级人工；不得为让 CI 变绿而弱化 schema 或结论一致性校验，禁止 `continue-on-error` / `|| true`
- **运行记录**：每轮结果写入 `docs/runs/`，可追溯
- **spec 路径**：任务 spec 位于 `docs/project-management/task-spec.md` / `task-user-spec.md`；分歧一律以冻结 spec 为准（工作流规范 v3 的 Writer 模板已按此实例化）
- 5 阶段流程，每阶段结束暂停评审（见根目录 `CLAUDE.md`「Development Process」）

## AI 友好约定

- 活跃源码（`src/`、`demo/src/`）单文件 ≤200 行，超限按职责拆分；`src/users.js`、`src/public/ui-logic.js` 保持门面导出不变
- 每个导出函数 / 类带 JSDoc，源码首行 `// @ts-check`；改动后 `npm run typecheck` 与 `npm test` 必须同时通过
- `tests/`、`demo/test/` 为测试目录，不纳入类型检查与 200 行限制（冻结 spec 的验收用例优先）
- 模块职责与数据流见 `README.md`「模块地图」；运行时零第三方依赖，`devDependencies` 仅 `typescript` / `@types/node` 供类型检查

## 快速命令

> 以下命令在第 3 阶段落地后生效（见 `docs/project-management/implementation-plan.md`）。

```bash
npm test                  # 全部单元测试（任务 1 + 任务 2 + 决策器，node --test）
npm run typecheck         # JSDoc + @ts-check 类型检查（tsc -p tsconfig.json）
npm start                 # 启动用户管理应用（默认端口 3035）
node --test demo/test/    # 任务 1（Todo 模块）单测
node scripts/decide.mjs   # 决策器（PASS / PASS_WITH_NOTES / FAIL）
```

## 文档

| 文档 | 用途 |
|------|------|
| `docs/project-management/task-spec.md` | 冻结任务 spec 1：Todo JSON 存储（R1–R8，实现契约） |
| `docs/project-management/task-user-spec.md` | 冻结任务 spec 2：用户管理页面（R1–R9，实现契约） |
| `docs/project-management/requirements.md` | 背景文件：REQ-DAR-001，DAR-01~DAR-14（不作为实现需求） |
| `docs/project-management/risks.md` | 风险登记册与范围外声明 |
| `docs/project-management/limitations.md` | 实现限制与待人工决策项（LIM-DAR-001~012） |
| `docs/architecture/agent-dev-review-workflow.md` | 工作流规范 v3（角色矩阵、流程、prompt 模板、决策规则） |
| `docs/architecture/architecture.md` | 架构设计（目录结构、数据模型、接口、权限模型、设计决策 D1–D8） |
| `docs/architecture/review-report.schema.json` | `review-report.json` JSON Schema |
| `docs/demo/meeting-demo-script.md` | 例会演示脚本（时间轴、备用方案、预跑结果备查） |
| `docs/qa/test-plan.md` | 测试策略、用例矩阵与验收清单 |
| `docs/project-management/implementation-plan.md` | 实施计划（第 3–5 阶段任务拆分） |
