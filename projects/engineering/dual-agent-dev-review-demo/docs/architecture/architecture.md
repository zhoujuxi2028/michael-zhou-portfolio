# Dual Agent Dev Review Demo — 架构设计（任务实现）

> 日期：2026-12-16 | 状态：已完成（2026-12-16 设计评审通过；D6–D8 挂起后续处理）
> 适用范围：冻结任务 spec 1 [task-spec.md](../project-management/task-spec.md)、任务 spec 2 [task-user-spec.md](../project-management/task-user-spec.md)
> 原则：**以冻结 spec 为准**——出现分歧时以 spec 验收标准为唯一契约；spec 未规定项由本文档补充，补充不得改变已冻结的验收标准。背景见 [requirements.md](../project-management/requirements.md)（DAR-01 等）、限制见 [limitations.md](../project-management/limitations.md)。

## 1. 任务与交付映射

| 任务 spec | 交付形态 | 代码目录 | 测试目录 | 测试命令 | 启动 |
|-----------|---------|---------|---------|---------|------|
| `task-spec.md`（Todo JSON 存储） | 纯模块库（无 HTTP） | `demo/src/` | `demo/test/` | `node --test demo/test/` | — |
| `task-user-spec.md`（用户管理页面） | 本地 Web 应用（`node:http` + 单页前端） | `src/`（含 `src/public/index.html`） | `tests/` | `node --test tests/`（全套 `npm test`） | `npm start` → `http://localhost:3035` |

技术栈（两任务统一约束）：Node.js ESM（`"type": "module"`），零运行时第三方依赖，测试用 `node:test` + `node:assert`。

## 2. 目录结构

```text
projects/engineering/dual-agent-dev-review-demo/
├── package.json                        # 基线（第 0 步由人/编排者创建）：type=module，scripts.start / test / typecheck，devDependencies 仅类型检查用
├── tsconfig.json                       # 类型检查配置：allowJs + checkJs + noEmit，覆盖 src/ 与 demo/src/
├── .gitignore                          # 基线：data/、node_modules/ 等
├── src/
│   ├── server.js                       # HTTP 启动入口（端口 3035，PORT 可覆盖）+ 静态资源白名单 src/public/*
│   ├── router.js                       # API 装配与分发、统一 JSON 响应与错误格式
│   ├── http.js                         # HttpError、JSON 请求体读取、统一错误响应
│   ├── routes/auth.js                  # 登录 / 登出 / 当前会话（HttpOnly cookie + 内存会话）
│   ├── routes/options.js               # 角色 / 组织 / 岗位下拉选项
│   ├── routes/users.js                 # 用户列表、新建、编辑、状态切换、重置密码接口
│   ├── auth.js                         # scrypt 密码哈希、Cookie 解析与构造、内存会话存储
│   ├── rbac.js                         # 功能权限计算（角色并集 ∩ 租户套餐范围）与接口 403 兜底
│   ├── data-scope.js                   # 数据权限过滤（dept / dept_and_children / all）+ 租户隔离
│   ├── store.js                        # JSON 文件持久化（data/db.json，原子写盘）与种子初始化
│   ├── seed.js                         # 种子数据：租户/套餐/组织树/角色/岗位选项
│   ├── seed-users.js                   # 演示用户种子与演示账号常量
│   ├── users.js                        # 用户领域门面（re-export user-*.js）
│   ├── user-common.js                  # 用户公共常量、UserError、sanitizeUser、输入归一化
│   ├── user-validation.js              # 用户输入校验与正整数参数解析
│   ├── user-query.js                   # 可见用户查找与列表筛选分页
│   ├── user-mutations.js               # 新建、编辑、状态切换、重置密码
│   └── public/
│       ├── index.html                  # 单页前端（原生 HTML/CSS/JS，无构建、无 CDN）
│       ├── ui-logic.js                 # 前端纯逻辑门面（re-export ui-*.js）
│       ├── ui-actions.js               # 权限动作、二次确认、表单校验与文案
│       ├── ui-filters.js               # 筛选状态控制器与查询串编码
│       └── ui-org.js                   # 组织树级联选择纯函数
├── tests/                              # 任务 2 测试（node:test；临时 data 目录 + 随机端口）
├── demo/
│   ├── src/todo-store.js               # 任务 1 实现（createStore）
│   └── test/todo-store.test.js         # 任务 1 测试
├── data/                               # 运行时生成（.gitignore）：db.json；删除即复位
├── docs/runs/                          # 每轮运行记录（阶段 3+）
└── docs/architecture/
    ├── agent-dev-review-workflow.md    # 工作流规范 v3
    ├── architecture.md                 # 本文档
    └── review-report.schema.json       # 报告 JSON Schema
```

**基线文件（第 0 步由人/编排者创建并提交，不占 Writer 轮次）：**

```json
{
  "name": "dual-agent-dev-review-demo",
  "private": true,
  "type": "module",
  "scripts": {
    "start": "node src/server.js",
    "test": "node --test tests/ demo/test/",
    "typecheck": "tsc -p tsconfig.json"
  },
  "devDependencies": {
    "@types/node": "^26.6.12",
    "typescript": "^5.9.3"
  }
}
```

`.gitignore` 基线：`data/`、`node_modules/`、`.DS_Store`。运行时保持零第三方依赖，`devDependencies` 仅 `typescript` / `@types/node` 供 `npm run typecheck`（`tsconfig.json`：`allowJs` + `checkJs` + `noEmit`，仅检查 `src/` 与 `demo/` 的源码，不包含测试）。活跃源码单文件 ≤200 行、导出函数带 JSDoc 与 `// @ts-check`；`tests/`、`demo/test/` 豁免类型检查与行数限制。Writer 不得新增运行时第三方依赖或改动基线脚本；基线更新由人主导的治理轮次完成。

## 3. 任务 1（Todo JSON 存储）设计要点

- 入口：`demo/src/todo-store.js` 导出 `createStore(filePath)`，返回 `{ add, list, complete, remove, stats }`。
- 持久化文件格式：`{ "nextId": 1, "items": [ { "id", "title", "completed" } ] }`；每次变更写回 `filePath`；`createStore` 时自动创建父目录（`mkdir recursive`），文件不存在则初始化空数据，非法 JSON 抛明确 `Error`。
- 校验：`add(title)` 前校验 `title` 为非空非纯空白字符串，校验失败抛 `Error` 且不产生副作用（不分配 id、不写盘）；`complete(id)` / `remove(id)` 对不存在 id 抛 `Error`。
- **重复 `complete(id)`：幂等**（保持 `completed: true`，不抛错），须在代码注释中说明（满足 R4 验收）。
- `list()` 按 id 升序返回副本；`stats()` 返回 `{ total, completed, pending }` 副本且**不触发持久化写入**（R8）。
- `complete` / `remove` 不得暴露内部数组引用；`add` 返回 `{ id, title, completed: false }`。

## 4. 任务 2（用户管理页面）设计

### 4.1 权限模型

- **功能权限** = 用户所拥有角色的 `permissions` 并集 ∩ 所属租户的 `planFeatures`（套餐功能范围）。
- 权限码清单（对应 LIM-DAR-008，设计提案待评审确认）：

| 权限码 | 控制范围 |
|--------|---------|
| `user:list` | 用户管理菜单渲染 + 列表/选项查询接口；无此权限不渲染菜单、接口 403 |
| `user:create` | 「新建」按钮 + 创建接口 |
| `user:edit` | 「编辑」行内按钮 + 更新接口 |
| `user:disable` | 「禁用」按钮 + 禁用接口 |
| `user:enable` | 「启用」按钮 + 启用接口 |
| `user:reset-password` | 「重置密码」按钮 + 接口 |
| `user:archive` | 「封存」按钮 + 接口 |

- 前端按「有效权限交集」渲染菜单与行内按钮；接口层按权限码统一兜底，无权限返回 403（R9）。
- 角色、组织、套餐均为**种子只读数据**模拟（LIM-DAR-003 / LIM-DAR-004），不做其管理 CRUD。

### 4.2 数据权限与多租户（R8）

- 租户隔离：所有查询与按 id 操作以当前会话租户为边界；跨租户用户数据互不可见，按 id 越租户操作返回 404。
- 角色 `dataScope` 设计：
  - `all`：本租户全部用户（种子管理员）；
  - `dept`：仅本部门（`user.orgId == viewer.orgId`）；
  - `dept_and_children`：本部门及下级（`user.orgId ∈ viewer.orgId 子树`）。
- 多角色时数据范围取最宽（`all` > `dept_and_children` > `dept`）；功能权限仍取并集交集规则。
- 列表接口在数据库过滤后再分页，保证总数与数据范围一致。

### 4.3 数据模型（`data/db.json`）

| 实体 | 字段（核心） |
|------|-------------|
| Tenant | `id`, `name`, `planFeatures: string[]`（模拟套餐功能范围，LIM-DAR-004） |
| Org | `id`, `tenantId`, `name`, `parentId: string \| null`（多层级树） |
| Role | `id`, `tenantId`, `name`, `permissions: string[]`, `dataScope: 'all' \| 'dept' \| 'dept_and_children'` |
| Position | 只读种子选项（LIM-DAR-007 提案）：后端开发 / 前端开发 / 测试工程师 / 产品经理 / 运维工程师 |
| User | `id`, `tenantId`, `name`, `phone`, `orgId`（必填，R5）, `roleIds: string[]`（可空）, `position`（可空）, `status: 'active' \| 'disabled' \| 'archived'`, `passwordHash`, `createdAt`, `updatedAt` |

- `status`：`active` 启用 / `disabled` 禁用 / `archived` 封存。
- 手机号：全局唯一（登录凭证为 手机号 + 密码），格式 `^1[3-9]\d{9}$`。
- 密码：`node:crypto` scrypt + 随机盐存储哈希；不存明文。
- 会话：登录成功下发 HttpOnly cookie，服务端内存会话（重启失效，属本地演示范围，见 LIM-DAR-012）。

### 4.4 接口设计（`/api`，JSON）

统一错误格式：`{ "error": { "code": "...", "message": "...", "field": "..." } }`；401 未登录、403 无权限、400 参数校验、404 不存在或不可见。

| 方法与路径 | 权限码 | 说明 |
|-----------|--------|------|
| `POST /api/auth/login` | 公开 | `{ phone, password }`；校验凭证与状态（R6：禁用/封存拒绝并返回明确提示，如「账号已禁用」/「账号已封存」） |
| `POST /api/auth/logout` | 已登录 | 销毁会话 |
| `GET /api/auth/me` | 已登录 | 当前用户信息 + 有效功能权限集合 |
| `GET /api/users` | `user:list` | 分页 + AND 组合筛选：`page`, `pageSize`, `name`（模糊）, `phone`, `roleId`, `position`, `status`；受数据权限 + 租户隔离（R2、R8） |
| `POST /api/users` | `user:create` | 新建（R3 / R5 校验：姓名、手机号、所属组织必填并逐项提示；手机号格式；角色/岗位/状态可空，状态缺省 `active`） |
| `PUT /api/users/:id` | `user:edit` | 编辑（R4：校验同 R3；所属组织不可清空，R5） |
| `POST /api/users/:id/disable` | `user:disable` | 禁用（status → `disabled`） |
| `POST /api/users/:id/enable` | `user:enable` | 启用（status → `active`；可用于重新启用被禁用/封存用户，R6） |
| `POST /api/users/:id/archive` | `user:archive` | 封存（status → `archived`） |
| `POST /api/users/:id/reset-password` | `user:reset-password` | 重置为一次性随机临时密码，响应返回明文临时密码（仅此一次），库中仅存新哈希（LIM-DAR-002 提案；旧密码立即失效） |
| `GET /api/options/roles` | 已登录 | 当前租户角色列表（拉取种子只读数据） |
| `GET /api/options/orgs` | 已登录 | 当前租户组织树（级联选择数据源） |
| `GET /api/options/positions` | 已登录 | 岗位选项 |

### 4.5 前端单页（`src/public/index.html`）

- 原生 HTML/CSS/JS 单页，无构建工具、无外部 CDN（离线可用）；布局遵循 spec 全局约束：左侧菜单导航、顶部面包屑、组织树、筛选区、数据表格与分页。
- 关键交互（对应 R1–R4、R9 验收）：
  - 菜单「用户管理」仅 `user:list` 渲染；行内按钮按各自权限码渲染（无权限不渲染）。
  - 筛选条件变化**不自动查询**；点击「查询」才请求；「重置」清空全部条件（不自动查询）。
  - 新建/编辑复用同一弹窗；编辑回显；所属组织为级联选择（`options/orgs`）且不可清空；三个必填项为空时提交拦截并逐项提示；手机号格式非法拦截提交。
  - 禁用与封存点击后必须弹**二次确认**，确认后才调用接口；「禁用(启用)」按钮按当前状态切换文案（`active`→禁用，`disabled`/`archived`→启用）。
  - 重置密码成功反馈中展示一次性临时密码。
- 权限渲染、筛选触发、表单校验、状态切换等交互判断拆为**纯函数**并挂载到可测模块（`node:test` 可测，满足 LIM-DAR-006）。

### 4.6 种子数据（LIM-DAR-009）

首次启动检测 `data/db.json` 不存在则写入种子（删除 `data/` 可复位）：

- **租户 A**（套餐功能含全部 `user:*`）与 **租户 B**（套餐功能少一项如 `user:archive`，用于验证「并集 ∩ 套餐」交集）。
- 租户 A 多层级组织树（如：总公司 → 研发部 → 后端组 / 前端组；总公司 → 测试部），租户 B 独立组织树。
- 角色：管理员（`all` + 全部权限）、部门管理员（`dept_and_children` + 管人权限）、普通查看者（`dept` + 仅 `user:list`）等。
- 演示用户：管理员、`dept` 查看者、`dept_and_children` 查看者、被禁用用户、被封存用户；另外租户 B 管理员。演示账号与密码在 README 标注为仅演示用（RSK-DAR-007）。

## 5. 配置与运行

- `npm start` 启动用户管理应用（默认端口 **3035**，`PORT` 可覆盖）；`npm test` 运行全部测试（`node --test tests/ demo/test/`）。
- `npm run typecheck` 运行 JSDoc + `@ts-check` 类型检查（首次需 `npm install` 安装 `typescript` / `@types/node` devDependencies）。
- 数据复位：删除 `data/` 后重启自动重建种子。
- 本地环境：Node v26.14.0，运行时零第三方依赖；无需数据库与网络。

## 6. 设计决策与待评审确认

| 编号 | 决策点 | 选择 | 状态 |
|------|--------|------|------|
| D1 | 单页路径（分歧处理） | `src/public/index.html`；Writer 写权限保持 `src/ tests/`（方案 B） | ✅ 已确认（2026-12-16） |
| D2 | 冲突裁决 | 以冻结 spec 为准；spec 未规定项由设计补充，不得改变验收标准 | ✅ 已确认（2026-12-16） |
| D3 | 任务 1 重复 `complete` | 幂等，代码注释说明 | ✅ 已确认（2026-12-16） |
| D4 | 任务 2 持久化 | JSON 文件 `data/db.json`（首次启动种子，可删除复位） | ✅ 已确认（2026-12-16） |
| D5 | 会话 | HttpOnly cookie + 服务端内存会话（重启失效） | ✅ 已确认（2026-12-16） |
| D6 | 功能权限码清单（LIM-DAR-008） | `user:list` / `user:create` / `user:edit` / `user:disable` / `user:enable` / `user:reset-password` / `user:archive` | ⏳ 后续处理（挂起，记录于 limitations.md） |
| D7 | 岗位字段模型（LIM-DAR-007） | 只读种子选项（5 项枚举），不实现岗位管理 | ⏳ 后续处理（挂起，记录于 limitations.md） |
| D8 | 重置密码策略（LIM-DAR-002） | 一次性随机临时密码（响应/页面一次性展示），不实现短信/邮件 | ⏳ 后续处理（挂起，记录于 limitations.md） |

## 7. 与 limitations / risks 的对应

- LIM-DAR-002 / 007 / 008：对应 D8 / D7 / D6，已记录于 limitations.md，**后续处理**；拍板前相关需求内容不进入 Writer/Reviewer 轮次。
- LIM-DAR-003 / 004：角色/组织/岗位/套餐仅种子只读模拟。
- LIM-DAR-005：不追求原型图视觉还原，按 spec 文字验收功能与交互。
- LIM-DAR-006：前端行为用纯函数单测 + 手工浏览器抽查。
- LIM-DAR-009：4.6 种子数据保证 R8 / R9 验收可复现。
- LIM-DAR-012：HTTPS、限流、审计日志、并发写、真实数据不实现。
