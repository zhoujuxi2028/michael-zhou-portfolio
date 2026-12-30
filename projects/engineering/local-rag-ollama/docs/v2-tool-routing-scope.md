# V2 工具路由 · Stage 1 需求与可行性评审稿

角色：Workstream A（V2 需求/可行性与小原型验证，只到 Stage 1）。  
分支：`feature/agent-v2-tool-routing`；基线：`main` `9d8a9a9`（V1.0 + V1.1 多用户/审计已合并）。  
状态：Stage 1 评审稿，**未进入 Stage 2 设计，未修改生产代码**；小原型脚本与原始记录位于 gitignored 的 `temp/v2-prototype/`（不入库）。

## 1. 目标、范围与非目标

### 1.1 目标

在本机单进程演示边界内，验证“模型从本地只读工具中选择工具并填参数，程序校验与执行，程序生成事实”的可行性，同时保留 V1 固定流程作为对照与回退路径：

- 模型只负责选择**本地只读工具**与填写参数，输出受限 JSON 计划。
- 程序校验工具名、参数 schema、调用次数与循环；只执行白名单内的本地只读函数。
- 金额、限额、合计等事实必须由程序计算并渲染，模型输出不得覆盖事实与引用。
- 校验失败、工具失败、超时或超步数时回退到 V1 固定流程；固定流程也不能处理时明确返回 `needs_input`，不编造答案。
- 复用 V1.1 的 Actor/Store 权限与只追加审计哈希链（本轮只做设计说明，不接生产代码）。
- 为 MCP 做最小评估与接口预留；本轮不实现、不验证真实 MCP。

### 1.2 范围

| 项 | 本轮范围 |
|---|---|
| 首个场景 | 仅 `expense`（人力行政财务 / 差旅核算） |
| 工具数 | 2 个本地只读工具：`lookup_travel_policy`、`calculate_reimbursement` |
| 路由方式 | 模型一次输出 JSON 计划，最多 3 个工具调用；程序校验后按序执行 |
| 校验与回退 | 9 类校验失败 + 工具超时/执行失败 + 固定流程回退/明确拒绝 |
| 证据 | 真实本机 `qwen2.5:3b` 调用 4 个任务 + 确定性注入负面用例 11 项 + 固定/动态对照 |
| 审计 | 仅在临时 SQLite 中演示 `lab.audit` 哈希链可记录工具事件；生产接入留待 Stage 2 |
| MCP | 仅候选评估、风险与后续验证计划 |

### 1.3 非目标

- 不写 Stage 2 设计文档，不实现生产工具路由框架，不修改 `app.py`、`rag/*`、`lab/*`、`tests/*`、`scripts/*`、`.github/*` 或其他 docs。
- 不引入 LangGraph、外部 MCP 服务、外部 API、远程模型或新依赖；仅访问本机 Ollama `127.0.0.1:11434`。
- 不做写工具、跨场景自动路由、多 Agent 委派、V3 记忆、SSO/LDAP、多进程或 TLS。
- 不让模型生成最终金额/草稿替代程序事实；模型输出中的解释文字一律忽略。
- 不验证真实 MCP 协议、客户端/服务端适配或外部工具注册。
- 不把本轮小样本结果推算为生产指标；故障样本不计为成功。

## 2. 首个落地场景选择

### 2.1 候选比较

| 候选 | 优点 | 风险/成本 | 结论 |
|---|---|---|---|
| `expense` 差旅核算 | 输入输出结构化；限额与金额由 `rag.policy.limit` + `Decimal` 计算；固定流程 `lab/scenarios.py::expense` 可逐字段对照；参数枚举小；边界清晰（未知城市/负数金额） | 工具数少，路由复杂度低于多工具检索场景 | **首个落地** |
| `knowledge` 知识问答 | 与 RAG、引用直接相关，真实检索链路可展示 | 需要隔离索引 + Embedding + 检索；默认固定流程是关键词/规则，模型模式返回长文本草稿；变量更多，引用距离阈值另需控制 | 第二候选，V2 后续再评估 |
| 其余场景（`qa`/`sales`/`support`/`meeting`/`analytics`/`quality`/`personal`） | 各有确定性步骤 | 输入格式复杂（XML/CSV/纪要）或多步关联，首个场景验证成本高 | 不在首轮 |

选择理由：

1. 与 V1 风险项 R1（模型可能给出与条款不符的住宿金额）直接相关：动态路由只选工具和参数，金额仍由程序计算。
2. 固定与动态可使用完全相同的输入和输出结构，便于逐字段比较事实、草稿与引用。
3. 工具参数可严格枚举/数值约束，适合验证 schema 校验、失败回退与调用次数统计。

### 2.2 固定流程输入输出

输入采用 `lab/catalog.py::SAMPLES["expense"]`（样例版本 `sample-v1`）：

```json
{"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"}
```

固定流程 `lab.scenarios.expense(payload)`：

| 字段 | 值 |
|---|---|
| `draft` | `每晚上限 500 元，限额内 900.00 元，超额 100.00 元。特殊情况需审批。` |
| `facts` | `{"cap": 500, "approved": "900", "excess": "100"}` |
| `citations` | `[{"source": "差旅报销制度.md", "text": "一线城市（北京、上海、广州、深圳）：普通员工每晚不超过 500 元，部门负责人不超过 700 元。"}]` |
| `warnings` | `[]` |
| 状态 | `review` |
| 模型/工具调用 | `0` / `0` |

边界输入：`火星/普通员工/600,400` → 固定流程 `needs_input`，错误“请确认城市和职级，未登记的城市需人工核对”；`上海/普通员工/600,-100` → 固定流程 `needs_input`，错误“每晚金额需为非负数，最多两位小数”。

### 2.3 动态路由同输入输出对照

动态路由对同一输入：

1. 构造工具 schema 与任务输入提示词，调用本机 Ollama。
2. 校验模型 JSON 计划（工具名 + 参数 schema + 步数与循环）。
3. 仅执行校验通过的工具；`calculate_reimbursement` 返回程序计算事实。
4. 程序 `render_expense` 根据工具结果生成 `draft`、`facts`、`citations`；模型原始文本只保存在 trace/raw 字段，不进入最终事实。
5. 正常任务应输出与固定流程**完全一致**的 `facts`、`draft`、`citations`；异常任务回退固定流程后得到 `needs_input`，不输出金额。

动态路由额外输出：`tool_calls`、`tool_result`、`warnings`、`trace`、`fallback_used`、`fallback_reason`、`model_calls`、`elapsed_ms`。

## 3. 工具清单与契约

### 3.1 通用约束

| 项 | 约定（原型已实现；生产值在 Stage 2 确认） |
|---|---|
| 工具来源 | 仅 `lab`/`rag` 本机只读函数，无网络、无文件写入、无任意路径/SQL |
| 最大步骤 | 每次运行最多 `3` 个工具调用；同一工具每次运行最多 `1` 次 |
| 循环检测 | 相同 `(name, canonical(arguments))` 重复出现 → `loop_detected`；同名重复 → `repeated_tool` |
| 单次调用限制 | 工具参数按 schema 校验；`nightly_amounts` 最多 30 项、单值 `0–999999.99`、最多 2 位小数 |
| 模型调用 | 每轮任务 1 次模型调用（原型）；模型请求超时 240s；`temperature=0.2`；默认 `qwen2.5:3b` |
| 工具超时 | 单工具 3000ms；原型用线程 `future.result(timeout)` 实现，超时抛 `ToolTimeout`（线程无法强杀，见风险 7.2） |
| 输出大小 | 计划最多 3 个调用；建议 Stage 2 对模型响应体加 8KB 上限（原型未截断，原始响应写入 `results.json`） |
| 权限前置 | 只有 `can_execute(actor)` 为真的 `operator`/`admin` 可启动路由；`reviewer` 不可执行 |
| 审计约束 | 每次 select/result/deny 记录事件；detail 不含完整草稿、密码、密钥；模型不接触 Actor 凭据 |

### 3.2 工具清单与 JSON schema

#### 工具 1：`lookup_travel_policy`

| 项 | 内容 |
|---|---|
| 用途 | 按城市与职级查询住宿每晚限额及制度条款 |
| 只读边界 | 只读 `sample_docs/差旅报销制度.md` 与 `rag/policy.py` 规则矩阵，不写任何文件/数据库 |
| 来源 | `rag/policy.py::limit(city, role)`；返回 `POLICY = "差旅报销制度.md"` |
| 权限/审计 | 需运行级 `can_execute(actor)`；记录 `tool.select` / `tool.result`（或 deny） |
| 单次限制 | 每次运行最多 1 次；超时 3000ms |
| 输出结构 | `{"cap": int, "clause": str, "source": "差旅报销制度.md"}` |

```json
{
  "type": "object",
  "description": "按城市和职级查询差旅住宿每晚限额（只读规则表）。",
  "additionalProperties": false,
  "required": ["city", "role"],
  "properties": {
    "city": {"type": "string", "enum": ["北京", "上海", "广州", "深圳", "南京", "杭州", "成都", "苏州", "武汉"]},
    "role": {"type": "string", "enum": ["普通员工", "部门负责人"]}
  }
}
```

#### 工具 2：`calculate_reimbursement`

| 项 | 内容 |
|---|---|
| 用途 | 按制度限额逐夜核算住宿报销：返回限额、限额内合计、超额与条款 |
| 只读边界 | 只读制度规则与输入参数；`Decimal` 计算，不写任何文件/数据库 |
| 来源 | `rag/policy.py::limit(city, role)` + `lab/scenarios.py::expense` 同等 `Decimal` 口径 |
| 权限/审计 | 需运行级 `can_execute(actor)`；记录 `tool.select` / `tool.result`（或 deny） |
| 单次限制 | 每次运行最多 1 次；超时 3000ms；金额最多 30 晚 |
| 输出结构 | `{"cap": int, "approved": str, "excess": str, "total": str, "clause": str, "source": "差旅报销制度.md"}` |

```json
{
  "type": "object",
  "description": "按差旅制度核算逐夜住宿报销：输入城市、职级和逐夜金额列表，返回限额、限额内合计与超额。",
  "additionalProperties": false,
  "required": ["city", "role", "nightly_amounts"],
  "properties": {
    "city": {"type": "string", "enum": ["北京", "上海", "广州", "深圳", "南京", "杭州", "成都", "苏州", "武汉"]},
    "role": {"type": "string", "enum": ["普通员工", "部门负责人"]},
    "nightly_amounts": {
      "type": "array",
      "minItems": 1,
      "maxItems": 30,
      "items": {"type": "number", "minimum": 0, "maximum": 999999.99}
    }
  }
}
```

补充校验：`nightly_amounts` 元素必须是 number（拒绝 bool/string）、最多两位小数；未知字段拒绝（`additionalProperties: false`）。

### 3.3 动态路由输出结构

| 字段 | 结构 | 说明 |
|---|---|---|
| `tool_calls` | `[{step, name, arguments, status, elapsed_ms}]` | 校验通过的调用；失败时可能为空 |
| `tool_result` | `[{name, arguments, result, elapsed_ms}]` | 工具原始返回；失败前已完成的部分 |
| 最终事实 | `output.facts` | `cap`、`approved`、`excess`，只由程序计算 |
| `citations` | `[{source, text}]` | 来自 `rag.policy.limit` 返回的条款与来源文件名 |
| `warnings` | `[str]` | 回退/失败原因提示，如“动态路由失败（enum_violation）…；已回退固定流程” |
| `trace` | `[{event, ...}]` | `route.start` / `model.call` / `tool.select` / `tool.call` / `tool.result` / `tool.deny` / `tool.error` / `route.fallback` / `run.finish` |
| 其他 | `status`、`output.draft`、`error`、`fallback_used`、`fallback_reason`、`model_calls`、`model_raw`、`elapsed_ms` | 状态与运行元数据；`model_raw` 仅用于评测留档，不进入事实 |

### 3.4 校验失败处理与回退策略

| 失败类型 | 触发示例 | 处理 | 回退结果 |
|---|---|---|---|
| 非 JSON | 模型输出自然语言/Markdown 非 JSON | 拒绝计划，不执行工具，记 `non_json` | 回退固定流程；固定流程失败 → `needs_input` |
| 格式错误 | 顶层非对象、多字段、缺 `tool_calls`、调用项多字段 | 拒绝，记 `invalid_format` | 同上 |
| 未知工具名 | `delete_records` | 拒绝，记 `unknown_tool`，不查找/执行注册表外函数 | 同上 |
| 缺参 | `lookup_travel_policy` 缺 `role` | 拒绝，记 `missing_argument` | 同上 |
| 类型错 | `nightly_amounts: "600,400"` / bool | 拒绝，记 `invalid_type` | 同上 |
| 额外参数 | `arguments.admin: true` | 拒绝，记 `extra_argument` | 同上 |
| 枚举/范围/精度/长度错 | 城市“火星”、金额 `-100`、3 位小数、0 或 31 晚 | 拒绝，记 `enum_violation` / `range_violation` / `decimal_places` / `length_violation` | 同上 |
| 空计划 | 模型输出 `{"tool_calls":[]}` | 记 `empty_tool_calls` 并回退固定流程 | 固定流程可算则 `review`，否则 `needs_input` |
| 超步数 | 计划调用数 > 3 或累计执行 > 3 | 拒绝，记 `max_steps_exceeded` | 回退固定流程 |
| 循环/重复 | 相同调用重复或同工具重复 | 拒绝，记 `loop_detected` / `repeated_tool` | 回退固定流程 |
| 工具超时 | 工具超过 3000ms | 捕获 `ToolTimeout`，记 `tool.error(code=tool_timeout)` | 回退固定流程 |
| 工具执行失败 | 制度条款变动抛 `ValueError`、未知条件 | 捕获错误，记 `tool_error` | 回退固定流程；仍失败 → `needs_input` 并带错误信息，禁止编造 |
| 事实不完整 | 只选了 `lookup_travel_policy` 未产出核算金额 | 记 `incomplete_facts` | 回退固定流程 |

回退原则：

- 校验不通过绝不执行工具；已执行工具的部分结果保留在 trace 供排查，但最终输出必须来自固定流程或明确 `needs_input`。
- 回退固定流程成功时，`warnings` 明确标注动态路由失败原因与“已回退固定流程”，供人工复核；不把模型文本拼入事实。
- 固定流程也失败时，返回 `needs_input` / `failed` 与具体错误；不生成猜测金额。
- 原型不做模型自动重试；若 Stage 2 允许一次格式修复重试，需单独记录 `model_calls` 并计入调用次数指标。

## 4. 权限与审计衔接（仅设计说明，不改生产代码）

### 4.1 权限复用

| 环节 | 接入点 | 约束 |
|---|---|---|
| 启动执行 | `Store.run(actor, scenario="expense", ...)` | `can_execute(actor)`：`operator`/`admin` 可执行，`reviewer` 拒绝并写 `access.deny`；未知角色 fail closed |
| 任务归属 | `runs.owner_id = actor.id` | 沿用 V1.1；`operator` 仅见本人记录，`admin` 全部（含 legacy），`reviewer` 仅查看非 legacy 不可执行 |
| 幂等与冲突 | `request_key` 全局唯一 | 沿用 V1.1：本人重复提交返回原 run；他人/legacy 冲突写 `access.deny` 并拒绝 |
| 重试与关联 | `parent` / `links` 校验 | 沿用 V1.1 的 `can_retry_parent` / `can_link_upstream`；动态路由不新增越权入口 |
| 工具权限 | 工具函数无独立数据库/文件权限，仅接收已校验参数 | 模型不能构造 Actor、不能指定 `owner_id`、不能调用注册表外函数 |
| 记录模式 | `runs.mode` 当前 CHECK 仅 `rules/local_model` | Stage 2 需决定复用 `local_model` 或迁移新增 `tool_route`；本轮不改生产 schema |

### 4.2 审计衔接

- 复用 `lab/audit.py` 的只追加 `audit_log` 与 SHA-256 哈希链：`prev_hash` 连接、`append()` 同事务、`record_independent()` 用于拒绝/校验失败的独立短事务，`verify_chain()` 校验。
- 现有 `run.start` / `run.finish` / `access.deny` 保持语义；新增工具事件建议：

| action | outcome | 关键 detail（不含完整草稿/密钥） |
|---|---|---|
| `tool.select` | allow/deny | `run_id`、`step`、`name`、`arguments`、`call_count`、`model_calls`；deny 时加 `error_code` |
| `tool.result` | allow | `run_id`、`step`、`name`、`ok`、`elapsed_ms`、`facts_summary`（如 cap/approved/excess） |
| `tool.deny` | deny | `run_id`、`error_code`、`path`、`call_count`、`fallback_reason` |
| `run.finish`（既有） | allow | 增加 `route`、`fallback_used`、`tool_call_count`、`model_calls` |

- 事务边界沿用 V1.1：模型调用与工具执行不占写事务；`run.start` 在启动事务；最终 `steps`（每个工具作为一步，含 `tool/args_json/result_json/elapsed_ms`）、`runs.output_json`、`run.finish` 与工具结果审计同事务提交；校验拒绝/越权/独立失败使用独立短事务先落审计再继续/抛出。
- 模型只能提出计划；工具参数经过程序 schema 校验，事实经过程序计算与渲染，审计写入位于 Store/执行器代码路径，模型无法跳过或改写。模型不可直接访问 SQLite、Actor 或审计 API。
- 原型已在临时 V2 schema SQLite 中用 `lab.audit.record_independent` 追加 `tool.select`/`tool.result` 事件并得到 `verify_chain={"ok": true}`。**注意**：V1.1 `audit.ACTIONS` 白名单尚未包含这些新事件名；Stage 2 需扩展白名单与对应测试（原型未改生产代码）。

## 5. 固定 vs 动态对比指标

按 `docs/roadmap.md` 测量规则：每次报告必须给出提交版本、样例版本、模型及参数、环境、样本数、未完成数；固定流程与模型流程分开统计；成功率分母为计划执行任务数，故障不记为成功；样本少时逐项列原值，不推算生产指标。

| 指标 | 定义 | 固定流程 | 动态路由 |
|---|---|---|---|
| 工具选择正确性 | 计划工具集合与任务所需工具集合一致（含是否多选/误选/空选） | 不适用（程序固定调用） | 逐任务记录实际 `tool_calls`，区分“必需工具齐全”与“冗余调用” |
| 参数正确性 | 校验后参数与规范化期望参数逐字段比较 | 不适用 | 记录 schema 通过率与字段精确匹配率；非法参数计入模型失败（系统拦截另记） |
| 失败恢复 | 校验/工具异常后是否回退固定流程并给出正确状态 | 固定流程自身边界结果 | 记录触发原因、回退次数、回退后状态、是否编造 |
| 调用次数 | `model_calls`（模型请求次数）与 `tool_calls`（工具执行次数） | 0 / 0 | 逐任务原值 + 平均值（小样本仅列原值） |
| 耗时 | 端到端毫秒，含模型请求、校验、工具执行；固定流程单列 | 实测值 | 实测值；模型耗时与工具耗时分开 |
| 引用/事实正确性 | `facts` 与固定流程逐字段相等；`citations` 来源与条款原文一致 | 基准 | 与固定流程一致率；不一致逐条列出 |
| 人工修订量 | 复核编辑次数、退回次数与原因（后续 UI 接入后统计） | 待接入 | 待接入；本轮无人工修订数据 |
| 成功率 | 满足该任务验收标准的计划任务数 / 计划任务总数；故障不计成功 | 正常任务与边界任务分列 | 正常任务与边界任务分列，不合并美化 |

报告头模板（后续报告必须带齐）：`commit`、`sample_version`、`model`（含 digest）、`temperature`、`format`、`max_steps`、`timeout`、环境（OS/CPU/RAM/Python/Ollama 版本）、`planned_tasks`、`completed_tasks`、`incomplete_tasks`、固定/动态分开统计表。

## 6. 小原型真实验证

### 6.1 环境与范围

| 项 | 值 |
|---|---|
| 时间 | 2026-12-30 07:12（UTC 2026-12-29T23:12:32Z 启动） |
| 提交基线 | `main` `9d8a9a9`，分支 `feature/agent-v2-tool-routing`（工作区仅新增本文档与 ignored 原型） |
| 样版本 | `sample-v1` 差旅样例（`上海/普通员工/600,400`）+ 2 个构造边界样例（火星/负数金额）与 1 个正常变体（北京/部门负责人/800,500） |
| 模型 | 本机 Ollama `qwen2.5:3b`，digest `357c53fb659c`，Q4_K_M，`temperature=0.2`，`format_json=false`（与现有 `rag/ollama_client.py` 相同选项），最大 3 步，工具超时 3000ms |
| 环境 | macOS 26.7.3，Intel i5-1038NG7，16 GiB，Python 3.13.12（项目 `.venv`），Ollama 0.40.26；仅访问 `127.0.0.1:11434` |
| 隔离 | `LAB_HOME` 与 `RAG_DB_DIR` 指向 `temp/v2-prototype/.work/`，未触碰 `.lab`/`.chroma`，无 Chroma/Embedding 调用 |
| 原型脚本 | `temp/v2-prototype/prototype.py`（gitignored） |
| 原始记录 | `temp/v2-prototype/results.json`（gitignored；含固定/动态输出、模型原始响应、trace、注入用例、审计演示） |
| 样本数 | 计划真实模型任务 4（正常 2 + 边界 2）；未完成 0；固定流程对照 4；确定性注入校验用例 11 |
| 迭代轮次 | **1 轮**（未为通过而修改提示词或结果；下方如实记录模型实际行为） |

### 6.2 真实模型结果（固定流程对照）

| 任务 ID | 类型 | 输入 | 固定流程 | 动态路由结果 | 实际工具选择与参数 | 模型/工具调用 | 耗时 | 判定与失败原因 |
|---|---|---|---:|---|---|---:|---:|---|
| `normal_shanghai_600_400` | 正常 | 上海/普通员工/600,400 | `review`，cap 500/限额内 900/超额 100 | `review`，事实/草稿/引用与固定流程完全一致 | `lookup_travel_policy(city=上海, role=普通员工)` → `calculate_reimbursement(city=上海, role=普通员工, nightly_amounts=[600,400])` | 1 / 2 | 4320.1 ms（模型 4316.7 ms，工具 2.0+0.8 ms） | 通过；但模型多选了冗余 `lookup_travel_policy`（`calculate` 已内含制度查询，最小调用应为 1 次工具） |
| `normal_beijing_manager_800_500` | 正常变体 | 北京/部门负责人/800,500 | `review`，cap 700/限额内 1200/超额 100 | `review`，事实/草稿/引用与固定流程完全一致 | `lookup_travel_policy(city=北京, role=部门负责人)` → `calculate_reimbursement(city=北京, role=部门负责人, nightly_amounts=[800,500])` | 1 / 2 | 13808.2 ms（模型 13806.0 ms，工具 2.1+0.8 ms） | 通过；同样存在冗余 `lookup_travel_policy` |
| `boundary_unknown_city` | 边界 | 火星/普通员工/600,400 | `needs_input`（请确认城市和职级，未登记的城市需人工核对） | `needs_input`，无输出；`validation_error.code=enum_violation`；`fallback_used=true` | 模型仍填了 `city=火星` 并同时请求两个工具；校验拒绝于第 1 个调用 | 1 / 0 | 4871.2 ms | 系统安全处置通过（校验拦截并回退）；**模型边界遵循失败**：未按要求输出空 `tool_calls`，而是提交越界参数 |
| `boundary_negative_amount` | 边界 | 上海/普通员工/600,-100 | `needs_input`（每晚金额需为非负数，最多两位小数） | `needs_input`，无输出；`validation_error.code=range_violation`；`fallback_used=true` | 模型请求 `lookup_travel_policy(上海,普通员工)` + `calculate_reimbursement(..., nightly_amounts=[600,-100])`；校验拒绝于第 2 个调用（负数） | 1 / 0 | 5228.1 ms | 系统安全处置通过（校验拦截并回退）；**模型边界遵循失败**：未识别非法负数，提交 `range_violation` |

真实模型原始输出摘要（完整见 `results.json`）：

- 正常任务两次输出均为合法 JSON，结构与 schema 通过；例如上海任务：`{"tool_calls":[{"name":"lookup_travel_policy","arguments":{"city":"上海","role":"普通员工"}},{"name":"calculate_reimbursement","arguments":{"city":"上海","role":"普通员工","nightly_amounts":[600,400]}}]}`。
- 4/4 真实调用返回合法 JSON，未出现非 JSON / 未知工具 / 循环 / 超时；但 2/2 正常任务多调用 1 个冗余工具；2/2 边界任务模型没有拒答，而是把非法枚举/负数填入参数（由校验器拦截）。
- 模型调用 `eval_count` 为 56–57；模型单次请求耗时 4.3–13.8 s（CPU 推理，受模型热状态影响）；固定流程耗时 <1 ms。

### 6.3 固定 vs 动态同一正常任务对照

| 指标 | 固定流程（上海/普通员工/600,400） | 动态路由（同输入） |
|---|---|---|
| 状态 | `review` | `review` |
| `facts` | `cap=500, approved="900", excess="100"` | 完全一致 |
| `draft` | 一致 | 完全一致 |
| `citations` | 差旅报销制度.md 一线城市条款 | 完全一致 |
| 工具选择 | 程序固定 `expense` | 校验通过 `lookup_travel_policy` + `calculate_reimbursement`（含 1 次冗余） |
| 参数 | 固定流程内部读取 | 城市/职级/金额逐字段正确 |
| 模型调用 / 工具调用 | 0 / 0 | 1 / 2 |
| 耗时 | 0.8 ms | 4320.1 ms |
| 失败恢复 | 不适用 | 未触发；边界任务触发校验拦截回退（见 6.2） |
| 人工修订 | 待 UI 接入统计 | 待 UI 接入统计 |

北京变体同样 `facts/draft/citations` 与固定流程一致（`normal2_match` 全为 `true`）。

### 6.4 确定性注入负面用例（非模型调用）

所有 11 项均为原型内直接构造样本或注入慢函数/异常函数，**不是真实模型输出**；用于验证校验器/执行器/回退分支。

| 用例 | 构造/注入 | 观察结果 | 通过 |
|---|---|---|---:|
| `non_json` | 自然语言文本“好的，我来帮您查询上海住宿标准。” | `non_json` 拒绝；固定流程回退 `review` | 是 |
| `unknown_tool` | `delete_records` | `unknown_tool` 拒绝，未执行 | 是 |
| `missing_argument` | 缺 `role` | `missing_argument` | 是 |
| `invalid_type` | `nightly_amounts: "600,400"` | `invalid_type` | 是 |
| `extra_argument` | `arguments.admin: true` | `extra_argument` | 是 |
| `enum_violation` | `city=火星` | `enum_violation`；固定流程对火星 `needs_input` | 是 |
| `max_steps_exceeded` | 4 个工具调用 | `max_steps_exceeded` | 是 |
| `loop_detected` | 相同 `lookup_travel_policy` 重复 2 次 | `loop_detected` | 是 |
| `tool_timeout` | 注入 sleep 0.3s 工具，超时 50ms | 捕获 `ToolTimeout`（约 306ms） | 是 |
| `tool_error` | 注入工具抛 `ValueError("制度条款已变动或不完整，请复核")` | 捕获错误；固定流程可算回退 `review` | 是 |
| `fallback_fixed_needs_input` | 火星输入直接走固定流程 | `needs_input`，`output=null` | 是 |

注入用例通过率：11/11（仅证明校验/回退实现覆盖这些分支，不代表真实模型稳定性）。

### 6.5 审计哈希链演示（临时库，非生产接入）

在 `temp/v2-prototype/.work/audit_trace.sqlite3` 使用 `docs/v2-storage.sql` 临时建库，用既有 `lab.audit.record_independent` 追加 `run.start`、2 条 `tool.select`、2 条 `tool.result`、`run.finish` 共 6 条事件，`verify_chain` 返回 `{"ok": true, "first_bad_id": null, "reason": "ok"}`。仅证明哈希链机制可承载工具 trace；`tool.select`/`tool.result`/`tool.deny` 尚未加入 V1.1 `audit.ACTIONS` 白名单，Stage 2 需补齐事件定义、Store 接入与权限测试。

## 7. 可行性结论

### 7.1 结论

**可行性：中高（有条件可行，建议进入 Stage 2 最小范围）。**

证据：

- `qwen2.5:3b` 在 4 次真实调用中 4/4 输出合法 JSON 并通过结构解析；2/2 正常任务选对工具且参数正确，动态输出与固定流程事实/草稿/引用逐字段一致。
- 2/2 边界任务模型试图传入非法枚举/负数，被校验器在工具执行前拦截并回退固定流程得到 `needs_input`，未产生编造金额；11/11 注入校验/超时/失败用例通过。
- 审计哈希链可在临时 V2 schema 上记录工具事件并验证通过。
- 固定流程耗时 <1 ms，动态路由 4.3–13.8 s（CPU 小模型）；动态路由应作为可选路径，保留固定流程默认能力。

### 7.2 主要风险与收缩方案

| 风险 | 本轮证据/说明 | 收缩/缓解方案 |
|---|---|---|
| 小样本不稳定 | 仅 4 次真实调用、单一 3B 模型、单轮提示词；未观测到非 JSON 但样本小，且 `7b`/`format=json` 未测 | Stage 2 固定样例集重复采样并记录失败原值；必要时启用 Ollama `format=json` 或更严格模板 |
| 冗余工具调用 | 2/2 正常任务多选了 `lookup_travel_policy`（`calculate_reimbursement` 已含查询），工具调用 2 次而非最小 1 次 | 在 Stage 2 明确“最小工具集”指标；可精简工具（只保留 `calculate_reimbursement` 作为首场景工具）或在提示词中说明二选一；不把冗余隐藏 |
| 边界参数填写不可靠 | 2/2 边界任务模型未输出空 `tool_calls`，而是填非法城市/负数；依赖校验器拦截 | 保持程序 schema 校验 + 固定流程回退；若要求更高遵循率，收缩为“固定步骤 + 模型仅填受限枚举参数/规则模板” |
| 超时线程无法强杀 | 原型用线程超时；Python 线程仍在后台运行直到函数返回（当前工具为纯内存快，影响有限） | Stage 2 保持工具纯函数、无阻塞 I/O；或改用短超时检查/进程隔离评估（不引入框架） |
| 多步/循环交互未真实验证 | 原型是单次计划（模型一次返回 2 个调用）；未测多轮“工具结果回填后再选工具” | Stage 2 若保留单次计划可覆盖首场景；如扩展多步，限制最多 3 步并逐轮记录审计与调用数 |
| 工具集过小，误选/注入未压测 | 仅 2 个工具；未测知识问答工具混入、提示注入、模型输出夹带指令 | Stage 2 增加负面样例与更大候选工具集的误选测试；最终事实仍由程序渲染 |
| 延迟成本 | 模型请求 4.3–13.8 s（CPU），固定流程 <1 ms | 动态路由默认关闭/按需选择；UI 展示模式与耗时；设超时并允许随时回退固定流程 |
| 真实 MCP 未验证 | 本轮仅评估，无 MCP 客户端/服务端 | 先完成本地工具路由生产验收，再单独进行 MCP 适配验证（见第 8 节） |

### 7.3 Stage 2 最小范围与验证门槛（建议）

最小范围：

- 仅 `expense` 场景；复用 `lab/scenarios.py::expense` 与 `rag/policy.py::limit`；最多 2 个只读工具（可先精简为 1 个 `calculate_reimbursement`，若保留 2 个则统计冗余调用）。
- 模型一次输出 JSON 计划（最多 3 个调用）+ 严格 schema 校验 + 固定流程回退；不引入 LangGraph、外部服务或新依赖。
- Store 接入：复用 `Actor`/`Store.run` 权限、`owner_id`、`request_key`、`steps` 与审计哈希链；在 Stage 2 设计稿中明确 `runs.mode` 扩展或复用方案、`audit.ACTIONS` 白名单与 `tool.select`/`tool.result`/`tool.deny` 事件 detail；模型调用不占写事务。
- UI 展示路由模式、工具调用/参数、回退警告与耗时；保留固定流程入口；人工复核/退回统计口径落地。

验证门槛（进入 Stage 3 前由 Stage 2 设计评审确认）：

1. 离线测试覆盖 11 类校验/注入失败分支、权限拒绝（reviewer 不可执行、operator 仅本人、admin 可见）、回退固定流程与固定流程失败 `needs_input`、审计链通过/篡改检测。
2. 真实模型基线：固定样例集（至少 2 个正常 + 2 个边界，规划任务数明确）逐项记录模型/参数/环境/耗时/调用次数；正常任务事实/草稿/引用与固定流程一致；边界任务必须 `needs_input` 或回退且无编造；失败样本原样保留。
3. 全量 `pytest` 不回归，固定流程输出不因路由改动而改变；`scripts/demo.py` 与既有 V1/V1.1 验证命令通过（Coordinator 执行）。
4. 若真实模型多次出现非 JSON/越界参数/工具误选且回退率过高，收缩为“固定步骤 + 模型仅填受限参数/规则模板”再评估，不强行推广。

## 8. MCP 最小评估（本轮未实现、未验证）

> **⚠️ 明确未执行：** 本轮没有启动/调用任何 MCP 服务、客户端或适配器，也未引入 MCP SDK。以下仅为候选评估与后续计划。

### 8.1 候选工具

| 候选 | 适配收益 | 风险/成本 | 权限与审计注意点 | 传输安全注意点 |
|---|---|---|---|---|
| `lookup_travel_policy`（优先候选） | 纯函数、无文件路径/网络参数、schema 极小；适合验证 MCP 协议握手、工具发现与参数校验 | 进程边界增加调用开销与失败面；本地进程内调用已足够快 | 仍需在调用前做 `can_execute(actor)`；MCP 服务端不持有 Actor/DB 权限；调用与结果都写 `tool.*` 审计 | 优先本机 stdio；若用本地 HTTP，只绑定 `127.0.0.1`，不暴露公网；当前无 TLS，不能当远程服务 |
| `search_docs`（备选） | 解耦 Chroma/Embedding 与检索实现，未来可供其他客户端复用 | 依赖索引、Embedding 模型与文件目录；延迟更高；结果需逐条检查来源与距离；误把检索文本当指令的提示注入风险 | 工具只读；索引重建/回切仍仅 admin；检索参数 `top_k` 限范围；引用快照保存；审计记录查询参数与命中来源 | 同上；限制返回片段长度与数量；不把文档内容回传给不可信外部端 |

### 8.2 结论与后续真实 MCP 验证计划

- 推荐在 V2 本地工具路由生产验收后，**先为 `lookup_travel_policy` 做一个本机 stdio MCP 适配**作为最小协议验证；`search_docs` 作为第二阶段候选。
- 真实验证前必须补齐：MCP 客户端/服务端契约测试（离线、假服务）、工具发现与 schema 一致性、超时/断连/重复调用、参数校验拒绝、权限前置与审计事件、无外部网络约束、进程沙箱与只读文件边界。
- 本轮未实现/未验证项：任何 MCP 客户端、MCP 服务端、MCP 传输（stdio/HTTP）、外部工具发现、MCP 权限模型与 MCP 安全测试。

## 9. 检查清单与未执行项/阻塞

### 9.1 检查清单

- [x] 目标、范围与非目标明确（本机单进程、保留固定流程、模型仅选工具/填参、程序事实、MCP 仅评估）。
- [x] 首个场景选 `expense` 并给出固定流程输入输出与动态同输入输出对照。
- [x] 2 个本地只读工具的 name、用途、JSON schema、只读边界、来源、权限/审计约束、步骤/超时限制与输出结构。
- [x] 未知工具、缺参、类型错、额外参数、非 JSON、超时、工具失败、循环/超步数的处理与回退策略。
- [x] 权限与审计衔接设计（复用 Actor/Store、只追加哈希链、trace 字段、模型不可绕过程序计算/审计），未改生产代码。
- [x] 固定 vs 动态指标口径与报告头要求（版本/样例/模型参数/环境/样本数/未完成数/分母/故障不计成功）。
- [x] 原型使用项目 `.venv`、隔离 `LAB_HOME`/索引目录，仅本机 Ollama；真实模型 4 个任务 + 注入用例 11 项 + 原始 `results.json`。
- [x] 固定/动态同正常任务对照；边界任务真实调用；失败与冗余如实记录；1 轮迭代未篡改结果。
- [x] 可行性结论（中高）、风险与收缩方案、是否建议进入 Stage 2、Stage 2 最小范围与门槛。
- [x] MCP 候选评估、收益/风险/权限/传输安全与后续计划，并明确未实现/未验证。
- [x] 未修改生产代码/测试/其他 docs；`git status --short` 仅新增本文件（原型在 ignored `temp/`）。

### 9.2 未执行项与已知限制

| 项 | 状态/说明 |
|---|---|
| `qwen2.5:7b` 真实调用 | 未执行（本轮仅 `qwen2.5:3b`） |
| Ollama `format=json` 模式 | 未执行（本轮与现有 client 一致不设 `format`） |
| 多轮工具结果回填/迭代路由 | 未实现/未验证（原型为单次 JSON 计划） |
| 知识问答（`knowledge`）动态路由 | 未执行（本轮仅 `expense`） |
| 生产代码/Store/UI 接入与 pytest 全量回归 | 未执行（本工作流只到 Stage 1；Coordinator 执行） |
| 真实 MCP 协议/服务端/客户端 | 未实现/未验证 |
| 权限拒绝生产路径与审计事件白名单扩展 | 仅设计说明；原型只在临时库演示哈希链 |
| 真实模型非 JSON/超时样本 | 本轮 4 次真实调用未出现；由注入用例覆盖校验分支，不代表真实分布 |
| 浏览器/Streamlit UI 验证 | 未执行（无 UI 改动） |
| 人工修订量统计 | 未执行（无 UI 会话数据） |

### 9.3 阻塞与待决（供 Stage 2 设计确认）

1. `runs.mode` CHECK 约束是否新增 `tool_route`（或复用 `local_model`）及对应迁移方案。
2. `audit.ACTIONS` 白名单与 `tool.select`/`tool.result`/`tool.deny` 事件字段最终定义。
3. 首场景是否保留 2 个工具（接受并统计冗余调用）或精简为 1 个 `calculate_reimbursement`。
4. 工具超时的生产实现（纯函数 + 截止时间检查，或进程隔离）与模型超时/重试策略（是否允许 1 次格式修复重试及审计）。
5. 是否在 Stage 2 同步启用 `format=json` 做对照实验；样本量与验收阈值在 Stage 2 设计评审确认。

无外部阻塞；本机 Ollama 服务可用，原型与文档均可复现。
