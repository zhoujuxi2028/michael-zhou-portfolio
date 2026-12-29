# V1.1 多用户权限与审计 · Stage 4 验证记录 · 2026-12-29

验证范围对应 [Stage 2 设计](multiuser-audit-design.md)、[Stage 1 需求](multiuser-audit-scope.md) 与路线图 V5 验证要求。分支 `feature/agent-multiuser-audit`，基线 `d1e3b32` + 两项 Minor 修复 `ae5c59a`、`ee249dc`。所有测试使用临时数据库/临时 `LAB_HOME`，未触碰本机 `.lab/` 与 `.chroma/`。

## 环境

| 项 | 结果 |
|---|---|
| 系统 | macOS 26.7.3，Intel i5-1038NG7，16 GiB |
| Python / SQLite | 3.13.12 / 3.54.1（`.venv`） |
| 依赖 | bcrypt 4.2.0、Streamlit 1.69.0、pytest 9.2.0 |
| 测试 bcrypt rounds | `LAB_BCRYPT_ROUNDS=4`（生产默认 12） |
| 浏览器 | Playwright Chromium（Node harness），临时端口 8515 |

## Reviewer Minor 修复

| 编号 | 修复内容 | 提交 |
|---|---|---|
| Minor-1 | `Actor` 携带 `session_version`；Store 所有公开 API 与 `auth._require_admin` 每次按 DB 重查 active/role/session_version，失效拒绝并写 `access.deny(session_invalid)` | `ae5c59a` |
| Minor-2 | `Store.run` 的 actor/parent/links/request_key 校验与 `run.start` 插入合并到单个 `BEGIN IMMEDIATE`，失败回滚后独立写 deny | `ae5c59a` |
| Minor-3 | 空 `selected`、非法 `kind`、导出/审计导出回调会话失效或越权均写对应 deny 审计 | `ee249dc` |
| Minor-4 | 审计导出回调使用 render 时快照 `count` 写入 `export.audit`，保证与下载 JSON 一致 | `ee249dc` |
| Minor-5 | 新增链中间删除/伪造插入、迁移后触发器、自身密码重置会话失效、回调 deny、快照 count 一致性回归测试 | `ae5c59a`、`ee249dc` |

## 自动化回归

| 验证项 | 命令 | 结果 |
|---|---|---|
| 全量离线/工作台测试 | `.venv/bin/python -m pytest -q` | **153 passed** |
| B1 阶段定向 | `.venv/bin/python -m pytest tests/test_auth.py tests/test_permissions.py tests/test_audit.py -q` | 40 passed |
| 后端 Minor 修复 | `.venv/bin/python -m pytest tests/test_auth.py tests/test_permissions.py tests/test_audit.py tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q` | 110 passed |
| Streamlit 工作台 | `.venv/bin/python -m pytest tests/test_workbench.py tests/test_workbench_v2.py -q` | 25 passed |
| V1 存储契约检查 | `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` | 5 tests OK |
| 项目布局检查 | `python3 -m unittest scripts.tests.test_project_layout -v` | 12 tests OK |
| 敏感标识检查 | `python3 scripts/check_sensitive.py` | 通过（本机未配置词表，仅跳过扫描） |
| 离线演示 | `.venv/bin/python scripts/demo.py` | 退出码 0，输出正常 |

## V1 → V2 迁移实跑

在临时目录用冻结的 `docs/v1-storage.sql` 创建 V1 库，写入一条 legacy review run（含步骤、修订、任务），然后用当前 `Store` 打开触发迁移并执行认证/Store/审计验证：

| 观察项 | 实际结果 |
|---|---|
| `PRAGMA user_version` | 2 |
| legacy run `owner_id` / revision `actor_id` | `None` / `None` |
| legacy run 状态 | `review`，历史与步骤/修订/任务保留 |
| admin `history` / `tasks` 数量 | 1 / 1 |
| operator 查看 legacy | 拒绝（`NotFound`），自身历史 0 |
| 审计事件 | `['system.migrate', 'user.bootstrap', 'user.create', 'access.deny']` |
| `system.migrate` 条数 | 1（创世） |
| `verify_chain` | `{'ok': True, 'first_bad_id': None, 'reason': 'ok'}` |

失败回滚与未知版本拒绝由 `tests/test_storage_v2.py` 覆盖并通过。

## Playwright 多会话浏览器验证

临时 `LAB_HOME`、空临时 `RAG_DB_DIR`、端口 8515，使用独立 Chromium 上下文分别登录：

| 步骤 | 实际结果 |
|---|---|
| 首启管理员与登录 | 页面创建首个管理员；admin 登录进入工作台；侧栏显示用户管理/审计日志 |
| 管理员用户管理 | 通过 UI 创建 operator `alice`、operator `bob`、reviewer `rita` |
| operator `alice` | 无用户管理/审计日志，只有“我的审计”；修改住宿金额 `600,501` 执行得到 1000.00/101.00；我的审计只读，无导出与哈希链校验按钮 |
| operator `bob` 隔离 | 初始历史为 0（看不到 alice 记录）；执行“个人效率”后重新登录历史为 1，仅显示个人效率，不包含 alice 的财务记录 |
| reviewer `rita` | 工作台无场景卡并显示“复核员（只读）”；历史看到 2 条非 legacy 记录；可接受复核；无“修改并重试”；知识库页无重建/回切按钮 |
| reviewer 复核审计 | 新增修订 `actor_id` 对应 `rita`（SQL 验证为 1）；产生 `review.revise` 审计 |
| admin 审计页 | 显示“哈希链校验通过”；导出审计 JSON 含 15 条记录；`export.audit` 仅新增 1 条 |
| 审计事件覆盖 | `auth.login`、`auth.logout`、`export.audit`、`review.revise`、`run.finish`、`run.start`、`user.bootstrap`、`user.create` |
| 浏览器错误 | `PAGE_ERRORS: []` |

## 验收对照

| 验收重点 | 结果 | 证据 |
|---|---|---|
| 三角色权限矩阵允许/拒绝 | 通过 | 自动化权限测试 + AppTest + Playwright |
| operator 互相不可见/改/导出/关联 | 通过 | `test_store_security.py` + Playwright bob/alice 隔离 |
| reviewer 只读复核限制 | 通过 | `test_store_security.py` + Playwright rita |
| 停用/改角色/重置密码后旧会话失效 | 通过 | `test_auth.py`、`test_store_security.py`、`test_workbench_v2.py` |
| 审计只追加 + 哈希链 + deny 审计 | 通过 | `test_audit.py`（含中间删除/伪造插入）、AppTest、Playwright |
| v1→v2 迁移与 legacy 仅 admin | 通过 | 本次迁移实跑 + `test_storage_v2.py` |
| 未知版本停止写入 | 通过 | `test_storage_v2.py` |
| 原 V1 功能回归 | 通过 | 全量 153 passed、demo、V1 冻结检查不变 |

## 未执行项 / 边界

| 项 | 说明 |
|---|---|
| 真实 SSO/外部身份 | 非目标；当前为本地账号演示 |
| 多进程/多 worker 并发 | 单进程 Streamlit 边界；并发验证为同进程多会话/连接 |
| Playwright 重复真实模型推理与索引重建 | 本轮浏览器聚焦多角色隔离与审计 UI；模型推理沿用 V1 验证，索引重建由自动化测试覆盖 |
| 浏览器端 5 次/15 分钟锁定演示 | 由 `tests/test_auth.py` 与 `tests/test_workbench_v2.py` 可注入时钟与 AppTest 覆盖，未在 Playwright 中真实等待 15 分钟 |
| 桌面生产级部署/审计不可抵赖 | 无密钥哈希链仅用于检测误改/篡改；生产需外部 WORM/签名锚点与账号治理 |
