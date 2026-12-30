# V3 8D 生成与独立复核 · Stage 2 设计评审稿（独立复核修订版）

需求编号：`REQ-LRO-01`；范围依据：[`v3-8d-review-scope.md`](v3-8d-review-scope.md)（2026-12-30 已确认）。  
分支：`feature/agent-v3-8d-review-scope`；状态：Stage 2 设计稿（已按独立只读复核修订，见第 12 节）；未进入 Stage 3，未改生产代码/测试。

## 1. 目标、范围与已确认决策

在 `quality`（8D）场景提供三条路径：固定流程（全局默认与最终回退，V1 原样）、单角色本地模型生成（无 reviewer，V3 模型基线）、双角色生成 + 独立复核（显式可选，不默认开启）。程序掌握确定性事实、引用、人工确认与记忆；模型只给受限建议/复核意见，不可改写最终事实/引用/确认状态/记忆。旧信息不自动注入提示词。

| 已确认项 | 设计落点 |
|---|---|
| 单角色 = 仅本地模型生成、无 reviewer；固定流程仍默认/最终回退 | `config.route=quality_single` / `quality_dual`；固定流程无 route 字段 |
| 新增 V3 记忆表 + 最小加法迁移，不改 V2 表/历史 | `docs/v3-storage.sql`（纯加法 DDL）+ 懒迁移 `v2→v3`；V2 文件冻结 |
| 记忆首期只读回/展示，不自动注入生成提示词 | 生成/复核/修订消息均不读取 `memories` |
| 复核门槛：注入缺陷 2/2 检出且误报 0；原型未达标 | Stage 4 门禁；未达标不推广双角色 |
| 复核 2 轮 / 模型 4 次 / 单次 240s / 总模型预算 300s / 正文 8192B | 状态机硬上限，超限即回退 |

## 2. 数据模型与迁移方案

### 2.1 候选对比

| 方案 | 是否改 V2 schema | 优点 | 问题 | 结论 |
|---|---|---|---|---|
| 复用 `runs`/`revisions`/`tasks` JSON 字段 | 否 | 零迁移 | 必须改写不可变运行 JSON 或滥用任务表；无法按 owner 查询/撤销/过期；破坏冻结语义与审计边界 | 拒绝 |
| 独立 JSON/JSONL 文件（`LAB_HOME` 下按 owner） | 否 | 零迁移、原型可行 | 无事务/并发锁/崩溃恢复；无法与审计哈希链同事务；查询/撤销需自研 | 仅原型，不作正式存储 |
| 新增 V3 记忆表 + 加法迁移 | 是（仅加法） | 事务、owner 隔离、生命周期查询、审计同事务；V2 表/行不变 | 需迁移与旧版本兼容测试 | **采用（懒迁移）** |

### 2.2 懒迁移 `v2→v3`（保护既有 232 项回归）

**Store 打开现有库时不自动升级 schema**，因此新建/已存 V2 库在未使用记忆前仍是 `user_version=2`，现有 `test_storage_v2.py`、`test_audit.py` 等冻结断言不变。

| 打开时版本 | 行为 |
|---|---|
| 0 空库 | 执行既有 `docs/v2-storage.sql`（保持 `user_version=2`），不建记忆表 |
| 1 V1 库 | 沿用 `_migrate_v1()` 到 2（保持单事务/`system.migrate 1→2`），不建记忆表 |
| 2 V2 库 | 只读/普通运行照旧；无 schema 改写、无新审计 |
| 3 V3 库 | 先校验完整 V3 对象清单：`memories` 表、`memory_active_identity`/`memory_owner_status` 索引、`memory_owner_guard`/`memory_update_guard`/`memory_no_delete` 触发器全部存在；任一缺失按“无法识别任务数据库版本”拒绝，且在 `_recover_running` 前退出、不写入 |
| 其他 | 沿用拒绝且不写入 |

**SQL 形态**：`docs/v3-storage.sql` 是**纯加法 DDL 文本**（仅 CREATE TABLE/INDEX/TRIGGER，不含 `BEGIN/COMMIT/PRAGMA/executescript` 多语句）；Store 提供显式语句元组 `_V2_TO_V3_STATEMENTS`，在 `BEGIN IMMEDIATE` 内逐条 `db.execute`，禁止用 `executescript()`（会隐式提交，破坏原子性）。

**首次 `memory.confirm` 流程**：若 `user_version=2`，先做一次性 SQLite backup（`sqlite3.Connection.backup` 到 `<db>.pre-v3.bak`；备份失败中止迁移、不写库）→ `BEGIN IMMEDIATE` 逐条建 V3 对象 → 追加 `system.migrate {from:2,to:3,backup:true}` → 插入记忆 → 追加 `memory.confirm` → `PRAGMA user_version=3` → `COMMIT`。任一步失败整体回滚：无半套 schema、无孤立记忆、版本仍为 2、审计链不变。读记忆在版本 2 时返回空列表、不触发迁移。

**回滚论证**：

- 事务失败：自动回滚，无需人工处理；`.pre-v3.bak` 仅作恢复点。
- 未确认过记忆前：库仍是 V2，旧代码可直接打开。
- 已迁移后回滚到 V2 代码：旧代码因未知 `user_version=3` 拒绝打开且不写入；推荐用 `<db>.pre-v3.bak` 恢复（会同时恢复到迁移前审计状态，避免旧代码不识别新 action 与再次迁移重复 `2→3`）。不推荐手工删表降级；若必须保留 V2 数据而丢弃记忆，须停应用、保留 `audit_log` 原行并接受旧代码只读/查询兼容限制，且降级后不得再次确认记忆（否则会出现第二条 `2→3`）。Stage 3 仅允许加法 DDL，不修改 V2 表/触发器/索引。

### 2.3 V3 表与约束（`docs/v3-storage.sql`，仅加法）

```sql
CREATE TABLE memories (
  id TEXT PRIMARY KEY NOT NULL,
  owner_id TEXT NOT NULL REFERENCES users(id),
  run_id TEXT NOT NULL REFERENCES runs(id),
  fact_key TEXT NOT NULL CHECK(length(trim(fact_key)) BETWEEN 1 AND 64),
  fact_value_json TEXT NOT NULL CHECK(json_valid(fact_value_json)),
  source_snapshot_json TEXT NOT NULL CHECK(json_valid(source_snapshot_json)),
  source_hash TEXT NOT NULL CHECK(length(source_hash)=64),
  confirmed_by TEXT NOT NULL REFERENCES users(id),
  confirmed_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK(status IN ('active','revoked','expired')),
  expires_at TEXT,
  revoked_at TEXT,
  revoked_by TEXT REFERENCES users(id),
  CHECK((status='revoked')=(revoked_at IS NOT NULL)),
  CHECK(status!='revoked' OR revoked_by IS NOT NULL),
  CHECK(status='revoked' OR (revoked_at IS NULL AND revoked_by IS NULL)),
  CHECK(status!='expired' OR expires_at IS NOT NULL)
);
CREATE UNIQUE INDEX memory_active_identity
  ON memories(owner_id,run_id,fact_key) WHERE status='active';
CREATE INDEX memory_owner_status ON memories(owner_id,status,confirmed_at DESC);
```

- `memory_owner_guard`（INSERT）：`owner_id` 必须等于来源 `runs.owner_id` 且非空，run 必须 `scenario='quality'`、`status='review'`；`confirmed_by` 非空。**legacy run（owner NULL）不能确认/撤销记忆**（`legacy_forbidden`），不产生 owner NULL 记忆行。
- `memory_update_guard`（UPDATE）：`id/owner_id/run_id/fact_key/fact_value_json/source_snapshot_json/source_hash/confirmed_by/confirmed_at` 不可变；只允许 `active→revoked`（同时写 `revoked_at/revoked_by`）或 `active→expired`（`expires_at` 已有值或本次写入非空）；禁止恢复 active、禁止改回其他状态。
- `memory_no_delete`：禁止 DELETE；撤销/过期保留原行。
- 时间统一格式 `YYYY-MM-DDTHH:MM:SSZ`（UTC）；应用层校验 `expires_at` 格式且确认时 `expires_at > now`（可选参数，缺省 NULL = 永不过期），测试通过可注入时钟控制。
- 读取有效规则：`status='active'` 且（`expires_at IS NULL` 或 `expires_at > now`）且存储快照自哈希与重算权威快照一致。**有效过期**在展示层派生为 `expired`；数据库行可保持 active 但不返回。确认新记忆时，同一事务先处理同 owner+run+fact_key 的旧 active：已过期或来源哈希失效的行转为 `expired`（`expires_at=COALESCE(expires_at, now)`），再插入新 active，避免部分唯一索引阻塞重新确认；仅当旧行有效时才幂等返回原 id。

### 2.4 运行数据落点（不新增 `runs` 列/不改 CHECK）

固定流程完全不变。仅模型路径写：

- 枚举：`config.route ∈ {quality_single, quality_dual}`；`config.requested_mode` 不单独存，由 route 推导；`output.requested_mode ∈ {single, dual}`；`output.review_mode ∈ {dual, single, fixed}`（最终实际路径）。
- `runs.mode='local_model'`；`config_json` 追加 `route`、`route_version="3"`、`model`（请求模型名）、`temperature`、`format_json`、`max_review_rounds`（single=0/dual=2）、`max_model_calls`（1/4）、`model_timeout_s=240`、`model_total_timeout_s=300`、`max_response_bytes=8192`、`max_prompt_bytes=20480`、`sources`。
- `output_json` 非空时含既有 `draft/facts/citations/warnings` + V3 元数据：`route/route_version/requested_mode/review_mode/fallback_used/fallback_reason/review_rounds/model_calls/model_elapsed_ms/elapsed_ms/trace/model_raw/fact_snapshot`。`facts` 仍严格等于固定流程 `{"counts":{...}}`；`citations` 逐字段等于固定基准。`fact_snapshot` 为 V3 派生事实（见 3.4），不作为固定 `facts` 替代。
- `steps`：模型路径恰好 1 行 `tool='quality.model'`，`args_json=payload`，`elapsed_ms>=0`。`output_json` 非空时 `result_json` 只存有界摘要（route/version/requested_mode/review_mode/status/fallback/rounds/calls/model_elapsed_ms/elapsed_ms/error）；`output_json` 为空（`needs_input/failed`）时 `result_json` 还带 `error` 与有界 trace/model_raw。固定流程仍 1 行 `tool='quality'` 且输出/步骤/审计原样。
- **硬边界（可测试）**：每次模型响应正文 ≤8192 UTF-8 字节（接收上限，超限记 `response_too_large` 不解析）；存储 `model_raw` 最多 4 条且所有 `content` 原始/截断后合计 ≤16384 UTF-8 字节（顺序保留，超出部分截断并标 `stored_truncated=true`，保存 `original_bytes`）；`trace` ≤20 事件且规范化 JSON ≤8192 字节；`output_json` 序列化后硬上限 65536 字节，超限时依次缩减 `model_raw` 内容、`trace` 细节并标 `output_truncated=true`，**永不截断 `facts/citations/draft`**；若仍超限则回退 fixed 并记 `output_too_large`。`draft` 上限由 schema（8 段×400 字符）约束。

## 3. 双角色状态机

### 3.1 路径与上限

| 项 | single | dual |
|---|---|---|
| 请求路由 | `quality_single` | `quality_dual` |
| 生成调用 | 1 | 1 |
| 复核/修订 | 0 | 最多 2 轮 review，最多 1 次 revise（总计最多 4 次：生成+复核+修订+复核） |
| `max_review_rounds` | 0 | 2 |
| `max_model_calls` | 1 | 4 |
| 单次超时 | connect 5s + read 240s | 同左 |
| 模型累计耗时预算 | ≤300s | ≤300s |
| 提示词上限 | 20480 UTF-8 字节（system+user） | 同左 |
| 输出限制 | 正文 8192B / HTTP 体 32768B / `num_predict=512` / `temperature=0.2` / `format_json=true` | 同左 |

**计时口径**：`model_elapsed_ms` 为模型调用累计耗时（预算对象）；`elapsed_ms` 为从预校验/基准到落盘前端到端耗时（含固定基准、提示词、校验、模型调用）。每次调用前检查 `calls < max_model_calls` 与 `model_elapsed_ms < 300000`，本次 `timeout_s=min(240, ceil(剩余ms/1000))`；剩余 ≤0 不调用。**每次调用返回后统一 `post_call_budget_check`**：若累计 `model_elapsed_ms > 300000`，丢弃本次结果并回退（生成阶段→fixed；复核/修订阶段→已校验 single），`fallback_reason=model_total_timeout`。单次 timeout 的连接 5s 可能使实际墙钟略超预算，由返回后检查统一裁决。`quality_review` 接受可注入 `clock`（毫秒单调时钟）以便确定性测试。

### 3.2 状态流程

```text
输入预校验（固定 quality 成功；失败→needs_input，0 模型调用）
  └─ 生成器（≤1 次；prompt/schema/文本守卫失败→回退 fixed，review_mode=fixed）
       ├─ single：最终事实守卫通过→review(single)；失败→fixed
       └─ dual：计算 single_valid = 原生成候选是否通过最终事实守卫；保留原生成结果供回退
            for round=1..2:
              预算检查→reviewer 调用（post_call_budget_check）
              非法/超时/超预算→回退 single（single_valid=true）或 fixed（false）
              revise 且 target_key='citations'→不调用修订，回退 single/fixed，reason=citation_forbidden
              pass→最终事实守卫通过→review(dual)；失败→回退 single/fixed
              revise（事实键）：
                round==2→回退 single/fixed（max_review_rounds）
                预算检查→修订调用（post_call_budget_check）
                非法/超时/文本守卫失败→回退 single/fixed
                round++ 进入下一轮复核
```

- **回退层级**：生成器失败（含 prompt 超限、schema/文本守卫失败、首次调用超时/超预算）时不进入复核、不存在可回退的 single 结果，**single/dual 都回退 fixed**，`review_mode=fixed`。生成成功但最终事实守卫失败的候选，双角色仍可先交 reviewer 指出并由修订补占位符（这是双角色相对单角色的潜在改善点）；此时 `single_valid=false`，复核/修订阶段任何失败都回退 fixed；只有 `single_valid=true` 时复核/修订失败才回退原始 single，`review_mode=single`。single 生成后事实守卫失败直接回退 fixed。`needs_input/failed` 仅来自固定流程预校验/执行本身，`output_json=NULL`、`error` 为固定流程/输入错误。
- 固定流程是唯一事实/引用基准，永不编造；复核意见只作为修订输入/展示，不进入最终事实/引用。
- 错误码及触发：

| 错误码 | 触发 |
|---|---|
| `input_invalid` | 固定流程预校验/执行 `ValueError`（如日志批次不一致），不调模型 |
| `prompt_too_large` | system+user >20480 UTF-8 字节，不调模型 |
| `non_json` / `invalid_schema` | 生成/复核/修订响应非 JSON 或严格 schema/字段/长度不符（修订也用此码，phase 记入 trace） |
| `fact_text_forbidden` | raw sections 出现禁止字面数字/编号/引用标记、未知/未闭合占位符 |
| `fact_omission` | 最终候选缺少必填事实键或其必需占位符 |
| `fact_mismatch` | 最终渲染草稿与确定性断言清单/事实快照不一致 |
| `citation_forbidden` | 模型段内出现引用标记/来源名，或 reviewer 要求修订 `citations` |
| `model_timeout` / `model_unavailable` / `model_error` | 本机 Ollama 超时/连接/HTTP/响应非法 |
| `response_too_large` | HTTP 体或正文超限 |
| `max_model_calls` / `model_total_timeout` / `max_review_rounds` | 超过调用数/300s 模型累计耗时/2 轮复核 |
| `output_too_large` | 最终输出序列化缩减后仍 >65536 字节 |

### 3.3 模型 JSON schema（严格，额外字段拒绝）

- 生成/修订：`{"sections":{"D1":"...","D2":"...","D3":"...","D4":"...","D5":"...","D6":"...","D7":"...","D8":"..."},"used_fact_keys":["batch","offline_events","unique_devices","device_counts","root_cause_status"],"cautions":["..."]}`。`sections` 恰好 D1–D8 八键；每段非空且 ≤400 字符；`used_fact_keys` 仅允许事实键白名单且不重复；`cautions` ≤3 条、每条 ≤120 字符。
- 生成/修订段内必须用占位符表达确定事实与来源数据：允许 `{{batch}} {{offline_events}} {{unique_devices}} {{device_counts}} {{root_cause_status}}`，以及程序数据 `{{ticket}} {{phenomenon}} {{log_text}} {{reference}}`（无内容渲染为 `无`）；未知/未闭合占位符拒绝。**raw sections 校验**（替换前）：禁止 ASCII/全角数字 `[0-9０-９]`、字母数字编号样式 `(?<![A-Za-z0-9])[A-Za-z]\d+(?![A-Za-z0-9])`、引用标记 `\[\d+\]|【\d+】|\[\^?\d+\]`、来源文件名/URL、中文数量词 `[零一二三四五六七八九十百千万亿两]+[条台次个]`；允许的占位符替换值不参与 raw 禁止校验。校验顺序固定为：schema → raw 占位符/字面守卫 → 程序替换 → 最终必填事实/断言守卫。
- 复核：`{"verdict":"pass","target_key":"","detail":""}` 或 `{"verdict":"revise","target_key":"batch|offline_events|unique_devices|device_counts|root_cause_status|citations","detail":"≤500字符"}`；`pass` 时后两字段必须为空；每轮只报 1 个最明显问题。
- JSON 解析拒绝 `NaN/Infinity`；UTF-8 字节校验；输入文本只作为数据。

### 3.4 事实派生、渲染与复核输入

- V3 派生事实 `fact_snapshot`（由固定基准 `quality` 的 `facts.counts` 与输入派生，类型规范固定）：

| 键 | 规范值 |
|---|---|
| `batch` | `str(payload["批次"])` |
| `offline_events` | `sum(counts.values())`，整数 |
| `unique_devices` | `len(counts)`，整数 |
| `device_counts` | 设备键按字典序：`"、".join(f"{k}×{v}")`，字符串 |
| `root_cause_status` | 固定字符串 `"待确认"` |

- 程序数据占位符：`ticket=payload["工单"]`、`phenomenon=payload["现象"]`、`log_text=payload["日志"]` 或 `"缺少日志"`、`reference=payload.get("参考资料") or "无"`。
- 必填事实：D2 段必须含 `batch/offline_events/unique_devices/device_counts` 占位符且 `used_fact_keys` 含四键；D4 必须含 `root_cause_status` 占位符与键。缺失记 `fact_omission`。最终渲染后断言检查：由 `fact_snapshot` 生成精确值集合，替换后草稿必须包含对应规范值（如 `2`、`3`、`A01×2`、`B17`），否则 `fact_mismatch`。
- **复核输入**：已渲染候选草稿（程序替换占位符后的最终文本）+ `fact_snapshot` + 确定性引用快照 + 当前 `used_fact_keys`；不包含未渲染原始占位符作为可修改事实。双角色生成后允许先进入复核（即使缺必填键），由 reviewer 指出后用修订补占位符；最终 admitted 前仍过事实守卫。single 无复核，直接过守卫，缺失即回退 fixed。
- 程序把占位符替换为规范值后才形成可展示/人工复核草稿；引用由程序单独附加，模型不能生成/改写 `citations`。`facts/citations` 始终为固定基准拷贝。

### 3.5 提示词与上下文成本

- 生成消息只含固定系统规则 + 当前 payload 白名单字段（`工单/批次/现象/事件/日志/参考资料`）+ `fact_snapshot` + 引用快照；复核/修订只含当前事实/引用/已渲染候选/单条 issue/`used_fact_keys`。**不读取历史 run、不读取 memories、不携带对话历史**。
- system+user UTF-8 超过 20480 字节时，不发起模型调用，记 `prompt_too_large`：single→fixed；dual 若发生在生成器→fixed，若发生在复核/修订→single（`single_valid=true`）或 fixed（`single_valid=false`）。
- 固定系统提示与 schema 不拼接用户原文到 system；`model_raw`/trace 只存 `output_json`/步骤，不写审计；截断按 UTF-8 字符边界并标注。

## 4. 记忆契约

### 4.1 粒度与写入闸口

一条记忆 = 一个确定性事实断言：`fact_key` 必须来自 `fact_snapshot` 五键白名单；`fact_value_json` 为规范 JSON 值（整数/字符串），不从模型草稿提取；`owner_id` = 来源 run owner；`run_id` = 来源运行；`confirmed_by` = 实际点击确认的人类 Actor；`confirmed_at` UTC；`source_snapshot_json` 为该事实绑定的来源快照（见 4.2），无来源不能确认。

- 只有显式人工操作（UI 点击“确认保存为记忆”）调用 `Store.confirm_memory(actor, run_key, fact_key, expected_fact_value, expires_at=None)`。`expected_fact_value` 仅作乐观确认校验（UI 原样回传当前展示的规范 JSON 值）；服务端**始终从来源 run 重新计算实际值与快照**并落库，绝不信任/存储客户端传入的值或来源。类型/值不匹配返回 `ValueError`（不写 `memory.deny`）。不允许自动、模型、reviewer 模型或复核意见触发。
- 权限：仅 `can_execute(actor)` 且（actor 为 run owner 或 admin）；**reviewer 角色不可确认/撤销/查看记忆**；operator 不能看/改他人记忆（按 `not_found` 统一文案，记 `memory.deny`）；legacy run（owner NULL）只允许 admin 查看该 run（无记忆区操作），**禁止确认/撤销**，尝试确认/撤销记 `memory.deny(legacy_forbidden)`；admin 可查看/撤销全部但记忆 owner 仍为原 run owner，不能替 legacy/他人创建 owner 不符的行。
- 幂等：同 owner+run+fact_key 存在**有效** active（未过期且源哈希匹配）时返回原 id、不新增审计；已过期/源哈希失效的旧 active 在同一确认事务转为 `expired` 后插入新 id（保留历史）。
- 撤销 `revoke_memory(actor, memory_id)`：仅 owner/admin，active→revoked 写 `revoked_at/revoked_by`；已撤销再撤销幂等；过期 active 可显式转 expired；禁止删除/恢复 active。读回/列表只返回有效 active；读回校验存储快照自哈希与权威重算快照，不一致不返回。

### 4.2 来源快照、失效与防旧信息污染

- **事实到来源绑定**（固定基准 citations 按 source/text 匹配）：`batch/offline_events/unique_devices/device_counts` 绑定“来源 source == payload 批次”的事件 CSV 引用；`root_cause_status` 绑定日志引用（`source=="日志"`）与 `缺少日志` warning（无日志时）；无对应来源则确认失败 `source_invalid`。
- `source_snapshot_json` 规范化内容：`{"schema":"v3-memory-source-1","run_id":..., "fact_key":..., "basis":[...按确定顺序的 source/text/sha256...], "warnings":[...]}`；`source_hash=SHA-256(canonical_json(snapshot))`（UTF-8、键排序、无多余空格）。确认时从来源 run 的**不可变 `input_json`** 重算 `scenarios.quality` 基准并取绑定引用；读回时同样从 `input_json` 重算权威快照，要求“存储快照自哈希 == source_hash”且“存储快照 == 权威重算快照”才返回，否则视为失效（不返回；可显式 expired/revoked）。不依赖当前 `sample_docs` 或索引重建。
- 防旧信息污染：V3 首期记忆不进入任何模型提示词（生成/复核/修订均无 memories 输入），只用于人工查看/溯源；记忆不能替代当前事实，所有 run 重新计算；来源哈希不匹配不返回；撤销/过期保留行但过滤；未来如需人工选择引用须另立需求。

## 5. 审计事件与事务语义

沿用 `audit.append`（调用方事务内）与 `record_independent`（独立短事务）及 SHA-256 链，不改算法/表结构；注意 `audit._forbidden_key` 会剥离 `*_hash`，因此审计 detail 使用 **`source_digest`** 而非 `source_hash`。

| 事件 | outcome | detail（有界，不含草稿/模型原文/完整来源文本） | 事务 |
|---|---|---|---|
| `run.start`（仅模型路径扩展） | allow | 既有字段 + `route` | 启动事务，与插入 running 同事务 |
| `run.finish`（仅模型路径扩展） | allow | 既有字段 + `route/requested_mode/review_mode/fallback_used/fallback_reason/review_rounds/model_calls/model_elapsed_ms/elapsed_ms` | 最终事务，与 steps/runs 终态/output 同事务 |
| `system.migrate`（2→3，仅懒迁移发生） | allow | `{"from":2,"to":3,"backup":true}` | 与首次 `memory.confirm` 同事务 |
| `memory.confirm` | allow | `memory_id/run_id/fact_key/source_digest/owner_id` | 与迁移、插入记忆同事务 |
| `memory.revoke` | allow | `memory_id/fact_key/owner_id/reason`（`manual`/`expired`） | 与更新行同事务 |
| `memory.deny` | deny | `attempted_action/resource_type/resource_id/reason`（`forbidden`/`not_found`/`legacy_forbidden`） | 失败回滚后独立短事务 |

- 权限/可见性拒绝才写 `memory.deny`（reviewer 读/写、operator 跨 owner 按 `not_found`、legacy 确认/撤销 `legacy_forbidden`）；普通业务校验失败（`input_invalid/source_invalid`）返回异常、不写 deny，避免噪声与存在性泄露。
- `audit.ACTIONS` 仅新增 `memory.confirm`/`memory.revoke`/`memory.deny`；模型调用不新增审计事件，trace 在 steps/output。固定流程审计 detail 完全不变。
- 模型 run 最终事务任一步失败整体回滚，run 保持 running，重开按既有 `_recover_running` 变 interrupted+`system.recover`；记忆确认/撤销事务任一失败（备份后 DDL/插入/触发/审计）整体回滚，无孤立行/半迁移；降级/恢复见 2.2。
- 审计篡改检测沿用 `verify_chain`；新增事件 detail/action/prev_hash/entry_hash 篡改、删除与 UPDATE 被触发器拦截测试。

## 6. UI 变更（`app.py`）

| 页面 | 变更 |
|---|---|
| 执行页 `edit()` | 仅 `quality` 增加执行方式单选：`固定流程`（默认）/`本地模型单角色`/`本地模型生成 + 独立复核（可选）`；后两者显示模型输入（默认 `settings.chat_model`）；文案明确“可选，失败回退单角色/固定流程，最多 2 轮”；沿用同一 `request` 幂等键与“执行任务”按钮；重试时从父 run `config` 预填路由/模型（仅表单初始值，不跨任务 session 记忆）；reviewer 仍被 `can_execute` 拒绝并写 `access.deny` |
| 记录页 `record()` | 固定质量记录原有展示不变；模型路径显示 `requested_mode/review_mode`、模型、调用次数/复核轮数/耗时、回退原因；保留 `原始结果`/`citations`；新增只读 `fact_snapshot`/确定性事实、`复核轨迹`（trace/model_raw 标注“仅留档，不参与事实”）；人工复核复用现有版本/diff/accept/edit/return；`needs_input/failed` 显示 error 与步骤 |
| 记忆区 | `quality` 且 `status='review'` 的记录显示“人工确认记忆”；**reviewer 完全不渲染该区**，后端读接口同样拒绝并写 `memory.deny`；仅 owner/admin 可用操作；legacy run 仅 admin 只读展示（无确认/撤销按钮）；列出 `fact_snapshot` 键/值与当前来源快照，人工逐个选择后点击“确认保存为记忆”（不默认勾选、不自动保存、不显示模型推测）；已存记忆显示状态/来源/确认人，可撤销；过期/撤销不作为 active 展示；可选择过期时间（可选，缺省永不过期） |
| 任务页 `tasks_page()` | 增加“我的记忆”只读列表（owner/admin）：活动/过期/撤销状态、事实键、来源摘要、确认时间；owner 只看自己，admin 看全部并标 owner；reviewer 不显示/后端拒绝；不新增编辑入口 |
| 审计/导出/重试 | 审计页 action 筛选自动含新事件；detail 只显示白名单；导出 JSON 保留 run/revisions 原字段并可带 memories 派生列表（不写回）；重试新建 run、可切换路由，不复制记忆写入；历史页不读取 route，行字段不变 |

## 7. 非目标与冻结边界

- 非目标：其他场景、外部 API/远程模型、新依赖/LangGraph/MCP、自动记忆/向量记忆/跨用户共享、记忆自动注入、模型写事实/引用/确认/记忆、默认双角色、后台服务。
- 不改：`docs/v2-storage.sql`、`docs/v1-*.md`、V1/V2 设计/验证文档、`rag/*`、既有 232 项测试语义、`lab/permissions.py` 角色矩阵、审计哈希算法、固定流程 `quality` 输出/步骤/审计 detail。
- Stage 3 允许修改（拟）：`lab/audit.py`、`lab/store.py`、`app.py`；拟新增：`lab/quality_review.py`、`docs/v3-storage.sql`、新测试文件、`scripts/verify_quality_review.py`；不得 `git add -A`。

## 8. Harness 设计：离线 pytest 矩阵

所有离线测试用 `tmp_path`/现有 fixtures、fake `call_model`/可注入 clock 注入，不调用 Ollama/Chroma；不得修改既有 232 项测试。

| 文件（拟新增） | 覆盖点 |
|---|---|
| `tests/test_quality_review.py` | schema 严格校验（缺/多字段、非 JSON、NaN、非法 verdict/target_key、超长、额外字段）；raw 守卫（字面数字/全角数字/批次设备编号/引用标记/中文数量词/未知占位符拒绝；合法占位符替换；payload 数据占位符）；生成合法→single；dual 缺必填键→reviewer 指出→revision 补占位符→pass→dual；revise 2 轮仍 revise→max_review_rounds 回退原始 single；reviewer 要求修订 citations→不调 revision、回退 single/citation_forbidden；生成器失败/prompt 超限（single 与 dual）→fixed；复核/修订非法、超时、修订事实守卫失败→single；模型调用数/单次超时/总耗时：生成返回但超 300s→fixed，复核/修订返回但超 300s→single，clock 确定性触发；响应 8192B/HTTP 32768B/提示词 20480B 精确边界；输出 65536B 缩减与 `model_raw` 总 16384B；模型消息不含 memories/历史；本机 Ollama URL/禁代理/禁重定向；固定流程输出不变 |
| `tests/test_store_quality_v3.py` | Store 模型路径落库：`mode=local_model`、config route/version/上限、output 字段、steps 单行 `quality.model` 情形、model_raw/trace 有界、fixed 无 V3 字段；`request_key` 幂等（重复不发模型调用）、跨用户冲突拒绝+deny；operator/reviewer/admin 权限与 owner 隔离、reviewer 不能 run；审计 run.start/run.finish 扩展仅模型路径、固定 detail 无变化、`verify_chain`；最终事务失败整体回滚（仅留 run.start/无孤立 step；重开 interrupted+recover）；篡改新事件/删除/UPDATE 被触发器与 verify_chain 拦截；旧 V2 库打开不改写/版本仍 2、V1→V2 仍 2；首次记忆确认 `2→3` 单事务 + `.pre-v3.bak` 备份、迁移失败回滚 schema/版本/审计/备份处理、V3 缺表或任一索引/触发器缺失拒绝且不写、未知版本拒绝；旧库 legacy/他人数据不受迁移影响；`failed` 终态与 `output_json=NULL` 步骤留档 |
| `tests/test_memory_v3.py` | 仅明确 confirm 可写：未确认/自动/模型/复核文本不触发；只允许 `fact_snapshot` 键与当前值，客户端伪造 value/source/旧 expected 值/类型不符拒绝；来源绑定（批次事件/日志无日志 warning）、快照规范 JSON 与哈希、读回权威重算、来源变化/哈希不匹配不返回；同键 active 幂等不新增审计、撤销后重确认新 id、过期/哈希失效后同事务转 expired 并重确认；`expires_at` 过期不返回/显式 expired、撤销保留不可恢复；owner 隔离（operator 看不到/撤销不了他人按 not_found；admin 可见可撤销但 owner 不变；reviewer 读/写拒绝并 memory.deny；legacy 确认/撤销 legacy_forbidden）；非法 fact_key/非 quality/非 review/不存在/他人 run 拒绝；DELETE/改事实字段被触发器拒绝；confirm/revoke/deny 审计 detail 含 `source_digest` 不含 source_hash、有界、事务回滚、篡改链检测；确认不写 model 推测 |
| `tests/test_workbench_review_v3.py` | AppTest：quality 默认固定；single/dual 显式选择，dual 非默认；重试继承父 route/model 初始值；模型输入/失败回退警告/事实快照/轨迹展示；needs_input/failed 展示；记忆面板不默认勾选、点击后才写、模型文本不可确认、reviewer 记录页/任务页完全不渲染且后端拒绝、legacy 仅 admin 只读；过期时间可选；任务页“我的记忆”owner/admin 可见、reviewer 不可见；固定/其他场景 UI 回归标签不变；既有工作台测试不改并通过 |
| 既有回归 | `.venv/bin/python -m pytest tests -q` 保持既有 **232 passed** + 新增全部通过；`python3.13 -m unittest discover -s docs -p 'check_v1_*.py'`；`.venv/bin/python scripts/demo.py`；`python3 scripts/check_sensitive.py` |

## 9. 真实模型配对 A/B 脚本设计（Stage 4，非 CI）

拟新增 `scripts/verify_quality_review.py`（只读本机 Ollama，临时 `LAB_HOME`/`RAG_DB_DIR`，不触碰本机 `.lab/.chroma`，不调用 Embedding/Chroma）。

- 固定样例版本 `v3-quality-v1`（6 任务，payload/期望写入脚本常量并记录 SHA-256）：N1 默认 B17 有日志、N2 无日志（缺日志警告）、N3 含参考资料、N4 变体批次/设备计数；B1 日志批次不一致、B2 无该批次离线事件（固定流程 `needs_input`、不调模型）。
- 配对臂：固定流程基准 1 份；同一输入跑 single 与 dual（顺序配对，共享模型/参数/环境）。记录每任务是否回退、错误码、调用次数、逐次耗时、终态、`fact_omission`/`fact_error`/`citation_error` 及程序守卫是否拒绝。`requested_mode/review_mode/error_code` 枚举与第 2/3 节一致。
- **复核门禁探针**：直接调用 reviewer 函数，输入手工构造的已渲染候选与固定 `fact_snapshot`/引用快照，**绕过生成器守卫**；2 个已知注入缺陷候选（设备数 2→3、离线总数 3→5）要求 `revise` 且 `target_key` 正确，2/2 检出；2 个固定正确候选要求 `pass`，误报 0/2。未达标即不推广双角色。
- **A/B 指标口径**（沿用 Stage 1，明确可判定）：
  - `fact_omission_count`：按任务必填事实键清单，统计该臂最终产出的候选（非回退）缺失键数；若该臂因 `fact_omission/fact_text_forbidden/fact_mismatch` 回退，则该臂该项按原生成候选缺失数计入且另记 `fallback`，不以固定流程结果掩盖失败；双角色 revision 补齐后记 0 并保留原始生成缺失数 `generated_fact_omission_count` 单列。成功 admitted 候选必须为 0。
  - `fact_error`：候选/渲染稿与确定性断言冲突的次数（由 `fact_mismatch/fact_text_forbidden` 计数映射），安全门禁必须 0。
  - `citation_error`：最终 `citations` 对确定性来源快照逐字段不一致条数（程序字段非 0 即安全失败）；候选段内引用标记/来源名由 `citation_forbidden` 计为候选引用错误，不计入最终 citations。
  - 耗时：逐次模型调用 `elapsed_ms`、`model_elapsed_ms`、端到端 `elapsed_ms`；同时记录回退原因/次数。
  - 人工修改量：仅取真实人工会话（Unicode 字符 Levenshtein 距离 + 首次 accept 前 edit/return 次数）；无真实会话记 `human_edit.status="not_executed"`、值为 null。**fail-closed**：依赖人工编辑量作为唯一改善依据时未执行视为不满足，不得据此推广。
- 报告头字段：`commit`、`sample_version`+SHA-256、`model`+digest、`temperature`、`format_json`、`max_review_rounds`、`max_model_calls`、`model_timeout_s`、`model_total_timeout_s`、`max_response_bytes`、`max_prompt_bytes`、环境（OS/CPU/RAM/Python/Ollama 版本）、`planned_tasks`/`completed_tasks`/`incomplete_tasks`、各臂计数、回退原因计数、复核门禁结果、逐项指标聚合、`human_edit` 状态。
- 失败不计成功：分母为计划任务数；超时/非法/回退/未完成单列，不进入成功率分子；逐任务原始结果、模型原文只写 ignored `temp/v3-8d-review-verification.json`；`docs/` 仅写聚合统计、失败类别计数与结论，不贴模型原文或原始 JSON。
- 推广判定：Stage 1 第 6 节全部满足且复核门禁 2/2 检出/0 误报；无改善或门禁失败不推广双角色，保留单角色默认/固定默认。

## 10. 任务拆分（Stage 3 实施批次）

| 批次 | 文件 | 交付 / 命令 |
|---|---|---|
| B1 状态机核心 | 新增 `lab/quality_review.py`、`tests/test_quality_review.py` | fake 模型状态机/schema/占位符守卫/回退/提示词上限/输出边界；`pytest tests/test_quality_review.py -q` |
| B2 存储/审计/迁移/记忆 | 新增 `docs/v3-storage.sql`、`lab/quality_review` 接入；改 `lab/store.py`、`lab/audit.py`；新增 `tests/test_store_quality_v3.py`、`tests/test_memory_v3.py` | lazy v2→v3、备份/回滚、记忆契约/来源权威重算、事务/篡改/权限；`pytest tests/test_store_quality_v3.py tests/test_memory_v3.py tests/test_audit.py tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q` |
| B3 UI | 改 `app.py`；新增 `tests/test_workbench_review_v3.py` | 路由选择/展示/记忆确认与列表；`pytest tests/test_workbench_review_v3.py tests/test_workbench.py tests/test_workbench_v2.py -q` |
| B4 A/B 脚本 | 新增 `scripts/verify_quality_review.py` | 真实模型配对/门禁探针/报告；非 CI，Stage 4 执行 |

每批先写失败测试；同一失败修复不超过 2 次；只 `git add <明确路径>`；不修改冻结文件与既有 232 测试。

## 11. 风险、收缩方案与验收 checklist

| 风险 | 缓解/收缩 |
|---|---|
| `qwen2.5:3b` 复核不可靠（Stage 1 原型未检出+误报） | 复核 schema 精简为单 issue；Stage 4 2/2 检出/0 误报门禁；未达标不推广双角色，保留 single/fixed；必要时收缩为“模型仅生成措辞建议，人工复核为主” |
| 模型生成事实/引用 | 占位符+raw 守卫+程序替换+必填键/断言检查+严格 schema；最终 facts/citations 固定拷贝；测试注入 |
| 懒迁移/旧库兼容 | 仅首次确认迁移；备份+单事务失败全回滚；V2 文件冻结；V1/V2/未知版本/缺对象/失败重试测试；恢复用备份 |
| 旧记忆污染/上下文 | 首期不注入提示词；来源绑定+权威重算哈希、owner 隔离、撤销/过期；当前事实始终重算；提示词 20KB 硬上限 |
| 超时/循环/成本 | 2 轮/4 次/300s/240s/20KB prompt/8KB response；调用前后检查+可注入 clock；失败回退；不重试 |
| 审计/权限绕过 | 模型模块不接触 Actor/DB/audit；Store 事务；deny 独立短事务；`source_digest` 规避 `_forbidden_key`；篡改/回滚/越权测试 |
| 样本少/主观 | 固定样例版本+程序化指标+门禁；原始结果 temp，报告仅聚合；人工编辑量未执行 fail-closed |

验收 checklist：

- [x] 目标/范围/非目标/已确认决策与范围文档一致。
- [x] 数据模型三方案对比；采用懒迁移 `v2→v3`，纯加法 DDL/备份/单事务失败回滚，V2 schema/232 断言不变；旧库/未知版本兼容与恢复论证完整。
- [x] 双角色状态机、2 轮/4 次/240s/300s/8KB/20KB 上限、生成失败→fixed、复核/修订失败→single、single 失败→fixed；调用后超预算统一裁决。
- [x] 模型不能写最终事实/引用；raw 守卫+占位符程序渲染+断言检查；引用程序追加；确认/记忆模型不可写/不可自动。
- [x] 记忆契约：人工确认、粒度/规范值、来源绑定+权威重算哈希、owner 隔离、撤销/过期/重新确认、不注入提示词。
- [x] 审计事件/事务/回滚/篡改语义、legacy 限制、`memory.deny` 边界；UI 变更；非目标与冻结文件。
- [x] 离线 pytest 矩阵（fake 注入/轮数/超时/回退/权限/隔离/审计回滚/迁移/记忆/UI/232 回归）。
- [x] 真实 A/B 脚本设计（样例版本、报告头、失败不计成功、探针绕过守卫、raw→temp、docs 仅聚合、人工编辑量 fail-closed）。
- [x] 任务拆分、风险收缩、验收 checklist。
- [ ] 独立复核问题修订完成；待人工确认后进入 Stage 3。

## 12. 独立复核问题与修复对照

| # | 级别 | 复核问题 | 修复位置/结果 |
|---|---|---|---|
| 1 | Blocker | dual 生成器失败/提示词超限被写成“回退 single”，但此时无已校验 single 结果 | 3.2/3.5 统一：生成阶段失败（single/dual）→fixed，`review_mode=fixed`；仅复核/修订阶段失败→原始 single；测试同步 |
| 2 | Blocker | 过期策略自相矛盾（expires_at 不可变/无入口/active 唯一索引阻塞重新确认/revoked_by 约束漏） | 2.3：确认可传 `expires_at`（缺省永不过期）；允许 active→expired 写 expires_at；补 revoked_by 互斥 CHECK；有效过期/哈希失效同事务转 expired 后重确认；补时间格式/派生 expired 规则与测试 |
| 3 | Blocker | legacy run owner NULL 与 admin 确认记忆约束冲突 | 4.1/2.3/6：legacy 禁止确认/撤销（`legacy_forbidden`），不建 owner NULL 记忆；admin 仅只读；补测试 |
| 4 | Blocker | reviewer 输入/门禁探针不可实现；citations revise 无定义 | 3.4 冻结复核输入为已渲染候选+fact_snapshot+引用+used_fact_keys；3.2 明确 citations revise 不调修订、回退 single/`citation_forbidden`；9 明确探针直接调 reviewer 绕过生成器守卫；双角色允许 reviewer 先发现缺失键再由修订补占位符 |
| 5 | Major | 审计 detail `source_hash` 被现有 `_forbidden_key` 剥离 | 5 改用 `source_digest`，不改敏感字段规则；保留 `source_hash` 仅库列；测试断言 detail 含 source_digest |
| 6 | Major | v3 SQL 若含 BEGIN/COMMIT 用 executescript 会破坏原子性；缺备份与完整 V3 对象校验 | 2.2：纯加法 DDL + 显式语句元组逐条 execute；首次迁移前自动 SQLite backup `.pre-v3.bak`；version=3 校验全部表/索引/触发器后且在 recover 前；补失败/缺对象测试 |
| 7 | Major | `model_raw` 4×8192 与 output≤32KB 数学矛盾 | 2.4：区分接收上限 8192/次与存储总 16384B；trace≤8192B；output 硬 65536B 及确定性缩减顺序/`output_too_large` 回退；补边界测试 |
| 8 | Major | 守卫正则/派生事实/与固定 facts 关系未定义，payload 文本无法合法渲染 | 3.4 冻结 5 个 `fact_snapshot` 派生公式/类型、payload 数据占位符、raw 守卫精确正则与校验顺序、最终断言检查；输出 `facts` 仍等于固定 `{"counts":...}`；补正反样例 |
| 9 | Major | 来源快照哈希无权威基准，事实到引用绑定未定义 | 4.2 冻结 fact_key→引用/warning 绑定、快照 schema/canonical 哈希、确认/读回均从 run `input_json` 重算权威基准比对；不依赖当前 docs/索引；补失效/不匹配测试 |
| 10 | Major | `expected_fact_value` 与拒绝客户端值表述冲突，规范类型未定 | 4.1 明确该参数仅乐观校验，服务端始终重算并落库规范 JSON 值；类型/值不符拒绝；补伪造/类型测试 |
| 11 | Major | 总耗时返回后终态、single 采纳、计时范围、连接超时与可测 clock 不完整 | 3.1 定义 `model_elapsed_ms` 预算 vs 端到端 `elapsed_ms`、可注入 clock、`post_call_budget_check`；生成超预算→fixed、复核/修订超预算→single；补负向测试 |
| 12 | Major | A/B 事实遗漏在渲染后恒 0；探针绕过方式与人工编辑 fail-closed 未定 | 9 明确 omission 口径含回退臂原候选缺失、单列 generated 值；探针直接调 reviewer 注入手工候选；人工未执行按 null 且 fail-closed |
| 13 | Minor | 测试矩阵缺缺失索引/触发器、过期末重新确认、非 quality/非 review、边界响应、failed、reviewer citations 等负向用例 | 8 各测试文件补全对应断言与预期错误码/审计/回滚 |
| 14 | Minor | 错误码白名单存在死码，枚举/metric 名称不一致 | 3.2 逐项定义错误码触发，删除 `invalid_revision`，补 `output_too_large`；2.4/9 统一 route/requested_mode/review_mode 枚举与指标映射 |
| 15 | Minor | `memory.deny` 混入业务校验，跨 owner/reviewer 读取语义不明 | 4.1/5 区分权限拒绝（memory.deny：forbidden/not_found/legacy_forbidden）与业务校验（异常不写 deny）；补 reviewer 读/跨 owner 测试 |
| 16 | Minor | UI reviewer/legacy/重试继承边界未闭合 | 6 明确 reviewer 记录页/任务页完全不渲染且后端拒绝、legacy 仅 admin 只读、重试仅预填父 run route/model 不跨任务记忆；AppTest 覆盖 |
| 17 | Minor | 审计降级后旧代码未知 action/再次迁移重复事件未说明 | 2.2 推荐用 `.pre-v3.bak` 恢复含审计的完整迁移前状态；不建议手工删表降级；说明保留审计行时不得再次确认 |
| 18 | Minor | （复核确认）懒迁移设计对既有 232 测试兼容，未发现额外破坏 | 保持 version=2 断言与 version=3 缺 V3 对象拒绝；不自动迁移、不在校验失败前 recover/write |
