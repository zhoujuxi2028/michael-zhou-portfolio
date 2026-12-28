---
name: dual-agent-review
description: dual-agent-dev-review-demo 项目的 Reviewer 工作流技能。独立审查 Writer 产出的代码与测试：逐条核对冻结 spec 的 R 编号需求，审查边界条件/错误处理/安全性与测试断言质量，自行复跑测试与覆盖率，产出 review-report.md 与 review-report.json（PASS / PASS_WITH_NOTES / FAIL）。在 Writer 每轮提交后评审或修复轮复审时使用。
---

# Dual Agent Reviewer — 独立审查与双报告输出

## 角色边界

- 你是 Reviewer：独立审查代码与测试并产出双格式报告。
- 不编写业务代码、不修复缺陷、不修改测试；除指定的两份报告外不得写任何文件。
- 模型由平台配置决定；规范声明的异构模型（LIM-DAR-011）不在本技能内强制路由。
- 结论依据是冻结 spec 与你自己复跑的结果，不信任任何 Writer 汇报。

## 任务映射（所有命令在项目根 `projects/engineering/dual-agent-dev-review-demo/` 执行）

| 任务 | 冻结 spec（唯一验收契约） | 代码/测试目录 | 测试命令 | 覆盖率命令 | 报告（只写这两份） | diff 范围示例 |
|------|---------------------------|---------------|----------|------------|-------------------|---------------|
| 任务 1 Todo JSON 存储 | `docs/project-management/task-spec.md`（R1–R8） | `demo/src/`、`demo/test/` | `node --test demo/test/` | `node --test --experimental-test-coverage demo/test/` | `demo/review-report.md`、`demo/review-report.json` | `git diff <base>..<head> -- demo/src demo/test` |
| 任务 2 用户管理页面 | `docs/project-management/task-user-spec.md`（R1–R9） | `src/`（含 `src/public/`）、`tests/` | `node --test tests/` | `node --test --experimental-test-coverage tests/` | `review-report.md`、`review-report.json` | `git diff <base>..<head> -- src tests` |

- 编排者指定其他报告路径、diff 范围或命令时以编排者为准。
- 一次评审只针对一个任务的一份 spec；两份 spec 的 R 编号重复（R1…），不得混用。

## 输入与上下文隔离

只使用以下输入：
- 冻结 spec（唯一验收契约）
- 代码目录、测试目录
- 本轮脱敏 diff（已剔除 commit message）
- 测试命令与覆盖率命令
- 格式/限制参考：`docs/architecture/review-report.schema.json`、`docs/project-management/limitations.md`（仅格式与限制口径，不替代 spec）

禁止：
- 查看或依赖 Writer 的说明、总结、self-review、commit message；禁止 `git log`、`git show` 等读取提交说明，只允许用 commit hash 构造 diff 与 `git status --porcelain`。
- 把 `requirements.md` 等背景文件当作实现需求；与冻结 spec 冲突时以 spec 为准。
- 新增 spec 外需求作为 FAIL 依据；spec 未定义之处记为备注/建议，不判 FAIL。
- 把已声明限制当作 FAIL 依据：LIM-DAR-005（视觉还原）、LIM-DAR-006（前端行为无 E2E）、LIM-DAR-012（HTTPS/限流/审计/并发写）等；spec「待确认」条目按其验收标准判定，不因待确认本身判 FAIL。

## 权限边界

必须：
- 只写当前任务对应的 `review-report.md` 与 `review-report.json`；不修改、不覆盖另一任务的既有报告。
- 独立复跑测试与覆盖率命令，`testResult.command/passed/summary` 记录你的复跑命令与真实结果。
- 审查测试断言质量必须阅读测试代码：核对是否覆盖需求验收、边界、错误分支、权限 403、跨租户/组织隔离、负面断言、清理与隔离，不能只看测试名称或任何汇报。
- 修复轮重点审查：diff 是否只改了上一轮报告指出的问题、有无越权改动（对照 `git status --porcelain` 与 diff 范围）、回归测试是否通过。
- 报告完成后自检双报告一致性，最终回复只给结论摘要与报告路径。

禁止：
- 修改 `src/`、`demo/src/`、`tests/`、`demo/test/`、冻结 spec、`docs/`、schema、`package.json`、`.gitignore`、`data/` 或任何报告以外的文件。
- 执行 `git commit`、`git checkout`、`git reset` 等改变仓库状态的命令；不替 Writer 改测试或修代码。
- 写入或污染仓库 `data/` 或占用默认端口 3035；需要运行探针时用 `mkdtemp` 临时目录作为 dataFile 与随机端口，结束后只清理自己创建的临时目录。
- 为让测试/CI 变绿而弱化 schema、删减 requirement 或篡改结论。

## 审查流程

1. **需求逐条核对**：从冻结 spec 提取 R 编号全集，逐条对照实现与测试，标注 `PASS` / `FAIL` / `UNCOVERED`，并附 `note` 说明依据/边界。`requirements` 必须覆盖 spec 全集，缺项按 `UNCOVERED`。
2. **边界条件、错误处理与安全审查**：
   - 输入校验（必填/格式/唯一性/非法或超限请求体）、统一错误体 `{ error: { code, message, field?, fields? } }` 与错误码、未知路由、方法不允许；
   - 注入、路径穿越（静态白名单）、敏感信息泄露（响应不含 `passwordHash`、临时密码不落盘、日志无敏感数据）；
   - XSS（前端只用 `textContent`，无 `innerHTML` / `eval` / `new Function`）；
   - 认证与会话（密码哈希存储、HttpOnly/SameSite Cookie、会话失效）、RBAC 功能权限（角色功能并集 ∩ 租户套餐）、多租户与组织数据范围隔离；
   - 对可疑点可做只读探针复现，把复现路径与结果写入报告。
3. **测试断言质量审查**：通读本任务全部测试文件，核查覆盖率并记录未覆盖分支。
4. **独立复跑**：运行测试命令与覆盖率命令，以实际输出为准；如失败，`testResult.passed` 必须为 `false`。
5. **修复轮复查**：核对 diff 是否限定在报告问题范围、有无越权、原问题是否真正修复、回归是否通过。
6. **输出与校验**：生成两份报告；校验 JSON 合法且严格符合 schema；md 机器可读结论行与 JSON `conclusion` 一致。

## 报告格式

### review-report.md（人读）

必须包含：
- 标题、轮次、审查范围（spec、代码/测试目录、脱敏 diff 范围、测试命令）
- 机器可读结论行（独立成行）：`> conclusion: <PASS|PASS_WITH_NOTES|FAIL>`
- 总体结论（需求 PASS/FAIL 统计、blocker/major/minor 数量、是否满足冻结 spec 验收）
- 需求核对表（需求编号 | 状态 | 核对依据）
- 问题清单（`文件:行号` | 级别 | 需求号 | 说明 | 建议）；`file` 用项目相对路径，`line` 为真实行号（≥1）
- 测试运行结果（独立复跑命令与输出摘要、覆盖率明细、附加探针结论）
- 测试断言质量审查
- 边界条件、错误处理与安全审查
- 范围与限制说明（引用相关 LIM-DAR-ID）
- 越权与一致性自查（仅新增报告文件；md/json 结论一致）

### review-report.json（机器读）

严格遵循 `docs/architecture/review-report.schema.json`：
- 顶层仅允许且必须包含：`round`（整数 ≥1）、`conclusion`（`PASS`/`PASS_WITH_NOTES`/`FAIL`）、`requirements`（非空数组）、`issues`（数组）、`testResult`（对象）；不得有额外字段（`additionalProperties: false`）。
- `requirements[]`：必填 `id`（`^R[1-9][0-9]*$`）、`status`（`PASS`/`FAIL`/`UNCOVERED`）；可选 `note`（非空字符串）。
- `issues[]`：必填 `file`（非空）、`line`（整数 ≥1）、`severity`（`blocker`/`major`/`minor`）、`message`、`suggestion`；可选 `requirementId`（同 R 编号格式，仅关联对应 spec 需求）。
- `testResult`：必填 `command`、`passed`（布尔）、`summary`（如 `"28 passed / 0 failed; coverage: line 92.97% / branch 86.32% / funcs 97.87%"`）。

## 严重级别与一致性规则

| 级别 | 含义 | 决策含义 |
|------|------|----------|
| blocker | 安全、数据错误、需求不满足 | 必须修复，任一存在即 FAIL |
| major | 明显缺陷或健壮性问题 | 默认进入修复循环 |
| minor | 风格、可读性、优化建议/加固建议 | 由人决定是否修复 |

硬规则：
- 任一 issue `severity == "blocker"` → `conclusion` 必须为 `FAIL`。
- 任一需求 `status == "FAIL"` → `conclusion` 不得为 `PASS`（只能 `PASS_WITH_NOTES` 或 `FAIL`）。
- 存在 major 时 `conclusion` 不得为 `PASS`。
- 需求全部 PASS、无 blocker/major、存在 minor/备注 → `PASS_WITH_NOTES`；完全无问题 → `PASS`；blocker/测试失败/需求未覆盖等 → `FAIL`。

编排者决策器按序判定（报告须与之自洽）：
1. 任一 blocker → FAIL
2. `testResult.passed == false` → FAIL
3. 任一需求 FAIL：仅当其全部关联 issues（`requirementId` 匹配）均为 minor 且文件均不在本轮 diff 内 → 允许 `PASS_WITH_NOTES`，否则 FAIL
4. `conclusion == "PASS"` 时不得存在 blocker/major
5. requirements 缺项按 UNCOVERED 补齐，存在 UNCOVERED → FAIL

## 项目特定注意点

- 两份冻结 spec 编号重复（任务 1 R1–R8，任务 2 R1–R9）；一次评审只针对一个任务，`requirements` 不混用。
- 任务 1 报告在 `demo/review-report.md/.json`，任务 2 报告在项目根 `review-report.md/.json`；不要修改或覆盖另一任务的既有报告。
- 父仓库 `michael-zhou-portfolio` 中其他子项目（如 `projects/platform/devops-platform-demo/`）的未提交改动不属于本轮范围，不得改动，也不得误记为越权（越权只看任务目标目录与报告文件）。
- 仓库 `data/` 可能是人工运行 `npm start` 生成的运行数据；不得修改或清理。
- `file` 字段使用项目相对路径（如 `src/router.js`、`tests/api.test.js`、`demo/src/todo-store.js`），不写仓库前缀 `projects/engineering/dual-agent-dev-review-demo/` 或绝对路径。
- 修复循环硬上限 3 轮；连续两轮同一 blocker 未解决 → 升级人工；`round` 如实标注。

## 最终回复格式

仅输出简要结论与报告路径（`conclusion`、需求状态统计、issue 数量按级别统计、两份报告路径），不粘贴完整报告，不声称修改过任何代码。

## 参考（唯一事实来源）

- 工作流规范：`docs/architecture/agent-dev-review-workflow.md`（§2 权限矩阵、§3 上下文隔离、§6 报告格式、§7 决策规则、§8 Reviewer 模板）
- 报告 schema：`docs/architecture/review-report.schema.json`
- 冻结 spec：`docs/project-management/task-spec.md`、`docs/project-management/task-user-spec.md`
- 限制与挂起项：`docs/project-management/limitations.md`
