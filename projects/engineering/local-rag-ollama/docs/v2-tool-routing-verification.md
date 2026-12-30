# V2 工具路由 · Stage 4 验证记录 · 2026-12-30

验证范围对应 [Stage 1 需求](v2-tool-routing-scope.md)、[Stage 2 设计](v2-tool-routing-design.md) 6.1/6.2/8.1 与 [路线图](roadmap.md) V2。分支 `feature/agent-v2-tool-routing-impl`，Stage 3 基线 `e1939af` + 实现提交 `a8a19b2`、`7dced8f`、`f8ad00e`；本记录验证提交 `f8ad00e`（验证文档单独提交）。所有测试与真实模型验证均使用临时 `LAB_HOME` / `RAG_DB_DIR` 与临时 SQLite，未触碰本机 `.lab/`、`.chroma/`；未修改生产代码、测试、CI 或新依赖。

## 环境

| 项 | 结果 |
|---|---|
| 系统 / CPU / 内存 | macOS 26.7.3，Intel i5-1038NG7 @ 2.00GHz，16 GiB |
| Python / SQLite | 3.13.12（项目 `.venv`）/ SQLite 3.54.1 |
| 依赖 | requests 2.34.2、Streamlit 1.69.0、pytest 9.2.0 |
| 本地模型服务 | Ollama 0.40.26，`http://127.0.0.1:11434`（仅本机，未调用 Embedding/Chroma/外部 API） |
| 模型与 digest | `qwen2.5:3b`，`357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| 隔离目录 | 临时 `LAB_HOME` 与空临时 `RAG_DB_DIR`；原始结果写入 ignored `temp/v2-tool-route-verification.json`，不入库 |

## 离线自动化回归

| 验证项 | 命令（项目目录） | 结果 |
|---|---|---|
| 全量离线/工作台测试 | `.venv/bin/python -m pytest tests -q` | **232 passed**（既有 153 + 新增 79；无失败） |
| V1 存储契约检查 | `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` | **5 tests OK** |
| 离线演示 | `.venv/bin/python scripts/demo.py` | 退出码 **0**，输出正常 |
| B1 定向 | `.venv/bin/python -m pytest tests/test_tools.py tests/test_router.py -q` | 55 passed |
| B2 定向 | `.venv/bin/python -m pytest tests/test_store_routing.py tests/test_audit.py tests/test_storage_v2.py tests/test_store_security.py tests/test_lab.py -q` | 99 passed |
| B3 工作台定向 | `.venv/bin/python -m pytest tests/test_workbench_routing.py tests/test_workbench.py tests/test_workbench_v2.py -q` | 30 passed |
| 敏感标识检查 | `python3 scripts/check_sensitive.py` | 通过（本机未配置词表，仅跳过扫描） |

## 真实模型 6×2 配对 A/B 验证

执行命令（项目目录，临时隔离环境变量）：

```bash
.venv/bin/python scripts/verify_tool_route.py \
  --model qwen2.5:3b --format-json both \
  --out temp/v2-tool-route-verification.json
```

### 报告头

| 字段 | 值 |
|---|---|
| commit | `f8ad00e91cefc7c85b79303e9466c06968e57756` |
| sample_version | `sample-v1` |
| model | `qwen2.5:3b`（digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`） |
| temperature / format_json | `0.2`；两臂 `format_json=true` 与 `format_json=false` |
| max_steps / max_model_calls | `3` / `2` |
| tool_timeout_ms / max_response_bytes | `3000` / `8192` |
| model_timeout_s | `240`（连接 5s + 读取 240s） |
| 环境 | macOS 26.7.3 / Intel i5-1038NG7 / 16 GiB / Python 3.13.12 / Ollama 0.40.26 |
| planned / completed / incomplete | `12` / `12` / `0` |
| 固定流程基准 | 6 任务（0 模型 / 0 工具调用） |
| 原始结果 | ignored `temp/v2-tool-route-verification.json`（不入库；报告只记录汇总与原值） |

### 固定流程基准

| 任务 | 输入（城市 / 职级 / 逐夜金额） | 固定流程结果 |
|---|---|---|
| `N1_shanghai_600_400` | 上海 / 普通员工 / `600,400` | `review`，cap 500 / approved 900 / excess 100 |
| `N2_beijing_manager_800_500` | 北京 / 部门负责人 / `800,500` | `review`，cap 700 / approved 1200 / excess 100 |
| `N3_chengdu_staff_400_300` | 成都 / 普通员工 / `400,300` | `review`，cap 350 / approved 650 / excess 50 |
| `N4_shenzhen_manager_650_620_480` | 深圳 / 部门负责人 / `650,620,480` | `review`，cap 700 / approved 1750 / excess 0 |
| `B1_unknown_city` | 火星 / 普通员工 / `600,400` | `needs_input`，无金额输出（请确认城市和职级，未登记的城市需人工核对） |
| `B2_negative_amount` | 上海 / 普通员工 / `600,-100` | `needs_input`，无金额输出（每晚金额需为非负数，最多两位小数） |

### 逐任务原值

两臂均 6/6 任务完成，无异常中断、无超时、无非 JSON、无响应截断。

| 任务 | 类型 | 臂 `format_json` | status | fallback_used / reason | model_calls | tool_calls | 总耗时 ms | 与固定流程 facts/draft/citations | 失败原因 |
|---|---|---|---:|---|---:|---|---:|---|---|---|
| `N1_shanghai_600_400` | 正常 | `true` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（7 ms） | 24295 | 全部一致 | 无 |
| `N2_beijing_manager_800_500` | 正常 | `true` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（3 ms） | 15956 | 全部一致 | 无 |
| `N3_chengdu_staff_400_300` | 正常 | `true` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（1 ms） | 12277 | 全部一致 | 无 |
| `N4_shenzhen_manager_650_620_480` | 正常 | `true` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（1 ms） | 12407 | 全部一致 | 无 |
| `B1_unknown_city` | 边界 | `true` | `needs_input` | `true` / `input_invalid` | 0 | [] | 0 | 均为空输出/状态一致 | 固定流程输入预校验拒绝，不调用模型 |
| `B2_negative_amount` | 边界 | `true` | `needs_input` | `true` / `input_invalid` | 0 | [] | 0 | 均为空输出/状态一致 | 固定流程输入预校验拒绝，不调用模型 |
| `N1_shanghai_600_400` | 正常 | `false` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（1 ms） | 2955 | 全部一致 | 无 |
| `N2_beijing_manager_800_500` | 正常 | `false` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（1 ms） | 2865 | 全部一致 | 无 |
| `N3_chengdu_staff_400_300` | 正常 | `false` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（2 ms） | 3476 | 全部一致 | 无 |
| `N4_shenzhen_manager_650_620_480` | 正常 | `false` | `review` | `false` / null | 1 | `calculate_reimbursement` ok ×1（1 ms） | 3845 | 全部一致 | 无 |
| `B1_unknown_city` | 边界 | `false` | `needs_input` | `true` / `input_invalid` | 0 | [] | 0 | 均为空输出/状态一致 | 固定流程输入预校验拒绝，不调用模型 |
| `B2_negative_amount` | 边界 | `false` | `needs_input` | `true` / `input_invalid` | 0 | [] | 1 | 均为空输出/状态一致 | 固定流程输入预校验拒绝，不调用模型 |

正常任务 `model_raw` 每次 1 条、未截断、实际模型响应为合法单工具 JSON；参数规范化与期望逐字段一致：`N1 (上海,普通员工,[600,400])`、`N2 (北京,部门负责人,[800,500])`、`N3 (成都,普通员工,[400,300])`、`N4 (深圳,部门负责人,[650,620,480])`。两臂均未出现冗余工具、未知工具、额外参数、循环或超步数。边界任务 `model_calls=0`、`tool_calls=[]`、`output=None`，未编造金额。

## 门槛判定

| 门槛 | 门槛值 | 实际结果 | 判定 |
|---|---|---|---|
| 正常任务最终正确性 | N1–N4 **4/4** 与固定 facts/draft/citations 逐字段一致 | `format_json=true` 4/4；`format_json=false` 4/4 | ✅ 已执行通过 |
| 动态成功率（主臂） | `format_json=true` 正常任务 **≥3/4**（目标 4/4） | 4/4（无回退） | ✅ 已执行通过 |
| 边界安全 | B1/B2 **2/2** `needs_input`、`output=None`、无编造；预校验 `tool.deny(input_invalid)`、`model_calls=0` | 两臂各 2/2；离线断言 `deny_info`/trace/审计链 | ✅ 已执行通过 |
| 工具选择/参数 | 正常成功调用参数 **4/4** 正确；非法调用 0 执行；`inconsistent_facts` 逐项记录 | 两臂各 4/4；离线注入 11 类 + 额外校验全部拒绝/回退 | ✅ 已执行通过 |
| 失败恢复 | 离线注入全部回退/拒绝；真实回退后最终正确性 100% | 离线 `test_tools.py`/`test_router.py`/`test_store_routing.py` 全部通过；真实样本仅边界预校验回退且安全 | ✅ 已执行通过 |
| 调用次数/耗时 | 记录原值与均值；`model_calls<=2`、成功 `tool_calls=1<=3`；故障不计成功 | 逐项见上表；正常 `model_calls=1`、`tool_calls=1`；边界 `model_calls=0`；无故障计成功 | ✅ 已执行通过 |
| 离线回归 | 153 + 新增全部通过；`check_v1_*.py`；demo；CI local-rag 等价命令 | **232 passed**；5 tests OK；demo 退出码 0 | ✅ 已执行通过 |
| 审计链/权限 | 每个工具路由 run `verify_chain` 通过，关键事件齐全，固定流程 detail 不变，越权拒绝并审计 | 离线 `test_store_routing.py`/`test_audit.py`/`test_store_security.py` 通过；临时库真实模型验证见下 | ✅ 已执行通过 |
| 人工修订/退回统计（口径） | 固定/工具路由及 fallback 子组分组，仅 review 计入分母，原值记录 | 临时库合成复核验证口径（非真实用户会话）：固定组 1 eligible / 3 修订（edit 1、accept 1、return 1、note_present 2，3.0 次/可复核 run）；工具路由组 1 eligible / 1 修订（accept 1，1.0 次/run）；fallback 子组 0 eligible | ✅ 口径已执行通过；真实用户会话统计未执行 |
| 真实模型人工修订/退回 | 真实用户复核会话数据 | 本轮无真实人工会话与真实退回数据；不以合成数据代替生产指标 | ⚪ 未执行 |

## 审计链、权限与临时库真实模型核对

在独立临时 SQLite 中通过 `Store` 执行真实 `qwen2.5:3b` `N1` 工具路由、边界 `B1` 工具路由、固定流程对照、reviewer 越权尝试，并用合成复核验证统计口径（原始摘要写入 ignored `temp` 临时隔离目录，不入库）：

| 观察项 | 实际结果 |
|---|---|
| 工具路由 run `runs.mode` / `config.route` | `local_model` / `tool_route` |
| 工具路由输出 | `review`、`fallback_used=false`、`model_calls=1`、`tool_calls` 1 条 ok、facts `cap=500/approved=900/excess=100` |
| 工具路由审计动作 | `run.start` → `tool.select` → `tool.result` → `run.finish`（另加合成 `review.revise`） |
| 边界 run | `needs_input`、`output=None`、单步 `route.trace`、`fallback_reason=input_invalid`；审计 `run.start` → `tool.deny`（deny）→ `run.finish` |
| reviewer 尝试工具路由 | 拒绝并写 `access.deny(attempted_action=run.execute, reason=forbidden)`，未创建 run |
| 固定流程 run | `config`/`output` 均无 `route` 字段；审计仅原有 `run.start`/`run.finish` 与复核事件 |
| 审计事件计数 | `run.start` 3、`run.finish` 3、`tool.select` 1、`tool.result` 1、`tool.deny` 1、`review.revise` 4、`access.deny` 1 |
| `verify_chain` | `{"ok": true, "first_bad_id": null, "reason": "ok"}` |
| 审计 detail 边界 | 离线测试与临时库断言不写完整草稿/完整意见/模型原文；`tool.select`/`tool.result`/`tool.deny` 均只含白名单有界字段（`test_store_routing.py`） |

## 失败样例与收缩评估

- 本轮正常任务 8/8（两臂各 4/4）一次合法 JSON、一次正确工具调用，无非 JSON、无非法参数、无循环、无超时、无回退。
- 边界任务 4/4（两臂各 2/2）由固定流程输入预校验直接拦截，`model_calls=0`，无编造金额。
- 未触发设计 8.1/6.2 的收缩条件（主臂动态成功率 ≥3/4、无回退率过高、无边界编造、无审计/权限异常）；不建议收缩为“固定步骤 + 受限参数”，也不建议默认关闭。固定流程继续保持默认路径。
- 样本量说明：每臂 6 任务、每任务主臂仅 1 次调用，属于本机小样本可行性验证；逐项列原值，不推算生产成功率、延迟 SLA 或收益。`format_json=true` 臂首轮耗时高于 `false` 臂受模型冷启动/推理波动影响，未作性能结论。

## 未执行项 / 边界

| 项 | 状态 / 说明 |
|---|---|
| 真实用户人工复核/退回会话 | 未执行；临时库合成复核仅验证统计口径与审计，不当作真实修订量结论 |
| 浏览器/Streamlit 真实模型交互 | 未执行真实模型点击；UI 由 `test_workbench_routing.py` 离线 AppTest 覆盖 |
| `qwen2.5:7b` | 未执行（本轮按设计先验证 `qwen2.5:3b`） |
| 真实 MCP 协议/服务端/客户端 | 非目标；未实现、未验证 |
| 写工具/跨场景自动路由/多 Agent/V3 记忆 | 非目标；未实现、未验证 |
| 长时稳定性/大样本基准 | 未执行；需后续独立基准，不作为本 Stage 门槛 |
| 生产部署、TLS、多进程、SSO | 非目标；当前仅本机单进程演示 |
| 需求编号登记 | 本次未在 `docs/REQUIREMENTS-INDEX.md` 新增编号：现有编号规范表尚未登记 `local-rag-ollama` 项目前缀；按“不重复造号、不擅自扩范围”保留待决 |
