# Enterprise AI Agent Lab · 企业智能体应用实践平台

V5 开发版沿用 local-rag-ollama 目录，在 V1.1 本地账号、三角色权限与只追加审计哈希链、V2 差旅工具路由、V3 8D 单角色/记忆、V4 离线回放与质量门禁之上，完成当前本机版本的安全加固（S1–S7）：威胁模型、所有模型/Embedding 入口本机 Ollama 隔离与禁代理/重定向、权限/IDOR 负向矩阵、提示注入/模型边界、记忆/审计完整性、文档/回放输入上限与错误消息脱敏；不扩 SSO/TLS/多进程、不新增依赖。V3 的 8D 单角色路径保留（双角色不推广），固定流程仍为全局默认路径，任何模型失败回退单角色/固定流程。在项目目录安装 requirements.txt 后，运行以下命令即可在本机体验，无需下载模型。

```bash
.venv/bin/python -m streamlit run app.py
```

1. 首次打开且无用户时，在页面创建首个管理员；之后由管理员在“用户管理”创建操作员（operator）、复核员（reviewer）或管理员（admin）。连续 5 次登录失败锁定 15 分钟，管理员可解锁或重置密码。
2. 选择知识问答、研发测试、销售、客服、会议、数据分析、差旅核算、质量或待办，修改虚构样例后执行。知识问答默认摘录样例原文，可单独选择 Ollama 检索模式。差旅核算页可选“模型工具路由（本地只读工具）”，默认仍为固定流程；质量页可选“本地模型单角色”填写 D3/D5/D7 非事实措辞，双角色仅作实验性选项且不推广；需先启动本机 Ollama 并准备对话模型（默认 `qwen2.5:3b`）。操作员仅能管理自己的记录与任务；复核员可查看、复核并导出全部非 legacy 记录但不能执行或重试，也不可确认/查看记忆。
3. 依次运行客服、研发测试、数据分析，再进入质量与售后关联三条 B17 记录。删除日志重试，检查 D4 证据缺口。会议输入采用“待办：内容｜负责人｜日期”格式，其他文本不自动提取。
4. 在结果页展开证据与执行参数，编辑、接受或退回草稿。可对比修订、导出选定版本 Markdown 及完整 JSON。关联任务复用原始结构化输入和输出，人工编辑只改变草稿；工具路由记录另显示程序事实与工具路由轨迹，回退时给出警告并保留固定流程结果；质量回顾记录可查看程序事实/复核轨迹，并由所有者或管理员显式确认/撤销确定性事实记忆（不自动写入）；导出、复核、执行、越权、记忆确认/撤销与用户管理均写入只追加审计，管理员可查看哈希链校验并导出审计 JSON，其他角色仅查看本人审计。
5. 仅运行一个工作台进程。SQLite 默认写入 .lab/runs.sqlite3，设置 LAB_HOME 可隔离测试数据。V1.0 单用户库首次打开会自动迁移到 V2，原历史标为 legacy 仅管理员可见。启动时未完成任务标为中断，重试会新建记录。保留数据库文件以保留历史。

业务步骤使用规则、精确匹配和模板，示例数据仅用于演示。证据过滤依赖文本重合度，可能漏掉同义表达。销售匹配需要人工核对，报销仅核算登记城市的普通住宿情形。未接入真实业务系统。开发检查使用 `.venv/bin/python -m pytest -q`，离线演示（不调用模型、使用临时数据库）运行 `.venv/bin/python scripts/demo.py`。

[九类场景](docs/business-agent-scope.md) · [详细架构](docs/v1-architecture.md) · [版本路线](docs/roadmap.md) · [V1 验证记录](docs/v1-verification.md) · [多用户权限与审计需求](docs/multiuser-audit-scope.md) · [多用户设计](docs/multiuser-audit-design.md) · [多用户验证记录](docs/multiuser-audit-verification.md) · [V2 工具路由需求](docs/v2-tool-routing-scope.md) · [V2 工具路由设计](docs/v2-tool-routing-design.md) · [V2 工具路由验证](docs/v2-tool-routing-verification.md) · [V3 8D 复核范围](docs/v3-8d-review-scope.md) · [V3 8D 复核设计](docs/v3-8d-review-design.md) · [V3 8D 复核验证](docs/v3-8d-review-verification.md) · [V4 回放门禁范围](docs/v4-replay-quality-gates-scope.md) · [V4 回放门禁设计](docs/v4-replay-quality-gates-design.md) · [V4 回放门禁验证](docs/v4-replay-verification.md) · [V5 安全范围](docs/v5-security-scope.md) · [V5 威胁模型](docs/v5-security-threat-model.md) · [V5 安全设计](docs/v5-security-design.md) · [V5 安全验证](docs/v5-security-verification.md)

## 可选的模型工具路由（V2）

仅支持 `expense` 差旅核算，且固定流程保持默认与回退路径。选择“模型工具路由（本地只读工具）”后：

- 先按固定流程同口径预校验输入并计算事实基准，非法输入不调用模型并返回 `needs_input`。
- 本地对话模型只输出受限 JSON 计划；唯一暴露的只读工具为 `calculate_reimbursement`，程序严格校验工具名、参数 schema、步数、循环与响应大小。
- 金额、限额与事实由程序计算并与固定流程基准逐字段比对；模型文本不进入事实、草稿或引用。校验失败、工具失败、超时、循环、响应过大或事实不一致时自动回退固定流程，不编造金额。
- 仅访问本机 Ollama，禁用代理与重定向；工具路由记录的“工具路由轨迹”展示调用参数、trace 与截断后的 `model_raw`（仅留档，不参与事实）。
- 复用 V1.1 权限与审计：新增 `tool.select`/`tool.result`/`tool.deny` 事件，`runs.mode` 仍为 `local_model` 并在 `runs.config_json.route="tool_route"` 区分；不新增表/列、不做数据库迁移、不引入新依赖。MCP、写工具、跨场景自动路由与多轮工具结果回填不在本轮范围。

真实模型验证（非 CI；仅本机 Ollama，结果写入 gitignored `temp/`）：

```bash
.venv/bin/python scripts/verify_tool_route.py --model qwen2.5:3b --format-json both --out temp/v2-tool-route-verification.json
```

2026-12-30 验证记录见 [V2 工具路由验证](docs/v2-tool-routing-verification.md)：`qwen2.5:3b` 两臂 6 任务各完成，正常 4/4 一致、边界 2/2 安全；为小样本验证，不代表生产指标。

## 可选的 8D 单角色模型路径（V3）

仅支持 `quality` 质量 8D 场景，固定流程保持默认与最终回退路径：

- 程序固定生成 8D 结构、事实和引用；本地模型只输出扁平 JSON 的 D3/D5/D7 非事实措辞，禁止数字/编号/引用及越界断言（根因已确认、已关闭、无需人工签字等）。
- 单角色为模型辅助默认：最多 1 次调用，失败/超时/非法输出回退固定流程。
- 双角色（生成 + 独立复核）仅作实验性选项且**不推广**：`qwen2.5:3b` 真实门禁 1/2 检出、2/2 误报，正常任务 0/4 成功；固定流程默认、单角色保留。
- 人工确认记忆：仅所有者/管理员对 `quality` 可复核记录显式确认确定性事实，原子写入 V3 `memories` 表（懒迁移，不改 V2 表/历史），带来源快照、归属隔离、撤销/过期；不自动注入模型提示词；reviewer 与 legacy 不可操作。
- 复用 V1.1 RBAC/owner/`request_key`/steps/只追加审计哈希链；新增 `memory.confirm`/`memory.revoke`/`memory.deny` 事件，模型调用轨迹仅在有界输出/步骤中。

真实模型配对验证（非 CI，仅本机 Ollama，结果写入 ignored `temp/`）：

```bash
.venv/bin/python scripts/verify_v3_quality_review.py \
  --model qwen2.5:3b \
  --model-digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b \
  --out temp/v3-8d-review-verification-stage4.json
```

2026-12-30 验证记录见 [V3 8D 复核验证](docs/v3-8d-review-verification.md)：离线 266 passed，真实单角色正常 4/4 成功、边界 2/2 安全，双角色门禁未通过并明确不推广；小样本不代表生产指标。

## 离线批量回放与质量门禁（V4）

仅使用确定性固定流程，离线、零模型调用、零网络：

```bash
.venv/bin/python scripts/v4_replay.py \
  --dataset datasets/v4-replay-v1.json \
  --out temp/v4-reports/replay.json \
  --gate --json
```

- 版本化数据集 `datasets/v4-replay-v1.json`：九类业务场景 normal + boundary 共 18 例，期望业务事实/引用/提示/状态。
- 报告 schema `v4-replay-report-1`：记录 commit、dataset version/digest、配置、计数、逐例 trace/失败原因与有界 actual；默认报告写入 ignored `temp/v4-reports/`。
- 趋势：传入 `--baseline <旧报告.json>` 计算 fixed/regressed/new/removed；基线回归会被门禁拒绝。
- 门禁：`--gate` 在任一失败、缺项、非法报告或基线回归时退出码 1（报告仍写出）；CI `local-rag` job 在 demo 前执行该门禁，失败阻断 demo。
- 本机模型基准仍由 V2/V3 验证脚本单独非 CI 运行，不混入离线回放门禁。

2026-12-30 验证记录见 [V4 回放门禁验证](docs/v4-replay-verification.md)：全量 274 passed，回放 18/18 通过且两次报告一致，失败注入与基线回归均非零退出并阻断 demo。

## 安全加固（V5）

当前本机单进程 Demo 的安全基线（不扩 SSO/LDAP/TLS/多进程/共享数据/外部写操作）：

- S1 威胁模型：资产/信任边界/STRIDE/滥用案例/残余风险见 [V5 威胁模型](docs/v5-security-threat-model.md)。
- S2 模型/网络隔离：`rag/net_guard.py` 统一校验本机 Ollama（`127.0.0.1`/`localhost`/`::1`），禁用环境代理/重定向；RAG 客户端、V2/V3 路由与 Streamlit `127.0.0.1` 一致。
- S3/S5 权限与完整性：operator/reviewer/admin/跨 owner/legacy 拒绝矩阵、记忆来源/撤销/过期、只追加审计哈希链与 detail 脱敏（`source_digest`，不存草稿/模型原文）。
- S4 提示注入/模型边界：资料/问题/日志/报告文本仅作数据；模型不能改写事实/引用/确认/记忆、不能调用白名单外工具，失败回退/门禁拒绝。
- S6 输入上限：文档单文件 5MiB/最多 200 个/总计 50MiB/文本 100 万字符，拒绝符号链接/目录外路径；V4 数据集 1MiB/500 例、报告 5MiB、JSON 深度 20。
- S7 敏感信息：错误消息脱敏（不泄露绝对路径/堆栈），敏感检查支持词表；raw 报告仅 ignored `temp/`；无硬编码密钥、无新依赖。

验证记录见 [V5 安全验证](docs/v5-security-verification.md)：全量 **281 passed**、安全测试 7 passed、V1 契约 5 OK、V4 回放 18/18、demo 退出码 0；真实模型/浏览器/正式词表 CI 未在 V5 重跑，残余风险已在威胁模型与验证文档记录。

## 可选的本地知识库

基于 **Ollama + 本地 Embedding + Chroma 向量库** 的离线知识库问答原型，面向“内部制度 + 产品文档问答”场景。所有推理和向量生成都在本机完成，不调用外部 API。

> 示例文档位于 `sample_docs/`，均为虚构样例，不代表任何真实公司资料。不要在本机原型中放入未经批准的敏感文档。

## 架构

```text
sample_docs/ (Markdown / TXT / PDF / DOCX)
        ↓
文档解析 → 分块（保留 source / page / chunk）
        ↓
Ollama Embedding 模型（bge-m3，本地）
        ↓
Chroma Persistent 向量库（.chroma/）
        ↓
检索 Top-K → 组装 Prompt → Ollama Chat 模型（默认 qwen2.5:3b）
        ↓
回答 + 引用来源（来源不足时明确拒答）
```

## 环境要求

- macOS / Linux，建议 16GB 内存以上
- Python 3.10+（本机使用 Python 3.13 虚拟环境）
- Ollama CLI 与服务已安装

本机实测环境：Intel i5 / 16GB RAM。3B 模型适合作为默认演示模型；7B 模型可切换但 CPU 推理明显更慢。

## 快速开始

### 1. 启动 Ollama 服务

```bash
ollama serve
```

如果本机 Ollama 是通过独立二进制安装，请按实际路径启动，并确认：

```bash
ollama --version
curl http://127.0.0.1:11434/api/tags
```

### 2. 安装依赖并拉取模型

```bash
./scripts/setup.sh
```

脚本会创建 `.venv`、安装依赖、拉取默认模型并索引 `sample_docs/`：

- Chat：`qwen2.5:3b`（可选 `qwen2.5:7b`）
- Embedding：`bge-m3`

也可以手动执行：

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
ollama pull qwen2.5:3b
ollama pull bge-m3
.venv/bin/python -m rag.ingest --docs sample_docs --reset
```

### 3. CLI 提问

```bash
.venv/bin/python -m rag.query "普通员工在上海出差住宿标准是多少？"
.venv/bin/python -m rag.query "XM100 支持哪些认证？" --show-context
.venv/bin/python -m rag.query "年假有几天？" --model qwen2.5:7b --top-k 3
```

### 4. Web 页面

```bash
.venv/bin/streamlit run app.py
```

登录后进入工作台。在侧栏“知识库管理”查看活动索引；仅管理员可重建索引或回切上一版。进入“知识问答”选择本地向量检索后可配置模型与 Top-K。管理员可在“用户管理”维护账号，在“审计日志”按事件/结果筛选、校验哈希链并导出 JSON；其他角色在“我的审计”只读查看本人记录。

## 交互与性能

- CLI 会先输出检索提示，再以流式方式逐字打印回答；首次加载本地模型在 Intel CPU 上约需 20–60 秒，请等待提示，不要提前按 `Ctrl-C`。
- 回答完成后会列出引用来源与 distance；`RAG_MAX_DISTANCE=0.5` 时，检索距离过远会直接返回“根据现有资料未找到依据”。
- 原型历史检索结果（不代表当前版本的回答）：
  - “出差住宿标准是多少？” → 命中 `差旅报销制度.md`（distance `0.2746`）
  - “年假有几天，怎么申请？” → 命中 `员工手册-考勤与休假.md`（distance `0.2977`）
  - “XM100 需要完成哪些认证？” → 命中 `产品规格书-XM100.md`（distance `0.4076`）
  - “火星基地的入职流程是什么？” → 返回“根据现有资料未找到依据”
- `qwen2.5:3b` 已实测；`qwen2.5:7b` 需先执行 `ollama pull qwen2.5:7b`，可在 CLI `--model` 或 Streamlit 侧边栏切换。

## 配置项

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Ollama 服务地址 |
| `OLLAMA_CHAT_MODEL` | `qwen2.5:3b` | 默认对话模型 |
| `OLLAMA_EMBED_MODEL` | `bge-m3` | 本地 Embedding 模型 |
| `RAG_DB_DIR` | `.chroma/` | 向量库持久化目录 |
| `RAG_COLLECTION` | `local_docs` | Chroma collection 名 |
| `RAG_CHUNK_SIZE` | `600` | 分块字符数 |
| `RAG_CHUNK_OVERLAP` | `100` | 分块重叠字符数 |
| `RAG_TOP_K` | `4` | 默认检索片段数 |
| `RAG_MAX_DISTANCE` | `0.5` | 检索距离高于该值时直接拒答（示例集调参；按实际文档集调整） |
| `LAB_HOME` | `.lab/` | 工作台 SQLite 数据目录（runs.sqlite3） |
| `LAB_BCRYPT_ROUNDS` | `12` | bcrypt 成本因子（4–15；测试可设 4 加速） |

## 测试

离线测试不需要 Ollama（覆盖九类固定流程、边界与跨场景关联、重启恢复、复核修订、导出内容、索引重建、规则矩阵、工作台页面、V2 迁移、三角色权限、登录锁定、审计哈希链与用户/审计页，V2 工具路由的 schema/计划校验、超时与精度、路由重试/回退、Ollama 硬隔离、Store/审计事务与工作台 UI，V3 8D 单/双角色契约、非事实措辞守卫、V3 记忆懒迁移/来源/撤销与工作台内存面板，V4 数据集校验、离线回放、报告/趋势、质量门禁与 CLI 退出码，以及 V5 模型/网络隔离、权限/IDOR、提示注入、记忆/审计完整性、输入上限与错误脱敏安全测试）：

```bash
.venv/bin/python -m pytest tests -q
python3.13 -m unittest discover -s docs -p 'check_v1_*.py'
```

## 目录结构

```text
projects/engineering/local-rag-ollama/
├── app.py                 # Streamlit 多用户九场景工作台（登录/用户管理/审计）
├── lab/
│   ├── auth.py            # bcrypt 账号、登录锁定、用户管理与会话校验
│   ├── permissions.py     # 三角色权限矩阵、Actor 与异常
│   ├── audit.py           # 只追加审计日志与哈希链校验（含 tool.* 事件）
│   ├── store.py           # SQLite v2/v3 懒迁移、actor 强制鉴权、工具路由与 V3 记忆落库
│   ├── tools.py           # 差旅报销只读工具注册表、schema/计划校验与事实渲染
│   ├── router.py          # 本地模型工具路由：预校验、Ollama 隔离调用、重试与回退
│   ├── quality_review.py  # V3 8D 事实/来源快照、非事实措辞单/双角色状态机与回退
│   ├── replay.py          # V4 数据集校验、离线回放、报告、趋势与质量门禁
│   ├── catalog.py / scenarios.py / links.py  # 场景注册、确定性步骤与跨场景关联
├── rag/
│   ├── config.py          # 环境变量配置
│   ├── documents.py       # 文档解析、分块
│   ├── ollama_client.py   # Ollama Chat/Embedding 封装（本机校验/禁代理/禁重定向）
│   ├── net_guard.py       # 本机 Ollama URL 守卫与无代理 Session
│   ├── safe_errors.py     # 错误消息脱敏公共函数
│   ├── index.py           # Chroma 候选索引切换与检索
│   ├── ingest.py          # 入库 CLI
│   ├── policy.py          # 差旅制度规则
│   ├── qa.py              # Prompt 组装、规则与证据过滤
│   └── query.py           # 查询 CLI
├── docs/                  # 需求、架构、存储契约与验证记录
├── sample_docs/           # 虚构示例文档
├── scripts/setup.sh       # 一键安装/拉模型/建索引
├── scripts/demo.py        # 离线九场景与 B17 演示
├── scripts/verify_tool_route.py  # 真实本机模型 6×2 A/B 验证（非 CI）
├── scripts/verify_v3_quality_review.py  # V3 8D 配对 A/B 与 reviewer 门禁（非 CI）
├── scripts/v4_replay.py   # V4 离线批量回放与质量门禁 CLI
├── datasets/              # v4-replay-v1.json 版本化离线回放样例
├── tests/                 # 离线测试与 Streamlit 工作台测试（含工具路由、V3 8D、V4 回放与 V5 安全回归）
├── requirements.txt
└── .chroma/               # 本地向量库（gitignore）
```

## 已知限制

- 这是本机单进程 Demo：已实现本地账号三角色 RBAC、资源归属与只追加审计哈希链，但未实现 SSO/LDAP、自助注册、多进程/跨主机部署、TLS 与文档级权限隔离；无密钥哈希链仅用于检测误改/篡改，不等价于不可抵赖。真实公司资料需使用公司批准的环境。
- 本机 `rag.query` / `rag.ingest` CLI 不经过工作台登录认证，仅作为单机 RAG 工具保留；多用户约束适用于 Streamlit 工作台。
- 运行时数据流只到本机 Ollama（`127.0.0.1:11434`）和本机 Chroma；Chroma 匿名遥测已关闭，Streamlit 使用统计已关闭（`.streamlit/config.toml`）。首次拉取模型会访问 Ollama 模型仓库，下载的是模型文件而非业务文档；如需完全离线，拉完模型后断网运行即可。
- PDF 扫描件需要 OCR（当前仅提取文本层 PDF）。
- 本地 CPU 推理速度有限：3B 适合演示，7B 会明显变慢；可换更小 Embedding / 更小量化模型。
- 回答依赖检索结果，`RAG_MAX_DISTANCE` 需要结合 Embedding 模型和文档集调参。
- V2 工具路由仅覆盖 `expense` 与单一只读工具 `calculate_reimbursement`，固定流程仍是默认；不支持写工具、跨场景自动路由、多轮工具结果回填或 MCP 服务。工具超时使用非阻塞 future，后台线程无法强杀（仅注册纯内存有界工具）；`model_raw` 仅保留在截断轨迹中，写作“仅留档”，审计 detail 不保存模型原文、完整草稿或完整复核意见。
- V3 仅覆盖 `quality` 8D：程序固定事实/引用，模型仅填 D3/D5/D7 非事实措辞；单角色保留，双角色因 reviewer 门禁未通过而**不推广**（V3 记忆首期只人工读回/展示，不自动注入提示词；懒迁移仅新增 V3 记忆表，不改 V2 表/历史；撤销/过期保留行并过滤）。
- Stage 4 真实模型验证仅执行 `qwen2.5:3b` 的 6 任务配对小样本，未执行 `qwen2.5:7b`、真实用户人工复核会话或真实浏览器点击；不得据此推算生产成功率或延迟。
- V4 回放门禁仅覆盖九类固定流程的 18 个虚构样例，不调用模型/网络；模型输出随机性与本机模型基准不在 CI 内；报告原始文件只写 ignored `temp/v4-reports/`，不提交原始大报告。
- V5 安全加固边界：无 TLS/SSO/MFA/多进程/容器隔离，本机 OS 管理员可读本地 SQLite/Chroma/temp；PDF/DOCX 解析器未沙箱化，仅通过大小/类型/路径/文本上限降低攻击面；无正式敏感词表时 `check_sensitive.py` 跳过扫描（CI 需配置 Secret）。
- 真实落地需补充：增量入库、文档更新/删除、评测集、引用页码统一定位、敏感信息脱敏和人工复核流程。
