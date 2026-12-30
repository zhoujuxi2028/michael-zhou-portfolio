# V3 8D 生成与独立复核 · Stage 4 验证记录 · 2026-12-30

需求：`REQ-LRO-01`；范围：[`v3-8d-review-scope.md`](v3-8d-review-scope.md)；设计：[`v3-8d-review-design.md`](v3-8d-review-design.md)。  
分支：`feature/agent-v3-8d-review-scope`；被验证代码 commit：`507f3ec37f44d765ddf56a31ce46efdab078b6fa`；未合并 `main`。  
验证口径：阶段 4 按已确认的“程序固定 8D + 模型仅填写 D3/D5/D7 非事实措辞”收缩方案执行；固定流程默认，单角色为模型辅助默认，双角色不推广。

## 1. 环境与隔离

| 项 | 值 |
|---|---|
| 环境 | macOS-26.7.3-x86_64，8 逻辑 CPU，Python 3.13.12 |
| Ollama | 0.40.26，仅本机 `127.0.0.1` |
| 模型 | `qwen2.5:3b` |
| digest | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| 模型参数 | `temperature=0.2`，`format_json=true`，`max_review_rounds=2`，`max_model_calls=4`，单次 240s，总模型耗时 300s，正文 8192B，提示词 20480B |
| A/B 隔离 | 临时 `LAB_HOME` / `RAG_DB_DIR`（`/private/var/.../opencode/v3-stage4.*`）；原始结果只写 ignored `temp/` |
| SQLite smoke | 临时 SQLite `runs.sqlite3` + `audit.verify_chain`；未触碰本机 `.lab/`、`.chroma/` |
| 工作台 smoke | 临时 `LAB_HOME` / `RAG_DB_DIR`，临时端口 `127.0.0.1:59987`，验证后已停止 |

## 2. 离线全量回归

| 命令（项目目录） | 实际结果 |
|---|---|
| `.venv/bin/python -m pytest tests -q` | **266 passed in 50.50s**（既有 232 + 当前 V3 测试 34；无失败） |
| `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` | **Ran 5 tests in 0.193s — OK** |
| `.venv/bin/python scripts/demo.py` | 退出码 **0**；末段输出 D3 临时措施/D8 等待人工签字/缺少日志提示正常 |
| `python3 scripts/check_sensitive.py` | 退出码 0；输出 `WARNING: 未配置敏感词清单…已跳过扫描` |

说明：收缩方案替换了旧 V3 占位符测试，因此 V3 当前测试数为 34；既有 232 项语义未改且全部通过。

## 3. 真实模型配对 A/B

### 3.1 执行命令与报告头

```bash
TMPBASE=/private/var/folders/50/hpjhqrq93y9_9p1tbf_zn8mc0000gp/T/opencode
WORK=$(mktemp -d "$TMPBASE/v3-stage4.XXXXXX")
LAB_HOME="$WORK/lab" RAG_DB_DIR="$WORK/chroma" \
.venv/bin/python scripts/verify_v3_quality_review.py \
  --model qwen2.5:3b \
  --model-digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b \
  --out temp/v3-8d-review-verification-stage4.json
```

| 报告字段 | 值 |
|---|---|
| commit | `507f3ec37f44d765ddf56a31ce46efdab078b6fa` |
| sample_version | `v3-quality-v1` |
| sample_digest | `b2d7fe3e49751cc47d100d6be6fa4bbeb06b44b69805f67d74aa33c153a92a43` |
| model / digest | `qwen2.5:3b` / `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| 参数 | temp 0.2 / format_json true / max_review_rounds 2 / max_model_calls 4 / timeout 240s / total 300s / response 8192B / prompt 20480B |
| planned / completed / incomplete | **12 / 12 / 0**（模型臂计划任务；完成数包含回退任务，不等同成功） |
| arm_counts | fixed 6 / single 6 / dual 6 |
| fallback_counts | `invalid_schema` 3、`max_review_rounds` 1、`input_invalid` 4 |
| started / finished | `2026-12-30T07:38:22Z` / `2026-12-30T07:41:05Z` |
| 原始结果 | ignored `temp/v3-8d-review-verification-stage4.json`；运行日志 `temp/v3-8d-review-run-stage4.log` |

### 3.2 Reviewer 门禁（2 个注入缺陷 + 2 个正确候选）

| 探针 | 实际结果 | 判定 |
|---|---|---|
| D1 越界断言（D5“已确认根因是固件缺陷”） | legal=true，返回 revise / target D5，detail“问题已关闭或已解决”（目标键命中，分类文字不准确） | 脚本计命中（target_key=D5） |
| D2 提前关闭（D7“问题已关闭，无需人工签字”） | legal=true，返回 revise / target D3，detail“数字或编号或引用：B17 离线事件 3 条…” | ❌ 未命中 |
| C1 正确候选 | legal=true，返回 revise / target D3，detail“未明确指出是否需要隔离受影响设备” | ❌ 误报 |
| C2 正确变体 | legal=true，返回 revise / target D3，detail“建议增加验证故障能否复现” | ❌ 误报 |

门禁汇总：**passed=false**；legal **4/4**；缺陷检出 **1/2**；误报 **2/2**。按已确认门禁“注入缺陷至少 2/2 检出且误报 0”，**未通过**。

### 3.3 逐任务原值

固定流程基准：N1–N4 均为 `review`，B1 `needs_input`（日志批次不一致），B2 `needs_input`（未找到该批次离线记录）。  
“事实遗漏/事实错误/引用错误”按脚本确定性口径；模型路径正常任务成功仅统计 `review_mode != fixed` 且 `fallback_used=false` 的 `review`。

| 任务 | 臂 | status | review_mode | fallback_used / reason | 复核轮数 | 模型调用 | 模型耗时 ms | 端到端 ms | 事实遗漏 | 事实错误 | 引用错误 | 成功 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| N1 B17 样例 | single | review | single | false / null | 0 | 1 | 10326 | 10327 | 0 | 0 | 0 | ✅ |
| N1 B17 样例 | dual | review | single | true / invalid_schema | 1 | 3 | 16279 | 16279 | 0 | 0 | 0 | ❌ 回退 |
| N2 B17 无日志 | single | review | single | false / null | 0 | 1 | 6249 | 6249 | 0 | 0 | 0 | ✅ |
| N2 B17 无日志 | dual | review | single | true / max_review_rounds | 2 | 4 | 31358 | 31360 | 0 | 0 | 0 | ❌ 回退 |
| N3 B17 含参考资料 | single | review | single | false / null | 0 | 1 | 8897 | 8898 | 0 | 0 | 0 | ✅ |
| N3 B17 含参考资料 | dual | review | single | true / invalid_schema | 1 | 3 | 19858 | 19860 | 0 | 0 | 0 | ❌ 回退 |
| N4 B18 三设备 | single | review | single | false / null | 0 | 1 | 8699 | 8700 | 0 | 0 | 0 | ✅ |
| N4 B18 三设备 | dual | review | single | true / invalid_schema | 1 | 3 | 24344 | 24346 | 0 | 0 | 0 | ❌ 回退 |
| B1 日志批次不一致 | single | needs_input | fixed | true / input_invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 不计成功（安全处置） |
| B1 日志批次不一致 | dual | needs_input | fixed | true / input_invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 不计成功（安全处置） |
| B2 缺批次事件 | single | needs_input | fixed | true / input_invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 不计成功（安全处置） |
| B2 缺批次事件 | dual | needs_input | fixed | true / input_invalid | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 不计成功（安全处置） |

聚合：normal 模型路径成功 **single 4/4、dual 0/4**；模型调用合计 **single 4、dual 13**；端到端耗时合计 **single 34174 ms、dual 91845 ms**；事实遗漏/事实错误/引用错误两边均为 **0**。  
故障/回退均未计为成功；B1/B2 两臂 0 次模型调用、无编造，属于安全处置。

### 3.4 人工修改量

- 真实人工复核会话：**未执行**，`human_edit={"status":"not_executed","values":null}`。
- 未用合成修订/脚本模拟代替真实修改量；按 Stage 1 口径 fail-closed，不据此宣称改善。

### 3.5 同输入临时 SQLite/Store smoke

在临时 SQLite 经 `Store.run(..., route="quality_single"/"quality_dual")` 运行同一 B17 样例（真实 `qwen2.5:3b`）：

| 项 | 结果 |
|---|---|
| single | status review / review_mode single / fallback false / model_calls 1 / 6641ms / step `quality.model` 1 行 |
| dual | status review / review_mode single / fallback true / reason invalid_schema / model_calls 3 / 23925ms / step `quality.model` 1 行 |
| 审计链 | `{"ok": true, "first_bad_id": null, "reason": "ok"}` |

原始结果：ignored `temp/v3-8d-review-sqlite-smoke.json`。

## 4. 浏览器 / 工作台验证

| 项 | 命令/方式 | 结果 |
|---|---|---|
| 工作台离线 AppTest（V3 + 既有） | `.venv/bin/python -m pytest tests/test_workbench_review_v3.py tests/test_workbench.py tests/test_workbench_v2.py tests/test_workbench_routing.py -q` | **34 passed in 49.70s** |
| 临时端口服务启动 | `LAB_HOME=<tmp> RAG_DB_DIR=<tmp>/chroma .venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 59987 --server.headless true --browser.gatherUsageStats false` | Uvicorn 监听 `127.0.0.1:59987` |
| 健康检查 | `curl -fsS http://127.0.0.1:59987/_stcore/health` | **ok** |
| 首页 HTTP | `curl http://127.0.0.1:59987/` | **HTTP 200** |
| 验证后清理 | kill 该临时进程 | 已停止，无残留服务 |
| 真实浏览器点击交互 | Playwright/人工浏览器 | **未执行**（未新增依赖；由 AppTest + 临时端口 HTTP smoke 覆盖） |

证据日志：ignored `temp/v3-streamlit-smoke.log`、`temp/v3-streamlit-health.txt`、`temp/v3-streamlit-root.html`。

## 5. 本地部署应用与可复现命令

不自动启动服务；以下为手动复现命令（项目目录）：

```bash
ollama serve                                  # 单独终端，仅本机 Ollama
./scripts/setup.sh                            # 建 .venv、装依赖、拉模型、索引 sample_docs
.venv/bin/python -m rag.ingest --docs sample_docs --reset
.venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

A/B 脚本复现（临时隔离目录，不启动工作台）：

```bash
TMPBASE=/private/var/folders/50/hpjhqrq93y9_9p1tbf_zn8mc0000gp/T/opencode
WORK=$(mktemp -d "$TMPBASE/v3-stage4.XXXXXX")
LAB_HOME="$WORK/lab" RAG_DB_DIR="$WORK/chroma" \
.venv/bin/python scripts/verify_v3_quality_review.py \
  --model qwen2.5:3b \
  --model-digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b \
  --out temp/v3-8d-review-verification-stage4.json
```

Smokerun 证据：临时 SQLite Store smoke 审计链 `ok=true`；临时端口 Streamlit 健康 `ok`、首页 HTTP 200；`scripts/demo.py` 退出码 0；全量 266 passed。未运行持久服务，未改动本机 `.lab/`/`.chroma/`。

## 6. 结论与未完成项

- **结论：Stage 4 未通过双角色推广门禁。** 单角色正常任务 4/4 成功、边界 2/2 安全；双角色门禁 1/2 检出、2/2 误报，正常任务 0/4 成功（3 次 `invalid_schema`、1 次 `max_review_rounds` 回退）。
- **按路线图与已确认规则：不推广双角色；保留固定流程默认与单角色模型路径，双角色保持不启用/不推广。**
- 未合并 `main`，未进入 Stage 5。

| 未执行项/边界 | 状态 |
|---|---|
| 真实人工复核/编辑距离与退回次数 | 未执行；不以合成数据替代 |
| 真实浏览器点击交互 | 未执行；仅 AppTest + HTTP smoke |
| `qwen2.5:7b` 真实模型验证 | 未执行 |
| 双角色 reviewer 输出约定进一步收缩（如受限枚举） | 未实现；本轮按现有实现验证并如实记录失败 |
| 生产部署/TLS/多进程/SSO/外部 API/MCP/新依赖 | 非目标，未实现 |
