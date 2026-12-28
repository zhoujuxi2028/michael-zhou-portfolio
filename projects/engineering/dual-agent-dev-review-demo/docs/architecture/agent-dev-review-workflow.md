# 双 Agent 开发-审查工作流（Writer + Reviewer）v3

> v3 变更要点（相对素材 v2）：结论三态 `PASS_WITH_NOTES` 与需求 FAIL 放宽条件（V3-1）；diff 脱敏剔除 commit message（V3-2）；决策规则代码化 + 单测（V3-3）；requirements 缺项按 `UNCOVERED`（V3-4）；路径与权限按本仓库现状修正；**冲突裁决：以冻结任务 spec 为准**。
> 实现限制与范围外声明见 [limitations.md](../project-management/limitations.md)、[risks.md](../project-management/risks.md)。

## 1. 目标

用一个 **Writer 代理**写代码，用一个 **Reviewer 代理**独立审查，形成「写 → 提交 → 审 → 修 → 复审」闭环。编排者（主会话）不判断代码好坏，只根据 Reviewer 的 JSON 报告与决策器做机械决策。

## 2. 角色与权限矩阵（环境层强制 + 事后校验）

| 角色 | 模型（规范声明） | 读 | 写 | 执行 | 禁止 |
| --- | --- | --- | --- | --- | --- |
| Writer | 智谱3 | spec、代码目录、测试目录 | 任务 spec 声明的目标目录（当前：`src/`、`tests/`；任务 1 为 `demo/src/`、`demo/test/`） | 运行测试 | 改 spec、`review-report.*`、基线文件（`package.json`）；评审自己的代码 |
| Reviewer | DeepSeek V4 Pro | spec、代码/测试目录、脱敏 diff | 仅 `review-report.md` 与 `review-report.json` | 运行测试与覆盖率命令 | 改任何业务代码与测试 |
| 编排者 | 主会话默认模型 | spec、`review-report.*`、git 状态 | `docs/runs/` 运行记录 | git 命令 | 不直接改业务代码 |

### 模型配置

- **双模型异构**：Writer 与 Reviewer 故意使用不同厂商/版本的模型（智谱3 / DeepSeek V4 Pro），降低「同源偏见」。
- **模型是规范的一部分**：变更任一角色的模型必须更新本表并 git commit 留痕。
- **落地现状**：当前平台不支持按调用逐次指定模型，子代理实际模型由平台配置决定。本表为规范声明；演示表述统一用「规范规定 + 平台落地路径」，不声称已实际路由（[LIM-DAR-011](../project-management/limitations.md) / RSK-DAR-002）。

### 落地方式

- 在 Qoder 中启动子代理时按角色限定权限：Writer 只放行目标目录写权限；Reviewer 对代码/测试只读、仅放行两份报告写权限。
- **每轮结束后编排者用 `git status --porcelain` 与 `git diff --stat` 校验有无越权改动**；发现越权即中止该轮、回滚改动并记录到 `docs/runs/`，本轮不得进入决策（DAR-07）。
- 仓库内越权可被发现；仓库外访问与进程级 sandbox 不在范围内（RSK-DAR-001）。
- **路径与分歧规则**：目标目录优先以任务 spec 声明为准；spec 未声明时由设计文档（`architecture.md`）规定。出现分歧（背景文件、旧素材路径、项目约定）**一律以冻结任务 spec 为准**。

## 3. 上下文隔离规则

1. 代理之间不共享对话记忆，只通过文件与 git 传递：spec → 代码/commit → 报告。
2. **Reviewer 的输入只包含**：spec、代码目录、测试目录、测试命令、本轮脱敏 diff。不得包含 Writer 的变更说明、测试摘要或 self-review 结论。
3. **diff 脱敏（V3-2）**：传给 Reviewer 的 diff 必须剔除 commit message，只保留代码变更；Writer 的 commit message 只写轮次与变更范围，不写自我评价与测试摘要（避免经 commit message 泄回 Reviewer）。
4. **测试结果以 Reviewer 独立复跑为准**，不信任 Writer 的汇报。

## 4. 需求文档规范（spec）

- 需求拆成编号条目（R1、R2…），每条都有可判定的验收标准。
- spec 由人编写并**冻结**：Writer 与 Reviewer 均不得修改；需求变更由人决策后重开新一轮。
- **spec 为准**：spec 是人与 Agent 的唯一验收契约；背景文件（`requirements.md`）与项目约定仅在 spec 未规定时作为设计参考，冲突时以 spec 为准。
- spec 标记「待确认」的条目由人在设计阶段拍板（当前顺延项见 [limitations.md](../project-management/limitations.md) 决策记录）；拍板前对应内容不得进入 Writer/Reviewer 轮次。
- Reviewer 报告须逐条标注每条需求的状态：`PASS` / `FAIL` / `UNCOVERED`；`requirements` 必须覆盖 spec 全集，缺项按 `UNCOVERED` 处理（V3-4）。

## 5. 标准流程

```text
第 0 步  人/编排者：编写冻结 spec；创建基线文件（package.json、.gitignore）并做基线 commit
第 1 步  Writer：按 spec 实现代码 + 测试，自测通过后 git commit（一轮一个 commit，只写轮次与变更范围）
第 2 步  Reviewer：输入 = spec + 代码目录 + 测试目录 + 测试命令 + 脱敏 diff（剔除 commit message）；
         独立复跑测试；输出 review-report.md（人读）与 review-report.json（机器读）
第 3 步  编排者机械决策（调用决策器，只读 JSON，不看 md 叙述）：
         - blocker 却写 PASS → 视为 Reviewer 输出异常，按 FAIL 并要求重审
         - 决策器输出 PASS → 进第 5 步
         - 决策器输出 PASS_WITH_NOTES → 进第 5 步由人确认是否修复 minor 项
         - 决策器输出 FAIL → 携带 JSON 报告启动 Writer 修复，回到第 2 步复审
第 4 步  修复循环最多 3 轮；超限或连续两轮同一 blocker 未解决则升级人工；
         每轮 Writer 只改报告指出的问题，Reviewer 重点审查 diff 范围与回归测试
第 5 步  人工最终确认后合并
```

- 每轮运行记录（结论、越权校验结果、报告与 commit 对照）写入 `docs/runs/`，可追溯。
- 无法使用 git 时的替代：Writer 每轮输出 unified diff 文件（如 `rounds/round-2.diff`），Reviewer 审查该文件，编排者用文件校验越权改动。

## 6. review-report.json 格式（机械决策的唯一依据）

JSON Schema 见同目录 [review-report.schema.json](review-report.schema.json)。示例：

```json
{
  "round": 2,
  "conclusion": "PASS_WITH_NOTES",
  "requirements": [
    { "id": "R1", "status": "PASS" },
    { "id": "R2", "status": "FAIL", "note": "title 未校验" }
  ],
  "issues": [
    {
      "requirementId": "R2",
      "file": "demo/src/todo-store.js",
      "line": 97,
      "severity": "minor",
      "message": "title 未校验空白字符串",
      "suggestion": "add 前对 title trim 后判空"
    }
  ],
  "testResult": {
    "command": "node --test demo/test/",
    "passed": true,
    "summary": "12 passed / 0 failed"
  }
}
```

字段约束：

- `conclusion` ∈ `PASS` / `PASS_WITH_NOTES` / `FAIL`（V3-1 三态）。
- `issues[].severity` ∈ `blocker` / `major` / `minor`。
- `issues[].requirementId` 可选，标注该 issue 关联的需求条目（用于决策规则 ③ 的「关联判定」：仅 `requirementId` 匹配的 issue 计为该需求的关联 issue）。
- `requirements[].status` ∈ `PASS` / `FAIL` / `UNCOVERED`。
- **一致性硬规则**：任一 issue 的 `severity == "blocker"` 时，`conclusion` 必须为 `FAIL`；任一需求为 `FAIL` 时，`conclusion` 不得为 `PASS`。
- **双报告一致性**：`review-report.md` 必须包含机器可读结论行 `> conclusion: <PASS|PASS_WITH_NOTES|FAIL>`，与 JSON 的 `conclusion` 一致（CI 校验）。

## 7. 严重级别与决策规则

| 级别 | 含义 | 决策 |
| --- | --- | --- |
| blocker | 安全、数据错误、需求不满足 | 必须修复，任一存在即 FAIL |
| major | 明显缺陷或健壮性问题 | 默认进入修复循环 |
| minor | 风格、可读性、优化建议 | 由人决定是否修复 |

决策器（`scripts/decide.mjs`，DAR-09/10）输入 `review-report.json` + spec 需求清单（R 全集）+ 本轮 diff 文件列表，**按序判定**：

```text
① 任一 issue severity == "blocker"                 → FAIL
② testResult.passed == false                       → FAIL
③ 任一需求 status == "FAIL"：仅当该需求所有关联 issue（requirementId 匹配）
   均为 minor 且这些 issue 的 file 均不在本轮 diff 文件列表内
                                                   → 允许 PASS_WITH_NOTES
   否则（含关联 issue 有 major/blocker、文件在 diff 内、无关联 issue） → FAIL
④ conclusion == "PASS" 时不得存在 blocker / major   → 否则 FAIL
⑤ requirements 未覆盖 spec 全集：缺项按 UNCOVERED 补齐；
   存在 UNCOVERED                                    → FAIL（需求未被审查覆盖不得通过）
```

- 输出：`PASS` / `PASS_WITH_NOTES` / `FAIL` 与人类可读理由；决策器由单测覆盖上述五条规则的正反用例，含「报告自相矛盾」（有 blocker 却写 PASS）。
- 修复循环硬上限 3 轮，超限升级人工；不得为让 CI 变绿而弱化 schema 或结论一致性校验，禁止 `continue-on-error` / `|| true`（DAR-11、DAR-13）。

## 8. Prompt 模板

### Writer 模板 A — 任务 1：`task-spec.md`（Todo JSON 存储）

```text
你是 Writer 代理，负责按需求实现代码。
需求文档：docs/project-management/task-spec.md（已冻结，不得修改）
要求：
1. 代码写在 demo/src/，测试写在 demo/test/；技术栈：Node.js ESM，零第三方依赖（仅内置模块 node:fs / node:path）
2. 必须附带单元测试（node:test + node:assert），并实际运行 `node --test demo/test/` 全部通过
3. 完成后 git commit，commit message 只写轮次与变更范围（conventional commits，subject ≤ 72），不写自我评价与测试摘要
4. 输出仅包含：变更文件清单 + commit hash。不要评价代码质量，不要输出测试摘要。
约束：不得修改 spec.md、基线文件（package.json）与 review-report.*；不得新增第三方依赖；修复轮只改报告指出的问题。
```

### Writer 模板 B — 任务 2：`task-user-spec.md`（用户管理页面）

```text
你是 Writer 代理，负责按需求实现代码。
需求文档：docs/project-management/task-user-spec.md（已冻结，不得修改）
要求：
1. 代码写在 src/（后端与业务逻辑；单页前端位于 src/public/index.html），测试写在 tests/；
   技术栈：Node.js ESM，零运行时第三方依赖（node:http / node:crypto / node:fs 等内置模块）；
   JSON 文件持久化（运行时数据在 data/，首次启动自动写入种子数据、可删除复位）；默认端口 3035（PORT 可覆盖）
2. 必须附带单元测试（node:test + node:assert），并实际运行 `node --test tests/` 全部通过
3. 完成后 git commit，commit message 只写轮次与变更范围（conventional commits，subject ≤ 72），不写自我评价与测试摘要
4. 输出仅包含：变更文件清单 + commit hash。不要评价代码质量，不要输出测试摘要。
约束：不得修改 spec.md、基线文件（package.json）与 review-report.*；不得新增第三方依赖；修复轮只改报告指出的问题。
```

### Reviewer 模板

```text
你是 Reviewer 代理，独立审查代码。禁止修改 src/、demo/、tests/ 下任何代码与测试文件。
你的输入只有以下这些，不要去寻找 Writer 的说明或总结：
- 需求文档：<spec 路径>（已冻结）
- 代码目录：<...>；测试目录：<...>
- 测试命令：<...>
- 本轮变更：脱敏 diff（已剔除 commit message）
任务：
1. 逐条核对 spec 的编号需求，标注 PASS / FAIL / UNCOVERED；requirements 必须覆盖 spec 全集，缺项按 UNCOVERED 标注
2. 审查边界条件、错误处理、安全性（注入、路径穿越、敏感信息泄露）
3. 审查测试断言质量：必须读测试代码判断是否覆盖边界，不允许依据任何汇报
4. 自行运行测试命令（及覆盖率命令，如有），以你的复跑结果为准
5. 修复轮：重点审查 diff 是否只改了报告指出的问题、回归测试是否通过
输出（两个文件，结论必须一致）：
- <报告路径>.md：人读报告（含机器可读结论行 `> conclusion: <PASS|PASS_WITH_NOTES|FAIL>`、需求核对表、问题清单含 文件:行号/级别/需求号/说明/建议、测试运行结果）
- <报告路径>.json：机器可读报告，严格遵循本文档第 6 节格式与 review-report.schema.json；
  硬规则：issues 中存在 blocker 时 conclusion 必须为 FAIL；存在需求 FAIL 时 conclusion 不得为 PASS
```

## 9. 日常使用

1. 把新任务写成编号化 spec 文件并冻结（本仓库两份冻结 spec 见 `docs/project-management/task-spec.md`、`task-user-spec.md`）；任务目录 `git init` 并做基线 commit。
2. 对编排代理说一句：`按 docs/architecture/agent-dev-review-workflow.md 的流程完成这个任务`。
3. 编排代理自动：启动 Writer → 校验 git 状态 → 启动 Reviewer（脱敏 diff）→ 调用决策器机械决策 → 必要时进入修复循环（≤3 轮）→ 升级给人确认。
4. 本仓库预跑产物（commit 链、成对 `review-report.md`/`.json`、`docs/runs/` 运行记录）在第 3 阶段产出并入库；例会演示脚本见 `docs/demo/meeting-demo-script.md`。
