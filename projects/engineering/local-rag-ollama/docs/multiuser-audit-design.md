# V1.1 多用户权限与审计 · Stage 2 设计评审稿

状态：Stage 2 已确认并实现完成（Stage 3/4 已完成，验证见 [multiuser-audit-verification.md](multiuser-audit-verification.md)）。分支 `feature/agent-multiuser-audit`，基线 `d260e73`。上游需求见 [multiuser-audit-scope.md](multiuser-audit-scope.md) 与 [v1-architecture.md](v1-architecture.md)；V1 契约见 [v1-storage.sql](v1-storage.sql)（冻结，不修改），V2 契约见 `docs/v2-storage.sql`。范围仍为本机单进程 Streamlit + SQLite + 本地 Chroma/Ollama，不引入外部服务。

## 1. 目标、范围与已确认决策

目标：在 V1.0 九类流程、复核、重试、导出与 B17 关联之上，加入三角色登录、数据归属隔离、只追加审计哈希链与 V1→V2 迁移；越权与未认证访问明确拒绝并留审计，不泄露资源存在性。

已确认决策（不再列为未决）：

| # | 决策 |
|---|---|
| 1 | 三角色固定为 `operator`（操作员）、`reviewer`（复核员）、`admin`（管理员）。 |
| 2 | 审计查看：admin 查看全部；operator / reviewer 仅查看本人作为操作者的审计（只读）；审计导出仅 admin，operator / reviewer 不可导出。 |
| 3 | 登录连续失败 5 次锁定 15 分钟；登录成功清零；admin 可解锁/重置；不存在用户也做 dummy bcrypt 校验，提示不泄露用户是否存在。 |
| 4 | 页面首次无用户时创建首个 admin；密码最小长度 8；bcrypt（`requirements.txt` 已有 `bcrypt==4.2.0`，rounds 可配置供测试降耗时）；无自助注册。 |
| 5 | reviewer：可查看全部非 legacy 任务/记录，可对全部非 legacy `review` 记录执行复核（edit/accept/return），可导出非 legacy 记录；不可执行/重试/关联上游/管理索引/管理用户；任务清单全部非 legacy 只读。 |
| 6 | operator：执行/重试、查看/修订/导出/任务清单仅本人记录；关联上游仅本人可见记录。 |
| 7 | admin：全部权限含 legacy；可执行/重试任意可见父任务；可关联任意可见上游；管理用户；重建/回切索引；查看/导出全部审计与校验哈希链。 |
| 8 | legacy = 迁移前 V1 历史（`owner_id IS NULL`），仅 admin 可见/可操作。 |
| 9 | 未知数据库版本停止写入（抛 `ValueError`，不执行任何 DDL/写入）。 |

边界澄清：V1 的 `knowledge` 属于九类可执行任务，reviewer 按决策 5 不可执行；知识库页面的索引片段统计对登录角色只读可见，重建/回切仅 admin。任务清单归属按运行记录所有者；admin 重试他人记录生成的新记录归 admin（执行者），原 `parent_id` 保留。

## 2. 架构与模块职责

| 文件 | 状态 | 职责 |
|---|---|---|
| `lab/auth.py` | 拟新增 | bcrypt 哈希/校验（可配置 rounds、模块级 dummy hash）、密码策略、登录/锁定/解锁、用户创建/停用/启用/改角色/重置密码、会话解析（每次从 DB 重查）、UTC 时间 helper。 |
| `lab/permissions.py` | 拟新增 | 纯函数权限矩阵、`Actor` 数据类、可见性 SQL 片段（runs/tasks/audit）、`PermissionDenied`/`NotFound` 异常定义。不访问数据库。 |
| `lab/audit.py` | 拟新增 | 审计事件模型、规范化 JSON、哈希链计算与 `append`（事务内/独立短事务两种入口）、`verify_chain`、审计查询过滤与导出载荷。不包含 Streamlit 逻辑。 |
| `lab/store.py` | 修改 | V2 Schema 初始化与 V1→V2 迁移；所有 `run/get/revise/history/tasks/export/audit` API 接收 `Actor` 并在 Store 层强制鉴权；包裹业务事务与审计；启动恢复；全局 `request_key` 冲突处理；任务 owner 维度去重/冲突；parent/link 归属校验；`get` 缺 ID 返回 `NotFound`。 |
| `lab/links.py` | 保持 | 纯字段映射与来源快照；演员可见性由 Store/UI 校验，不在此拼 SQL。 |
| `app.py` | 修改 | 认证门禁、首启建管、角色化导航与页面、record/id 防伪造、导出 `on_click` 审计回调、错误分类提示、退出清空会话与业务 state。 |
| `docs/v2-storage.sql` | 已实现 | 新库完整 V2 契约（`PRAGMA user_version = 2`），与 `v1-storage.sql` 并存。 |
| `scripts/demo.py` | 修改 | 创建临时 V2 库并 bootstrap admin，以 admin `Actor` 调用 Store，行为与输出保持。 |
| 测试 | 拟新增/修改 | 见第 9、10 节；新增 `tests/conftest.py` 共享 fixture。 |

依赖方向：`app.py → lab/store.py → {lab/auth.py, lab/permissions.py, lab/audit.py, lab/scenarios.py, rag/*}`；`lab/permissions.py`、`lab/audit.py` 为基础模块，不反向依赖 `app.py` 或 Streamlit。

## 3. V2 数据模型（`docs/v2-storage.sql`）

所有连接（`Store.connection` 与测试连接）必须设置：

```sql
PRAGMA foreign_keys = ON;
PRAGMA recursive_triggers = ON;
```

`recursive_triggers=ON` 用于让 `INSERT OR REPLACE` 触发的隐式删除也命中删除保护触发器；业务 SQL 本身不使用 `REPLACE`。每个表列约束在 V2 契约与原 V1 列/CHECK 基础上增补如下。

### 3.1 users（新表）

| 列 | 定义 |
|---|---|
| `id` | `TEXT PRIMARY KEY NOT NULL`，应用层 UUID hex |
| `username` | `TEXT NOT NULL COLLATE NOCASE UNIQUE`，去首尾空白、非空、长度 1–32 |
| `password_hash` | `TEXT NOT NULL`，bcrypt 哈希，不存明文 |
| `role` | `TEXT NOT NULL CHECK(role IN ('operator','reviewer','admin'))` |
| `active` | `INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))` |
| `failed_attempts` | `INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts>=0)` |
| `locked_until` | `TEXT`，应用层 UTC ISO 时间或 NULL |
| `session_version` | `INTEGER NOT NULL DEFAULT 1 CHECK(session_version>0)` |
| `created_at` / `updated_at` | `TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP` |

用户只停用不物理删除，保证审计与 owner 外键可追溯；停用用户名不可复用。

### 3.2 runs（V2 定义）

沿用 V1 全列、CHECK 与状态约束，新增：

- `owner_id TEXT REFERENCES users(id)`；legacy 行为 `NULL`，新 run 必须非空（触发器 + 应用层）。
- 索引：`run_history ON runs(owner_id, scenario, started_at DESC)` 与 `run_owner_time ON runs(owner_id, started_at DESC)`；`request_key` 继续全局 `UNIQUE`（冲突语义见第 6 节）。
- 触发器：
  - `retry_guard`（保留语义）：`parent_id` 非空时必须存在同场景且 `status!='running'` 的父 run。parent 的归属/可见性由 Store 校验（admin 允许跨 owner 重试，故触发器不限制同 owner）。
  - `run_owner_guard BEFORE INSERT ON runs WHEN NEW.owner_id IS NULL` → `RAISE(ABORT,'run owner required')`。仅约束新插入；legacy 迁移复制完成后才建触发器。
  - `run_update_guard`（V1 基础上增加 `NEW.owner_id IS NOT OLD.owner_id`）：继续禁止修改 `id/request_key/parent_id/scenario/mode/input_json/config_json/started_at/owner_id`，且只允许 `running → 终态` 的单向转换。

### 3.3 steps（沿用 V1）

字段与主键 `(run_id, seq)` 不变；仍以外键引用 `runs(id)`。

### 3.4 revisions（V2 定义）

沿用 V1 全列、主键 `(run_id, version)` 与追加保护，新增：

- `actor_id TEXT REFERENCES users(id)`；legacy 修订为 `NULL`，新修订必须非空。
- `revision_guard`（V2）在 V1 三条件（run 为 `review`、`version = max+1`、`return` 非空 note）基础上增加 `OR NEW.actor_id IS NULL`。
- `revision_no_update` / `revision_no_delete` 保持拒绝 UPDATE/DELETE。

### 3.5 tasks（V2 重建）

V1 全局主键 `(source_type, source_id, action_id)` 会导致不同用户相同来源编号互相冲突，故改为按 owner 维度唯一：

| 列 | 定义 |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `owner_id` | `TEXT REFERENCES users(id)`；legacy 为 `NULL`，新任务非空 |
| `source_type` / `source_id` / `action_id` | `TEXT NOT NULL` |
| `title` | `TEXT NOT NULL` |
| `due_on` | `TEXT` |
| `run_id` | `TEXT NOT NULL REFERENCES runs(id)` |

约束与索引：

```sql
CREATE UNIQUE INDEX task_identity
  ON tasks(ifnull(owner_id,'~legacy'), source_type, source_id, action_id);
CREATE INDEX task_owner_due ON tasks(owner_id, due_on);
```

- 哨兵 `~legacy` 与用户 UUID 不会碰撞，legacy 任务集合独立于任何用户。
- `task_owner_guard BEFORE INSERT ON tasks`：`NEW.owner_id IS NULL` 或不存在 `runs.id=NEW.run_id AND runs.owner_id=NEW.owner_id` 时 ABORT，防止新任务缺失 owner 或挂到他人 run。
- 新任务写入 `owner_id = 当前执行者`；去重/冲突查询与唯一索引均为 owner 维度（legacy 为哨兵维度）。

### 3.6 audit_log（新表）

| 列 | 定义 |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `created_at` | `TEXT NOT NULL`，应用层 UTC ISO 时间（`YYYY-MM-DDTHH:MM:SSZ`） |
| `actor_id` | `TEXT REFERENCES users(id)`，匿名/系统可 NULL |
| `actor_name` | `TEXT NOT NULL`，操作时快照用户名/anonymous/system |
| `action` | `TEXT NOT NULL`，事件名见第 7 节 |
| `resource_type` | `TEXT NOT NULL`，如 `run/user/task/audit/index/database` |
| `resource_id` | `TEXT` |
| `outcome` | `TEXT NOT NULL CHECK(outcome IN ('allow','deny'))` |
| `detail_json` | `TEXT NOT NULL CHECK(json_valid(detail_json))`，规范化 JSON，不含密码/哈希/完整草稿 |
| `prev_hash` | `TEXT NOT NULL CHECK(length(prev_hash)=64)` |
| `entry_hash` | `TEXT NOT NULL CHECK(length(entry_hash)=64)` |

- 索引：`audit_actor_time ON audit_log(actor_id, id DESC)`、`audit_action_time ON audit_log(action, id DESC)`。
- 触发器：`audit_no_update BEFORE UPDATE ON audit_log` 与 `audit_no_delete BEFORE DELETE ON audit_log` 均 `RAISE(ABORT,'audit log is append-only')`。
- 全部连接开启 `recursive_triggers`，避免 `REPLACE` 隐式删除绕过保护。

### 3.7 版本与导出兼容

- V2 脚本末尾 `PRAGMA user_version = 2`；`docs/v1-storage.sql` 保持冻结。
- `config.version` 继续为 `"1.0"`，不改既有导出断言；导出 JSON/Markdown 保留 V1 字段，新增 `owner_id`、修订 `actor_id` 属附加字段。

## 4. V1→V2 迁移与启动恢复策略

`Store.__init__(path)` 在写任何业务数据前执行，按以下顺序：

1. 建目录，打开连接并设置 `foreign_keys=ON`、`recursive_triggers=ON`。
2. 读取 `PRAGMA user_version`：
   - `0` 且库内无任何 sqlite_master 对象：执行 `docs/v2-storage.sql`（脚本自带 `BEGIN/COMMIT`，无挂起事务，可 `executescript`）创建全新 V2 库。
   - `0` 但库中已有对象：视为未知/损坏，抛 `ValueError("无法识别任务数据库版本，停止写入")`。
   - `1`：执行下述 V1→V2 迁移。
   - `2`：直接进入启动恢复。
   - 其他任何值：抛同类 `ValueError`，不做 DDL、不写恢复、不写审计。
3. 启动恢复：`UPDATE runs SET status='interrupted',error='上次执行中断',finished_at=CURRENT_TIMESTAMP WHERE status='running'`；若有行被更新，同事务追加一条 `system.recover` 审计（detail 含数量）。仍遵守单进程边界：`app.py` 用 `st.cache_resource` 单例仅初始化一次；测试或重启通过重新打开触发恢复；多进程/多 worker 不在范围。

V1→V2 迁移必须单事务，禁止 `executescript` 包裹含挂起 `BEGIN` 的迁移（`sqlite3.executescript` 会隐式提交，破坏原子性）。实现方式：`Store` 内迁移函数用 `db.execute("BEGIN IMMEDIATE")` 后逐条 `db.execute` 执行，任一步异常 `ROLLBACK` 并抛错，库保持 `user_version=1` 且无半成品。步骤：

1. 创建 `users`、`audit_log` 及审计保护触发器。
2. `ALTER TABLE runs ADD COLUMN owner_id TEXT REFERENCES users(id)`；删除并重建 `retry_guard`、`run_update_guard`（含 `owner_id` 不可变）与 `run_owner_guard`；重建 runs 索引。旧 runs 保留，`owner_id` 自然为 `NULL`（legacy）。
3. `ALTER TABLE revisions ADD COLUMN actor_id TEXT REFERENCES users(id)`；删除并重建 `revision_guard`（要求新插入 `actor_id` 非空）。旧修订保留 `actor_id=NULL`，不改写历史草稿/意见。
4. 重建 tasks：`CREATE TABLE tasks_v2`（V2 定义）→ `INSERT INTO tasks_v2(owner_id, source_type, source_id, action_id, title, due_on, run_id) SELECT NULL, source_type, source_id, action_id, title, due_on, run_id FROM tasks` → `DROP TABLE tasks` → `ALTER TABLE tasks_v2 RENAME TO tasks` → 创建 `task_identity`、`task_owner_due` 与 `task_owner_guard`。保留原任务业务字段，`owner_id=NULL`。
5. 迁移不伪造历史审计，不补造历史登录/运行事件；仅在同一事务末尾追加一条 `system.migrate`：`actor_id=NULL`、`actor_name='system'`、`action='system.migrate'`、`resource_type='database'`、`outcome='allow'`、detail `{"from":1,"to":2}`。这是审计链创世条目（`prev_hash` 为 64 个 `0`）。
6. 设置 `PRAGMA user_version = 2`，`COMMIT`。

迁移失败（含触发器/约束错误、模拟磁盘/异常）必须整体回滚：runs/steps/revisions/tasks 保持 V1 原样，重开仍识别 `user_version=1` 并可再次尝试；不留下 `users`/`audit_log` 半表。

## 5. 身份、密码、锁定、会话设计

### 5.1 密码与账号

- 哈希：`bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=rounds))`；rounds 从环境变量 `LAB_BCRYPT_ROUNDS` 读取，默认 12，合法范围 4–15；测试固定为 4 以降低耗时。
- 密码策略：最小 8 字符，且 UTF-8 字节长度 ≤ 72（避免 bcrypt 截断）；用户名去空白后 1–32 字符、非空、大小写不敏感唯一；角色仅三角色。
- dummy 校验：模块加载时用当前 rounds 生成一个有效 bcrypt 哈希，登录时用户不存在则对该 dummy 执行 `checkpw`，与存在用户耗时形态一致；不存在用户、密码错误、已停用、锁定对外均返回同一句提示（如“用户名或密码错误，或账号暂不可用”），不泄露存在性/锁定细节。审计详情可记录内部原因，仅 admin 可见。
- 无自助注册/找回密码；首个 admin 由页面首启表单创建，事务内 `BEGIN IMMEDIATE` 重新检查 `count(users)=0`，并发重复提交只有首个成功，记录 `user.bootstrap`（actor 为该 admin 或 system 语义见第 7 节）。

### 5.2 登录失败与锁定

- 状态字段：`users.failed_attempts`、`locked_until`（UTC ISO）。时间通过可注入时钟获取，便于测试 15 分钟边界且不依赖真实等待。
- 流程：先只读查用户并执行一次 bcrypt 校验（不存在用 dummy），再 `BEGIN IMMEDIATE` 重读最新状态并原子更新，避免长 bcrypt 占用写锁、同时串行化并发失败计数：
  - `locked_until > now`：拒绝登录，提示通用失败，不改写锁定计数，记录 `auth.login` deny（detail 标 locked）。
  - 锁定已过期：清除 `locked_until/failed_attempts` 后按正常尝试处理。
  - 密码正确且 `active=1`：`failed_attempts=0, locked_until=NULL`，记录 `auth.login` allow。
  - 密码错误（或账号停用）：`failed_attempts+1`；达到 5 时设 `locked_until = now + 15 分钟`，并记录 `auth.lock`；同时记录 `auth.login` deny。成功登录清零。
- admin 解锁：清空 `failed_attempts/locked_until`，记录 `user.unlock`。admin 重置密码：写新哈希、清空失败计数与锁定、`session_version+1`，记录 `user.password_reset`（不记录密码/哈希）。
- 并发失败：多个登录失败请求在 `BEGIN IMMEDIATE` 内重读并递增，计数不丢失；第 5 次触发锁定。

### 5.3 会话与即时生效

- `st.session_state` 仅保存 `user_id`、`session_version`（不存密码/角色缓存）。每次页面 rerun 与每个 Store/认证操作都按 `user_id` 重查 DB：
  - 用户不存在、`active=0`、或 DB `session_version` 与 session_state 不一致 → 会话失效：记录一次 `access.deny`（reason `session_invalid`，若可定位 actor 则带 actor_id；随后清空 state，避免重复刷审计），跳回登录页。
  - 角色始终取 DB 当前 `role`，管理员改角色后下一次操作立即按新角色判定，不要求登出。
- `session_version` 递增时机：停用账号、重置密码。角色变更即时生效但不递增；重新启用已停用账号不重置 `session_version`，因此停用前的旧会话仍无效。
- 停用/改角色/重置密码对长任务的 TOCTOU 策略：任务启动时强校验执行权限并记录 owner；若执行期间用户被停用/改角色，任务仍以“已启动操作”继续执行并写回终态与审计（不再重新要求执行权限），owner 不变；其他所有操作（查看、复核、导出、重试、关联、用户/索引管理）每次都重新鉴权。
- 登录锁定不注销已登录会话；仅停用账号与重置密码使旧会话失效。多会话（同账号不同浏览器）允许，除上述版本失效外互不干扰。
- 退出：写 `auth.logout` 后清空整个 `session_state`（含 `page/kind/parent/request/selected` 及带用户前缀的 widget 状态/下载键），回到登录页。

## 6. 权限矩阵与 API 契约

### 6.1 Actor 与异常

```python
@dataclass(frozen=True)
class Actor:
    id: str
    username: str
    role: str  # operator | reviewer | admin
```

异常层次（`lab/permissions.py` 或公共模块）：

- `PermissionDenied(LabError)`：角色本身无权执行某类动作（如 reviewer 执行任务、非 admin 管理用户/索引/导出审计），不含资源存在性信息。
- `NotFound(LabError)`：资源不存在 **或** 当前 actor 不可见（含 legacy 对非 admin、他人运行/任务、伪造 ID）；统一消息“记录不存在或无权访问”，不泄露存在性。`get`/`revise`/retry parent/link 查询均走此规则。
- `ValueError`：输入/状态校验失败（草稿为空、非 review、版本冲突、跨批次、未知版本等），保持 V1 行为。
- 所有审计拒绝与业务失败在独立短事务落库后再抛异常；UI 分别映射提示。

### 6.2 权限函数（纯函数）与可见性 SQL

| 函数 | operator | reviewer | admin |
|---|---|---|---|
| `can_execute(actor)` | 是 | 否 | 是 |
| `can_view_run(actor, run)` | `run.owner_id == actor.id` | `run.owner_id is not None` | 是（含 legacy） |
| `can_revise_run(actor, run)` | 本人且 `status='review'` | 非 legacy 且 `review` | 是（含 legacy 且 `review`） |
| `can_retry_parent(actor, parent)` | `can_execute` 且本人父任务 | 否 | `can_execute` 且任意可见父任务 |
| `can_link_upstream(actor, upstream)` | 本人可见/本人所有 | 否（不可执行） | 任意可见（含 legacy） |
| `can_export_run(actor, run)` | 同 `can_view_run` | 同 `can_view_run`（非 legacy） | 是 |
| `can_view_tasks(actor)` | 本人任务 | 全部非 legacy 只读 | 全部（含 legacy） |
| `can_manage_index(actor)` | 否 | 否 | 是 |
| `can_manage_users(actor)` | 否 | 否 | 是 |
| `can_view_audit(actor, entry)` | `entry.actor_id == actor.id` | `entry.actor_id == actor.id` | 是 |
| `can_export_audit(actor)` / `can_verify_audit(actor)` | 否 | 否 | 是 |

可见性 SQL 片段（参数化，`owner_id IS ?` 对 NULL 安全）：

| 资源 | admin | reviewer | operator |
|---|---|---|---|
| runs | `1=1` | `owner_id IS NOT NULL` | `owner_id = ?` (`actor.id`) |
| tasks | `1=1` | `owner_id IS NOT NULL` | `owner_id = ?` (`actor.id`) |
| audit_log | `1=1` | `actor_id = ?` | `actor_id = ?` |

失败即拒绝（fail closed）：未知角色任何 `can_*` 为 False；SQL 查询必须拼接可见性片段，禁止先查全表再在 UI 过滤。

### 6.3 Store API 契约（全部需 Actor）

| API | 鉴权与行为 |
|---|---|
| `history(actor)` | 按可见性 SQL 返回 runs 摘要（含 owner_id、scenario、status、started_at），按时间倒序。 |
| `tasks(actor)` | operator 本人；reviewer 非 legacy 只读；admin 全部含 legacy；按到期排序。 |
| `get(actor, key)` | 不存在或不可见 → `NotFound`（修复 V1 缺 ID 时 `fetchone()` 为 None 触发 TypeError）；返回 runs+steps+revisions 及解析 JSON。 |
| `revise(actor, key, decision, draft, note, expected=None)` | 取 run 并鉴权：不可见 → `NotFound`；角色/状态不允许 → `PermissionDenied` 或 `ValueError`（复审仅 review）。事务内校验 expected 版本、插入 `actor_id=actor.id` 的修订并同事务写 `review.revise` 审计。 |
| `run(actor, scenario, payload, request, parent=None, model=None, top_k=4, links=())` | `can_execute` 否则拒绝并审计。`parent` 可见且 `can_retry_parent` 且同场景/已结束，否则拒绝。`links` 中每个 ID 必须存在且满足 `can_link_upstream`；operator 只能链接本人记录，admin 任意可见，reviewer 无法执行。新 run `owner_id=actor.id`。 |
| `log_export(actor, key, format)` | 校验 `can_export_run(actor, run)`，通过则写一条 `export.run` 审计；不满足写 deny 审计并拒绝。 |
| `audit_entries(actor, filters)` | 自动附加 `can_view_audit` 对应 SQL 约束；仅返回按 id 排序条目；非 admin 不可导出/校验。 |
| `export_audit(actor, format)` | 仅 admin；写且仅写一条 `export.audit`（不递归）。 |
| `verify_audit(actor)` | 仅 admin；调用 `verify_chain` 返回首个断点或通过。 |

全局 `request_key`：`runs.request_key` 继续全局唯一。`run()` 在事务 1 查询已有 key：

- 已存在且 `owner_id == actor.id`：幂等返回已有 run id，不新建、不重复审计 start。
- 已存在但 `owner_id` 属于他人或为 legacy（含 admin 与 operator 之间）：回滚/不写业务数据，在独立短事务写 `access.deny`（reason `request_key_conflict`），抛 `PermissionDenied`（对外不返回他人 run id、不透露归属）。
- 不存在：插入 running（owner=actor）并同事务写 `run.start`。

任务归属与去重：新 run 的 `owner_id=actor.id`；personal 任务冲突/去重查询与唯一索引增加 owner 维度（`ifnull(owner_id,'~legacy')` + 三编号）。不同用户相同来源编号各自独立；legacy 任务只与 legacy 竞争；同 owner 相同三编号不同内容 → `needs_input` 冲突保持 V1 行为。`config.version` 保持 `"1.0"`。

长任务期间权限变化：启动事务完成强校验与 `run.start` 后释放锁；模型/步骤在无写事务中执行；最终事务写 steps/tasks/run 终态 + `run.finish` 审计，不再重查执行权限，owner 不变；审计使用启动时 actor 快照（actor_id/username）并保留。

## 7. 审计事件、哈希链与事务边界

### 7.1 哈希链算法

- 创世 `prev_hash = "0" * 64`；后续 `prev_hash = 上一条（按 id 最大）entry_hash`。
- 规范化：`canonical(obj) = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`。`detail_json` 列存 `canonical(detail)`。
- 哈希输入：`entry_hash = sha256((prev_hash + canonical(payload)).encode("utf-8")).hexdigest()`，其中 `payload` 为固定字段对象（`id` 不参与；链顺序由 `id` 与 `prev_hash` 锚定）：
  `{"created_at", "actor_id", "actor_name", "action", "resource_type", "resource_id", "outcome", "detail"}`，`detail` 为解析后的 JSON 对象（`detail_json` 的规范化对象）；`None` 统一序列化为 `null`。
- 追加：必须在 `BEGIN IMMEDIATE` 内读取链尾 `SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1`，计算后 `INSERT`，串行化写锁避免分叉/并发重号。提供两个入口：
  - `append(db, event)`：假设调用方已在 `BEGIN IMMEDIATE` 写事务内，与业务写入同提交/同回滚。
  - `record_independent(event)`：自行打开独立短事务 `BEGIN IMMEDIATE` 追加并提交，用于拒绝/登录失败/导出/索引等。
- `verify_chain(db)`：按 `id ASC` 重算，检查创世 `prev_hash`、每条 `prev_hash` 连续性与 `entry_hash` 重算值；返回 `{"ok": bool, "first_bad_id": id|None, "reason": ...}`，不修改数据。
- 能力边界：无密钥哈希链仅用于防误改与检测篡改/插入/中间删除；拥有数据库文件写权限者可重算整条链或截断尾部（尾部截断无外部锚点不可检测），不等于不可抵赖或 WORM 存储。文档与审计页说明此限制。
- 审计 detail 永不记录密码、密码哈希、完整草稿或敏感密钥；记录事件元数据、资源 ID、结果、失败原因/数量。

### 7.2 事件清单

| action | outcome | actor | detail 最少字段 | 提交方式 |
|---|---|---|---|---|
| `system.migrate` | allow | NULL/system | from=1,to=2 | 迁移同事务 |
| `system.recover` | allow | NULL/system | interrupted 数量 | 恢复同事务 |
| `user.bootstrap` | allow | 新 admin 或 system | username, role | 建首个 admin 同事务 |
| `user.create` / `user.disable` / `user.enable` / `user.role_change` / `user.password_reset` / `user.unlock` | allow | admin | target_user_id, 变更摘要（角色旧/新；不含密码） | 用户写入同事务 |
| `auth.login` | allow/deny | 用户（存在则 id）/ NULL（不存在） | username, reason（bad_password/locked/disabled/unknown） | 登录状态更新同事务；不存在用户独立短事务 |
| `auth.lock` | deny | 目标用户 | username, locked_until | 触发锁定的同事务 |
| `auth.logout` | allow | 用户 | — | 独立短事务 |
| `run.start` | allow | actor | run_id, scenario, parent_id, mode | run 事务 1 同事务 |
| `run.finish` | allow | actor | run_id, status, error/结果摘要 | run 最终事务同事务 |
| `review.revise` | allow | actor | run_id, version, decision, note_present | revise 同事务 |
| `export.run` | allow/deny | actor | run_id, format(json/markdown) | `on_click` 独立短事务（单条） |
| `export.audit` | allow/deny | admin | format, filters/条数 | 独立短事务，仅一条不递归 |
| `index.rebuild` / `index.rollback` | allow/deny | admin | success, fragment_count, error | 索引操作后独立短事务 |
| `access.deny` | deny | actor/匿名 | attempted_action, resource_type/id, reason | 独立短事务，先落审计再抛异常 |

### 7.3 事务边界

| 场景 | 事务与审计策略 |
|---|---|
| 权限拒绝/未认证/伪造资源 ID/request_key 冲突/会话失效 | 业务不写；`record_independent` 独立短事务提交 `access.deny`（或 `auth.login` deny），不因业务异常/回滚丢失。 |
| 登录失败/锁定 | 失败计数/锁定更新与 `auth.login` deny、`auth.lock` 同写事务提交；bcrypt 在校验阶段不持有写锁。 |
| 用户管理写入 | 状态变更 + 审计同事务；最后 admin/自身保护在事务内判定。 |
| run 启动（事务 1） | `BEGIN IMMEDIATE`：request_key 查重 + 插入 running + `run.start` 同提交；冲突则不写业务，转独立 deny 事务。 |
| run 最终写回（事务 2） | `BEGIN IMMEDIATE`：personal 任务冲突检查/插入（owner 维度）、steps 插入、runs 终态更新、`run.finish` 同提交。模型调用不占写事务。 |
| 复核 revise | `BEGIN IMMEDIATE`：校验版本/状态、插入 revisions（含 actor_id）、`review.revise` 同提交；任一步失败整体回滚（含审计）。 |
| 导出 run / 导出审计 | 读取无写事务；下载按钮 `on_click` 回调写单条 `export.run`/`export.audit` 审计（独立短事务）；导出文件是其导出前快照，不包含本次导出事件本身，DB 中存在该事件。 |
| 索引重建/回切 | Chroma 与 SQLite 无法同事务：先鉴权（拒绝独立落审计），执行后以独立短事务记录结果/片段数/失败原因；崩溃窗口可能缺失该条审计，列为已知限制。 |
| 迁移 | 全部 DDL/数据搬迁 + `system.migrate` + `user_version=2` 同一事务，失败全回滚。 |

## 8. UI 页面流程与门禁

- 启动顺序：`st.cache_resource` 初始化 `Store`（迁移/恢复/版本检查）→ 判断用户表是否为空 → 未认证流程；**认证前绝不调用 `db.history()` 或任何业务查询**。
- 首启页（users 为空）：仅显示“创建首个管理员”表单（用户名、密码、确认密码，密码 ≥8），提交调用 auth 事务内创建并写 `user.bootstrap`；成功后跳登录页（不自动登录），失败显示 `ValueError` 校验提示；并发建管失败提示已初始化。
- 登录页（users 非空且未登录）：仅登录表单；失败统一通用提示；锁定/停用/未知用户不区分；成功写 `auth.login`、设置 `user_id/session_version`，清空任何遗留业务 state，跳工作台。
- 每次 rerun：先解析当前 Actor（从 DB 重查 active/role/session_version）；无效则记录一次 session 失效 deny、清空 `state`、显示登录页。侧栏显示用户名/角色与“退出”；退出清空全部 state 与业务键（`page/kind/parent/request/selected`、复核/下载 widget 键）。
- 角色化导航（仅隐藏入口，Store 仍强制鉴权）：

| 页面 | operator | reviewer | admin |
|---|---|---|---|
| 工作台 | 九类场景卡 + 本人最近运行 | 无执行卡，展示提示与非 legacy 最近记录 | 九类场景卡 + 全部最近运行（标 legacy） |
| 执行历史 | 本人 | 全部非 legacy | 全部含 legacy（显示 owner/legacy 标记） |
| 记录详情/复核/导出 | 本人可见且本人可复核/导出 | 非 legacy 全部，可复核与导出；无重试/无关联 | 全部含 legacy，可复核/重试/导出 |
| 编辑/执行页 | 可执行/重试/关联本人上游 | 不可进入（即使伪造 state 也拒绝并审计） | 可执行/重试任意可见父任务/关联任意可见上游 |
| 个人任务清单 | 本人 | 全部非 legacy 只读 | 全部含 legacy |
| 知识库页面 | 片段统计只读 | 片段统计只读 | 统计 + 重建/回切 |
| 用户管理 | 不可见 | 不可见 | 创建/停用/启用/改角色/重置密码/解锁（保护规则见下） |
| 审计 | “我的审计”只读（actor_id=self），无导出/校验 | 同左 | 全部审计、过滤、导出 JSON、校验哈希链 |

- 防伪造与可见性：所有来自 `session_state` 的 `selected/parent/link id` 都经 `db.get(actor, ...)` 与权限函数校验；不可见与不存在统一显示“记录不存在或无权访问”，同时记录 `access.deny`；`edit` 页面每次进入重验 `can_execute`、父任务 `can_retry_parent`、链接候选仅列出当前 actor 可关联的上游（operator 仅本人，admin 任意可见）。
- record 页：非本人/legacy 与角色限制隐藏“修改并重试”、复核表单与下载按钮，但隐藏不是安全边界，提交路径同样校验；复核 `expected` 版本冲突显示 `ValueError`“记录已更新，请重新加载”。admin 查看 legacy 记录显示 legacy 徽标。
- 导出：Markdown/JSON 仍由 `db.get(actor, selected)` 生成，保留 V1 字段；下载按钮使用 `on_click` 回调（顶层定义），回调重新从 DB 解析 actor、校验 `can_export_run` 并写一条 `export.run` 审计；回调内失败写 deny 审计并设置错误提示，不执行 `st.rerun`。审计页导出同理写单条 `export.audit`，不递归。
- 用户管理保护（事务内强制，UI 仅禁用提示）：禁止管理员停用自己或修改自己的角色（可由另一 admin 操作）；禁止停用/降级最后一名 `active=1` 的 admin；密码重置会递增 `session_version`（若重置自己，下一次 rerun 需重新登录）。
- 错误分类提示：`PermissionDenied` → “当前角色无权执行此操作”；`NotFound` → “记录不存在或无权访问”；`ValueError` → 具体输入/状态校验信息；会话失效 → 回登录页；`sqlite3.Error`/`OSError` 保持通用错误提示，不回显内部数据。
- 侧栏版本文案更新为“V1.1 多用户与审计 · 本机单进程”。

## 9. 测试计划与验收矩阵

测试基建：新增 `tests/conftest.py`（拟新增）提供临时 V2 库/`Store`、bcrypt rounds=4 环境、可注入时钟、bootstrap admin 与 `make_actor(role)` 辅助；集成测试通过真实 Store/auth API 创建用户与 actor，不绕过鉴权。所有测试使用 `tmp_path`，不触碰真实 `.lab`。

### 9.1 原有 68 项适配

| 范围 | 数量 | 适配 |
|---|---|---|
| `tests/test_rag.py`、`tests/test_v1.py` 及 `tests/test_lab.py` 中场景纯函数测试 | 51 | 保持不变。 |
| `tests/test_lab.py` 中 7 个 Store 集成测试（`test_store`、`test_model_failure`、`test_join`、`test_changed_input_and_conflicting_tasks`、`test_b17_chain_and_retry`、`test_restart_recovery_and_revisions`、`test_export_payload_contains_revisions_and_steps`） | 7 | 传入 admin/operator Actor；直接 SQL 插入 running run 补 `owner_id` 合法值；期望字段仍兼容，`config.version == "1.0"` 不变。 |
| `tests/test_workbench.py` | 10 | 每项用 helper 完成首启建 admin + 登录（含重启后的新 AppTest 重新登录）；`LAB_BCRYPT_ROUNDS=4`；其余断言保留。 |
| `scripts/demo.py` | — | 临时库 bootstrap admin 并传 Actor，输出与 V1 一致。 |

### 9.2 新增测试矩阵

| 测试文件（拟新增/修改） | 覆盖点 |
|---|---|
| `tests/test_auth.py`（拟新增） | 密码 ≥8 校验、哈希非明文；bcrypt rounds 生效；不存在用户走 dummy 校验（mock 计数）；5 次失败锁定 15 分钟（注入时钟）、成功清零、过期恢复；admin 解锁/重置密码；停用/重置后 `session_version` 失效；改角色即时生效；最后 active admin 与自我停用/降级保护；并发失败计数（多连接线程）。 |
| `tests/test_permissions.py`（拟新增） | 三角色权限允许/拒绝矩阵（纯函数 + 可见性 SQL）；未知角色 fail closed；异常层次与统一消息。 |
| `tests/test_audit.py`（拟新增） | 创世哈希、规范化 JSON 与哈希重算；`verify_chain` 通过、篡改字段/prev_hash 报告首个断点；UPDATE/DELETE 被触发器拒绝、`REPLACE` 不能绕过删除保护；并发追加串行且链完整；detail 不含密码/哈希；`verify_chain` 不修改数据。 |
| `tests/test_storage_v2.py`（拟新增） | 新库 V2 契约/触发器/索引；V1 临时库（由冻结 `v1-storage.sql` 构造含 runs/steps/revisions/tasks）迁移后全量保留、owner/actor 为 NULL legacy、仅新增一条 `system.migrate`；迁移失败整体回滚；未知 `user_version`（如 3、0+脏对象）拒绝且无写入；`run_update_guard` 保护 owner_id；tasks 同 owner 唯一/跨 owner 不冲突/legacy 哨兵；`task_owner_guard`；v2 revision_guard 强制 actor_id。 |
| `tests/test_store_security.py`（拟新增） | 三角色 Store API 允许/拒绝；operator A 看不到/改不了/导不出/关联不到 B 的记录与任务，`request_key` 跨用户冲突拒绝并记 deny；reviewer 全量非 legacy 查看/复核/导出与禁止执行/重试/关联/索引/用户；admin 含 legacy、跨 owner 重试 parent 归属结果、任意可见上游；任务同编号跨用户隔离；`get` 缺失/不可见抛 `NotFound`；拒绝审计独立提交（即使业务回滚保留）；业务成功与审计同事务回滚；登录/执行/复核/导出/索引/迁移审计事件；审计查看权限（admin 全部、operator/reviewer 仅本人无导出）与导出单条不递归；长任务期间停用/改角色仍完成且 owner 不变；伪造 state 不可越权。 |
| `tests/test_workbench.py`（修改） | 原 10 项适配首启/登录；会话退出清空业务 state；未登录仅登录页、不执行 history；角色化导航/按钮隐藏；伪造 selected 显示统一无权限提示；下载 `on_click` 写审计；用户管理/审计页门禁。 |
| `tests/test_workbench_v2.py`（拟新增） | 首启建 admin 并发保护；登录失败通用提示与锁定；reviewer/operator/admin 页面流程；退出/切换账号清理 state；admin 用户管理保护与解锁/重置；审计页仅 admin 导出与校验链、非 admin 仅本人只读；legacy 仅 admin 可见。 |
| `tests/test_e2e_multiuser.py`（拟新增，Playwright） | 启动本地 Streamlit（临时 `LAB_HOME`、`LAB_BCRYPT_ROUNDS=4`），两个独立浏览器上下文分别登录 operator/reviewer/admin 验证记录隔离、角色门禁与审计页；环境未装 Python Playwright/浏览器时 skip，并在验证记录中使用本机 Node Playwright Chromium 执行等价双会话流程，记录命令与实际结果。 |

### 9.3 验收检查命令（项目目录下）

```bash
.venv/bin/python -m pytest tests/test_auth.py tests/test_permissions.py tests/test_audit.py -q
.venv/bin/python -m pytest tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q
.venv/bin/python -m pytest tests/test_workbench.py tests/test_workbench_v2.py -q
.venv/bin/python -m pytest tests -q
.venv/bin/python docs/check_v1_storage.py
.venv/bin/python scripts/demo.py
```

## 10. 文件改动清单与 Stage 3 实施批次

| 批次 | 负责人 | 文件所有权 | 依赖 | 完成门槛 |
|---|---|---|---|---|
| B1 Foundation | Writer-Foundation | `docs/v2-storage.sql`（新增）、`lab/auth.py`（新增）、`lab/permissions.py`（新增）、`lab/audit.py`（新增）、`tests/conftest.py`（新增）、`tests/test_auth.py`、`tests/test_permissions.py`、`tests/test_audit.py`（新增） | 无 | 上述 3 个单测文件通过；Schema 可建立新库；不修改 V1 冻结文件与 `app.py`。测试命令：`.venv/bin/python -m pytest tests/test_auth.py tests/test_permissions.py tests/test_audit.py -q` |
| B2 Store/Audit | Writer-Store | `lab/store.py`（修改）、`scripts/demo.py`（修改）、`tests/test_lab.py`（修改 7 项）、`tests/test_storage_v2.py`（新增）、`tests/test_store_security.py`（新增） | B1 | V2 迁移/启动/全部 Store 鉴权与审计测试通过；demo 输出不退化。测试命令：`.venv/bin/python -m pytest tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q`；`.venv/bin/python docs/check_v1_storage.py`；`.venv/bin/python scripts/demo.py` |
| B3 UI | Writer-UI | `app.py`（修改）、`tests/test_workbench.py`（修改）、`tests/test_workbench_v2.py`（新增） | B2 | 登录/首启/角色导航/防伪造/导出回调/审计页流程通过。测试命令：`.venv/bin/python -m pytest tests/test_workbench.py tests/test_workbench_v2.py -q` |
| B4 Reviewer/Verifier | Reviewer（只读评审）、Verifier（新增 e2e 测试） | `tests/test_e2e_multiuser.py`（Verifier 新增）；Reviewer 不持有生产代码写权限，问题反馈回对应 Writer 修复 | B1–B3 | 全量回归 + 权限矩阵/审计链/迁移人工复核；测试命令：`.venv/bin/python -m pytest tests -q`；Playwright：`.venv/bin/python -m pytest tests/test_e2e_multiuser.py -q`；仓库根 `python3 scripts/check_sensitive.py`。 |

同时不得修改：`docs/v1-storage.sql`、`docs/v1-architecture.md`、`docs/check_v1_storage.py`、`lab/links.py`、`lab/scenarios.py`、`lab/catalog.py`、`rag/*`、`requirements.txt`（bcrypt 已存在）。若实现中发现接口需变更，先更新本设计文档再编码。

## 11. 风险与非目标

| 项 | 说明 / 缓解 |
|---|---|
| 单进程边界 | 启动恢复与 `cache_resource` 假设仅一个 Streamlit 进程；多进程/多 worker 可能误标其他进程 running 记录，明确非目标；页面仍仅本机 `127.0.0.1`。 |
| 长任务 TOCTOU | 启动后停用/改角色仍完成已启动任务（owner/审计保真）；其余操作每次重查 DB 即时生效；已写入设计并测试。 |
| 哈希链局限 | 无密钥，拥有 DB 文件者可重算全链或截断尾部；只防误改/检测常规篡改，不提供不可抵赖；后续如需更强保证需外部 WORM/签名锚点（非目标）。 |
| 索引审计窗口 | Chroma 与 SQLite 无法同事务，索引操作成功但审计写入前崩溃会缺一条记录；不尝试两阶段提交，文档说明。 |
| 导出快照 | 导出文件为点击前生成数据，不包含本次导出的审计事件；审计在 DB 中留单条，不递归。 |
| 登录提示/计时 | dummy bcrypt 与统一消息降低用户枚举，但不承诺严格恒定时间；锁定不注销已登录会话（仅停用/重置密码使会话失效）。 |
| 旧记录可见性 | reviewer 可见全部非 legacy 记录/任务属已确认产品决策；legacy 仅 admin；迁移不伪造历史审计，无法还原历史操作者。 |
| 测试性能 | bcrypt 默认 12 rounds 较慢，测试固定 rounds=4 且用注入时钟，不 sleep；Playwright 依赖未加入 `requirements.txt`，缺失时 skip 并记录。 |
| 非目标 | SSO/LDAP、自助注册、找回密码、邮件通知、TLS/跨主机部署、用户物理删除、真实业务系统写操作、多进程并发调度、外部审计存储、数据库加密、审计不可抵赖。 |

## 12. Stage 2 检查清单

- [x] 覆盖 12 个必需章节，产品决策 1–9 全部写入且不再列为未决。
- [x] 逐项纳入 Scout 约束：Store 事务点、触发器扩展（owner_id 不变列/audit UPDATE DELETE 拒绝/recursive_triggers）、单事务迁移（不用 executescript）、ALTER 后重建触发器、仅 system 迁移审计、V1 SQL 冻结、V2 SQL 拟定。
- [x] 明确 V2 表/字段/约束/触发器/索引：users、runs(owner_id)、steps、revisions(actor_id)、tasks 重建与表达式唯一索引、audit_log 哈希链。
- [x] 明确认证：bcrypt/dummy/5 次 15 分钟/成功清零/admin 解锁/首启 admin/密码 ≥8/无自助注册/session_version/角色即时生效/最后 admin 与自我操作保护。
- [x] 明确权限矩阵与 Store 强制鉴权、Actor/异常契约、可见性 SQL、request_key/任务/父任务/上游归属、legacy 仅 admin。
- [x] 明确审计事件、规范化哈希链算法、链尾串行、verify_chain、独立拒绝事务与业务同事务边界、导出单条不递归、能力边界。
- [x] 明确 UI 认证门禁、首启/登录/退出清 state、防伪造 state、角色页面、导出 on_click 回调、错误分类提示。
- [x] 明确原 68 项测试适配（7 项 Store + 10 项 workbench，51 项不变）、demo 适配与新增测试矩阵（含并发与 Playwright）。
- [x] 明确文件改动清单、B1–B4 文件所有权、依赖、测试命令；未修改除本文件外的任何文件，未提交。
- [x] 引用的现有仓库路径均存在；拟新增文件均标注“拟新增”。

