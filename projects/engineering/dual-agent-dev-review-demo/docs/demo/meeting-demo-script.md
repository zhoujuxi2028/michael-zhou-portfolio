# 10-07 例会演示脚本：后端岗位的多任务协作（生产任务 + 检查任务自动化）

总时长约 5 分钟。核心叙事：**Writer = 生产任务自动化，Reviewer = 检查任务自动化，Qoder 编排，人只负责 spec 和最终确认。**

## 1. 开场（30 秒）

> 我是后端开发。我的日常岗位流程是：领需求 → 编码 + 单测 → 提交代码评审 → 按意见修复 → 合并。
> 今天演示把其中两个环节交给两个**互相隔离**的 Agent：
> 「生产任务」= Writer 代理（编码 + 单测 + 提交），「检查任务」= Reviewer 代理（独立评审 + 复跑测试），
> 编排者（主会话）不判断代码好坏，只按机器可读报告做决策。

## 2. 素材清单（会前确认都在）

| 文件 | 用途 |
| --- | --- |
| `docs/architecture/agent-dev-review-workflow.md` | 规范：角色权限矩阵、流程、JSON schema、prompt 模板 |
| `docs/project-management/task-spec.md`、`task-user-spec.md` | 编号化需求：任务 1 R1–R8（Todo 存储）、任务 2 R1–R9（用户管理）+ 验收标准（冻结 = 人与 Agent 的契约） |
| `demo/src/`、`demo/test/`、`src/`、`tests/` | 代码与测试（任务 1：9 个用例；任务 2：28 个用例；全量 37 个） |
| `demo/review-report.md` / `.json` | 任务 1 真实预跑的双报告（round=1，PASS_WITH_NOTES） |
| `review-report.md` / `.json` | 任务 2 真实预跑的双报告（round=1，PASS_WITH_NOTES） |
| `.qoder/agent-team/code-write.md`、`pro-reviewer.md` | 持久化的 Writer / Reviewer 子代理定义 |
| `.qoder/skills/dual-agent-write/`、`dual-agent-review/` | 提炼为 Qoder 项目 Skill 的双代理工作流 |
| `git log --oneline` | 基线 → spec → 实现 → 评审报告 / Qoder 资产的完整流程轨迹 |

## 3. 时间轴

| 时间 | 动作 | 讲解要点 |
| --- | --- | --- |
| 0:30–1:00 | 打开 `docs/project-management/task-spec.md`（或 `task-user-spec.md`） | 需求编号化 + 每条有验收标准；spec 冻结，Writer/Reviewer 都不能改 |
| 1:00–2:00 | Writer 轮 | 展示规范第 8 节 Writer 模板（实例化为 Skill `.qoder/skills/dual-agent-write`）→ 启动 Agent。强调：产出只有「文件清单 + commit」，**不写自我评价和测试摘要**，防止污染 Reviewer |
| 2:00–2:30 | git 越权校验 | `git status --porcelain` + `git diff --stat`：本轮只动了允许的目标目录（任务 1：`demo/src/`、`demo/test/`；任务 2：`src/`、`tests/`）——「权限隔离」不是口号，是可验证的 |
| 2:30–3:30 | Reviewer 轮 | 展示 Reviewer 模板（Skill `.qoder/skills/dual-agent-review`）：输入只有 spec + 代码 + 测试命令 + 脱敏 diff，**看不到 Writer 的任何汇报**；自己复跑测试（任务 1：9；任务 2：28；全量 37）；产出 md（人读）+ json（机器读）双报告 |
| 3:30–4:15 | 机械决策 | 现场打开 `review-report.json`（任务 2）：conclusion=PASS_WITH_NOTES、R1–R9 全 PASS、1 major + 7 minor、无 blocker、一致性自洽；或 `demo/review-report.json`（任务 1）：R1–R8 全 PASS、4 minor。强调：编排者只认 JSON，不被叙述性文字带偏 |
| 4:15–4:45 | 提炼机制 | 三个设计：① 两次独立 Agent 调用，**文件是唯一记忆介质**；② JSON 机械决策 + blocker 硬规则；③ 修复闭环 ≤3 轮，超限升级人工（讲稿见第 4 节） |
| 4:45–5:00 | 收尾 | 重复一句话总结 + 演示口令：「对 Qoder 说：按 docs/architecture/agent-dev-review-workflow.md 的流程完成这个任务」 |

## 4. 提炼机制讲稿（4:15–4:45）

### 机制一：文件是唯一记忆介质（上下文隔离）

- **做法**：Writer 与 Reviewer 是两次独立 Agent 调用，不共享对话记忆；只通过冻结 spec、代码/测试、commit、评审报告传递信息。Writer 只输出「变更文件清单 + commit hash」，不写自评与测试摘要；传给 Reviewer 的 diff 剔除 commit message；Reviewer 独立复跑测试，不信任 Writer 的汇报。
- **项目证据**：两份冻结 spec（任务 1 R1–R8、任务 2 R1–R9）→ `demo/src`/`src` 实现 → 成对 `review-report.md` / `.json`；全量 `npm test` **37 passed**（任务 1：9，任务 2：28）；越权可用 `git status --porcelain` + `git diff --stat` 事后复查；隔离已沉淀为 `.qoder/agent-team/code-write.md`、`pro-reviewer.md` 与 `.qoder/skills/dual-agent-write`、`dual-agent-review`。
- **一句话**：隔离不靠提示词，而靠输入输出契约 + 可复查的文件介质。

### 机制二：JSON 机械决策 + 硬规则

- **做法**：md 给人读（含独立行 `> conclusion: ...`），json 给机器读；schema 用 `additionalProperties: false` 锁结构，并用 `allOf` 写死一致性硬规则（有 blocker ⇒ FAIL；有需求 FAIL ⇒ 不得 PASS）。编排者只读 JSON，按决策器五条规则判定：
  1. 存在 blocker → FAIL
  2. `testResult.passed == false` → FAIL
  3. 需求 FAIL 仅当关联 issues 全为 minor 且不在本轮 diff 才允许 `PASS_WITH_NOTES`，否则 FAIL
  4. `PASS` 不得存在 blocker / major
  5. 缺项按 `UNCOVERED` 处理 → FAIL
- **项目证据**：
  - 任务 1（`demo/review-report.json`）：round=1，`PASS_WITH_NOTES`，R1–R8 全 PASS，4 条 minor；9 passed / 0 failed；覆盖率 line 97.78% / branch 97.06% / funcs 100%。
  - 任务 2（`review-report.json`）：round=1，`PASS_WITH_NOTES`，R1–R9 全 PASS，1 条 major + 7 条 minor；28 passed / 0 failed；覆盖率 line 92.97% / branch 86.32% / funcs 97.87%。
  - 1 项 major 是 Reviewer 用独立探针复现的真实缺口（`deptManager` 可经 `PUT /api/users/:id` 将自身改为 `role-a-admin`），说明评审不是走过场。
- **一句话**：可信不靠 Agent 自述，而靠可校验 JSON + 硬规则 + 独立复跑。

### 机制三：修复闭环 ≤3 轮，超限升级人工

- **做法**：决策器 FAIL → 携带 JSON 报告启动 Writer 修复，只改报告指出的问题 → Reviewer 重点审 diff 范围与回归；修复循环硬上限 3 轮，超限或连续两轮同一 blocker 未解决即升级人工；规则不可放宽（不得为让 CI 变绿而弱化 schema / 结论一致性校验，禁止 `continue-on-error` / `|| true`）；人只负责冻结 spec 与最终确认。
- **项目现状**：本轮两份报告均为 `PASS_WITH_NOTES`、无 blocker，未触发修复轮；任务 2 的 1 major + 7 minor 与挂起项 LIM-DAR-002/007/008（R7 重置密码、R2/R3 岗位字段、R9 权限码）留给人决策，Agent 不自行假设。
- **一句话**：轮次上限 + 人工升级是成本与风险的刹车片。

## 5. 现场实跑（可选加分项，约 2 分钟）

如果时间充裕且现场稳定：会前在任务 1 spec 预埋一条 R9（如 `clearCompleted()`，注意不与任务 2 spec 的 R1–R9 编号混用），现场只跑 Writer + Reviewer 各一轮，观众看 git diff 和 JSON 实时产生。控制要点：

- 用预写好的 prompt 模板（或 `.qoder/agent-team/` + `.qoder/skills/` 资产），现场只改路径和 diff 范围参数；
- 设好心理预期：一次 Agent 调用约 1–2 分钟，期间讲解规范不冷场。

## 6. 兜底方案

现场 Agent 调用失败 / 超时 / 网络异常时，直接切预跑产物讲解：

- `git log --oneline` 展示流程轨迹：`4c45cdd`（Phase 1 需求基线）→ `6358d71`（Phase 2 设计基线）→ `5787a97`（Phase 3 基线）→ `9d7ecc7`（任务 1 + 任务 2 实现）→ `96e81f1`（评审报告 + Qoder agent/skill）；
- 打开 `demo/review-report.md` 与 `.json`（任务 1）或 `review-report.md` 与 `.json`（任务 2）讲审查深度：R1–R8 / R1–R9 逐条核对、9/9 与 28/28 测试独立复跑、diff 范围核查、安全性评估与独立探针。

## 7. 预跑结果备查（2026-12-16）

- **任务 1**（Todo JSON 存储，`demo/review-report.*`）：round=1，`PASS_WITH_NOTES`；R1–R8 全部 PASS，4 条 minor；Reviewer 独立复跑 `node --test demo/test/`：**9 passed / 0 failed**；覆盖率 line 97.78% / branch 97.06% / funcs 100%。
- **任务 2**（用户管理页面，`review-report.*`）：round=1，`PASS_WITH_NOTES`；R1–R9 全部 PASS，1 条 major + 7 条 minor；Reviewer 独立复跑 `node --test tests/`：**28 passed / 0 failed**；覆盖率 line 92.97% / branch 86.32% / funcs 97.87%。全量 `npm test`：37 passed / 0 failed。
- 可能被问「有 major 为什么总体不是 FAIL」：按决策规则，只有 blocker、测试失败或需求 FAIL（且不满足 minor 豁免条件）才强制 FAIL；该 major 是冻结 spec 未规定的角色分配授权缺口，R1–R9 验收项均 PASS，因此结论为 `PASS_WITH_NOTES`，major 列给人决策是否开修复轮或补 spec——这正是人工兜底存在的意义。
- 可能被问「为什么 Writer 和 Reviewer 用不同模型」：规范第 2 节规定 Writer 用智谱3、Reviewer 用 DeepSeek V4 Pro——双模型异构降低「同源偏见」，同一模型的相似盲区不会同时出现在生产侧和检查侧；模型写进规范、变更需 commit 留痕。注意表述分寸：当前 Qoder 子代理模型由平台配置决定，规范是声明与演进目标（LIM-DAR-011），可答「平台支持按调用指定模型后即按表执行」。
