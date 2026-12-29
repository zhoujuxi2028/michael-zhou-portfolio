# Enterprise AI Agent Lab · 企业智能体应用实践平台

V1.1 开发版沿用 local-rag-ollama 目录，在 V1.0 九类固定流程之上加入本地账号、三角色权限与只追加审计哈希链。在项目目录安装 requirements.txt 后，运行以下命令即可在本机体验，无需下载模型。

```bash
.venv/bin/python -m streamlit run app.py
```

1. 首次打开且无用户时，在页面创建首个管理员；之后由管理员在“用户管理”创建操作员（operator）、复核员（reviewer）或管理员（admin）。连续 5 次登录失败锁定 15 分钟，管理员可解锁或重置密码。
2. 选择知识问答、研发测试、销售、客服、会议、数据分析、差旅核算、质量或待办，修改虚构样例后执行。知识问答默认摘录样例原文，可单独选择 Ollama 检索模式。操作员仅能管理自己的记录与任务；复核员可查看、复核并导出全部非 legacy 记录但不能执行或重试。
3. 依次运行客服、研发测试、数据分析，再进入质量与售后关联三条 B17 记录。删除日志重试，检查 D4 证据缺口。会议输入采用“待办：内容｜负责人｜日期”格式，其他文本不自动提取。
4. 在结果页展开证据与执行参数，编辑、接受或退回草稿。可对比修订、导出选定版本 Markdown 及完整 JSON。关联任务复用原始结构化输入和输出，人工编辑只改变草稿；导出、复核、执行、越权与用户管理均写入只追加审计，管理员可查看哈希链校验并导出审计 JSON，其他角色仅查看本人审计。
5. 仅运行一个工作台进程。SQLite 默认写入 .lab/runs.sqlite3，设置 LAB_HOME 可隔离测试数据。V1.0 单用户库首次打开会自动迁移到 V2，原历史标为 legacy 仅管理员可见。启动时未完成任务标为中断，重试会新建记录。保留数据库文件以保留历史。

业务步骤使用规则、精确匹配和模板，示例数据仅用于演示。证据过滤依赖文本重合度，可能漏掉同义表达。销售匹配需要人工核对，报销仅核算登记城市的普通住宿情形。未接入真实业务系统。开发检查使用 `.venv/bin/python -m pytest -q`，离线演示（不调用模型、使用临时数据库）运行 `.venv/bin/python scripts/demo.py`。

[九类场景](docs/business-agent-scope.md) · [详细架构](docs/v1-architecture.md) · [版本路线](docs/roadmap.md) · [V1 验证记录](docs/v1-verification.md) · [多用户权限与审计需求](docs/multiuser-audit-scope.md) · [多用户设计](docs/multiuser-audit-design.md) · [多用户验证记录](docs/multiuser-audit-verification.md)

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

离线测试不需要 Ollama（覆盖九类固定流程、边界与跨场景关联、重启恢复、复核修订、导出内容、索引重建、规则矩阵、工作台页面、V2 迁移、三角色权限、登录锁定、审计哈希链与用户/审计页）：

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
│   ├── audit.py           # 只追加审计日志与哈希链校验
│   ├── store.py           # SQLite v2 存储、V1→V2 迁移与 actor 强制鉴权
│   ├── catalog.py / scenarios.py / links.py  # 场景注册、确定性步骤与跨场景关联
├── rag/
│   ├── config.py          # 环境变量配置
│   ├── documents.py       # 文档解析、分块
│   ├── ollama_client.py   # Ollama Chat/Embedding 封装
│   ├── index.py           # Chroma 候选索引切换与检索
│   ├── ingest.py          # 入库 CLI
│   ├── policy.py          # 差旅制度规则
│   ├── qa.py              # Prompt 组装、规则与证据过滤
│   └── query.py           # 查询 CLI
├── docs/                  # 需求、架构、存储契约与验证记录
├── sample_docs/           # 虚构示例文档
├── scripts/setup.sh       # 一键安装/拉模型/建索引
├── scripts/demo.py        # 离线九场景与 B17 演示
├── tests/                 # 离线测试与 Streamlit 工作台测试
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
- 真实落地需补充：增量入库、文档更新/删除、评测集、引用页码统一定位、敏感信息脱敏和人工复核流程。
