# local-rag-ollama

本机离线知识库与 Enterprise AI Agent Lab：Ollama 3B/7B 量化模型 + 本地 Embedding（bge-m3）+ Chroma 向量库，并提供九类业务工作台、本地三角色权限与只追加审计；V2 为 `expense` 差旅核算提供可选的本地模型工具路由（只读工具 + 固定流程回退）；V3 为 `quality` 8D 提供程序固定事实/引用 + 模型仅填 D3/D5/D7 非事实措辞的单角色路径（保留），以及人工确认事实记忆（双角色不推广）；V4 提供版本化数据集离线批量回放、报告趋势与 CI 质量门禁（不调用模型/网络）；V5 对当前本机版本做安全加固（威胁模型、模型/网络隔离、权限/IDOR、提示注入/模型边界、记忆/审计完整性、输入上限与错误脱敏，不扩 SSO/TLS/多进程）。

## 运行命令

```bash
ollama serve                                  # 单独终端启动服务
./scripts/setup.sh                            # 建 venv、装依赖、拉模型、索引 sample_docs
.venv/bin/python -m rag.ingest --docs sample_docs --reset
.venv/bin/python -m rag.query "出差住宿标准是多少？"
.venv/bin/streamlit run app.py
.venv/bin/python -m pytest tests -q
```

## 模块地图

| 文件 | 职责 |
|------|------|
| `rag/config.py` | 环境变量配置（Ollama 地址、模型、分块、Top-K、距离阈值） |
| `rag/documents.py` | Markdown/TXT/PDF/DOCX 解析、切分与 V5 大小/数量/文本上限、符号链接/路径边界 |
| `rag/ollama_client.py` | 本机 Ollama `/api/embed`、`/api/chat` 封装（V5 本机校验、禁代理/重定向、通用错误） |
| `rag/net_guard.py` | V5 本机 Ollama URL 校验与无代理 Session |
| `rag/safe_errors.py` | V5 错误消息脱敏（不泄露绝对路径/堆栈） |
| `rag/index.py` | Chroma PersistentClient 建库、upsert、检索；关闭 telemetry |
| `rag/ingest.py` | 建库 CLI |
| `rag/qa.py` | Prompt 组装、检索距离门限、调用本地模型、返回引用 |
| `rag/query.py` | 查询 CLI |
| `app.py` | Streamlit 多用户九场景工作台（登录/用户管理/审计；`expense` 工具路由；`quality` 可选单/双角色、轨迹与人工确认记忆） |
| `lab/catalog.py` | 场景标题、可编辑样例与字段提示 |
| `lab/scenarios.py` | 九类确定性业务步骤 |
| `lab/store.py` | SQLite v2/v3 懒迁移、actor 强制鉴权、运行历史/步骤/修订/任务；工具路由与 V3 记忆确认/撤销/过期、来源校验、审计事务 |
| `lab/auth.py` | bcrypt 密码、首启管理员、登录锁定、用户管理与会话校验 |
| `lab/permissions.py` | 三角色权限矩阵、Actor、权限异常与可见性 SQL |
| `lab/audit.py` | 只追加审计日志、规范化 JSON 与 SHA-256 哈希链校验；`tool.*` 与 `memory.confirm/revoke/deny` 白名单 |
| `lab/links.py` | 跨场景字段映射与来源快照 |
| `lab/tools.py` | 差旅报销只读工具注册表、严格 schema/计划校验、超时执行与程序事实渲染 |
| `lab/router.py` | 输入预校验、固定流程基准、本机 Ollama 硬隔离调用、格式重试、一致性比对与回退 |
| `lab/quality_review.py` | V3 8D 事实派生/来源快照、非事实措辞守卫、单/双角色有界状态机与回退 |
| `lab/replay.py` | V4 数据集校验/摘要、离线批量回放、报告契约、趋势对比与质量门禁 |
| `docs/v2-storage.sql` | V2 数据库契约（users/audit_log/owner/actor/tasks） |
| `docs/v3-storage.sql` | V3 记忆表加法 DDL（纯 DDL，由 Store 懒迁移事务逐条执行） |
| `docs/multiuser-audit-scope.md` / `multiuser-audit-design.md` / `multiuser-audit-verification.md` | 多用户权限与审计需求、设计与验证记录 |
| `docs/v2-tool-routing-scope.md` / `v2-tool-routing-design.md` / `v2-tool-routing-verification.md` | V2 工具路由需求、设计与 Stage 4 验证记录 |
| `docs/v3-8d-review-scope.md` / `v3-8d-review-design.md` / `v3-8d-review-verification.md` | V3 8D 收缩范围/设计/Stage 4 验证（双角色不推广） |
| `docs/v4-replay-quality-gates-scope.md` / `v4-replay-quality-gates-design.md` / `v4-replay-verification.md` | V4 回放范围/设计/Stage 4 验证 |
| `docs/v5-security-scope.md` / `v5-security-threat-model.md` / `v5-security-design.md` / `v5-security-verification.md` | V5 当前版本安全范围/威胁模型/设计/Stage 4 验证 |
| `datasets/v4-replay-v1.json` | V4 版本化离线回放数据集（九类 normal+boundary 18 例） |
| `scripts/demo.py` | 离线九场景与 B17 演示 |
| `scripts/verify_tool_route.py` | 真实本机模型 6×2 配对 A/B 验证脚本（非 CI） |
| `scripts/verify_v3_quality_review.py` | V3 8D 固定/单/双角色配对与 reviewer 门禁验证脚本（非 CI） |
| `scripts/v4_replay.py` | V4 离线批量回放/趋势/质量门禁 CLI（`--gate` 失败非零） |
| `docs/v1-verification.md` | V1 批次 E 验证与未执行项记录 |
| `sample_docs/` | 虚构示例文档（非敏感） |
| `tests/test_rag.py` | 分块、Prompt、Chroma 往返、无依据拒答测试 |
| `tests/test_v1.py` | 索引候选切换、规则矩阵、证据过滤测试 |
| `tests/test_lab.py` | 九场景正常/边界、跨场景、重启、修订、导出测试 |
| `tests/test_tools.py` / `test_router.py` | 工具 schema/计划校验、精度、超时、路由重试/回退与 Ollama 硬隔离测试 |
| `tests/test_store_routing.py` | 工具路由 Store 落库、四类 steps、审计事务/回滚/篡改与权限测试 |
| `tests/test_auth.py` / `test_permissions.py` / `test_audit.py` | 认证锁定、权限矩阵、审计哈希链测试 |
| `tests/test_storage_v2.py` / `test_store_security.py` | V2 迁移、跨用户隔离与 Store 鉴权测试 |
| `tests/test_workbench.py` / `test_workbench_v2.py` / `test_workbench_routing.py` | Streamlit 基础流程、多用户/审计与工具路由 UI 测试 |
| `tests/test_quality_review.py` / `test_store_quality_v3.py` / `test_memory_v3.py` | V3 8D 状态机/守卫、Store/审计集成、V3 记忆契约测试 |
| `tests/test_workbench_review_v3.py` / `test_verify_v3_script.py` | V3 工作台 UI 与真实模型验证脚本离线契约测试 |
| `tests/test_replay.py` | V4 数据集/回放/报告/趋势/门禁/CLI/CI 顺序离线测试 |
| `tests/test_security_v5.py` | V5 S2–S7 安全回归（网络隔离/权限/注入/记忆审计/输入上限/脱敏） |

## 边界

- 仅使用本机 Ollama 推理与 Embedding，不调用外部 API；Chroma 关闭匿名遥测，Streamlit 关闭使用统计并只监听 `127.0.0.1`。
- 示例文档为虚构内容，不要放入未经批准的真实敏感文档。
- 当前是本机单进程 Demo：已实现本地账号三角色 RBAC、归属隔离与只追加审计哈希链；无 SSO/LDAP、自助注册、多进程部署或 TLS；`rag.query`/`rag.ingest` CLI 不经工作台认证。PDF 仅文本层，扫描件需 OCR。
- V2 工具路由仅支持 `expense`，固定流程仍为默认；仅暴露一个只读工具 `calculate_reimbursement`，模型只输出受限 JSON 计划，程序校验、计算、渲染并与固定基准逐字段比对；任何非法输入/校验失败/超时/不一致回退固定流程。不实现写工具、跨场景自动路由、多轮工具结果回填或 MCP 服务。
- V3 仅支持 `quality` 8D：程序固定 8D 事实/引用与结构，模型仅填 D3/D5/D7 非事实措辞（禁止数字/编号/引用/越界断言）；单角色保留，固定流程默认与最终回退；双角色生成+复核因 reviewer 门禁未通过而**不推广/不默认启用**。记忆懒迁移为 V3 加法表，仅人工确认可写，owner/admin 可读/撤销，reviewer 与 legacy 不可写；首期只读回/展示、不自动注入提示词；不改 V2 表/历史/审计链。
- 模型调用硬限制为仅本机 Ollama（`127.0.0.1`/`localhost`/`::1`），禁用代理与重定向；审计不写完整草稿/完整意见/模型原文/完整来源文本，`model_raw` 仅留在有界输出轨迹中；记忆审计 detail 用 `source_digest`。
- 默认模型 `qwen2.5:3b`，可通过 `--model qwen2.5:7b` 或 `OLLAMA_CHAT_MODEL` 切换；Stage 4 真实验证仅执行 `qwen2.5:3b` 小样本（V2 6×2、V3 6 任务配对 + 门禁），未验证 `qwen2.5:7b`、真实人工修改量或真实浏览器点击。
- V4 回放门禁完全离线（`mode=fixed`、`model_calls=0`），CI 在 `local-rag` job 的 demo 前执行；失败/缺项/基线回归非零阻断。报告原始文件只写 ignored `temp/v4-reports/`；本机模型基准保持独立非 CI；不改 V1–V3 契约与既有测试语义。
- V5 安全边界：仅当前本机单进程 Demo，不扩 SSO/LDAP/TLS/多进程/共享数据/外部写操作；所有模型入口强制本机 Ollama/禁代理/禁重定向；文档导入与 V4 数据集/报告有大小/数量/文本/JSON 深度上限并拒绝符号链接/目录外路径；错误输出脱敏不泄露绝对路径/堆栈；无 TLS/容器隔离、OS 管理员可读本地文件，PDF/DOCX 未沙箱化，无正式敏感词表时检查跳过；不改 V1–V4 冻结语义与既有 274 项测试。
