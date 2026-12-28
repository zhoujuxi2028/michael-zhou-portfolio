# Dual Agent Dev Review Demo — 测试计划

> 日期：2026-12-16 | 状态：已完成（2026-12-16 设计评审通过）
> 依据：[task-spec.md](../project-management/task-spec.md)、[task-user-spec.md](../project-management/task-user-spec.md)、[architecture.md](../architecture/architecture.md)、[limitations.md](../project-management/limitations.md)

## 1. 测试范围与层级

| 层级 | 对象 | 工具 | 说明 |
|------|------|------|------|
| 单元测试（任务 1） | `demo/src/todo-store.js` R1–R8 | `node:test` + `node:assert` | 每用例使用独立临时目录/临时文件 |
| 接口/单元测试（任务 2） | `src/*`（store / auth / rbac / data-scope / users / router）R1–R9 | `node:test` + `node:assert` | 临时 `data` 目录 + 随机端口 HTTP 请求，或直接调用模块 |
| 前端纯函数单测 | 权限渲染、筛选触发、表单校验、状态切换逻辑 | `node:test` | 对应 LIM-DAR-006；文件内联纯函数导出可测 |
| 前端行为人工验证 | 二次确认、条件变化不自动查询、菜单/按钮渲染、级联选择 | 手工浏览器（Chrome/Firefox/Edge） | 按验收清单执行并记录结果 |
| 决策器单测 | `scripts/decide.mjs` 五条规则 ± 用例 + 自相矛盾报告 | `node:test` | DAR-09 / DAR-10 |
| 报告校验脚本单测 | JSON schema 校验、双报告结论一致性校验 | `node:test` | DAR-08 / DAR-13 |
| CI 确定性检查 | 全部测试 + schema + 一致性 + 决策器单测 | GitHub Actions | 不调用任何模型；禁止 `continue-on-error` / `|| true` |

## 2. 任务 1（Todo JSON 存储）用例矩阵

| 需求 | 覆盖用例 |
|------|---------|
| R1 | 合法路径返回含 `add/list/complete/remove` 的对象；`filePath` 为空、非字符串时抛 `Error` |
| R2 | 连续 `add` 的 id 严格递增（从 1 开始），返回 `{ id, title, completed: false }`；title 为空串、非字符串、纯空白时抛 `Error` 且无副作用（list 不变、不产生 id） |
| R3 | `list()` 按 id 升序；修改返回值不影响内部数据（副本） |
| R4 | `complete` 后 `list()` 反映 `completed: true`；不存在的 id 抛 `Error`；重复 complete 幂等（按设计 D3），代码注释存在 |
| R5 | `remove` 后 `list()` 不含该 id；不存在的 id 抛 `Error` |
| R6 | 新实例加载同一文件数据不丢失；文件不存在时自动创建（含父目录）；手工写入非法 JSON 后 `createStore` 抛明确 `Error` |
| R7 | 覆盖空列表、操作不存在 id、持久化恢复三类边界；全部为强断言（断言具体返回值/错误/状态，禁止只有「不抛错」） |
| R8 | 空 store `stats()` 返回 `{ total: 0, completed: 0, pending: 0 }`；add/complete 后三数字实时正确；返回副本；`stats()` 不触发持久化写入（文件内容/mtime 不变） |

## 3. 任务 2（用户管理页面）用例矩阵

| 需求 | 接口/单元用例 | 纯函数 / 人工验证 |
|------|--------------|------------------|
| R1 | 列表分页（页码/页大小/总数）；编辑、禁用(启用)、重置密码、封存接口可用 | 分页表格渲染；四个行内操作可用；「禁用(启用)」按状态切换文案；**禁用与封存未确认不发请求，确认后才调用接口** |
| R2 | 姓名模糊、手机号、角色、岗位、状态多条件 AND 组合查询；重置清空条件 | 条件变化不触发查询请求；仅点击「查询」发请求；「重置」清空全部条件 |
| R3 | 姓名/手机号/所属组织为空逐项报错拦截；手机号非法格式拦截；角色/岗位/状态可空；成功创建默认状态 `active` | 弹窗三个必填项逐项提示；手机号格式校验提示；所属组织为级联选择 |
| R4 | 编辑接口回显与保存；校验同 R3 | 新建弹窗复用为编辑并回显；保存后列表即时更新 |
| R5 | 新建/编辑 `orgId` 必填且不可清空（置空请求被拒）；系统内无无组织用户 | 级联选择不可清空 |
| R6 | 禁用/封存用户登录被拒并返回明确提示；重新启用后可正常登录 | — |
| R7 | 重置后旧密码失效、临时新密码可登录；重置响应返回一次性临时密码；明确成功反馈 | 成功提示展示临时新密码（按设计 D8；待 LIM-DAR-002 拍板） |
| R8 | `dept` 查看者仅见本部门用户；`dept_and_children` 见本部门及下级；跨租户用户互不可见（列表 + 按 id 操作） | 组织树与列表范围辅助核对 |
| R9 | 无 `user:list` 访问列表接口 403；各操作缺权限码接口 403；有效权限 = 角色权限并集 ∩ 租户套餐范围（租户 B 缺 `user:archive` 时封存 403） | 无 `user:list` 不渲染用户管理菜单；无某操作权限对应行内按钮不渲染 |

## 4. 决策器用例（DAR-09 / DAR-10）

输入：`review-report.json` + spec 需求清单（R 全集）+ 本轮 diff 文件列表。输出：`PASS` / `PASS_WITH_NOTES` / `FAIL` + 人类可读理由。

| 规则 | 正例 | 反例 |
|------|------|------|
| ① 任一 issue blocker → FAIL | blocker + conclusion=FAIL → FAIL | blocker + conclusion=PASS（自相矛盾）→ FAIL |
| ② `testResult.passed == false` → FAIL | passed=false → FAIL | passed=true 不触发 |
| ③ 需求 FAIL 放宽条件 | 需求 FAIL + 关联 issue 全 minor + 文件不在 diff → PASS_WITH_NOTES | 关联 issue 含 major → FAIL；文件在 diff 内 → FAIL；无关联 issue → FAIL（保守） |
| ④ conclusion==PASS 不得存在 blocker/major | PASS + 无 blocker/major → PASS | PASS + major → FAIL |
| ⑤ 缺项按 UNCOVERED | requirements 覆盖 spec 全集 | requirements 漏项 → 补齐 UNCOVERED → FAIL |
| 组合 | 多规则同时命中按序判定 | 报告自相矛盾（blocker 却写 PASS）→ FAIL + 标记 Reviewer 输出异常 |

## 5. 报告与 CI 校验（DAR-08 / DAR-13）

- `review-report.json` 通过 [review-report.schema.json](../architecture/review-report.schema.json) 校验（结构 + 一致性硬规则条件）。
- 双报告一致性：`review-report.md` 中机器可读结论行 `> conclusion: <...>` 必须与 JSON `conclusion` 一致，由确定性脚本校验。
- CI 只做确定性校验：业务测试、schema 校验、一致性校验、决策器单测；**不调用任何模型**；禁止 `continue-on-error` / `|| true`。
- 第 4 阶段执行**报红验证**：分别注入测试失败、schema 违规、双报告结论不一致，确认 CI 拦截并记录证据。

## 6. 人工验收清单（LIM-DAR-006）

在浏览器（`npm start` → `http://localhost:3035`）逐项验证并记录：

- [ ] 登录：管理员 / `dept` 查看者 / `dept_and_children` 查看者 / 禁用用户 / 封存用户（提示明确）
- [ ] 无 `user:list` 账号不渲染用户管理菜单；无操作权限不渲染对应行内按钮；越权接口 403
- [ ] 筛选条件修改不自动发请求；点击「查询」才请求；「重置」清空条件
- [ ] 新建/编辑弹窗：空必填逐项提示、手机号非法拦截、所属组织级联且不可清空、编辑回显
- [ ] 禁用与封存弹二次确认；确认后状态更新；按钮文案切换
- [ ] 重置密码成功提示展示一次性临时密码；旧密码失效、新密码可登录
- [ ] 数据范围：`dept` / `dept_and_children` 查看者列表与组织边界一致；租户 B 数据不可见

## 7. 出口标准

- [ ] 任务 1、任务 2 单元/接口测试全绿；前端人工验收清单通过并留记录
- [ ] 决策器单测、报告校验脚本单测全绿
- [ ] schema 校验与双报告一致性校验通过
- [ ] CI 绿灯 + 报红验证证据入库
- [ ] 预跑每轮运行记录写入 `docs/runs/`，报告与 commit 可对照

## 8. 依赖与限制口径

- LIM-DAR-002 / 007 / 008（对应设计 D8 / D7 / D6）拍板前，R7、R2/R3、R9 中涉及「重置密码策略 / 岗位选项 / 权限码」的验收判定不得进入 Writer/Reviewer 轮次。
- LIM-DAR-005：不评判原型图视觉还原度；LIM-DAR-006：前端行为以纯函数单测 + 手工清单为准；LIM-DAR-010 / 011：sandbox 与强制模型路由不在范围。
