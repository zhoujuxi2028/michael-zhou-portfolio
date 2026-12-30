# V4 批量回放、趋势、追踪与质量门禁 · Stage 4 验证记录 · 2026-12-30

需求：`REQ-LRO-02`；范围：[`v4-replay-quality-gates-scope.md`](v4-replay-quality-gates-scope.md)；设计：[`v4-replay-quality-gates-design.md`](v4-replay-quality-gates-design.md)。  
分支：`feature/agent-v4-replay-impl`；被验证代码 commit：`c12c8903ea5497a36197724afc3729d3e7a47c3d`；基线 `main` `7bc96df`；未合并、未进入 Stage 5。

## 1. 环境与隔离

| 项 | 值 |
|---|---|
| 环境 | macOS-26.7.3-x86_64，Python 3.13.12 |
| 回放模式 | `fixed`，`model_calls=0`；不调用 Ollama/Chroma/网络/SQLite |
| 数据集 | `datasets/v4-replay-v1.json`，版本 `v4-replay-v1`，18 例，digest `cd2e9ea7e6cdef023cfa570abef4b587d8f731a600916b1e0552f1be68701f9a` |
| 报告归档 | ignored `temp/v4-reports/`；本记录仅写聚合与失败分类，不贴原始大报告 |
| 临时负向样例 | ignored `temp/v4-reports/bad-dataset.json`（仅复制数据集并改错 1 个期望，用于门禁/趋势失败验证） |

## 2. 离线全量回归

| 命令（项目目录） | 实际结果 |
|---|---|
| `.venv/bin/python -m pytest tests -q` | **274 passed in 57.89s**（既有 266 + V4 8） |
| `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` | **Ran 5 tests in 0.240s — OK** |
| `.venv/bin/python scripts/demo.py` | 退出码 **0** |
| `python3 scripts/check_sensitive.py` | 退出码 0；未配置词表，提示跳过扫描 |

## 3. V4 批量回放、确定性与追踪

正常数据集两次 CLI 运行（均显式 `--out --gate --json`）：

```bash
.venv/bin/python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json \
  --out temp/v4-reports/stage4-a.json --gate --json
.venv/bin/python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json \
  --out temp/v4-reports/stage4-b.json --gate --json
```

| 检查项 | 实际结果 |
|---|---|
| 报告 schema | `v4-replay-report-1` |
| planned / completed / passed / failed | **18 / 18 / 18 / 0** |
| gate | `{"evaluated": true, "passed": true, "reasons": []}` |
| 两次报告（归一化 started_at/finished_at 后） | **完全相等** `deterministic_equal=true` |
| 配置 | `mode=fixed`、`model_calls=0`、python 3.13.12、platform macOS |
| 逐例追踪 | 每例含 dataset_version/dataset_digest/input_digest/expected_digest/actual_digest；18 例覆盖九类 normal+boundary |

原始报告：ignored `temp/v4-reports/stage4-a.json`、`stage4-b.json`；摘要日志 `stage4-a.stdout`、`stage4-b.stdout`。

## 4. 失败样例、趋势回归与 demo 阻断

临时把 `expense_normal_1` 的期望 facts 改错（其余 17 例不变），运行：

```bash
.venv/bin/python scripts/v4_replay.py --dataset temp/v4-reports/bad-dataset.json \
  --out temp/v4-reports/stage4-bad-gate.json --gate --json
.venv/bin/python scripts/v4_replay.py --dataset temp/v4-reports/bad-dataset.json \
  --out temp/v4-reports/stage4-regression.json \
  --baseline temp/v4-reports/stage4-a.json --gate --json
```

| 检查项 | 实际结果 |
|---|---|
| 失败回放 | planned 18 / passed 17 / failed 1；gate `passed=false`，reasons `["failed_cases"]`；退出码 **1**（报告仍写出） |
| 基线趋势 | `counts={"fixed":0,"regressed":1,"unchanged_pass":17,"unchanged_fail":0,"new":0,"removed":0}`；`regressed=["expense_normal_1"]` |
| 回归门禁 | gate `passed=false`，reasons `["failed_cases","regressed:expense_normal_1"]`；退出码 **1** |
| demo 阻断模拟 | `v4_replay --gate && python scripts/demo.py` 链式执行；退出码 **1**，`DEMO_OUTPUT_PRESENT=no`（demo 未执行） |

原始报告/日志：ignored `temp/v4-reports/stage4-bad-gate.json`、`stage4-regression.json` 及对应 `.stdout`；阻断模拟输出 `stage4-block.stdout`。

## 5. CI 等价命令

本地按 CI `local-rag` job 顺序执行：

```bash
.venv/bin/python -m pytest tests -q \
&& .venv/bin/python -m unittest discover -s docs -p 'check_v1_*.py' \
&& .venv/bin/python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json \
     --out temp/v4-reports/stage4-ci.json --gate \
&& .venv/bin/python scripts/demo.py
```

结果：**退出码 0**；门禁输出 `V4 replay: 18/18 passed · gate=PASS · out=temp/v4-reports/stage4-ci.json`；全量 pytest 274 passed。  
CI 文件已在 `local-rag` job 的 demo 前加入 `python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json --gate`；失败时非零退出阻断 demo。未在 GitHub Actions 重复触发（本地等价命令已执行；PR/远端 CI 留待 Stage 5）。

## 6. 本机模型基准与未执行项

| 项 | 状态 / 说明 |
|---|---|
| 本机模型基准 | V4 未新增/重跑模型基准；继续由既有 `scripts/verify_tool_route.py`（V2）与 `scripts/verify_v3_quality_review.py`（V3）单独非 CI 运行，raw 只入 `temp/`；V4 离线回放门禁不调用模型/不混算模型输出 |
| 历史生产报告趋势 | 未执行；趋势以本次同数据集报告与临时负向基线验证 |
| 真实浏览器/UI 验证 | 未执行；V4 无 UI 变更 |
| GitHub Actions 实际运行结果 | 未触发；仅本地 CI 等价命令验证 |
| Stage 5 文档同步/PR/合并 | 未执行 |

## 7. 结论

- V4 离线数据集、回放报告、确定性追踪、趋势对比、质量门禁与 CI 阻断均按设计验证通过。
- 正常数据集 **18/18** 通过，两次回放报告归一化后完全一致；故障样例返回非零并阻断后续 demo；基线回归被准确识别且门禁拒绝。
- 既有 266 项回归 + V4 8 项共 **274 passed**；V1 契约 5 OK；demo 退出码 0；无模型/网络依赖，未改 V1–V3 冻结契约。
- Stage 4 完成，等待确认后进入 Stage 5 文档同步与 PR。
