# V5 当前版本安全加固（S1–S7） · Stage 1 范围

需求编号：`REQ-LRO-03`。  
分支：`feature/agent-v5-security`；基线 `main` `2b8d9f8`（V4 已合并，PR #210/#211）。  
状态：Stage 1 需求分析草案；未进入 Stage 2 设计，未修改生产代码/测试。

## 1. 重定位与目标

原 V5（多进程/跨主机部署、外部身份、共享资源与外部写操作的权限/审计扩展）在当前**本机单进程 Demo + 本地 operator/reviewer/admin 三角色**边界下标记为**暂缓 / 不适用**，由 V1.1 本地 RBAC、owner 隔离与只追加审计覆盖。

重定义后的 V5 = **当前本机版本的安全加固（S1–S7）**：在不扩大部署形态、不引入外部 API/远程模型/新依赖/新框架的前提下，明确威胁模型并补齐/验证网络隔离、访问控制、提示注入、记忆与审计完整性、输入资源上限、敏感信息与秘密管理，形成可重复的安全回归证据。

## 2. 范围 S1–S7

| 编号 | 需求 | 最小验收证据 | 优先级 |
|---|---|---|---|
| S1 威胁模型与资产边界 | 明确资产（SQLite runs/revisions/tasks、审计链、V3 记忆、sample_docs/索引、模型与工具输出、报告/CLI）、信任边界、攻击面、现有控制、残余风险与本机单进程假设 | `docs/v5-security-threat-model.md`：资产清单、STRIDE 类威胁、信任边界图、控制/残余风险/缓解；与 S2–S7 一一映射 | P0 |
| S2 模型与网络隔离加固 | 所有模型/Embedding 入口（RAG `rag.ollama_client`、V2 工具路由、V3 8D 路由、脚本）统一仅允许本机 Ollama（`127.0.0.1`/`localhost`/`::1`）；拒绝 userinfo/path/query/fragment/外部 host；禁用代理/重定向与遥测；Streamlit 仅 `127.0.0.1`；错误不泄露内部路径 | 离线测试 monkeypatch 外部 host/环境代理/3xx 重定向/非法 URL 全部拒绝且无外发请求；`rag.qa`/`rag.ollama_client`、V2/V3 路由、Streamlit 配置均覆盖；合法本机调用保持原行为 | P0 |
| S3 权限与越权回归（IDOR/RBAC） | 对 run、step、revision、tasks、导出、审计、记忆、legacy 记录建立 operator/reviewer/admin/跨 owner 的允许/拒绝矩阵；统一 `not_found` 避免存在性泄露；reviewer 不可执行/写记忆/看记忆；legacy 仅 admin 只读；拒绝写 `access.deny`/`memory.deny` | `tests/test_security_v5.py` 负向矩阵：跨 owner 读写/导出/复核/重试/记忆确认撤销全部拒绝且无数据泄露；允许路径仍正常；审计链 `verify_chain` 通过；既有 274 项回归不变 | P0 |
| S4 提示注入与模型边界 | 文档、工单、现象、日志、JUnit、参考资料、V4 报告/数据集中的指令不得越权改变系统规则；模型不得改写事实/引用/人工确认/记忆、不得调用白名单外工具、不得绕过复核/门禁；输出严格 schema/大小/超时边界 | 对抗性输入矩阵：RAG 注入文档、V2 非法工具/参数/额外字段、V3 越界断言/数字引用/组合 target、V4 数据集注入文本均被拒绝或回退；最终事实/引用/确认/记忆不被模型改写；无外发/无越权执行 | P0 |
| S5 记忆与审计完整性 | 人工确认闸口唯一可写；来源快照绑定与权威重算；owner 隔离、撤销/过期/重新确认；V3 懒迁移不改 V2 表/历史；审计只追加、哈希链可校验、detail 脱敏（无完整草稿/模型原文/完整来源/密钥，使用 `source_digest`）；记忆触发器/审计回滚 | 篡改/删除/越权/过期/哈希失效/迁移失败/回滚测试；`verify_chain` 通过；审计 detail 白名单；V2 旧库打开不改写；无模型写入路径 | P0 |
| S6 输入与资源上限（DoS/路径安全） | 文档导入限制类型/大小/路径穿越/符号链接/异常解析；模型调用轮数/调用数/超时/提示词与响应大小保持硬上限；V4 数据集/报告大小、用例数、JSON 深度/字段/路径校验；所有失败 fail-closed 非零退出，不阻塞主流程 | 超大文件/非法扩展/路径穿越/符号链接/损坏 PDF/DOCX/超深 JSON/超大报告/缺字段/超时/超轮输入全部拒绝或回退；CLI/门禁非零；合法样例正常；测试使用临时目录不写本机数据 | P0 |
| S7 敏感信息与秘密管理 | 仓库、日志、审计、报告、导出、错误页不泄露令牌/密钥/敏感词/内部绝对路径/堆栈；`scripts/check_sensitive.py` 接入本地/CI 检查；raw 报告/模型原文只保存在 ignored `temp/`；无硬编码秘密；`.streamlit` 遥测关闭；错误信息有界且不泄露存在性 | 敏感词检查通过（配置词表时）；日志/报告/审计/错误输出扫描无敏感内容/内部路径/堆栈；忽略目录验证；秘密/配置检查清单；不新增依赖 | P0 |

## 3. 非目标

- 不引入外部 API、远程模型、SSO/LDAP、多进程/跨主机、TLS、共享数据、外部写操作、审批工作流、新依赖、LangGraph、MCP 或前端框架。
- 不把本机 Demo 扩成生产部署；不改变 V1.1 角色集合（operator/reviewer/admin）；不做用户自助注册。
- 不改变 V1–V4 已冻结输出、步骤、审计/记忆语义与既有 274 项测试；安全修复若需触碰冻结契约必须先回 Stage 1/2 确认。
- 不重写模型能力、不新增模型基准、不做真实业务数据/密钥接入。

## 4. 硬约束

- 仅本机 Ollama/本机 Chroma/本地 SQLite；禁外部网络、代理、重定向；CI 无模型、无网络、无浏览器。
- 默认行为与固定流程不回归；安全失败必须 fail-closed（拒绝/回退/非零），不得静默放行或编造。
- 测试仅用虚构数据与临时目录；不提交原始报告/模型原文/敏感词表；只用 `git add <明确路径>`。
- 仅使用既有依赖；如新增测试依赖需回 Stage 1 确认（默认不新增）。

## 5. 现有控制与需核查缺口（可行性初判）

| 项 | 现状 | Stage 2 需核查/设计 |
|---|---|---|
| V1.1 RBAC/owner/审计链 | 已有三角色、owner 隔离、`access.deny`、只追加哈希链与触发器 | 补全 V3 记忆/导出/legacy 负向矩阵与存在性泄露检查 |
| V2/V3 模型隔离 | 已有 `call_local_model` 本机 host 校验、禁代理/重定向、响应上限 | 统一/复用校验；覆盖 `call_model` 注入绕过与错误边界 |
| RAG 模型客户端 | `rag/ollama_client.py` 当前用 requests 按 `OLLAMA_HOST` 拼接，未见统一本机 host/禁代理/禁重定向校验 | **Stage 2 重点**：是否统一本机校验/禁代理/禁重定向/禁遥测，且不改变合法本机行为；若需改 V1 文件先列影响 |
| 提示注入/模型边界 | V2/V3 已有 schema/事实守卫/回退测试 | 补跨入口对抗矩阵（RAG 文档/参考资料/日志/报告）与“模型不可写事实/引用/确认/记忆”统一断言 |
| 记忆/审计完整性 | V3 已有懒迁移、来源哈希、撤销/过期、审计事件与回滚测试 | 补跨 owner/篡改/过期/重新确认/错误边界与 detail 脱敏全覆盖 |
| 输入/资源上限 | V3 模型调用上限已有；V4 回放校验 schema 但无专门文件系统/路径/大小攻击测试 | 核查文档导入路径/符号链接/大小/类型与 V4 报告/数据集上限；设计安全边界 |
| 敏感信息 | 既有 `scripts/check_sensitive.py`、audit `_forbidden_key`、raw 仅 temp | 补日志/导出/错误页/报告路径扫描与秘密清单；确认无硬编码秘密 |

### 5.1 代码核查后的可行性结论（Stage 1 补充）

| 项 | 实际核查发现 | 可行性结论 | 是否需要生产代码改动 |
|---|---|---|---|
| S1 威胁模型 | 无威胁模型文档；V1–V4 控制散落在设计/验证文档与测试 | **可行**：Stage 2/3 补资产/信任边界/攻击面对照表，不需代码 | 否（文档为主） |
| S2 模型/网络隔离 | V2 `lab/router.py` 已有本机 host 校验 + `Session(trust_env=False)` + 空代理 + 禁重定向；V3 复用该调用；Streamlit `.streamlit/config.toml` 已是 `127.0.0.1` 且 `gatherUsageStats=false`。**`rag/ollama_client.py` 直接 `requests.post/get`，按 `OLLAMA_HOST` 拼接，未做本机 host 校验/禁代理/禁重定向；`check_ollama` 也直接请求** | **可行但需最小改动**：统一本机 URL 校验与禁代理/禁重定向；不得影响合法本机 RAG/入库/CLI；现有 `test_rag.py` 主要 monkeypatch `embed_texts`，回归风险可控但必须跑全量 | 是（`rag/ollama_client.py` 及必要的共享校验；属 V1 文件，需确认允许） |
| S3 权限/IDOR | `permissions.py` 已有三角色矩阵；`store.py` 已用 owner/`can_view_run`/`can_execute`/`can_revise_run` 与 `_record_deny`；`memories` 有 owner/admin/reviewer 规则；`tests/test_store_security.py`/`test_memory_v3.py` 已覆盖部分 | **可行**：以参数化负向矩阵补齐 run/revision/tasks/export/audit/memory/legacy 的跨 owner 与角色拒绝；预期以测试补证为主，发现缺口再做局部修复 | 预计否/局部小改 |
| S4 提示注入与模型边界 | V2 有严格 JSON/schema/工具白名单/事实比对；V3 有非事实措辞守卫/越界断言拒绝/程序固定事实；RAG 直接拼接文档与用户问题，需补对抗性验证 | **可行**：全部用 fake 模型/确定性解析测试，不依赖真实模型；需补 RAG 注入/资料注入/报告注入用例与统一“模型不可写事实/引用/确认/记忆”断言 | 预计否/局部小改 |
| S5 记忆/审计完整性 | V3 已实现懒迁移/来源快照/撤销/过期/审计事件/触发器；`audit._forbidden_key` 剥离 `*_hash`，现有 `source_digest`；V2 旧库兼容测试已有 | **可行**：补篡改/回滚/跨 owner/过期/重新确认/脱敏全覆盖与失败边界；不需要数据库结构变更 | 预计否/局部小改 |
| S6 输入/资源上限 | `rag/documents.py::build_chunks` 使用 `rglob("*")` + `is_file()`，无大小/文件数/总时长限制，未拒绝或校验指向目录外/符号链接；`rag/ingest.py` 无大小上限；`lab/replay.py` 读取数据集/报告无文件大小/用例数/JSON 深度上限；模型调用上限已有 | **可行但需改动**：为文档/数据集/报告加入 Size/数量/深度/符号链接/路径边界校验，失败 fail-closed；需选定上限并确保 `sample_docs`、18 例数据集、274 测试不误伤；不新增依赖 | 是（`rag/documents.py`、`rag/ingest.py`、`lab/replay.py` 等，需确认可改 V1 文件） |
| S7 敏感信息/秘密 | `scripts/check_sensitive.py` 存在，但无词表时跳过；`audit` 脱敏已有；`rag/ingest.py` 直接打印 `exc`（含路径），`app.py` 多处 `st.error(str(exc))`，`lab/quality_review.py`/`router.py`/`scripts` 多处 `str(exc)` | **可行但需改动**：错误输出统一为有界、无内部绝对路径/堆栈的消息；补日志/导出/报告/错误页扫描与秘密清单；不改变成功路径与既有错误语义中必要信息；无硬编码密钥核查 | 是（错误消息处理/检查配置，需确认范围） |

**总体可行性结论**：S1–S7 在本机单进程 Demo、不扩 SSO/TLS/多进程、不增依赖的边界内**整体可行**；其中 S1/S3/S4/S5 以补威胁模型与安全测试为主，S2/S6/S7 需要少量生产代码改动（主要集中在 RAG 客户端本机校验、文档/回放输入上限与错误消息脱敏）。风险集中在触碰 V1 `rag/*` 与 `app.py` 错误输出，须在 Stage 2 明确允许改动文件、上限数值与回归范围；若不允许改 V1 文件，则 S2/S6 收缩为文档化现有残余风险并只做测试，不能宣称完整闭环。

## 6. 候选决策（Stage 2 确认）

| 项 | 候选 | 说明 |
|---|---|---|
| 测试组织 | 新增 `tests/test_security_v5.py`（可按 S1–S7 分组）+ 现有测试回归 | 不修改既有 274 项语义 |
| 威胁模型文档 | `docs/v5-security-threat-model.md` | S1 交付，Stage 2/3/4 持续映射 |
| 本机地址校验 | 抽公共纯函数/复用 V2 `_validate_ollama_url` 语义，RAG/路由/脚本统一 | 是否允许 `localhost`/IPv6 与现有 V2 规则一致；不引入新依赖 |
| 对抗输入 | 以虚构恶意字符串/临时文件/临时报告注入，不接真实敏感数据 | 所有失败可判定、无外发 |
| 安全验证记录 | `docs/v5-security-verification.md`（Stage 4 聚合） | 原始扫描/攻击报告仅 ignored `temp/` |
| 不新增依赖/不改 UI 业务 | 仅必要安全修复与配置校验；不新增页面 | 若需改 `rag/ollama_client.py` 需验证 CLI/RAG 回归 |

## 7. 验证计划（Stage 3/4）

- Stage 3（TDD）：新增安全测试覆盖 S2 外部 host/代理/重定向/遥测、S3 权限/IDOR 矩阵、S4 提示注入与模型边界、S5 记忆/审计篡改/回滚、S6 输入资源/路径/符号链接/JSON 上限、S7 敏感输出扫描；每项先失败测试再实现。
- Stage 4：`pytest tests -q`（既有 274 + 新增）、`check_v1_*.py`、`scripts/demo.py`、V4 replay gate、`scripts/check_sensitive.py`（配置词表时强制）；临时目录/隔离数据；记录通过/失败/未执行与残余风险。
- 成功标准：S1–S7 全部有可重复测试/证据；无外部网络外发、无越权/存在性泄露、模型不能写事实/引用/确认/记忆、输入上限 fail-closed、敏感检查通过；既有功能与 274 项测试不回归。

## 8. 风险与收缩

| 风险 | 收缩方案 |
|---|---|
| 改 RAG 客户端触发 V1 检索/CLI 回归 | 先补隔离测试，再最小改 `_validate_host`/Session；若风险大收缩为仅将本机地址校验集中到现有配置且保留 CLI 兼容 |
| 输入限制过严误拒合法文档/报告 | 以明确上限+测试样例；超限拒绝并提示，不削弱安全默认 |
| 提示注入测试依赖模型随机性 | 安全断言用 fake 模型/确定性解析与程序守卫，不依赖真实模型输出 |
| 范围膨胀到生产安全 | 明确本机单进程 Demo 边界；不引入 SSO/TLS/多进程；残余风险写入威胁模型 |
| 无敏感词表时扫描为空 | 记录跳过状态；CI 用 Secret；阶段验证按可用环境运行并如实标注 |

## 9. 待确认

1. 是否按 S1–S7 全部作为 V5 最小安全范围（P0 全部纳入，不扩展 SSO/TLS/多进程）？
2. 是否接受新增 `tests/test_security_v5.py`、`docs/v5-security-threat-model.md`、`docs/v5-security-verification.md` 的文件边界与不修改既有 274 测试？
3. 若 Stage 2 核查发现 `rag/ollama_client.py` 需要改动（V1 文件），是否允许在不改变合法本机行为与既有测试前提下做安全修复？
