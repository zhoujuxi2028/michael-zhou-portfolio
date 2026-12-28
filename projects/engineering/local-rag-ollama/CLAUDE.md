# local-rag-ollama

本机离线 RAG 原型：Ollama 3B/7B 量化模型 + 本地 Embedding（bge-m3）+ Chroma 持久化向量库，面向内部制度与产品文档问答。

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
| `rag/documents.py` | Markdown/TXT/PDF/DOCX 解析，按段落切分并保留 source/page/chunk 元数据 |
| `rag/ollama_client.py` | 本机 Ollama `/api/embed`、`/api/chat` 封装 |
| `rag/index.py` | Chroma PersistentClient 建库、upsert、检索；关闭 telemetry |
| `rag/ingest.py` | 建库 CLI |
| `rag/qa.py` | Prompt 组装、检索距离门限、调用本地模型、返回引用 |
| `rag/query.py` | 查询 CLI |
| `app.py` | Streamlit 页面 |
| `sample_docs/` | 虚构示例文档（非敏感） |
| `tests/test_rag.py` | 分块、Prompt、Chroma 往返、无依据拒答测试 |

## 边界

- 仅使用本机 Ollama 推理与 Embedding，不调用外部 API；Chroma 关闭匿名遥测，Streamlit 关闭使用统计并只监听 `127.0.0.1`。
- 示例文档为虚构内容，不要放入未经批准的真实敏感文档。
- 当前是单机 Demo：无 SSO/RBAC/审计，PDF 仅文本层，扫描件需 OCR。
- 默认模型 `qwen2.5:3b`，可通过 `--model qwen2.5:7b` 或 `OLLAMA_CHAT_MODEL` 切换。
