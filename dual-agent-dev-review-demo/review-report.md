# Reviewer 报告 — 用户管理页面（task-user-spec.md）

> conclusion: PASS_WITH_NOTES

- 轮次：1
- 需求文档：`docs/project-management/task-user-spec.md`（已冻结，R1–R9）
- 代码目录：`src/`；测试目录：`tests/`
- 审查范围：脱敏 diff `5787a97..9d7ecc7 -- src tests`（15 个文件，+3450 行：`src/*.js` 8 个、`src/public/index.html`、`src/public/ui-logic.js`、`tests/*.js` 5 个）；未查看 commit message 与 Writer 的任何说明/总结
- 测试命令：`node --test tests/`；覆盖率命令：`node --test --experimental-test-coverage tests/`

## 总体结论

`PASS_WITH_NOTES`。逐条核对冻结 spec 的 R1–R9，**全部 PASS**；独立复跑测试 **28 passed / 0 failed**；未发现 blocker；存在 **1 项 major**（角色分配授权缺口，冻结 spec 未定义该策略，属需求/设计层面缺口，列为 major 供人工决策）与 **7 项 minor**（安全加固、UI 一致性、边界健壮性、测试缺口）。实现满足冻结 spec 的验收标准，建议人工确认是否处理 major 及 minor 事项。

## 需求核对表

| 需求 | 状态 | 核对依据（实现 + 测试 + 独立验证） |
|------|------|------------------------------------|
| R1 用户列表 | PASS | `listUsers` 分页 + `GET /api/users`；表格渲染编辑/禁用(启用)/重置密码/封存行内按钮，`getRowActions` 纯函数按状态切换「禁用/启用」文案；行内禁用/封存经 `requiresConfirmation` 触发 `window.confirm` 后才请求。API 测试覆盖分页/操作；`ui-logic.test.js` 覆盖按钮与确认规则（前端 DOM 交互无 E2E 属已知限制 LIM-DAR-006）。编辑弹窗改状态可绕过二次确认，列为 minor（问题 2）。 |
| R2 查询筛选 | PASS | `listUsers` 对姓名（小写 includes 模糊）、手机号（精确）、角色（roleIds includes）、岗位、状态做 AND 过滤；`buildUserQueryParams` 忽略空值。筛选输入仅 `controller.setField` 不发请求，仅点击查询触发 `onQuery`；重置清空全部输入与内部条件。`users.test.js`、`ui-logic.test.js`、`api.test.js` 覆盖。重置后未同步 `lastQuery` 列为 minor（问题 6）。 |
| R3 新建用户弹窗 | PASS | 三个必填项为空时 `validateUserForm` 拦截并逐项提示（`showFieldError` name/phone/org），手机号正则前后端一致；组织为多级级联选择；角色/岗位/状态非必填且 payload 归一化。`ui-logic.test.js`、`users.test.js`、`api.test.js` 覆盖。岗位模型与权限码清单属 LIM-DAR-007/008 挂起提案，按现有实现验收。 |
| R4 编辑用户 | PASS | 复用新建弹窗（`openModal('edit')`），回显姓名/手机号/组织路径/角色/岗位/状态；保存走 `PUT /api/users/:id`，成功后 `reloadCurrentQuery()` 即时刷新；校验规则与 R3 一致。API 测试覆盖更新与校验。多角色用户经 UI 编辑会丢失多余角色，列为 minor（问题 5）。 |
| R5 归属组织约束 | PASS | `validateUserInput` 强制 orgId 非空且属于当前租户；前端 `validateUserForm` 同样必填；种子用户均有合法组织，API 测试覆盖清空组织 400 与跨租户组织拦截。系统内不存在无组织用户。 |
| R6 状态与登录联动 | PASS | 登录时按状态返回 403 `ACCOUNT_DISABLED` / `ACCOUNT_ARCHIVED` 明确提示；重新启用后可正常登录；API 测试覆盖禁用→登录失败→启用→登录成功全流程。既有会话不随禁用/封存失效属安全加固项，列为 minor（问题 3，spec 仅要求登录时校验）。 |
| R7 重置密码 | PASS | 管理员重置后返回一次性随机临时密码（`randomBytes(9).base64url`），页面反馈区明确展示「密码已重置，临时密码：…（仅显示一次）」；旧密码失效、新密码可登录、临时密码不落盘（data 文件校验）均由 `api.test.js` / `users.test.js` 覆盖。生成/通知方式属 LIM-DAR-002 待人工确认项，按冻结 spec 验收标准判定，不作 FAIL 依据。 |
| R8 数据权限 | PASS | `resolveDataScope`（多角色取最宽）+ `canViewUser` 实现 dept / dept_and_children / all 与租户隔离；`listUsers` 先按数据范围过滤再筛选分页；跨租户操作返回 404。`users.test.js` 取 4/6/8/2 人等精确集合断言，`api.test.js` 覆盖跨租户 404 与 options 按租户过滤。 |
| R9 功能权限控制 | PASS | 无 `user:list` 不渲染用户管理菜单（`canShowUserMenu` 测试 + 前端分支）；无权限接口 403（GET /api/users、POST、archive、reset 等测试覆盖）；行内按钮按权限码与状态渲染（`getRowActions` 单测）；功能权限 = 角色并集 ∩ 租户套餐（`rbac` 单测 + 租户 B 缺 `user:archive` 403 测试）。options 仅校验登录列为 minor（问题 4）；角色分配授权缺口列为 major（问题 1，spec 未规定）。 |

## 问题清单

| # | 文件:行号 | 级别 | 需求号 | 说明 | 建议 |
|---|-----------|------|--------|------|------|
| 1 | `src/users.js:95` | **major** | R9 | 角色分配缺少授权边界：`validateUserInput` 仅校验 roleIds 属于当前租户。独立探针实测：deptManager（13800000003，初始无 `user:archive`、数据范围 `dept_and_children`）可 `PUT /api/users/u-a-dept-manager` 将自身 `roleIds` 改为 `role-a-admin`，立即获得 `user:archive` 与 `all` 数据范围（列表总数 6→8，封存接口 200）；同理可新建/编辑用户为租户管理员。冻结 spec 未规定角色分配授权策略，属需求/设计缺口而非偏离 spec，故列为 major 供人工决策。 | 先由人明确角色分配策略，再在服务端与 `options/roles` 同步实现（如仅允许分配操作者自身权限子集内的角色、禁止修改自身角色/状态），并为 create/update 补越权用例；或在 spec 中显式声明该演示不做此限制。 |
| 2 | `src/public/index.html:729` | minor | R1 | 编辑弹窗复用新建弹窗后含「状态」字段，保存时直接读取 `form-status` 提交 PUT；管理员在编辑中把状态改为 disabled/archived 会直接生效，未触发行内禁用/封存的 `window.confirm` 二次确认，R1 的敏感操作确认约束存在绕过路径。 | 保存前检测状态向 disabled/archived 的变更并弹二次确认；或在编辑模式下不允许修改状态，仅通过行内操作变更，并补对应测试。 |
| 3 | `src/router.js:132` | minor | R6 | `getAuth` 只按会话 userId 查找用户，不校验 `user.status`。独立探针实测：用户被禁用后既有内存会话仍可访问 `/api/auth/me`（200，返回 status=disabled）；重置密码后旧会话同样继续有效（`/api/users` 200）。spec 仅要求登录时校验状态，列为安全加固建议。 | `getAuth` 校验 `user.status === 'active'`，非启用状态返回 401/403 并清理会话；`setUserStatus`/`resetUserPassword` 后销毁该用户全部会话；补 API 测试。 |
| 4 | `src/router.js:213` | minor | R9 | 三个 `/api/options/*` 接口只校验登录、不要求 `user:list`。探针实测无任何权限用户（13800000006）可拉取角色（含 permissions/dataScope）、组织树与岗位；前端 `enterApp` 在判断菜单权限前也先 `loadOptions()`（index.html:432）。spec 未明确 options 权限，列为加固建议。 | 为 options 接口增加 `user:list`（或 create/edit）权限校验，前端先判断 `canShowUserMenu` 再加载选项，并补 403 测试。 |
| 5 | `src/public/index.html:727` | minor | R4 | 前端角色为单选下拉：编辑回显只取 `roleIds[0]`（index.html:706），保存时 `roleIds` 仅包含单个值；多角色用户（API 支持数组、权限按并集）经 UI 编辑保存会丢失其余角色。 | 改为多选并保留完整 roleIds 回显与提交；若产品口径为单角色，则后端限制 roleIds 最多一个并在 spec 明确。 |
| 6 | `src/public/index.html:809` | minor | R2 | 点击重置仅清空输入并调用 `controller.reset()`，未刷新列表也未同步 `state.lastQuery`；重置后表格仍显示旧条件结果，后续行内操作经 `reloadCurrentQuery()`（index.html:605-606）继续用旧 queryString 请求，与已清空的筛选区不一致。 | 重置后显式以空条件查询并更新 lastQuery（输入变化仍不自动查询），或清空 lastQuery 并让 reloadCurrentQuery 按空条件加载；补测试。 |
| 7 | `src/router.js:159` | minor | — | `POST /api/auth/login` 请求体为合法 JSON `null` 时，`body.phone` 抛 TypeError，被顶层捕获返回 500 `INTERNAL_ERROR` 而非 400 校验错误（其他写接口经 `validateUserInput` 有 null 防护，仅登录路径缺失）。探针已复现。 | 将非对象请求体归一化为 `{}` 后再做字段校验返回 400 `VALIDATION_ERROR`；在 `tests/api.test.js` 增加 raw body `null` 用例。 |
| 8 | `src/router.js:71` | minor | — | 错误/边界分支测试不足：整体覆盖率 line 92.97% / branch 86.32%；`router.js` 87.08%/79.82%、`server.js` 74.63%/64.29%、`auth.js` 83.33%/78.13%、`store.js` 92.16%/80.00%。未覆盖 `BODY_TOO_LARGE`、`INVALID_JSON`、非 `/api` 路径 404、静态资源非 GET/HEAD 405、未登录 logout/options、store 非法数据结构与非法 filePath、auth 异常输入与畸形哈希等分支。 | 在 `tests/api.test.js` 补上述错误分支用例（断言状态码/错误码/错误体），`tests/store-and-permissions.test.js` 补 `assertValidData` 失败分支，`tests/auth.test.js` 补异常输入用例。 |

## 测试运行结果（Reviewer 独立复跑）

命令：`node --test tests/` → **28 passed / 0 failed**（cancelled 0 / skipped 0 / todo 0）。

覆盖率命令：`node --test --experimental-test-coverage tests/`：

| 文件 | line % | branch % | funcs % | 未覆盖行 |
|------|--------|----------|---------|----------|
| `src/auth.js` | 83.33 | 78.13 | 100.00 | 7-8, 16-17, 26-27, 30-31, 42-43, 46-47, 52-53 |
| `src/data-scope.js` | 95.24 | 88.00 | 100.00 | 39-40, 62 |
| `src/rbac.js` | 88.89 | 71.43 | 100.00 | 13-14, 22-23 |
| `src/router.js` | 87.08 | 79.82 | 95.24 | 38-39, 66-67, 70-73, 78-79, 83-85, 89-90, 93-96, 109-110, 134-135, 153-155, 185-186, 198-199, 232-233, 248-249, 274-275, 290-291, 321-322, 331-332, 335-336, 351-352 |
| `src/seed.js` | 100.00 | 100.00 | 100.00 | — |
| `src/server.js` | 74.63 | 64.29 | 66.67 | 26-29, 46-48, 58-67 |
| `src/store.js` | 92.16 | 80.00 | 100.00 | 18-19, 24-25 |
| `src/users.js` | 99.22 | 94.74 | 100.00 | 26-27 |
| `src/public/ui-logic.js` | 98.91 | 90.36 | 100.00 | 164-165 |
| **all files** | **92.97** | **86.32** | **97.87** | — |

附加独立探针（临时 dataFile + 随机端口，不触碰仓库文件）验证：非法 JSON 登录返回 400 `INVALID_JSON`；数组/`null` 请求体创建用户返回 400 校验；`pageSize=abc` 返回 400；未知 API 返回 404；静态资源 POST 返回 405；非法 JSON 登录 400；JSON `null` 登录返回 500（问题 7）。并复现问题 1、3、4。

## 测试断言质量审查

- 已通读 `tests/api.test.js`、`tests/users.test.js`、`tests/auth.test.js`、`tests/store-and-permissions.test.js`、`tests/ui-logic.test.js`。
- 优点：API 测试使用临时 dataFile + 真实 HTTP server（隔离、无状态泄漏）；断言包含状态码、错误码、`fields` 结构、响应不回传 `passwordHash`、临时密码不落盘、跨租户 404、HttpOnly/Max-Age Cookie；`users.test.js` 对数据范围用户集合做精确 ID 断言（4/6/8/2 人）；`ui-logic.test.js` 对「筛选变化不查询、仅查询时发请求」「重置不触发查询」「二次确认」「按钮按权限/状态渲染」「组织级联路径」有明确正反用例；密码哈希测试验证随机盐。
- 缺口：错误分支覆盖不足（问题 8）；前端 DOM 真实交互（弹窗回显、confirm 弹框、菜单/按钮实际渲染、点击重置后列表行为）无法自动验证，依赖纯函数单测 + 代码审查 + 手工抽查，属 LIM-DAR-006 已知限制，不据此判 FAIL。

## 边界条件、错误处理与安全审查

- **错误处理**：统一错误体 `{ error: { code, message, field?, fields? } }`；读取请求体 1MB 上限与非法 JSON 400；未登录 401、无权限 403、跨租户/不存在 404、未知接口 404、静态资源非 GET/HEAD 405；顶层兜底 500 不泄露堆栈（`INTERNAL_ERROR`）。发现登录 `null` 请求体返回 500（问题 7）。
- **注入 / 路径穿越 / XSS**：静态文件采用固定白名单映射，无用户输入拼接路径；数据层为内存 JSON，无 SQL/命令执行；前端全部使用 `textContent`，`src/` 中检索无 `innerHTML`、`eval`、`new Function`、`document.write`。
- **认证与会话**：密码 scrypt + 随机盐 + `timingSafeEqual`；会话令牌 `randomBytes(32)`，Cookie `HttpOnly; SameSite=Lax`；`sanitizeUser` 剥离 `passwordHash`；重置密码临时密码仅出现在响应中、不落盘。发现既有会话不随禁用/封存/重置密码失效（问题 3）。
- **授权与租户隔离**：接口按权限码校验、数据范围过滤、跨租户 404，options 按租户过滤；发现角色分配越权提权（问题 1）与 options 仅校验登录（问题 4）。

## 范围与限制说明

- 按 [limitations.md](docs/project-management/limitations.md)：LIM-DAR-005（视觉还原不评判）、LIM-DAR-006（前端行为无 E2E，纯函数单测 + 代码审查）不作为 FAIL 依据；LIM-DAR-012（HTTPS/限流/审计/并发写不实现）属范围外。
- LIM-DAR-002（R7 重置密码生成/通知方式）、LIM-DAR-007（岗位模型）、LIM-DAR-008（权限码清单）在决策记录中仍为挂起项；本次按冻结 spec 验收标准判定 R2/R3/R7/R9 为 PASS，实现采用了既有提案（一次性随机临时密码、5 项岗位种子、7 个权限码），建议人工确认后再更新决策记录。
- 问题 1（角色分配授权）为 spec 未覆盖的安全策略缺口，不判 blocker/FAIL，但建议人工决策是否开启修复轮或补充 spec。

## 越权与一致性自查

- 本轮 Reviewer 仅新增本文件与 `review-report.json`；未修改 `src/`、`tests/`、spec、schema、`package.json` 或 `demo/` 下任何文件（任务 1 的 `demo/review-report.*` 保持原样未动）。
- 本文件机器可读结论行 `> conclusion: PASS_WITH_NOTES` 与 `review-report.json` 的 `conclusion` 一致；JSON 满足 `review-report.schema.json` 全部约束（无 blocker；R1–R9 全覆盖且均为 PASS）。
