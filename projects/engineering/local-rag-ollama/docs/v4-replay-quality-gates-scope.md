# V4 批量回放、趋势、追踪与质量门禁 · Stage 1 范围

需求编号：`REQ-LRO-02`。  
分支：`feature/agent-v4-replay-quality-gates`；基线 `main` `1c3e05f`（PR #208 / V3 已合并）。  
状态：Stage 1 需求与可行性草案；未进入 Stage 2 设计，未修改生产代码/测试。

## 1. 背景与目标

V1–V3 已有离线 pytest、九类确定性场景、V2/V3 本机模型验证脚本，但缺少可复用的同一套验收资产：版本化样例、批量回放报告、报告间趋势对比、可追溯到样例/配置/提交记录的字段，以及失败即阻断的 CI/demo 质量门禁。V4 按路线图做**分步、离线、无模型依赖**的建设：

- 用版本化数据集批量回放九类固定流程（含正常与边界样例）；
- 每例记录期望与实际业务事实/引用/提示/状态，报告带样例版本、配置、提交版本与逐例追踪字段；
- 支持与基线报告比较，识别回归/修复/不变；
- 质量门禁在任一失败、缺失完成项或基线回归时非零退出，阻断 CI/demo；
- 模型基准继续在本机单独运行（非 CI、raw 入 `temp/`），不与离线门禁混算。

## 2. 最小范围

| # | 需求 | 验收要点 |
|---|---|---|
| R1 | 版本化数据集 `datasets/v4-replay-v1.json` | 覆盖九类场景正常+边界；含稳定 `dataset_version`、每例 `id/scenario/kind/input/expect`；schema 校验、重复 ID/缺失字段拒绝；文件 SHA-256 记录到报告 |
| R2 | 离线批量回放引擎 `lab/replay.py` | 只调用确定性 `lab/scenarios.execute`（无需 Ollama/Chroma/DB/网络）；按数据集逐例运行并比较期望；非法输入捕获为 `needs_input`；故障/异常不得算通过；支持注入时钟/固定报告时间便于测试 |
| R3 | JSON 报告契约（schema `v4-replay-report-1`） | 报告头含 `commit`、`dataset_version`、`dataset_digest`、`config`（mode=fixed、model_calls=0、Python/平台）、计划/完成/失败数、时间；每例含 `case_id/scenario/kind/input_digest/expected/actual/status/pass/failure_reasons/trace`；不写模型原文/敏感数据 |
| R4 | 趋势对比 | 同一 schema 两份报告比较：总数变化、`fixed`（fail→pass）、`regressed`（pass→fail）、`unchanged`、`new`、`removed`；输出确定排序；不推算生产指标 |
| R5 | 质量门禁 | 全部计划用例完成且通过、无事实/引用/提示/状态不匹配、报告 schema/计数自洽；提供 `--baseline` 时任一回归即失败；失败/缺项/非法报告返回非零退出码；默认 `--gate` 才阻断，单纯回放可生成报告 |
| R6 | CLI 与报告归档 | `scripts/v4_replay.py` 支持 `--dataset`、`--out`（默认 ignored `temp/v4-reports/`）、`--baseline`、`--gate`、`--json`；报告写入明确路径，不触碰本机 `.lab/.chroma`；重复运行结果除时间/commit 外稳定 |
| R7 | CI 接入 | 根 `.github/workflows/ci.yml` 的 `local-rag` job 在既有 pytest/V1 检查后、demo 前执行 `v4_replay --gate`；失败阻断该 job/demo；CI 不调用 Ollama/网络/新依赖 |
| R8 | 本机模型基准独立 | 继续使用现有 `scripts/verify_tool_route.py`、`scripts/verify_v3_quality_review.py`（非 CI），raw 只入 `temp/`；V4 不把模型输出计入离线回放门禁，不新增模型依赖/服务 |

## 3. 非目标

- 不在 CI 调用 Ollama、Embedding、Chroma 或外部 API/远程模型；不引入新依赖、LangGraph、MCP、前端框架或服务拆分。
- 不改 V1/V2/V3 已冻结的输出、步骤、审计、权限、数据库契约与旧测试语义。
- 不做生产指标预测、自动修复样例、自动改写期望事实或模型输出；不采集真实用户数据。
- 不新增工作台页面、不修改 Streamlit 业务行为；不把趋势报告写入可跟踪文档的原始大段数据。
- 不做 V5 身份/权限/审计新模型或跨用户共享数据。

## 4. 硬约束

- 离线回放只读本地文件与纯函数；CI 必须零模型调用、零网络访问。
- 期望事实/引用须来自确定性业务事实（以 `scenarios` 输出为基准）；样例为虚构数据，不含敏感信息。
- 报告 schema 版本化（`report_schema="v4-replay-report-1"`），未知版本/字段类型/计数不一致拒绝。
- 失败样例按失败计，不修成成功；质量门禁失败必须非零退出并阻断。
- 不修改既有 266 项测试；新增测试使用 `tmp_path` 与临时输出；提交只 `git add <明确路径>`。

## 5. 候选设计决策（Stage 2 确认/细化）

| 项 | 候选值 | 说明 |
|---|---|---|
| 数据集位置 | `datasets/v4-replay-v1.json` | tracked、可版本化；后续新增版本另建文件，不改旧版本 |
| 数据集规模 | 九类各至少 1 正常 + 1 边界（约 18 例） | 覆盖 V1 既有九类验收口径；小样本只做回归门禁，不推算生产指标 |
| 比较口径 | 仅结构与业务事实/引用/提示/状态，不做全文草稿模糊相似 | 期望字段以 `facts` 精确、`citations` 来源/文本精确、`warnings` 精确、`status` 精确、可选 `draft_contains` 精确子串；避免脆弱全文 diff |
| 报告归档 | `temp/v4-reports/replay-<timestamp>.json` 为默认 ignored 位置；`--out` 可覆盖 | 可跟踪文档只记录聚合与样例版本，不提交原始大报告 |
| 趋势基线 | 命令行传入 `--baseline <report>`；无基线时只做当前门禁 | CI 默认不依赖历史文件；趋势由离线测试/手动对比验证 |
| 门禁默认 | 显式 `--gate` 时失败非零；CI 固定使用 `--gate` | 不影响本地仅生成报告；`scripts/demo.py` 保持原样，CI 门禁位于 demo 前形成阻断 |
| 本地模型基准 | 复用 V2/V3 验证脚本，报告留 ignored `temp/` | V4 不改模型提示/路由/结果口径；模型基准结果独立于离线 gate |

## 6. 可行性评估

| 项 | 结论 |
|---|---|
| 九类场景确定性入口 | `lab/scenarios.py::execute` 与 `catalog.SAMPLES` 可直接复用，无需新依赖 |
| 现有测试/CI | 266 项离线测试与 CI `local-rag` job 可作为回归基线；新增门禁步骤不改既有测试 |
| 数据与报告 JSON 能力 | 标准库 `json/hashlib/dataclasses` 足够；无新增依赖 |
| 风险 | 样例期望过依赖全文草稿会脆弱 → 采用业务事实/引用/提示/状态为主；边界异常需统一映射 `ValueError→needs_input`；基线报告路径不存在/损坏必须门禁失败 |
| 收缩方案 | 若趋势对比范围膨胀，收缩为先交付数据集+回放+门禁；趋势保留最小 pass/fail 计数与回归列表；不引入数据库/UI |

## 7. 验证计划（Stage 3/4）

- 离线 pytest：数据集 schema/重复 ID/缺失字段/非法期望；九类正常/边界回放；事实/引用/提示/状态不匹配失败；异常计失败；报告字段/计数/确定性；趋势 fixed/regressed/new/removed；门禁 pass/fail/基线回归/损坏报告/非零退出；CLI 输出与临时目录隔离；不调用 Ollama/Chroma/网络。
- 回归：既有 266 项全通过；`check_v1_*.py` 5 OK；`scripts/demo.py` 退出码 0；CI 本地等价命令。
- Stage 4 证据：两次回放报告确定性比对；注入失败样例/基线回归的门禁非零与阻断证据；版本化报告 raw 存 `temp/`、验证记录只聚合；本机模型基准单独记录/未执行项如实列出。
- 成功标准：门禁对正常数据集通过、对任一回放失败或基线回归失败并阻断；报告可追溯到 commit/dataset/config/case；无模型依赖、无新依赖、既有契约不变。

## 8. 待确认

1. 是否接受上述最小范围与“18 例左右九类正常+边界”的版本化数据集口径？
2. 是否同意报告 schema `v4-replay-report-1`、默认归档 `temp/v4-reports/`、趋势通过 `--baseline` 手动传入（CI 不做历史基线）？
3. 是否同意 CI 在 `local-rag` job 中新增 `v4_replay --gate` 步骤（位于既有 demo 前），模型基准继续单独非 CI？
