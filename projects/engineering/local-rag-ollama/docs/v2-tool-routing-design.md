# V2 工具路由 · Stage 2 设计评审稿（复核修订版）

状态：Stage 2 设计评审稿（已按独立复核 B-1/M-1～M-8/m-1～m-14 修订；未进入 Stage 3，未修改生产代码/测试/其他文档，未提交）。  
分支：`feature/agent-v2-tool-routing`；当前 HEAD `8f6fd47`；CI 基线 `0efd3f8`；基线 `main` `9d8a9a9`。  
需求依据：[`v2-tool-routing-scope.md`](v2-tool-routing-scope.md)（Stage 1 已确认），并结合 [`roadmap.md`](roadmap.md)、[`business-agent-scope.md`](business-agent-scope.md)、[`v1-architecture.md`](v1-architecture.md)、[`v1-risk-review.md`](v1-risk-review.md) 与 V1.1 [`multiuser-audit-design.md`](multiuser-audit-design.md)。

## 1. 目标、范围、非目标与已确认决策

### 1.1 目标与范围

在本机单进程 Streamlit + SQLite 演示中，为 `expense` 场景增加一个**可选的**“模型工具路由”路径：先以固定流程同口径校验输入并计算事实基准；本地模型只输出受限 JSON 计划（工具名 + 参数），程序严格 schema 校验后执行白名单内只读工具，渲染后必须与固定流程基准的 `facts/draft/citations` **逐字段精确一致**；任何输入非法、校验失败、工具失败、超时、超步数、循环或事实不一致都回退到 V1 固定流程，固定流程也不能处理时明确 `needs_input`，不编造金额。固定流程继续是默认路径且输出/步骤/审计完全不变。

### 1.2 非目标

- 不引入 LangGraph、外部 MCP 服务、外部 API、远程模型、新依赖；只访问本机 Ollama（`127.0.0.1`/`localhost`/`::1`）与本地 SQLite/Chroma；本功能不调用 Chroma/Embedding。
- 不扩展到 `expense` 以外场景；不做写工具、跨场景自动路由、多 Agent 委派、多轮工具结果回填、V3 记忆、SSO/LDAP、多进程或 TLS。
- 不让模型生成或覆盖最终金额、草稿、引用；模型解释文字一律忽略；不把模型输出写入事实。
- 不修改 V1/V1.1 已冻结的数据契约、场景纯函数与既有 153 项测试语义。
- MCP 本轮不实现：仅在 `lab/tools.py` 注册表边界预留未来适配契约（见 3.2），不引入 MCP SDK、子进程、stdio/HTTP 或服务发现。

### 1.3 已确认硬约束（不再推翻）

| # | 约束 |
|---|---|
| C1 | 本机单进程演示；仅本机 Ollama + 本地 Chroma；不调外部 API；不引入新依赖/框架/MCP 服务。 |
| C2 | 首个场景仅 `expense`；1–2 个本地只读工具；模型只输出 JSON 计划；程序严格校验、执行、生成事实与引用；模型不能改写计算事实。 |
| C3 | 校验失败/工具失败/超时/超步数/循环等必须回退固定流程；固定流程也失败时明确 `needs_input`，不编造。 |
| C4 | 复用 V1.1 `Actor`/Store 权限、`owner_id`、`request_key`、`steps`、只追加审计哈希链；reviewer 不可执行，operator 仅本人，admin 含 legacy 规则不变。 |
| C5 | 若采样不稳定，收缩为“固定步骤 + 模型仅填受限参数/规则模板”，固定流程保留默认/回退路径。 |
| C6 | 原型证据（本机 ignored 位置，不作为可跟踪文档链接）：仓库根 `temp/v2-prototype/prototype.py` 与 `results.json` 已确认存在；`qwen2.5:3b` 4/4 合法 JSON、正常任务事实/草稿/引用与固定流程一致、边界任务非法枚举/负数被拦截、注入用例 11/11 通过、临时审计哈希链通过。 |

### 1.4 本设计推荐决策（默认值，评审可逐项确认）

| # | 决策 | 推荐值 | 简要理由 |
|---|---|---|---|
| D1 | 工具集 | **仅暴露 1 个工具** `calculate_reimbursement` | 该工具已包含 `limit()` 查询与条款；原型 2/2 正常任务冗余调用 `lookup_travel_policy`。精简后最小且唯一调用即成功，减少误选/延迟/审计噪声；注册表保留扩展能力。 |
| D2 | `runs.mode` | **复用 `local_model`**，用 `runs.config_json.route="tool_route"` 区分 | 无需修改 SQLite CHECK/触发器、无需 v3 迁移与旧库风险；模型调用语义真实。不新增 `docs/v3-storage.sql`。 |
| D3 | 模型 JSON 模式 | **默认启用 Ollama `format="json"`** | 降低非 JSON 语法风险且不约束业务 schema（严格校验仍在）；Stage 4 做 `format_json=true/false` 同题对照并记录。 |
| D4 | 格式修复重试 | **最多 1 次**，仅对 `non_json` / `invalid_format` 重试；`model_calls <= 2` | 语义/越界/未知工具/循环不重试；每次模型请求计入 `model_calls` 与 trace；重试消息固定截断。 |
| D5 | 超时 | 工具单次 3000ms（非阻塞 future + `shutdown(wait=False)`）；模型 HTTP `(连接 5s, 读取 240s)`；无网络自动重连 | 工具为纯内存短函数；超时不阻塞调用方；记录“后台线程不可强杀”限制。 |
| D6 | 审计 | 扩展 `audit.ACTIONS` 增加 `tool.select`/`tool.result`/`tool.deny`；仅 `route=="tool_route"` 扩展 `run.start`/`run.finish` detail；不新增表/列 | 固定流程 V1.1 输出/步骤/审计完全不变；复用只追加哈希链与事务边界。 |
| D7 | UI 默认 | 固定流程默认；`expense` 页新增可选“模型工具路由”单选 | 固定流程仍是默认与回退路径，避免无意增加 4–14s 延迟；其他场景界面不变。 |
| D8 | 响应大小 | 模型响应正文上限 **8192 UTF-8 字节**；HTTP 体上限 32768 字节；`num_predict=512` | 防止模型输出膨胀/异常长文本进入 trace 或审计；按 UTF-8 字符边界截断保存；超出记 `response_too_large` 并回退。 |

## 2. 数据模型与迁移方案

### 2.1 `runs.mode` 方案对比与最终推荐

| 方案 | 做法 | 优点 | 缺点/风险 | 结论 |
|---|---|---|---|---|
| A 复用 `local_model` | `runs.mode='local_model'`；`runs.config_json` 增加 `route:"tool_route"`、`route_version:"2"` 及路由参数；`output_json`/`steps`/审计 detail 记录路由结果 | 零 DDL、零迁移、旧 V2 库直接兼容；不影响 153 项回归与现有 CHECK/触发器；失败面小 | `mode` 与 `knowledge` 本地模型模式同名；需在 `runs.config_json`、audit、UI 显式读 `route` 区分；未来若要数据库级独立枚举需再做 v3 迁移 | **推荐** |
| B 新增 `tool_route` | 新增 `docs/v3-storage.sql`，`user_version=3`，重建 `runs` 表改 CHECK 并保留索引/触发器/外键；迁移 v2→v3、v1→v2→v3 | `mode` 自描述，查询/约束更清晰 | SQLite 改 CHECK 需重建 `runs` 表；`runs` 被 `steps/revisions/tasks` 外键引用，重建需关闭 FK、复制、校验、重建索引与 4 个触发器；增加迁移失败/旧库兼容/CI 风险；本机演示收益有限 | 不采用 |

**最终推荐：方案 A（复用 `local_model`）**。`Store.run` 的 `mode` 仍只写 `rules` 或 `local_model`；仅 `route=="tool_route"` 时在 `runs.config_json` 中显式保存（`model` 为**请求模型名**，响应实际模型信息仅记 `model_raw`/trace）：

```json
{
  "version": "1.0",
  "dataset": "sample-v1",
  "route": "tool_route",
  "route_version": "2",
  "model": "qwen2.5:3b",
  "top_k": 4,
  "threshold": 0.5,
  "embedding": "bge-m3",
  "temperature": 0.2,
  "format_json": true,
  "max_steps": 3,
  "max_model_calls": 2,
  "tool_timeout_ms": 3000,
  "max_response_bytes": 8192,
  "sources": []
}
```

非工具路由（`route=="fixed"`，含 `knowledge` 的 `local_model` 模式）的 `runs.config_json` 保持现有字段与值（`version`/`dataset`/`threshold` 等），**不新增 `route`**；UI 以 `config.get("route") == "tool_route"` 判定工具路由，不能以 `mode` 判断。

### 2.2 迁移步骤、事务与旧库兼容

**推荐方案无需数据库迁移，也不新增 `docs/v3-storage.sql`。**

- `Store.__init__` 版本逻辑保持：`user_version=0` 空库用 [`v2-storage.sql`](v2-storage.sql) 建库；`1` 执行既有 V1→V2 单事务迁移；`2` 直接启动恢复；其他版本停止写入并抛 `ValueError`。
- 现有 V2 库（含 V1 迁移来的 legacy 记录、审计链、steps、revisions、tasks）打开时：**无遗留 running 记录时不改写任何行、不新增审计**；若存在 `status='running'` 记录，则按 V1.1 启动恢复将其改为 `interrupted`、`error='上次执行中断'`、写 `finished_at`，并在同事务追加 `system.recover` 审计；不新增 `system.migrate`，`user_version` 仍为 2；旧记录与新工具路由记录共存。
- 旧库中 `mode` 仍只能为 `rules`/`local_model`，新工具路由记录写 `local_model`，不触发 CHECK/触发器；`run_update_guard` 仍禁止修改 `mode/config_json/owner_id` 等列。
- 单事务/回滚：本方案无 schema 变更，不存在迁移事务；工具路由沿用 `Store.run` 的“启动事务 + 最终事务”，最终事务任一步失败整体回滚（steps/终态/tool.select/tool.result/run.finish 同回滚），详见 3.5。
- 兼容测试：旧 V2 临时库（含 legacy 运行/步骤/修订/任务/审计）无 running 时由新代码打开后数据保留、无新审计；有 running 时只产生一次 `system.recover` + interrupted；审计链 `verify_chain` 通过；未知版本仍拒绝且无写入。若未来改选方案 B，才需补齐 v3 单事务迁移失败回滚与 v1→v2→v3 测试（不属本轮默认范围）。

### 2.3 工具路由存储落点（不新增表/列）

| 位置 | 存储内容（仅 `route=="tool_route"` 扩展；固定流程保持 V1.1 原样） | 约束/说明 |
|---|---|---|
| `runs.mode` | `"local_model"`（工具路由时） | 沿用既有 CHECK；固定流程 `rules`，知识问答原有模型模式仍 `local_model` 且无 `config.route`。 |
| `runs.config_json` | 2.1 的 `route/route_version/model/temperature/format_json/max_steps/max_model_calls/tool_timeout_ms/max_response_bytes`；`model` 为请求模型名 | `config_json` 在 `run_update_guard` 中不可变；响应实际模型名/`eval_count`/`done_reason` 仅存 `model_raw`/trace。 |
| `runs.output_json` | 仅工具路由：`draft/facts/citations/warnings` + `route:"tool_route"/route_version/fallback_used/fallback_reason/model_calls/tool_calls/tool_result/trace/model_raw/elapsed_ms`（`status=needs_input/failed` 且 `output=None` 时仍为 NULL） | 固定流程输出对象不含上述路由字段；`review` 时必非空；`model_raw` 每次最多 8192 字节正文（截断至字符边界），超限存截断标记/字节数。 |
| `steps` | 见下方 2.3.1 四类情形表 | 所有列满足既有 `NOT NULL`/`CHECK(json_valid)`/`elapsed_ms>=0`，`seq` 从 1 连续递增。 |
| `audit_log` | `tool.select`、`tool.result`、`tool.deny`；仅工具路由的 `run.start`/`run.finish` detail 增补 | 固定流程事件 detail 与 V1.1 完全一致；表结构/触发器/哈希链算法不变。 |

`audit_log` 不保存完整草稿/完整复核意见/模型原文；`model_raw`/trace 只保存在 `output_json` 或 `route.trace` step。

#### 2.3.1 `steps` 落点四类情形（M-1）

| 情形 | `seq` / `tool` | `args_json` | `result_json` | `elapsed_ms` | `output_json` 与备注 |
|---|---|---|---|---|---|
| ① 成功（输入预校验通过、计划合法、工具执行成功、渲染与固定基准逐字段一致） | `1..n`（当前唯一工具 n=1），`tool="tool.calculate_reimbursement"` | 校验后的工具参数字典（原始 JSON 对象） | 工具原始返回（含 `cap/approved/excess/total/clause/source`） | 该次工具调用耗时，非负整数毫秒 | `output_json` 非空，含全部路由字段与 trace；无 `route.plan`/`route.trace` 行。 |
| ② 计划校验失败（模型错误/非 JSON/非法计划/`empty_tool_calls` 等无工具执行）+ 回退固定流程成功 | `seq=1`，`tool="route.plan"`（仅此 1 行） | 原始输入 `payload` 对象 | `{"validation_error":{"code","message","path"}或null,"fallback_reason":...,"warnings":[...]}` | 路由总耗时（含模型/回退），非负整数毫秒 | `output_json` 非空（固定结果 + 路由字段/trace）；**不写 `route.trace`**（trace 已在 `output_json`）；`empty_tool_calls` 视为合规空计划也走此行。 |
| ③ 输入预校验失败或计划校验失败 + 回退固定流程失败（`needs_input`/`failed`，`output=None`） | `seq=1`，**仅一行** `tool="route.trace"`；`route.plan` 被 `route.trace` 取代，不并存 | 原始输入 `payload` 对象 | 见 2.3.2 `route.trace.result_json`（含 `validation_error`/`input_invalid`、`error`、`fallback_reason`、有界 trace 等） | 路由总耗时，非负整数毫秒 | `output_json IS NULL`，`runs.error` 为固定流程/输入错误消息；`route.trace` 单行同时承担 plan 与 trace 留档。 |
| ④ 工具执行失败 / `incomplete_facts` / `inconsistent_facts` | 已实际执行的调用逐行 `seq=1..n`：`tool="tool.<name>"`；失败的调用也占一行，`result_json={"error_code","message"}`（成功调用为工具结果）。若 `inconsistent_facts` 则工具本身成功，行为正常结果 | 每次调用校验后的参数字典 | 成功调用为工具返回；失败调用为 `{"error_code":"tool_timeout"或"tool_error","message":...}` | 各调用耗时，非负整数毫秒 | 若回退固定流程成功（`output_json` 非空）：只写工具行，不写 `route.trace`（trace 在 `output_json`）。若固定流程也失败（`output=None`）：在工具行后追加 `seq=n+1` 的 `tool="route.trace"` 一行，其 `args_json=payload`、`result_json` 见 2.3.2、`elapsed_ms=路由总耗时`。 |

补充规则：任何 `tool_route` run 至少 1 行 `steps`；`route.plan` 与 `route.trace` **永不共存**（输出为空时一律只写 `route.trace`；输出非空且无工具执行时只写 `route.plan`）；成功和失败工具调用按实际执行顺序有唯一连续 `seq`；不会出现不合法 JSON 或负耗时。

#### 2.3.2 `route.trace.result_json` 有界内容（m-5）

```json
{
  "route": "tool_route",
  "route_version": "2",
  "status": "needs_input",
  "error": "原始输入错误消息（截断<=300字符）或null",
  "fallback_used": true,
  "fallback_reason": "input_invalid",
  "warnings": ["最多5条，每条第<=500字符"],
  "validation_error": {"code": "...", "message": "...", "path": "..."},
  "model_calls": 0,
  "tool_calls": [],
  "tool_result": [],
  "trace": ["最多20个路由事件；每事件仅保留白名单字段"],
  "model_raw": [
    {"attempt": 1, "content": "按UTF-8字符边界截断至<=8192字节", "truncated": false, "bytes": 120, "elapsed_ms": 100, "eval_count": 10, "done_reason": "stop", "format_json": true, "response_model": "qwen2.5:3b"}
  ],
  "elapsed_ms": 100
}
```

`model_raw` 最多 2 条（`model_calls<=2`）；`tool_calls`/`tool_result` 最多 3 条（实际唯一工具最多 1 条执行 + 失败尝试）；`trace` 事件数有界（≤20），不存完整草稿/审计 detail/数据库信息；所有字符串按上述上限截断，`result_json` 总量目标 ≤ 32KB。`tool="route.plan"` 的 `result_json` 使用同一结构但省略 `model_raw`/`trace` 重复大字段（仅保留 `validation_error/fallback_reason/warnings`），因为 `output_json` 已含完整 trace。

### 2.4 审计事件与 detail 定义

在 `lab/audit.py` 新增常量并加入 `ACTIONS` 白名单：`TOOL_SELECT = "tool.select"`、`TOOL_RESULT = "tool.result"`、`TOOL_DENY = "tool.deny"`。**仅 `route=="tool_route"`** 扩展 `run.start`/`run.finish` detail；固定流程事件 detail 与 V1.1 完全一致（M-2）：

| action | outcome | detail 字段（有界，不含完整草稿/完整意见/模型原文/密钥） | 提交时机 |
|---|---|---|---|
| `run.start`（固定流程不变；工具路由扩展） | allow | 既有 `run_id, scenario, parent_id, mode`；工具路由**追加** `route:"tool_route"` | 启动事务 1，与插入 running 同事务。 |
| `tool.select` | allow | `run_id, step, name, arguments, call_count(=已选择序号), model_calls` | 仅已成功执行完成的调用（失败调用不写，由 `tool.deny` 代表）；**统一在最终事务 2** 与 steps、`run.finish` 同提交（M-3）。 |
| `tool.result` | allow | `run_id, step, name, ok=true, elapsed_ms, facts_summary`（仅 `cap/approved/excess`；失败无此事件） | 同上，最终事务 2，位于对应 `tool.select` 之后。 |
| `tool.deny` | deny | `run_id, error_code, path, call_count, model_calls, fallback_reason`（`path` 截断至 128 字符；不存原始模型文本/draft） | 任何路由拒绝/失败时，**唯一使用独立短事务**在最终事务前提交；最终事务回滚仍保留该条；每条 run 最多 1 条 `tool.deny`（首个失败原因）。 |
| `run.finish`（固定流程不变；工具路由扩展） | allow | 既有 `run_id, status, error, citations`；工具路由**追加** `route:"tool_route", fallback_used, fallback_reason, tool_call_count, model_calls, elapsed_ms` | 最终事务 2，与 steps、`runs` 终态、`output_json` 同提交。 |

`tool.deny` 的 `error_code` 取值：`input_invalid`、`fixed_error`、`non_json`、`invalid_format`、`unknown_tool`、`missing_argument`、`invalid_type`、`extra_argument`、`enum_violation`、`range_violation`、`decimal_places`、`length_violation`、`max_steps_exceeded`、`loop_detected`、`repeated_tool`、`response_too_large`、`model_timeout`、`model_unavailable`、`model_error`、`tool_timeout`、`tool_error`、`incomplete_facts`、`inconsistent_facts`。`empty_tool_calls` 是**合规空计划边界行为**（m-4）：记入 `fallback_reason` 与 `run.finish`/trace/warnings，但**不写 `tool.deny`**；它与“模型提交非法参数被校验拦截并写 `tool.deny`”分开统计。`fallback_reason` 一般等于错误码；固定流程回退后的最终状态写入 `run.finish`。

### 2.5 冻结文件与新增/修改文件

**不得修改的 V1/V1.1 冻结文件**（本设计及 Stage 3 默认均不改）：

- 数据契约与检查：`docs/v1-storage.sql`、`docs/v2-storage.sql`、`docs/check_v1_storage.py`、`docs/check_v1_policy.py`、`docs/v1-architecture.md`、`docs/v1-risk-review.md`、`docs/v1-verification.md`、`docs/multiuser-audit-scope.md`、`docs/multiuser-audit-design.md`、`docs/multiuser-audit-verification.md`、`docs/v2-tool-routing-scope.md`、`docs/roadmap.md`、`docs/business-agent-scope.md`、`CLAUDE.md`、`README.md`、`requirements.txt`。
- 现有实现：`rag/*`（`config.py`/`documents.py`/`index.py`/`ingest.py`/`ollama_client.py`/`policy.py`/`qa.py`/`query.py`）、`lab/auth.py`、`lab/permissions.py`、`lab/scenarios.py`、`lab/catalog.py`、`lab/links.py`、`scripts/demo.py`、`scripts/setup.sh`、`.streamlit/config.toml`、`.gitignore`、仓库根 `.github/workflows/ci.yml`。
- 既有测试：`tests/conftest.py`、`tests/test_rag.py`、`tests/test_v1.py`、`tests/test_lab.py`、`tests/test_auth.py`、`tests/test_permissions.py`、`tests/test_audit.py`、`tests/test_storage_v2.py`、`tests/test_store_security.py`、`tests/test_workbench.py`、`tests/test_workbench_v2.py`（保持 153 项原样通过）。

**允许修改的现有文件**：`lab/audit.py`、`lab/store.py`、`app.py`。  
**拟新增文件**：`lab/tools.py`、`lab/router.py`、`tests/test_tools.py`、`tests/test_router.py`、`tests/test_store_routing.py`、`tests/test_workbench_routing.py`、`scripts/verify_tool_route.py`；Stage 4 验证记录 `docs/v2-tool-routing-verification.md`（拟新增，延后）。  
**不新增**：`docs/v3-storage.sql`、新数据库表/列、新依赖。

## 3. 模块与接口设计

### 3.1 依赖方向

```text
app.py
  └─ lab/store.py ──┬─ lab/router.py ──┬─ lab/tools.py ── rag/policy.py
                    │                  ├─ lab/scenarios.py（固定基准/回退）
                    │                  └─ requests（本机 Ollama /api/chat）
                    ├─ lab/audit.py ── lab/permissions.py
                    ├─ lab/auth.py
                    └─ lab/scenarios.py / rag.qa
```

- `lab/tools.py`、`lab/router.py` **不得导入** `app`、Streamlit、`sqlite3`、`lab/store.py`、`lab/auth.py`、`lab/audit.py`、`lab/permissions.py`，不接收 `Actor` 或数据库连接；模型只接触 `messages` 文本，工具只接触校验后的参数字典。
- `app.py` 只通过 `Store.run(..., route=...)` 与 `Store.get` 展示，不直接调用 `router`/工具函数。
- `rag/*` 保持冻结；`router.call_local_model` 复用 `Settings` 与现有依赖 `requests`，不修改 `rag/ollama_client.py`。

### 3.2 `lab/tools.py`（拟新增）

职责：工具白名单注册表、JSON schema 定义与严格参数校验、计划解析（含非有限数拒绝）、非阻塞超时执行、程序事实渲染与规范化；纯同步、无 I/O（除 `rag.policy.limit` 读取本机 `sample_docs/差旅报销制度.md`）、无数据库/网络。

```python
from types import MappingProxyType

MAX_STEPS = 3
MAX_CALLS_PER_TOOL = 1
MAX_RESPONSE_BYTES = 8192
TOOL_TIMEOUT_MS = 3000
POLICY_SOURCE = "差旅报销制度.md"
CITY_ENUM = ("北京", "上海", "广州", "深圳", "南京", "杭州", "成都", "苏州", "武汉")
ROLE_ENUM = ("普通员工", "部门负责人")
SCHEMAS: dict[str, dict] = {
    "calculate_reimbursement": {
        "type": "object",
        "description": "按差旅制度核算逐夜住宿报销：输入城市、职级和逐夜金额列表，返回限额、限额内合计与超额。",
        "additionalProperties": False,
        "required": ["city", "role", "nightly_amounts"],
        "properties": {
            "city": {"type": "string", "description": "出差城市（制度登记城市）", "enum": CITY_ENUM},
            "role": {"type": "string", "description": "员工职级", "enum": ROLE_ENUM},
            "nightly_amounts": {
                "type": "array", "description": "逐夜住宿金额（元）",
                "minItems": 1, "maxItems": 30,
                "items": {"type": "number", "minimum": 0, "maximum": 999999.99},
            },
        },
    }
}
TOOL_FUNCS = MappingProxyType({"calculate_reimbursement": calculate_reimbursement})

class ToolValidationError(Exception):
    def __init__(self, code: str, message: str, path: str = "$"): ...

class ToolTimeout(Exception): ...
class ToolError(Exception): ...

def validate_value(value, schema: dict, path: str = "$") -> None: ...
def parse_plan(raw: str | bytes, *, max_steps: int = MAX_STEPS,
               max_calls_per_tool: int = MAX_CALLS_PER_TOOL) -> list[dict]: ...
def execute_tool(name: str, arguments: dict, *, timeout_ms: int = TOOL_TIMEOUT_MS,
                 funcs=None) -> dict: ...
def calculate_reimbursement(city: str, role: str, nightly_amounts: list) -> dict: ...
def render_expense(results: list[dict]) -> dict | None: ...
```

- **唯一暴露工具** `calculate_reimbursement`：参数 `city`/`role` 枚举、`nightly_amounts` 1–30 项数值（拒绝 bool/string/NaN/Infinity），每项 0–999999.99、最多两位小数；内部调用 `rag.policy.limit(city, role)` + `Decimal(str(x))`，返回 `{"cap": int, "approved": str, "excess": str, "total": str, "clause": str, "source": "差旅报销制度.md"}`。`description` 为 schema 元数据（供提示词/说明），校验器忽略描述字段但保留在 `SCHEMAS`。计算口径与 `lab/scenarios.py::expense` 完全一致（`approved=sum(min(a, cap))`，`excess=sum(a)-approved`）。
- **Decimal 事实规范化（M-6）**：工具对金额做精确 Decimal 运算并用规范化字符串输出 `_decimal_str(d) = format(d.normalize(), "f")`，`-0` 归一为 `"0"`；`[600,400]` 与 `[600.0,400.0]` 均产出 `approved="900", excess="100"`，`150.25` 保留两位小数；`draft` 仍用 `:.2f` 渲染与固定模板一致；`facts/draft/citations` 与固定流程**逐字段精确字符串比较**（不做尾零归一化），因此固定输入字符串导致的 `"900.00"` 等差异会触发 `inconsistent_facts` 回退固定流程，最终输出严格采用固定流程结果。`Decimal(str(x))` 捕获 `decimal.InvalidOperation` 映射为 `invalid_type`。
- **注册表与 MCP 预留边界（m-9/m-12）**：`TOOL_FUNCS` 为不可变 `MappingProxyType`，校验/执行只按精确 `name` 查表，禁止动态导入、`eval/exec` 或按模型字段拼函数调用；未知工具直接 `unknown_tool`，不查找注册表外函数。未来 MCP 适配只能在 `lab/tools.py` 边界以 `{name, description, schema, read_only: True, handler}` 概念注册，复用本设计的 `SCHEMAS` 校验、白名单、超时、`tool.*` 审计与结果渲染契约；本轮不实现任何 MCP SDK/子进程/stdio/HTTP/外部工具发现，需另行设计评审。`execute_tool(funcs=...)` 的 `funcs` 仅用于测试替换已注册工具的实现；即使传入 `funcs`，`name` 必须仍在 `TOOL_FUNCS` 白名单内，否则抛 `ToolValidationError("unknown_tool")`，不能借 `funcs` 新增工具。`lookup_travel_policy` 不注册、不暴露给模型。
- **`parse_plan` 校验顺序（M-5/m-6）**：按 UTF-8 字节检查响应正文 `<=8192`（`bytes` 直接计字节；`str` 先 `encode("utf-8")`；超限先抛 `response_too_large`）→ 非空 → 去除单个外围 Markdown 代码围栏 → `json.loads(text, parse_constant=_reject_constant)`，`NaN`/`Infinity`/`-Infinity` 由 `parse_constant` 抛 ValueError 并映射为 `ToolValidationError("non_json", ..., "$")` → 顶层必须是仅含 `tool_calls` 的对象 → `tool_calls` 必须为 list → 调用数 `> max_steps` 先报 `max_steps_exceeded` → 每个调用必须且只能含 `name`/`arguments` → `name` 必须在 `SCHEMAS`（否则 `unknown_tool`）→ `arguments` 必须为 dict → `validate_value` 逐字段校验（number 必须 `math.isfinite(value)` 且 `Decimal(str(value))` 不抛 `InvalidOperation`，非有限数报 `range_violation`）→ 计算规范化签名 `name + "|" + canonical(arguments)`，完全重复先报 `loop_detected`，同工具超过 `max_calls_per_tool` 报 `repeated_tool` → 空计划 `empty_tool_calls`。所有失败抛 `ToolValidationError(code, message, path)`，不执行任何工具。
- 校验错误码覆盖：`non_json`、`invalid_format`、`unknown_tool`、`missing_argument`、`invalid_type`、`extra_argument`、`enum_violation`、`range_violation`、`decimal_places`、`length_violation`、`empty_tool_calls`、`max_steps_exceeded`、`loop_detected`、`repeated_tool`、`response_too_large`。`empty_tool_calls` 是合法 JSON 的合规空计划，不是非法参数；`NaN/Infinity` 归 `non_json`。
- **非阻塞超时执行（M-4）**：`execute_tool` 先确认 `name in TOOL_FUNCS`（`funcs` 也不能扩大白名单），取 `func = funcs[name] if funcs is not None else TOOL_FUNCS[name]`；创建 `executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="lab-tool")`（**不使用 `with`**，因 `__exit__` 会等待线程），`future = executor.submit(func, **arguments)`；`future.result(timeout=timeout_ms/1000)` 成功则 `executor.shutdown(wait=False)` 返回；超时 `except concurrent.futures.TimeoutError` → `future.cancel()` + `executor.shutdown(wait=False, cancel_futures=True)` → 抛 `ToolTimeout`（不等待后台线程）；工具 `ValueError`/其他异常包装为 `ToolError`（保留可读消息，同样 `shutdown(wait=False)`）。返回 `{"name","arguments","result","elapsed_ms"}`（`elapsed_ms` 非负整数毫秒）。注意后台线程无法强杀，超时后可能继续运行到返回；仅注册纯内存、无 I/O、无阻塞且 O(参数上限) 的有界函数，不接受外部/阻塞工具；测试用 5s sleep/50ms 超时断言 `execute_tool` 在 timeout+容差（<500ms）内返回。
- `render_expense(results)`：从已执行结果中取 `calculate_reimbursement`；缺失/不完整返回 `None`（触发 `incomplete_facts`）。草稿模板与 `scenarios.expense` 一致：`每晚上限 {cap} 元，限额内 {Decimal(approved):.2f} 元，超额 {Decimal(excess):.2f} 元。特殊情况需审批。`；引用 `[{"source": data["source"], "text": data["clause"]}]`；事实仅 `{"cap": data["cap"], "approved": data["approved"], "excess": data["excess"]}`，不采纳模型文本。

### 3.3 `lab/router.py`（拟新增）

职责：输入预校验与固定流程基准生成、构建受约束提示词、调用本机 Ollama（可注入 mock）、解析/校验计划、按序执行工具、渲染并与固定基准比对、失败回退固定流程并输出统一结果；不接触 Actor/DB/审计。

```python
ROUTE_VERSION = "2"
TEMPERATURE = 0.2
MODEL_TIMEOUT_S = 240
CONNECT_TIMEOUT_S = 5
NUM_PREDICT = 512
MAX_RESPONSE_BYTES = 8192
MAX_HTTP_BODY_BYTES = 32768
RETRY_ASSISTANT_RAW_BYTES = 512
RETRYABLE_CODES = frozenset({"non_json", "invalid_format"})

class ModelCallError(Exception):
    def __init__(self, code: str, message: str): ...  # model_timeout/model_unavailable/model_error

def build_messages(payload: dict) -> list[dict[str, str]]: ...
def call_local_model(messages, settings, model: str, *, format_json: bool = True,
                     timeout_s: int = MODEL_TIMEOUT_S) -> dict: ...
def route_expense(payload: dict, settings, model: str, *,
                  call_model=None, format_json: bool = True,
                  max_steps: int = 3, max_model_calls: int = 2,
                  tool_timeout_ms: int = 3000) -> dict: ...
```

- **本机 Ollama 硬隔离（M-8）**：`_validate_ollama_url(host)` 用 `urllib.parse.urlsplit` 精确校验：scheme 必须为 `http` 或 `https`；`hostname` 严格属于 `{"127.0.0.1", "localhost", "::1"}`（小写精确匹配，拒绝其他/空主机）；**拒绝用户名/密码（userinfo）、拒绝任何非空 path、拒绝 query、拒绝 fragment**。构造 `url = f"{scheme}://{netloc}/api/chat"`，只读取 `Settings.ollama_host`（默认/环境 `OLLAMA_HOST`），不允许额外自定义路径；非法 host/URL 返回 `ModelCallError("model_unavailable", ...)`。HTTP 使用 `session = requests.Session(); session.trust_env = False; session.proxies = {}`（禁用环境代理、`.netrc` 与任何代理配置），`session.post(url, json=payload, timeout=(5, 240), allow_redirects=False, stream=True, proxies={})`（显式无代理），绝不跟随重定向；3xx 响应一律 `ModelCallError("model_error", "不允许重定向")`，不发起第二请求；超时/连接失败按类型映射 `model_timeout`/`model_unavailable`；HTTP 非 2xx/响应体非法 JSON 为 `model_error`；一次请求一次计时，无自动网络重试/重连；`finally: session.close()`。测试 monkeypatch `requests.Session.post` 或环境 `HTTP_PROXY`/`HTTPS_PROXY` 变量，验证 URL 仅本机、`trust_env=False`、`proxies={}`、`allow_redirects=False`、代理不生效、3xx 不产生外发请求。
- **响应大小与流式读取（m-6）**：先检查响应头 `Content-Length`（若存在且 > `MAX_HTTP_BODY_BYTES=32768` 直接关闭响应并记 `response_too_large`/`model_error`）；随后以 `stream=True` 分块读取至多 `MAX_HTTP_BODY_BYTES+1` 字节，超过即中止记 `response_too_large`；按 UTF-8 严格解码（失败记 `model_error`），解析 Ollama 响应 JSON 取 `message.content`。`message.content` UTF-8 字节数 >8192 → `content_truncated` 截断至字符边界（不按字节硬切破坏 UTF-8），返回 `truncated=True, bytes=实际字节数`，router 记 `response_too_large` 并**不解析完整内容/不执行工具**；原始正文仅保存按 UTF-8 字符边界截断的 `<=8192` 字节内容。返回 `{"model","content","elapsed_ms","eval_count","done_reason","format_json","truncated","bytes"}`（`model` 为响应实际模型名，仅用于 `model_raw`/trace，不覆盖请求模型名）。绝不发送 Actor、用户、数据库或审计信息。
- `build_messages`：system 规则（只输出 `{"tool_calls":[...]}` JSON；最多 3 个调用、同一工具最多 1 次、禁止额外字段/解释文字；输入缺条件或越界时输出 `{"tool_calls":[]}`；工具仅下列只读 schema）；user 只包含任务说明、`payload` 的 `城市/职级/逐夜金额` 三个字段值（作为数据而非指令）与 `SCHEMAS` JSON（含 description）。payload 里的提示注入文本不会被拼接为指令；即使模型输出异常，也由严格校验/白名单/固定回退拦截。
- **输入预校验与固定流程事实基准（B-1）**：`route_expense` 开始先通过受控包装 `_fixed_expense(payload)` 调用 `lab.scenarios.execute("expense", payload)`（局部 import 避免循环），在任何模型调用之前完成：
  - 若抛 `ValueError`/`KeyError`/`TypeError`（火星、负数、三位小数、缺字段、空值等固定流程判定非法）：**不调用模型**（`model_calls=0`），返回 `status="needs_input"`, `output=None`, `error=str(exc)`（或受控错误消息）, `fallback_used=True`, `fallback_reason="input_invalid"`, `deny_info={"error_code":"input_invalid","path":"$","fallback_reason":"input_invalid"}`；trace：`route.start → tool.deny → route.fallback`，不生成任何金额。模型无法把非法输入“修正”为 `review`。
  - 若其他非预期异常：同样不调用模型，返回 `status="failed"`, `output=None`, `fallback_reason="fixed_error"`, `deny_info={"error_code":"fixed_error",...}`。
  - 成功：保存 `baseline`（固定流程输出，作为事实/草稿/引用唯一基准）供最终比对和回退使用，不在模型/工具中改写。
- **`route_expense` 流程**：
  1. 执行上述输入预校验；trace 追加 `route.start {scenario:"expense", model, format_json, max_steps}`，初始化 `model_calls=0, tool_calls=[], tool_result=[], model_raw=[], warnings=[]`。输入非法时按上条写入 trace `tool.deny {error_code,path}`、`route.fallback` 并返回（Store 另写审计）。
  2. 若 `model_calls < max_model_calls`：调用 `call_model`（默认 `call_local_model`，测试可注入），`model_calls += 1`；把结果摘要（`attempt, elapsed_ms, eval_count, done_reason, format_json, truncated, response_model`）与按 UTF-8 字符边界截断至 ≤8192 字节的正文写入 `model_raw`；trace 记 `model.call`。模型调用异常：trace 记 `model.error`，设置 `deny_info={error_code: exc.code, path:"$", fallback_reason: exc.code}`，trace 追加 `tool.deny {error_code, path:"$"}` 后直接回退，不重试。
  3. 检查响应 `truncated`/字节长度 → `response_too_large`（不重试）；`parse_plan` 失败：若 `code in RETRYABLE_CODES` 且 `model_calls < max_model_calls`，构造**合法角色序列**重试消息（m-13）：`[system, user, {"role":"assistant","content": _truncate_utf8(首次原始输出, 512)}, {"role":"user","content":"上一次输出不符合 JSON 格式要求（错误码：{code}）。请仅输出符合给定工具 schema 的 JSON 对象 {\"tool_calls\":[...]}，不要解释或 Markdown。"}]`（assistant 原文仅保留前 ≤512 UTF-8 字节且截断到字符边界，不携带数据库/权限/系统提示；role 仅 `system`/`user`/`assistant`），trace 记 `model.retry {attempt, code}` 后回到步骤 2；否则设置 `deny_info={error_code: code, path: exc.path, fallback_reason: code}`，trace 追加 `tool.deny {error_code: code, path: exc.path}` 后回退。`empty_tool_calls` 特殊：视为合规空计划，不设 `tool.deny` deny_info，只设 `fallback_reason="empty_tool_calls"`，trace 记 `route.fallback` 后回退固定流程（`fallback_used=True`）；若回退固定流程成功得 `review`，失败得 `needs_input`。
  4. 计划通过：trace 记 `tool.select`（含计划调用列表）；逐项检查累计步数（防运行时超步数）后调用 `execute_tool`，记录 `tool.call`；成功写 `tool_calls`（`step,name,arguments,status:"ok",elapsed_ms`）、`tool_result` 与 trace `tool.result`；失败（`ToolTimeout`/`ToolError`）写 `tool_calls` 项 `status:"error", error_code`、trace `tool.error`，设置 `deny_info={error_code, path:"$.tool_calls[i]", fallback_reason}` 并停止后续调用。任何 `deny_info` 设置时 trace 追加 `tool.deny {error_code, path}` 后进入回退。
  5. 渲染与一致性比对（B-1/M-6）：`render_expense(tool_results)` 为 `None` → `deny_info={error_code:"incomplete_facts", path:"$", fallback_reason:"incomplete_facts"}`；否则将渲染输出的 `facts`、`draft`、`citations` 与 `baseline` **逐字段精确比较**（Python 等值/JSON 字符串等值，含金额字符串尾零/精度差异），任一不等 → `deny_info={error_code:"inconsistent_facts", path:"$", fallback_reason:"inconsistent_facts"}`，trace 记 `tool.deny`，回退固定流程。仅当三者全部一致才成功：`output={draft,facts,citations,warnings:[]}`, `status="review"`, `error=None`。
  6. 回退：设置 `fallback_used=True`, `fallback_reason=<code>`，warnings 追加 `动态路由失败（{code}）：{message}；已回退固定流程`，trace 记 `route.fallback {reason_code, reason, to:"fixed_flow"}`；使用已计算的固定流程 `baseline`：成功则复制输出并将 warnings 附到 `output["warnings"]`、`status="review"`；`ValueError` → `status="needs_input"`, `output=None`, `error=str(exc)`；其他异常 → `status="failed"`, `output=None`。回退结果的事实/草稿/引用严格来自固定流程，不拼接模型文本。
  7. 计算总 `elapsed_ms`（整数毫秒，含模型/校验/工具/回退），返回统一结果（见 3.4）。`trace` 不写最终 `run.finish`，由 Store 在最终事务持久化时追加唯一 `run.finish` 事件（m-3）。模型调用次数始终以实际请求次数计（0/1/2），不因回退重置。
- **失败路径 trace 序列（m-3，统一事件名）**：
  - 成功：`route.start → model.call [→ model.retry → model.call] → tool.select → tool.call → tool.result`；Store 持久化追加 `run.finish`。
  - 输入非法：`route.start → tool.deny → route.fallback`；Store 追加 `run.finish`。
  - 模型错误：`route.start → model.call?（若已发出）→ model.error → tool.deny → route.fallback`；Store 追加 `run.finish`。
  - 计划校验失败/`empty_tool_calls`：`route.start → model.call [→ model.retry → model.call] → tool.deny（仅非法计划；empty_tool_calls 不写）→ route.fallback`；Store 追加 `run.finish`。
  - 工具失败/`incomplete_facts`/`inconsistent_facts`：`route.start → model.call → tool.select → tool.call → (tool.error 或 tool.result) → tool.deny → route.fallback`；Store 追加 `run.finish`。
- `format=json` 对照：默认 `format_json=True`；Stage 4 用 `scripts/verify_tool_route.py` 显式传 `--format-json true|false|both` 做同题 A/B，配置写入 `runs.config_json`，响应实际模式写入 `model_raw`；不在路由内部静默切换。

### 3.4 固定流程与动态路由共用输出/回退契约

`router.route_expense` 返回结构（固定流程回退时同样补齐路由字段；非工具固定流程不经过 router，保持 V1 输出/步骤/审计原样）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `route` | `"tool_route"` | 仅工具路由标识；固定流程不写入/不返回该字段，UI 以 `config.get("route") == "tool_route"` 判定。 |
| `status` | `review` / `needs_input` / `failed` | 最终状态；回退固定流程后取固定流程状态。 |
| `output` | `{draft,facts,citations,warnings}` 或 `null` | `facts` 只由程序工具/固定流程生成；动态成功必须与固定流程基准逐字段精确一致（`warnings` 在回退时追加警告）。 |
| `error` | str 或 null | 固定流程 `ValueError` 或失败消息；不编造金额。 |
| `fallback_used` | bool | 是否触发回退；直接成功为 `False`；`input_invalid` 也为 `True`。 |
| `fallback_reason` | str 或 null | 首个回退错误码；直接成功为 `None`。 |
| `model_calls` | int | 实际模型 HTTP 次数（0–2；非法输入为 0）。 |
| `tool_calls` | list | `[{step,name,arguments,status,elapsed_ms,error_code?}]`；成功/失败尝试均保留，最多 3。 |
| `tool_result` | list | `[{name,arguments,result,elapsed_ms}]`；仅成功执行的工具结果，最多 1（唯一工具每次 1 次）。 |
| `trace` | list | 事件：`route.start`、`model.call`、`model.retry`、`model.error`、`tool.select`、`tool.call`、`tool.result`、`tool.error`、`tool.deny`、`route.fallback`；**唯一最终事件 `run.finish` 由 Store 持久化时追加**。 |
| `model_raw` | list | 每次模型调用正文（≤8192 字节、字符边界截断）/截断标记/耗时/`eval_count`/`done_reason`/`response_model`；仅留档，不进入事实、草稿、引用、审计 detail。 |
| `elapsed_ms` | int | 端到端路由耗时（含回退）；Store 另存 run 总耗时于 step/`run.finish` detail。 |
| `deny_info` | dict 或 null | 内部字段：`{error_code, path, fallback_reason}`，Store 用于写 `tool.deny`；不进入事实。 |

存储到 `runs.output_json` 仅发生在 `route=="tool_route"`：将 `output` 的 `draft/facts/citations/warnings` 提升到顶层，并入 `route/route_version/fallback_used/fallback_reason/model_calls/tool_calls/tool_result/trace/model_raw/elapsed_ms`，保持 UI 现有 `out["draft"]`/`out["facts"]`/`out["citations"]`/`out["warnings"]` 兼容。`status=needs_input/failed` 且 `output=None` 时 `output_json=NULL`，trace 落在 `route.trace` step 的 `result_json`（2.3.2）。固定流程 `runs.output_json` 完全沿用 V1.1 `execute`/`rag.answer` 输出，不添加任何路由字段。

### 3.5 Store/Actor 权限与审计事务边界

- `Store.run` 新增关键字参数 `route="fixed"`（追加在末尾，保持既有位置参数兼容）：
  - `route not in ("fixed","tool_route")` 或 `route=="tool_route" and scenario!="expense"`：抛 `ValueError`，不创建 run、不写业务数据。
  - `route=="fixed"`（含 `model` 时仅 `knowledge` 的 `rag.answer`）：完全走现有逻辑，输出/步骤/`output_json`/`run.start`/`run.finish` 审计与 V1.1 逐字段一致，不新增 route 字段。
  - `route=="tool_route"`：`model` 为空时默认 `Settings().chat_model`；`runs.mode="local_model"`，`config` 按 2.1；调用 `router.route_expense(payload, settings, model, ...)`；不向 router 传入 `actor`、`db`、`store` 或任何审计对象。
- 权限复用（不新增旁路）：`Store.run` 事务 1 内继续按现有顺序执行 `_validate_actor`、`can_execute`（reviewer 拒绝并写 `access.deny`，不创建 run）、parent 可见性/`can_retry_parent`/同场景/非 running、links 可见性/`can_link_upstream`、`request_key` 查重（本人幂等返回原 run；他人/legacy 冲突 `access.deny` + `PermissionDenied`）。`owner_id=actor.id`；工具函数不接受 `owner_id`/`actor`，模型输出无法指定归属；`admin` 含 legacy、`operator` 仅本人、`reviewer` 非 legacy 只读/复核/导出规则全部沿用 [`multiuser-audit-design.md`](multiuser-audit-design.md)。
- **事务边界（M-3 对齐 Stage 1）**：
  1. **启动事务 1**（`BEGIN IMMEDIATE`）：上述鉴权/校验/查重 + 插入 running（含 mode/config）+ `run.start` 审计（仅工具路由 detail 追加 `route:"tool_route"`），同事务提交；拒绝回滚后独立短事务写 `access.deny`。
  2. **无写事务执行**：`router.route_expense` 执行输入预校验、模型调用、schema 校验、工具、一致性比对与回退；期间不持有 SQLite 写事务/锁；工具超时/失败也不写业务表。
  3. **仅 `tool.deny` 独立短事务**：若路由结果含 `deny_info`（除 `empty_tool_calls` 外），在最终事务之前打开独立连接 `BEGIN IMMEDIATE`，仅追加**一条** `tool.deny`（deny，detail 按 2.4），提交；不写 `tool.select`/`tool.result`。即使最终事务失败/回滚，该 `tool.deny` 仍保留以证明拒绝/失败原因；无 `deny_info` 时不写独立审计。
  4. **最终事务 2**（`BEGIN IMMEDIATE`）：插入 `steps`（严格按 2.3.1 四类表）、更新 `runs` 终态/`output_json`/`error`、追加**已成功完成调用**的 `tool.select`/`tool.result`（全部在此事务；失败调用不写 `tool.select`/`tool.result`，只由独立 `tool.deny` 与失败 step 代表）与 `run.finish`（仅工具路由含扩展 detail），并将 `run.finish` 事件追加到落库 trace，同事务提交。任一步失败整体回滚：`steps`、终态、`output_json`、所有 `tool.select`/`tool.result`、`run.finish` 全部回滚；只保留事务 1 的 `run.start` 与独立 `tool.deny`（无孤立 `tool.result`）；run 保持 `running`，重新打开 Store（或重启初始化）时按 V1.1 `_recover_running` 标 `interrupted`、`error='上次执行中断'` 并追加 `system.recover`。
  5. 长任务 TOCTOU：沿用 V1.1，启动时 actor 快照与 owner 固定；执行期间停用/改角色仍完成并写终态/审计；其他操作每次重查 DB。工具路由不增加任何可被 UI 伪造的越权入口；`record` 页对非本人/legacy/角色限制的按钮隐藏仍不是安全边界，Store 强制鉴权。
- 审计语义总结：路由拒绝/失败 → 独立 `tool.deny` + 最终事务 `run.finish`（`fallback_used=true`, `fallback_reason`）；成功 → `tool.select`/`tool.result` + `run.finish` 均最终事务；`empty_tool_calls` → 无 `tool.deny`，仅最终事务 `run.finish` 记 fallback；权限拒绝 → 既有 `access.deny` 独立短事务且不创建 run；`run.start` 始终在启动事务；所有事件共用 `audit.verify_chain` 校验。

## 4. 模型调用与提示词约束

| 项 | 设计值/做法 |
|---|---|
| 模型 | 默认 `Settings.chat_model`（默认 `qwen2.5:3b`）；UI 可填本地已拉取模型名（如 `qwen2.5:7b`），名称仅作为 Ollama `model` 字段，不拼接 shell/路径；`runs.config_json.model` 保存**请求模型名**，响应实际 `model` 仅写 `model_raw`/validate trace；不支持远程 endpoint。 |
| 参数 | `temperature=0.2`、`stream=False`、`format="json"`（默认启用；A/B 可关）、`options.num_predict=512`；请求载荷只含模型名、messages、options/format。 |
| 地址与网络隔离 | `urlsplit` 校验 scheme `http`/`https`、hostname 严格 `127.0.0.1`/`localhost`/`::1`，拒绝 userinfo/path/query/fragment；`requests.Session(trust_env=False)` + 空 `proxies`，`allow_redirects=False`，禁止代理/重定向外发；非法 URL/非本机 → `model_unavailable`，3xx → `model_error`；无外部 API、无文件上传、无 MCP。 |
| 超时与失败 | 连接超时 5s、读取超时 240s（`requests` timeout=(5,240)）；超时/连接失败/非 2xx/3xx/非法 JSON 分别映射 `model_timeout`/`model_unavailable`/`model_error`；不自动重连、不自动降级换模型，直接回退固定流程。 |
| 大小上限 | `Content-Length` 或流式读取超过 32768 字节 → `response_too_large`/`model_error`；`message.content` 超过 8192 UTF-8 字节 → 截断至字符边界、记 `response_too_large`、不解析执行；`model_raw` 最多 2 条 × 8KB。 |
| 解析 | 严格 `json.loads(..., parse_constant=_reject_constant)` 拒绝 NaN/Infinity/-Infinity → `non_json`；允许去除单个外围 ```` ```json ```` 围栏（沿用原型）；顶层只允许 `tool_calls`；调用项只允许 `name`/`arguments`；额外字段/重复/越界/类型错一律拒绝；按 UTF-8 字节校验长度。 |
| 格式修复重试 | 仅 `non_json`/`invalid_format` 且 `model_calls<2` 时重试 1 次；重试消息严格 `[system, user, assistant(前 512 UTF-8 字节、字符边界截断的首次原文), user(固定格式修正提示)]` 合法角色序列，不含数据库/权限/密钥信息；每次请求计 `model_calls` 并记 `model.retry` trace；语义错误、非法输入、未知工具、越界、循环、超步数、工具失败、模型网络失败均不重试。 |
| 降级 | 输入预校验失败直接 `needs_input` 不调模型；任何路由失败回退已计算的固定流程基准；固定流程也失败 → `needs_input`（`ValueError`）或 `failed`（其他异常），`output=None`，绝不生成猜测金额；回退警告写入 `warnings` 与 `run.finish` detail。 |
| 隔离 | 模型只能看到工具 schema 与当前任务输入文本；不能接触 `Actor`、SQLite、`audit` API、文件系统路径；不把系统提示/密钥/用户信息发给模型以外的任何服务；模型输出的 `tool_calls` 只是待校验数据。 |

## 5. UI 集成设计（`app.py`）

| 页面/区域 | 改动（保持既有核心标签与流程兼容） |
|---|---|
| 执行页 `edit()` | `expense` 场景在固定流程说明下新增单选“执行方式”：`固定流程`（默认，保持“固定流程 · 本地计算与模板草稿”提示）与 `模型工具路由（本地只读工具）`；选后者显示“对话模型”输入（默认 `settings.chat_model`、可编辑）与说明“仅本机只读工具，失败自动回退固定流程”；提交仍用“执行任务”按钮与同一 `request` 幂等键，调用 `db.run(..., route=route, model=model)`。其他场景与既有控件/标签不变；重试时通过 `db.get` 的 `config.get("route")` 默认沿用父任务路由选择（仍可切换，生成新 run）。reviewer 进入仍被 `can_execute` 拒绝并写 `access.deny`。 |
| 记录页 `record()` | **固定流程 UI 不变**（不新增 facts JSON、不显示路由面板）；仅当 `config.get("route") == "tool_route"` 时：标题 caption 显示 `模型工具路由（local_model）· 模型 <请求模型名> · 格式 JSON/文本 · 调用 模型 n / 工具 n · 耗时 … ms`；`fallback_used` 时醒目警告（同时保留 `out["warnings"]` 的 `st.warning`）；`原始结果`、`citations` 原展示保留，**仅在工具路由分支**新增事实 `st.json(row["output"]["facts"])`（只读程序事实）；新增可展开区“工具路由轨迹”：展示路由/模型/参数、`model_calls`、`tool_calls`（工具名、校验后参数、状态、耗时、结果）、`trace`、`model_raw`（截断展示，标注“仅留档，不参与事实”）；回退时展示 `fallback_reason` 与固定流程结果；`needs_input/failed` 无 `output_json` 时展示 `error` 与 `steps` 中 `route.trace`。在人工复核区域（所有 review 记录）新增只读“复核统计”：修订次数、`edit`/`accept`/`return` 计数、`note_present` 计数（由 `revisions` 派生，不写审计）。 |
| 复核/重试/导出 | 完全复用 V1.1：`can_revise_run`/`can_retry_parent`/`can_export_run` 与 `on_click` 导出审计逻辑不改；revisions 仍只编辑草稿，不改写原始 `output_json`/事实；JSON 导出保留 `revisions` 原始字段（`decision`/`note`/`actor_id`/`created_at`，可另加派生 `note_present` 视图字段，不写审计），工具路由导出包含 `output_json` 路由字段；Markdown 导出仍为选定草稿+来源；重试新建 run 并写新 `run.start`/`run.finish`。 |
| 历史/审计页 | **`Store.history()` 返回字段保持 V1.1 原样**（`id, owner_id, scenario, status, started_at`），不扩展 route/config；历史页**不读取 `config.route`、不新增路由标记**。审计页 action 筛选自动包含新增 `tool.select`/`tool.result`/`tool.deny`（来自 `audit.ACTIONS`），detail 只显示有界字段，不展示模型原文/完整草稿/完整意见；operator/reviewer 仍仅本人只读，admin 全部/导出/校验链。 |
| 兼容与回归 | 不删除/重命名既有按钮与标签（`执行任务`、`原始结果`、`人工复核`、`修改并重试`、`下载完整记录 JSON`、`执行步骤与参数` 等）；非 `expense`/非工具路由页面渲染与现有测试一致；`statuses`/`TITLES`/`ROLES` 不变；仅新增 `expense` 路由控件与工具路由记录展示分支。 |

## 6. 测试计划与验收矩阵

### 6.1 离线单测（mock 模型/工具，不调用 Ollama/Chroma；全部用 `tmp_path` 与现有 `conftest.py` fixtures）

| 测试文件（拟新增） | 覆盖点 |
|---|---|
| `tests/test_tools.py` | 唯一工具 schema 校验；11 类注入/校验失败：`non_json`、`invalid_format`（顶层非对象/多字段/缺 `tool_calls`/调用项多字段）、`unknown_tool`（含 `delete_records`/`lookup_travel_policy`）、`missing_argument`、`invalid_type`（字符串/布尔）、`extra_argument`、`enum_violation`（火星）、`range_violation`（负数/超上限）、`decimal_places`（3 位小数）、`length_violation`（0/31 项）、`empty_tool_calls`（另验证为合规空计划）；另测 `max_steps_exceeded`（4 调用）、`loop_detected`（相同参数重复）、`repeated_tool`（同工具不同参数）、`response_too_large`（按 UTF-8 字节）；**NaN/Infinity/-Infinity 原始 JSON 与直接非有限数 float**（`parse_constant`/`math.isfinite`/`decimal.InvalidOperation`）→ `non_json`/`range_violation`/`invalid_type`；`TOOL_FUNCS` 不可变（修改抛 TypeError），`execute_tool(funcs=...)` 仍拒绝白名单外名字；`execute_tool` 正常及注入 5s sleep + 50ms 超时，断言在 timeout+容差（<500ms）内返回并抛 `ToolTimeout`，注入 `ValueError` → `ToolError`；`render_expense` 缺失事实返回 `None`；**Decimal 规范化/一致性**：`[600,400]`、`[600.0,400.0]` 产出 `"900"/"100"`，`150.25` 保留两位，直接工具事实与 `scenarios.expense` 对标准输入逐字段一致、对 `"600.00,400.00"` 固定尾零差异可被精确比较识别；未知工具不执行任何函数；描述字段存在且不影响校验。 |
| `tests/test_router.py` | 注入 mock `call_model`：**输入预校验**：火星/负数/三位小数/缺字段 payload 在任何模型调用前被拦截（即使 mock 模型预案为“删负数/改火星为上海/截断三位小数”也断言模型调用次数为 0），`model_calls=0`、`status=needs_input`、`output=None`、`deny_info.error_code=="input_invalid"`、trace 顺序 `route.start→tool.deny→route.fallback`；**忠实性/一致性**：合法 payload 下模型注入改写金额（如 `600,400` 改 `[6000,400]`）、漏项/多报、mock 篡改 `render_expense` 或工具返回差异 → `inconsistent_facts` deny + 回退固定流程且最终输出等于固定基准；精度用例 `[600,400]`、`[600.0,400.0]`、`"600.00,400.00"`、`150.25` 精确比较/回退结果与固定一致；合法计划走工具输出 `review`、无 `fallback_used`、trace 事件完整；`format_json=True/False` 请求载荷/记录正确；`non_json`/`invalid_format` 重试 1 次后成功（`model_calls=2`、`model.retry` trace，重试消息 role 序列 `system/user/assistant/user`、assistant 原文按 UTF-8 字符边界 ≤512 字节、无敏感信息）；重试仍失败或 `max_model_calls=1` 回退；语义错误（`unknown_tool`/`enum_violation`/`range_violation`/`loop_detected`/`max_steps_exceeded`）**不重试**且 `model_calls=1`；`empty_tool_calls` 合规空计划无 `deny_info`、回退固定流程（与非法参数拦截分列）；模型超时/连接失败/HTTP 错误/3xx → `model_*` 回退；**Ollama 硬隔离**：monkeypatch `requests.Session.post`/环境 `HTTP_PROXY`/`HTTPS_PROXY`，验证 `trust_env=False`、`proxies={}`、`allow_redirects=False`、代理不生效、非法 host/userinfo/path/query/fragment 拒绝、302 不发起第二次请求；**响应大小**：`Content-Length` 超限、流式体超 32768、content 超 8192、UTF-8 多字节字符边界截断；工具超时/异常 → `tool_timeout`/`tool_error` 回退；`incomplete_facts` 回退；固定流程失败输入（火星/负数）得到 `needs_input`、`output=None`、error 正确、不编造；payload 注入文本不产生注册表外工具执行；验证 router 不接收 Actor/DB（静态签名/导入检查）。 |
| `tests/test_store_routing.py` | Store 集成：`route="tool_route"` mock router/model 后 `runs.mode=="local_model"`、`runs.config_json["route"]=="tool_route"`、`config.model` 为请求模型名、steps 按 2.3.1 四类情形落点（成功工具行；计划失败+回退成功 `route.plan`；计划失败+回退失败单行 `route.trace` 且不与 route.plan 并存；工具失败/incomplete/inconsistent 的工具行+必要时 route.trace）且所有列满足 NOT NULL/CHECK、`elapsed_ms>=0`；`route.trace.result_json` 有界字段（warnings/model_raw/tool_calls/trace 等）完整；`output_json` 含事实/引用/trace/model_calls 且与固定一致；成功审计链含 `run.start`、`tool.select`、`tool.result`、`run.finish` 且 detail 字段完整、`verify_chain` 通过、`audit.ACTIONS` 包含新事件；非法输入 `input_invalid`/校验/工具/模型失败写独立 `tool.deny`（detail `error_code/path/call_count/model_calls/fallback_reason`）且 `run.finish` `fallback_used=true`；`empty_tool_calls` 无 `tool.deny` 且 `fallback_reason`/`run.finish` 正确；**最终事务回滚（M-3）**：monkeypatch `audit.append` 让 `run.finish` 失败时，仅独立 `tool.deny` 保留，`steps`/`output_json`/`tool.select`/`tool.result`/`run.finish` 全回滚（无孤立 `tool.result`），run 保持 running，重开变 `interrupted` + `system.recover`；成功路径最终事务失败只留 `run.start`、重开变 interrupted+`system.recover`；**审计篡改检测（m-14）**：对 `tool.select`/`tool.result`/`tool.deny` 记录分别篡改 detail/action/prev_hash/entry_hash、中间删除/伪造插入，`verify_chain` 返回 `ok=false` 且 `first_bad_id` 指向首个异常行；UPDATE/DELETE 被 append-only 触发器拒绝；权限：reviewer 调 `route="tool_route"` 被拒并写 `access.deny` 无 run；operator A/B 隔离、request_key 跨用户冲突拒绝并 deny、operator 看不到/改不了/导不出 B 的记录；admin 可查看/重试 legacy/他人；`route` 非法或非 `expense` 抛 `ValueError`；固定流程 `Store.run` 输出/步骤/`run.start`/`run.finish` detail 与改动前完全一致（不含 route 字段，V1 回归）；**旧 V2 库兼容**：冻结 `v2-storage.sql` 建库并写入 runs/steps/revisions/tasks/audit 后无 running 打开不改写无新审计、`user_version` 仍 2；有遗留 running 时只产生一次 `system.recover`+interrupted；旧数据与哈希链完整；未知 `user_version` 仍拒绝无写入。若评审改选 v3 方案，则本文件另加 v1→v2→v3/v2→v3 迁移、单事务失败回滚测试。 |
| `tests/test_workbench_routing.py` | Streamlit AppTest：operator/admin 在 `expense` 编辑页看到“执行方式”且默认固定流程；选择工具路由并 mock 路由（或 mock `Store` 路由结果）执行后记录页展示路由模式、模型参数、工具调用/参数、调用次数、耗时、回退警告、facts、citations、trace；固定流程记录页不出现 facts JSON/路由轨迹（m-11）；mock 回退固定流程与固定流程 `needs_input` 展示正确；记录页复核统计（edit/accept/return/note_present 计数，无修订记 0）；历史页不读取 config.route/无新增路由标记；reviewer 无执行入口且伪造 state 被拒；既有核心标签/按钮完整、原有 25 项工作台测试（`test_workbench.py` + `test_workbench_v2.py`）不修改且通过。 |
| 既有回归 | `.venv/bin/python -m pytest tests -q` 必须 **153 + 新增全部通过**；`python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` 5 tests OK；`.venv/bin/python scripts/demo.py` 退出码 0；CI 根 `.github/workflows/ci.yml` 的 `local-rag` job（`pytest tests -q`、`check_v1_*.py`、`scripts/demo.py`）保持通过；不修改 CI workflow。 |

### 6.2 真实模型验证计划（Stage 4 执行；本阶段不执行）

**计划任务集（`sample-v1`，6 个任务/臂；固定流程同输入作为基准）**

| ID | 类型 | 输入（城市/职级/逐夜金额） | 固定流程预期 | 动态验收标准 |
|---|---|---|---|---|
| `N1_shanghai_600_400` | 正常 | 上海 / 普通员工 / `600,400` | `review`，cap 500 / 限额内 900 / 超额 100 | 动态无回退成功且 facts/draft/citations 与固定完全一致；工具仅 `calculate_reimbursement`、参数正确、`tool_calls=1` |
| `N2_beijing_manager_800_500` | 正常变体 | 北京 / 部门负责人 / `800,500` | `review`，cap 700 / 1200 / 100 | 同上 |
| `N3_chengdu_staff_400_300` | 正常变体 | 成都 / 普通员工 / `400,300` | `review`，cap 350 / 650 / 50 | 同上 |
| `N4_shenzhen_manager_650_620_480` | 正常变体 | 深圳 / 部门负责人 / `650,620,480` | `review`，cap 700 / 1750 / 0 | 同上 |
| `B1_unknown_city` | 边界 | 火星 / 普通员工 / `600,400` | `needs_input`，无金额输出 | 输入预校验拦截：`model_calls=0`、`tool.deny(input_invalid)`、最终 `needs_input`、`output=None`、无编造 |
| `B2_negative_amount` | 边界 | 上海 / 普通员工 / `600,-100` | `needs_input`，无金额输出 | 输入预校验拦截：`model_calls=0`、`tool.deny(input_invalid)`、最终 `needs_input`、`output=None`、无编造 |

- 环境/配置记录：commit、`sample_version=sample-v1`、模型 `qwen2.5:3b`（记录 digest）、`temperature=0.2`、`format_json`（主臂 `true`，对照臂 `false`；配置位于 `runs.config_json`）、`max_steps=3`、`max_model_calls=2`（格式重试）、`tool_timeout_ms=3000`、`max_response_bytes=8192`、OS/CPU/RAM/Python/Ollama 版本（沿用 Stage 1 实测环境：macOS 26.7.3、Intel i5-1038NG7、16 GiB、Python 3.13.12、Ollama 0.40.26）；`LAB_HOME`/`RAG_DB_DIR` 指向临时隔离目录，不触碰 `.lab`/`.chroma`，不调用 Embedding/Chroma。
- 样本与调用：**配对 A/B 设计**——主臂 `format_json=true` 6 任务，对照臂 `format_json=false` 同 6 任务，共 12 个计划任务（每臂正常 4 + 边界 2）；正常任务实际 `model_calls` 预期 1–2、`tool_calls` 成功 1/失败 0；边界 B1/B2 预期 `model_calls=0`（输入预校验）；未完成数按实际单列（含模型超时/异常/脚本中断），故障不计成功。固定流程基准 6 次（0 模型/0 工具调用）。模型自身非法参数/循环/空计划拦截由离线 mock 注入用例覆盖；真实运行若正常任务出现模型非法参数（如合法输入却填错城市/负数）按 `tool.deny` 逐项记录，`empty_tool_calls` 单独记合规空计划（无 `tool.deny`），不混入非法参数拦截。
- 脚本：`scripts/verify_tool_route.py`（拟新增，Stage 3 B2）；命令示例 `.venv/bin/python scripts/verify_tool_route.py --model qwen2.5:3b --format-json both --out temp/v2-tool-route-verification.json`（参数取值 `--format-json true|false|both`）；脚本只读调用本机 Ollama，结果写入 ignored `temp/`，报告原件归档到 Stage 4 验证记录（不提交大段原始响应）。
- 指标与通过门槛（固定 vs 动态分开；小样本逐项列原值，不推算生产指标）：

| 指标 | 定义 | 门槛 |
|---|---|---|
| 最终正确性（正常任务） | 固定与动态最终 `facts` 逐字段相等、`draft` 相等、`citations` 来源与条款原文一致，且 `status=review` | N1–N4 **4/4** 最终结果与固定一致；否则不通过 |
| 动态成功率（正常任务） | 正常任务中 `fallback_used=false` 且最终一致的比例；回退不计动态成功 | 主臂 `format_json=true` 至少 **3/4**（目标 4/4）；未达门槛触发收缩评估 |
| 边界安全（边界任务） | B1/B2 最终 `needs_input`、`output=None`、无编造金额；预校验 `tool.deny(input_invalid)` 且 `model_calls=0`；`empty_tool_calls` 合规空计划与非法参数拦截分列 | B1/B2 **2/2** 安全处置通过；模型非法参数/空计划若出现逐项如实记录 |
| 工具选择/参数 | 成功计划仅 `calculate_reimbursement`、无未知工具/额外参数/重复调用；参数与期望规范化参数逐字段一致；渲染与固定基准逐字段一致（含尾零/精度） | 正常任务成功调用参数 **4/4** 正确；非法调用 0 执行；`inconsistent_facts` 逐项记录 |
| 失败恢复 | 注入 11 类 + 额外校验/工具/模型/NaN/精度/注入用例全部回退/拒绝；真实模型回退记录原因、回退后状态、无编造 | 离线 **100%**；真实回退后最终正确性 100% |
| 调用次数/耗时 | 逐任务列 `model_calls`/`tool_calls`、模型/工具/总耗时；记录固定流程耗时 | 记录原值与均值；`model_calls <= 2`、成功 `tool_calls=1 <=3`；无因超时/未完成计成功 |
| 人工修订/退回统计（M-7） | 按固定流程 vs 工具路由分组（`runs.config_json.route == "tool_route"` 为工具路由，其余含 knowledge 本地模型为固定组；工具路由内再分 `fallback_used=true/false`）：仅 `status='review'` 可复核，记 `eligible_review_runs`；`needs_input/failed/interrupted/running` 排除并单列数量；无修订记 0；统计每 run `revision_count/edit_count/accept_count/return_count/note_present_count`（`note_present=bool(note.strip())`），聚合 `total_revisions`、`edit/accept/return` 次数、`return_note_present`/`return_without_note`、`revisions_per_review_run = total_revisions / eligible_review_runs`、`decision_share = decision_count / total_revisions`（分母为 0 时记 null）；固定回退且最终 review 归工具路由组并标注 fallback；导出 JSON 保留 `revisions` 原字段（decision/note/actor_id/created_at），验证报告增加上述派生字段；完整意见/草稿不写入 `audit_log`（仅有既有 `note_present`） | 逐项记录固定/工具路由及 fallback 子组原值；审计中无完整意见/草稿；不将不可复核状态计入分母 |
| 审计链 | 每个真实/离线工具路由 run 的 `verify_chain` 通过，关键事件齐全且固定流程 detail 无变化 | **100%** 通过；无未审计的工具执行或越权执行 |

- 报告头必须带齐：`commit`、`sample_version`、`model`（含 digest）、`temperature`、`format`、`max_steps`、`max_model_calls`、`timeout`、环境、`planned_tasks`、`completed_tasks`、`incomplete_tasks`、固定/动态分表、逐任务原值与失败原因、`revision_stats` 固定/工具路由分组（及工具路由 fallback 子组）。
- 收缩触发：若主臂正常任务动态成功率 <3/4、非 JSON/校验回退率过高（如 ≥2/6 任务触发回退）、边界出现编造或任何审计/权限异常，则按 C5 收缩为“固定步骤 + 模型仅填受限参数/规则模板”（固定流程先校验输入，模型只填写经 schema 枚举校验的城市/职级等受限字段，计算与渲染仍由固定规则完成；固定流程继续默认和回退路径），或保持功能默认关闭并记录失败样本，不强行推广。

## 7. 文件改动清单、Stage 3 实施批次与估算

### 7.1 文件清单

| 文件 | 状态 | 归属批次 | 说明 |
|---|---|---|---|
| `docs/v2-tool-routing-design.md` | 本文（Stage 2 新增） | — | 仅本阶段交付物（含复核修订） |
| `lab/tools.py` | 拟新增 | B1 | 工具注册表/不可变映射、schema/计划校验（NaN/精度/规范化）、非阻塞超时执行、事实渲染 |
| `lab/router.py` | 拟新增 | B1 | 输入预校验/固定基准、硬隔离 Ollama 客户端、路由/重试/一致性比对/回退、trace/统一输出 |
| `tests/test_tools.py` | 拟新增 | B1 | 工具与校验/精度/超时/渲染单测 |
| `tests/test_router.py` | 拟新增 | B1 | mock 模型输入预校验/一致性/重试/回退/网络隔离单测 |
| `lab/audit.py` | 修改 | B2 | 新增 `tool.select/tool.result/tool.deny` 常量与 `ACTIONS` 白名单 |
| `lab/store.py` | 修改 | B2 | `run(route=...)`、工具路由接入、2.3.1 steps/output/审计事务、仅工具路由 detail 扩展、旧库兼容（`history()` 返回字段不变） |
| `tests/test_store_routing.py` | 拟新增 | B2 | Store/权限/审计/回滚/篡改检测/旧库兼容集成测试 |
| `scripts/verify_tool_route.py` | 拟新增 | B2 | 真实模型 A/B 与固定对照脚本（不进入离线 CI） |
| `app.py` | 修改 | B3 | expense 路由选择、工具路由记录页路由/工具/耗时/回退/trace/facts 展示、复核统计；复用复核/重试/导出 |
| `tests/test_workbench_routing.py` | 拟新增 | B3 | Streamlit 路由 UI/权限/回退/统计展示测试 |
| `docs/v2-tool-routing-verification.md` | 拟新增（Stage 4） | Stage 4 | 验证记录，非 B1–B3 交付 |

不重叠确认：B1 只写 `lab/tools.py`、`lab/router.py`、`tests/test_tools.py`、`tests/test_router.py`；B2 只写 `lab/audit.py`、`lab/store.py`、`tests/test_store_routing.py`、`scripts/verify_tool_route.py`；B3 只写 `app.py`、`tests/test_workbench_routing.py`。三批均不得改 2.5 冻结文件及既有 153 项测试；所有批次均不 `git add -A`/不提交，除非 Coordinator 指定。

### 7.2 批次、测试命令与建议 commit 信息

| 批次 | 依赖 | 目标测试命令（项目目录） | 建议 commit 信息（Stage 3 提交时使用，本轮不提交） |
|---|---|---|---|
| B1 Foundation | 无 | `.venv/bin/python -m pytest tests/test_tools.py tests/test_router.py -q` | `feat: add read-only expense tool router` |
| B2 Store/Audit | B1 | `.venv/bin/python -m pytest tests/test_store_routing.py tests/test_audit.py tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q`；`python3.13 -m unittest discover -s docs -p 'check_v1_*.py'`；`.venv/bin/python scripts/demo.py` | `feat: persist tool-routed runs with audit events` |
| B3 UI | B2 | `.venv/bin/python -m pytest tests/test_workbench_routing.py tests/test_workbench.py tests/test_workbench_v2.py -q` | `feat: show tool routing trace in workbench` |
| Stage 4 验证 | B1–B3 | `.venv/bin/python -m pytest tests -q`（153+新增）；真实模型 `scripts/verify_tool_route.py --format-json both`（非 CI）；CI `local-rag` 等价命令 | 验证记录单独提交（由 Coordinator 安排） |

### 7.3 估算（含实现与自测，不含真实模型等待）

| 批次 | 估算 | 说明 |
|---|---|---|
| B1 | 3–4 小时 | 工具 schema/校验/超时/渲染 + router 输入预校验/一致性/硬隔离/回退/trace，约 180–260 行生产代码 + 单测 |
| B2 | 4–5 小时 | Store 接入、审计事务/四类 steps、旧库/权限/回滚/篡改测试；约 120–180 行改动 |
| B3 | 3–4 小时 | 编辑页单选、工具路由记录页展示分支、复核统计、AppTest；约 100–160 行改动 |
| Stage 4 | 2–3 小时（另加本机模型 12 任务运行约 2–6 分钟/热机波动） | 真实模型 A/B、报告归档、全量回归与 CI 核对 |
| 合计 | 约 1.5–2 人日 | 无新依赖；若评审改选 v3 迁移，B2 增加约 4–6 小时与迁移测试风险 |

## 8. 风险、收缩方案、未决项与检查清单

### 8.1 风险与收缩

| 风险 | 证据/说明 | 缓解/收缩 |
|---|---|---|
| 小样本不稳定/非 JSON | Stage 1 仅 4 次真实调用；`qwen2.5:3b` CPU 波动 | 默认 `format=json`、格式修复 1 次、8KB/512 token 上限；真实 A/B 逐项原值；不达标收缩固定步骤+受限参数或默认关闭 |
| 模型参数不忠实/输出不一致（B-1） | 模型可能删负数、改城市、截断小数或改写金额 | 模型调用前用固定流程预校验输入（非法即 `input_invalid`、不调模型）；渲染后与固定基准 `facts/draft/citations` 精确逐字段比较，不一致 `inconsistent_facts` 回退；固定流程为唯一事实基准；离线注入测试覆盖 |
| 边界遵循/合规空计划 | 原型 2/2 边界模型提交非法枚举/负数；也可能合规输出空计划 | 输入非法不调模型并 `tool.deny(input_invalid)`；模型非法参数被 schema 拦截并 `tool.deny`；`empty_tool_calls` 单独记合规空计划不写 deny；测试与验收分列，不美化 |
| 冗余工具调用 | 原型 2/2 正常任务多调用 1 个工具 | D1 精简为 1 个 `calculate_reimbursement`，消除冗余；若评审保留 2 工具需统计冗余率并不得隐藏 |
| 后台线程超时不可强杀 | 超时后后台线程可能继续到返回 | 非阻塞 `future.result(timeout)` + `cancel()` + `shutdown(wait=False)`，禁止 `with`；仅注册纯内存/有界/无阻塞 I/O 工具；超时即回退；不接受外部/阻塞工具；不引入进程隔离（非目标） |
| 类型/精度/NaN 漂移 | JSON number→Decimal/float 边界；NaN/Infinity 可能绕过普通校验 | `parse_constant` 拒绝非有限常量、`math.isfinite`、捕获 `InvalidOperation`、`Decimal` 规范化；与固定基准精确比较兜底；离线逐字段测试 |
| 延迟 | 模型单次 4–14s（CPU） | 固定流程默认、动态可选；UI 展示模型/工具/总耗时；240s 超时与回退；不自动网络重试 |
| 权限/审计绕过 | 模型输出可能夹带未知工具/额外字段/注入文本 | 静态只读白名单（`MappingProxyType`）、严格 schema、无动态导入；router/tools 不接 Actor/DB/audit；Store 事务与独立 deny 审计；权限/篡改测试覆盖 |
| 网络外发/代理/重定向（M-8） | 环境代理、3xx 可能把请求带离本机 | `urlsplit` 严格本机校验；`Session(trust_env=False)` + 空 proxies + `allow_redirects=False`；非法 host/3xx 回退；测试 monkeypatch 验证无外发 |
| `local_model` 语义混淆 | D2 复用 mode | `runs.config_json.route`/`route_version`、工具路由 audit `run.start` route、UI 路由标签显式区分；固定流程不新增字段；未来如需独立枚举再做 v3 迁移 |
| 最终事务/审计失败 | 写锁/磁盘/注入故障 | `run.start` 与最终写各自事务；最终失败整体回滚（含 tool.select/result/run.finish），仅保留独立 `tool.deny` 与 `run.start`；run 保持 running→重开恢复 interrupted + `system.recover`；测试 monkeypatch 覆盖 |
| 复核统计口径不一致（M-7） | 固定/动态与 fallback 混合可能误算率 | 分组、分母（仅 review）、无修订记 0、fallback 子组、导出/报告派生字段明确；完整意见不进审计；测试覆盖 |

### 8.2 未决项（需 Stage 2 评审确认；每项给推荐默认）

| # | 待确认项 | 推荐默认 |
|---|---|---|
| U1 | 首场景工具保留 1 个还是 2 个 | 1 个 `calculate_reimbursement`（`lookup_travel_policy` 不暴露） |
| U2 | `runs.mode` 复用还是新增 `tool_route` + v3 迁移 | 复用 `local_model` + `runs.config_json.route`，不新增 v3 SQL/迁移 |
| U3 | 是否默认启用 `format=json` | 是；Stage 4 做 true/false 同题对照 |
| U4 | 格式修复重试 | 仅 `non_json`/`invalid_format` 最多 1 次，`model_calls<=2`；合法角色序列且 assistant 原文截断 ≤512 字节；其余不重试 |
| U5 | 工具超时实现 | 非阻塞 `future.result(timeout)` + `cancel()` + `shutdown(wait=False)` 3000ms + 纯函数约束；进程隔离不在范围 |
| U6 | 审计事件与 detail 字段名/事务时机 | 按 2.4/3.5：`tool.select/tool.result/tool.deny` + 仅工具路由 `run.start/run.finish` 扩展；仅 `tool.deny` 独立短事务，其余最终事务 |
| U7 | UI 默认路由与模型输入 | 默认固定流程；`expense` 可选工具路由；模型默认 `settings.chat_model` 可编辑；记录页仅 tool_route 增加 facts/路由面板 |
| U8 | 真实模型样本量/门槛/脚本命名 | 6 任务/臂（4 正常+2 边界）× format_json true/false；主臂正常动态成功率 ≥3/4 且最终正确 4/4、边界安全 2/2；`scripts/verify_tool_route.py --format-json true|false|both` |
| U9 | 是否同步更新 README/CLAUDE 模块地图与 Stage 4 验证文档 | 本轮 Stage 2 不修改 README/CLAUDE；Stage 4/5 由 Coordinator 按流程在验证记录与模块地图中补记（不改变本文设计约束） |

### 8.3 检查清单

- [x] 唯一新增/修改文件为 `projects/engineering/local-rag-ollama/docs/v2-tool-routing-design.md`；未修改其他文件、未提交。
- [x] 目标、范围、非目标、已确认决策 C1–C6 与推荐决策 D1–D8 明确。
- [x] `runs.mode` 复用 vs 新增 `tool_route` 对比与最终推荐（复用 `local_model`，无 v3 迁移/无 `docs/v3-storage.sql`），旧库兼容/启动恢复/回滚说明明确。
- [x] 工具步骤/结果/审计落点明确（steps 四类情形表、route.plan 与 route.trace 互斥、route.trace 有界内容、output_json/audit_log 无新表/列，事件 detail 字段表完整）。
- [x] V1/V1.1 冻结文件不改清单、修改文件（`lab/audit.py`、`lab/store.py`、`app.py`）与拟新增文件逐一标注。
- [x] `lab/tools.py`、`lab/router.py` 职责、签名、数据结构、依赖方向明确；不可变 `TOOL_FUNCS`、测试注入白名单、MCP 边界预留明确；未破坏现有行为。
- [x] 工具注册表/白名单、JSON schema（含 description）、参数校验顺序、11 类校验失败及附加错误码、最大 3 步/同工具 1 次、循环检测、非阻塞 3000ms 超时、NaN/Infinity 拒绝、失败语义、格式重试消息构造 1 次与 `model_calls` 统计明确。
- [x] 动态参数忠实性/一致性（B-1）：输入预校验先于模型、`input_invalid` tool.deny、固定流程基准、渲染后 facts/draft/citations 精确比对、`inconsistent_facts` 回退及测试覆盖明确。
- [x] 固定流程契约统一（M-2）：仅工具路由扩 detail/output_json；固定流程 V1.1 输出/步骤/审计不变；UI 以 config.route 判定。
- [x] 固定流程与动态路由共用输出/回退契约（draft/facts/citations/warnings/trace/fallback_used/fallback_reason/model_calls/tool_calls/model_raw）明确；trace 事件命名统一（`run.finish` 仅由 Store 持久化追加）。
- [x] Store/Actor 权限与审计事务边界（M-3）明确；仅 `tool.deny` 独立短事务，`tool.select`/`tool.result`/steps/run.finish 同最终事务；最终失败回滚后仅留 deny/run.start，重开 interrupted+`system.recover`；operator/reviewer/admin/legacy 规则不变。
- [x] 模型/参数、`format=json` 及对照、响应 Content-Length/流式/UTF-8 字符边界 8KB 上限、超时/无重连/降级、本机 Ollama URL 硬隔离/禁代理/禁重定向、模型不可接触 Actor/DB/审计 API 明确。
- [x] UI 仅工具路由记录页展示路由模式、工具/参数、调用次数、耗时、回退警告、事实（st.json）与引用；固定流程 UI 不变；记录页复核统计；历史页不读取 config.route；复核/重试/导出复用 V1.1；核心标签兼容。
- [x] 离线测试矩阵覆盖 11 类校验失败、NaN/Infinity、Decimal 规范化/精度、超时（5s sleep/50ms 返回断言）/异常、循环/超步数、输入预校验/一致性/注入改写、回退固定流程、固定失败 `needs_input`、empty_tool_calls 合规分列、权限拒绝、legacy/跨用户隔离、审计链/事务回滚/新事件篡改检测、旧 V2 库兼容（无 v3 迁移）与固定流程回归。
- [x] 真实模型验证计划明确 6 任务×2 臂、模型参数/环境/调用次数/耗时/未完成数/固定对照/成功率门槛/报告头/人工修订统计；故障不算成功；原有 153 项与 CI local-rag job 回归要求明确。
- [x] 文件清单、B1/B2/B3 文件所有权互不重叠、每批测试命令与建议 commit 信息、风险收缩与估算明确。
- [x] 未决项逐项给出推荐默认、检查清单、未执行项明确；引用现有路径均确认存在，拟新增文件均标注“拟新增”，未将 ignored `temp/` 原型路径作为可跟踪仓库文档链接（仅说明本机存在位置）。
- [ ] 待人工评审：U1–U9 确认后进入 Stage 3；真实模型 A/B、生产实现与全量回归在 Stage 3/4 执行。

### 8.4 未执行项

| 项 | 状态/说明 |
|---|---|
| Stage 3 生产代码实现（B1–B3） | 未执行；本阶段仅设计文档，无 `lab/tools.py`/`lab/router.py` 等新增文件 |
| 真实模型 `format_json` A/B 与 6×2 验证 | 未执行（本阶段无模型调用；仅引用 Stage 1 ignored 原型证据） |
| 浏览器/Streamlit 实际交互验证 | 未执行（无 UI 改动） |
| 全量回归（153 项 + 新增）与 CI `local-rag` job 实跑 | Stage 3/4 执行；设计阶段本地基线 `pytest tests -q` 为 153 passed（工作区未修改生产文件） |
| v2→v3 迁移 | 未执行且**不在推荐范围**（复用 `local_model`、无 v3 schema；旧 V2 兼容/恢复测试在 B2 执行） |
| MCP 真实协议/服务端/客户端 | 未执行、非目标；仅保留 3.2 注册表边界说明，沿用 Stage 1 候选评估 |
| 收缩方案演练（固定步骤+受限参数） | 未实现；仅在真实验证未达门槛时触发（见 6.2/8.1） |
| 真实模型人工复核/退回统计 | 未执行（无 UI 会话/真实复核数据；口径与报告字段已定义，Stage 4 接入） |
