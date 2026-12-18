# Dual Agent Dev Review Demo

## 项目说明

用 **Writer** 与 **Reviewer** 两个上下文隔离的 Agent 完成「写 → 提交 → 审 → 修 → 复审」闭环：Writer 按冻结 spec 实现代码与测试，Reviewer 独立复跑测试并产出 md（人读）+ json（机器读）双报告，编排者只按 JSON 做机械决策。个人演示项目（#1070）。

**要证明的事**：AI 的产出必须被独立验证才能进主干——权限隔离可用 `git` 复查，审查结论可用规则判定，而不是听 Agent 自述。

## Phase 规划

| 阶段 | 内容 | 状态 |
|------|------|------|
| 1 需求 | 需求、可行性、初始风险 | 已完成（2026-12-16 评审通过；LIM-DAR-002/007/008 顺延第 2 阶段） |
| 2 设计 | 架构、测试计划、实施计划 | 已完成（2026-12-16 评审通过；D6–D8 挂起后续处理） |
| 3 开发 | 被测应用、工作流规范、决策器、预跑 | 已完成（2026-12-16 演示版：任务 1 + 任务 2 应用与单测、工作流规范 v3、预跑双报告与 Qoder 资产已入库；决策器/校验脚本未交付） |
| 4 测试 | 单元测试、schema 校验、CI、报红验证 | 已完成（2026-12-16：`npm test` 37 passed、`npm run typecheck` 通过，CI 已接入 dual-agent 测试与类型检查；schema/报红自动化未交付） |
| 5 收尾 | 复用文档、root 注册、Wiki | 已完成（2026-12-16 演示交付收尾：演示脚本、双报告、模块地图与 AI 友好约定已入库；2026-12-18 补齐 root 登记：项目列表、端口 3035、REQ-DAR-001 索引与台账；Wiki 不在演示范围） |

## 模块地图（面向 Agent）

| 路径 | 职责 |
|------|------|
| `src/server.js` | HTTP 入口（端口 3035）+ 静态资源白名单（`src/public/*`） |
| `src/router.js` | API 装配与分发：登录 / 会话 / 选项 / 用户路由 + 统一错误转换 |
| `src/routes/auth.js` | 登录、登出、`/api/auth/me` |
| `src/routes/options.js` | 角色 / 组织 / 岗位下拉选项 |
| `src/routes/users.js` | `/api/users` 查询、新建、编辑、状态切换、重置密码 |
| `src/http.js` | `HttpError`、JSON 请求体读取、统一 JSON 响应与错误格式 |
| `src/auth.js` | scrypt 密码哈希、Cookie 解析/构造、内存会话存储 |
| `src/rbac.js` | 功能权限：角色权限并集 ∩ 租户套餐功能范围 |
| `src/data-scope.js` | 数据范围（`dept` / `dept_and_children` / `all`）与租户隔离 |
| `src/users.js` | 用户领域门面（保持原有导出，re-export `user-*`） |
| `src/user-common.js` / `user-validation.js` / `user-query.js` / `user-mutations.js` | 用户公共常量与 `UserError` / 输入校验 / 查询分页 / 新建编辑与状态密码变更 |
| `src/store.js` | `data/db.json` 持久化（临时文件 + rename 原子写盘）与种子初始化 |
| `src/seed.js` / `src/seed-users.js` | 租户/组织/角色种子与演示账号 |
| `src/public/index.html` | 单页前端（原生 HTML/CSS/JS，无构建、无 CDN） |
| `src/public/ui-logic.js` | 前端纯逻辑门面（保持原有导出，re-export `ui-*`） |
| `src/public/ui-actions.js` / `ui-filters.js` / `ui-org.js` | 权限动作与表单校验 / 筛选分页控制器 / 组织级联纯函数 |
| `demo/src/todo-store.js` | 任务 1：Todo JSON 文件存储（`createStore`） |

- 数据流：`server.js → router.js → routes/* → users.js（user-*） / rbac.js / data-scope.js → store.js → data/db.json`；浏览器 `index.html → /ui-logic.js → ui-*.js`。
- 边界：角色 / 组织 / 套餐为种子只读模拟；会话为内存态，重启失效；运行时零第三方依赖。
- 约束：活跃源码单文件 ≤200 行，导出函数带 JSDoc 与 `// @ts-check`；`tests/`、`demo/test/` 为测试目录，不纳入类型检查与 200 行限制。

## 本地验证

> 应用使用 Node.js 内置模块，零运行时依赖；`typescript` / `@types/node` 仅作为 devDependencies 供 `npm run typecheck` 使用。

```bash
npm test                  # 全部单元测试（任务 1 + 任务 2，node --test）
npm run typecheck         # JSDoc + @ts-check 类型检查（tsc -p tsconfig.json）
npm start                 # 启动用户管理应用（默认端口 3035）
node --test demo/test/    # 任务 1（Todo 模块）单测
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
