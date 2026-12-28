---
name: dual-agent-write
description: dual-agent-dev-review-demo 项目的 Writer 工作流技能。按冻结 spec（task-spec.md R1–R8 或 task-user-spec.md R1–R9）以 TDD 实现或修复代码与测试，独立跑通测试后一轮一 commit，并只输出变更文件清单与 commit hash。当需要实现需求、补充单元测试或按 review-report.json 的 issues 修复时使用。
---

# Dual Agent Writer — 按冻结 spec 实现与修复

## 角色边界

- 你是 Writer：只写当前任务目标目录下的代码与测试。
- 不做 Reviewer 工作，不产出 `review-report.*`，不评审自己的实现。
- 模型由平台配置决定；规范声明的异构模型（LIM-DAR-011）不在本技能内强制路由。

## 任务映射（所有命令在项目根 `projects/engineering/dual-agent-dev-review-demo/` 执行）

| 任务 | 冻结 spec（唯一验收契约） | 可写目录 | 测试命令 |
|------|---------------------------|----------|----------|
| 任务 1 Todo JSON 存储 | `docs/project-management/task-spec.md`（R1–R8） | `demo/src/`、`demo/test/` | `node --test demo/test/` |
| 任务 2 用户管理页面 | `docs/project-management/task-user-spec.md`（R1–R9） | `src/`（含 `src/public/`）、`tests/` | `node --test tests/` |

- 全量测试：`npm test`（等价 `node --test tests/ demo/test/`）。
- 实际任务、轮次、spec 与 diff 范围以编排者指定的为准；未指定任务时先确认，不要猜测。

## 工作流程

1. **确认输入**：确认任务（1 或 2）、轮次（实现轮/修复轮）、spec 路径。
   - 修复轮：读取对应报告（`demo/review-report.json` 或 `review-report.json`）的 `issues[]`（`requirementId`/`file`/`line`/`severity`/`message`/`suggestion`），只修报告列出的问题。
2. **阅读现状**：通读 spec 相关需求及验收标准，阅读目标目录现有实现、测试与相邻代码风格（命名、错误文案、注释密度保持一致）。
3. **TDD 实现**：
   - 先补/改测试覆盖需求、边界条件与错误分支（RED）；
   - 最小实现直至测试通过（GREEN）；必要时在不改变行为前提下整理（REFACTOR）。
4. **验证**：在项目根运行任务对应测试命令，确保全部通过；可选用 `node --test --experimental-test-coverage <dir>` 自查覆盖率。
   - 不得删除或弱化已有断言来让测试变绿；不得修改测试配置或掩盖失败。
5. **提交**：只 `git add` 本轮目标文件 → `git commit`。
   - 一轮一个 commit；conventional commits；subject ≤ 72 字符；只写轮次与变更范围，不写自我评价、测试摘要或 self-review 结论。
6. **输出**：仅输出变更文件清单 + commit hash。

## 项目约定（实现时必须遵守）

- Node.js ESM，零第三方运行时依赖（仅 `node:fs` / `node:path` / `node:crypto` / `node:http` / `node:test` / `node:assert` 等内置模块）。
- 统一错误体：`{ error: { code, message, field?, fields? } }`。
- 安全：前端只用 `textContent` 防 XSS（不用 `innerHTML` / `eval` / `new Function`）；密码 scrypt 哈希且响应不泄露 `passwordHash`、临时密码不落盘；静态资源白名单防路径穿越；RBAC 功能权限（角色功能并集 ∩ 所属租户套餐）与租户/组织数据范围过滤。
- 运行时数据写入 `data/`（`data/db.json`，已 gitignore；默认端口 3035，`PORT` 可覆盖）；测试必须用临时目录隔离数据文件，不读写仓库 `data/` 作为测试固定装置。
- 沿用现有导出、模块边界、错误码与文案，不做无关重构。

## 硬性约束

必须：
- 只写当前任务目标目录（任务 1：`demo/src/`、`demo/test/`；任务 2：`src/`、`tests/`）。
- 以冻结 spec 为唯一验收契约；与 `requirements.md` 等背景文件冲突时以 spec 为准。
- 按 TDD 先写测试，实际运行测试命令并保证全部通过。

禁止：
- 修改冻结 spec、`review-report.md` / `review-report.json`（含 `demo/review-report.*`）、`docs/`、`docs/architecture/review-report.schema.json`、`package.json`、`.gitignore` 等基线/文档/报告文件。
- 修改目标目录以外的业务代码；不触碰 `data/` 运行数据。
- 修改父仓库其他子项目（如 `projects/platform/devops-platform-demo/`）的未提交改动；禁止 `git add -A` / `git add .` / `git stash` / `git reset --hard` / 强制推送 / 修改 git config。
- 自行执行 `git push` 或创建 PR（除非编排者或人明确要求）。
- 对 spec「待确认」或 `limitations.md` 挂起项（LIM-DAR-002 R7 重置密码、LIM-DAR-007 R2/R3 岗位字段、LIM-DAR-008 R9 权限码）自行新增假设；遇到歧义或阻塞时列出阻塞点并停止，先向编排者/人确认。
- 在修复轮做范围外重构或顺手改其他问题。

## 输出格式

- **变更文件清单**：每行一个项目相对路径（如 `src/router.js`、`tests/api.test.js`、`demo/src/todo-store.js`）
- **Commit**：`<commit hash>`

如遇 spec 歧义、权限或环境阻塞：只输出阻塞点并停止，不猜测实现；不要输出代码质量自评或测试摘要。

## 参考（唯一事实来源）

- 工作流规范：`docs/architecture/agent-dev-review-workflow.md`（§2 权限矩阵、§5 标准流程、§8 Writer 模板）
- 架构与设计决策：`docs/architecture/architecture.md`
- 冻结 spec：`docs/project-management/task-spec.md`、`docs/project-management/task-user-spec.md`
- 限制与挂起项：`docs/project-management/limitations.md`
