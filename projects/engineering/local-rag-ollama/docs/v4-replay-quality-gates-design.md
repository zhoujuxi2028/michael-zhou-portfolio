# V4 批量回放、趋势、追踪与质量门禁 · Stage 2 设计

需求编号：`REQ-LRO-02`；范围依据：[`v4-replay-quality-gates-scope.md`](v4-replay-quality-gates-scope.md)（2026-12-30 已确认三项决策）。  
分支：`feature/agent-v4-replay-quality-gates`；状态：Stage 2 设计稿；未进入 Stage 3，未改生产代码/测试。

## 1. 目标与范围

在 `local-rag-ollama` 中新增**完全离线、零模型调用**的固定流程批量回放资产：版本化数据集、逐例业务事实/引用/提示/状态比较、带 commit/dataset/config/逐例追踪字段的 JSON 报告、报告间趋势、失败阻断质量门禁，并接入现有 CI `local-rag` job 的 demo 前。V1–V3 的运行、权限、审计、数据库、模型路由与提示均不自改；本机模型基准继续单独非 CI。

## 2. 数据集契约

### 2.1 位置与结构

新增 tracked 文件 `datasets/v4-replay-v1.json`：

```json
{
  "dataset_version": "v4-replay-v1",
  "description": "V4 固定流程离线回放样例（虚构）",
  "cases": [
    {
      "id": "knowledge_normal_1",
      "scenario": "knowledge",
      "kind": "normal",
      "input": {"问题": "普通员工在上海出差每晚住宿限额是多少？"},
      "expect": {
        "status": "review",
        "facts": {},
        "citations": [{"source": "差旅报销制度.md", "text": "..."}],
        "warnings": [],
        "draft_contains": ["500"]
      }
    }
  ]
}
```

- `dataset_version` 必须为 `v4-replay-v1`；`cases` 非空列表；至少覆盖 `TITLES` 九类各 1 个 `normal` 与 1 个 `boundary`（约 18 例，实际以 Stage 3 定稿为准）。
- 每例必填：`id`（项目内唯一、`[A-Za-z0-9_-]+`）、`scenario`（`TITLES` 白名单）、`kind`（`normal|boundary`）、`input`（对象）、`expect`（对象）；示例文字只使用虚构数据。
- `expect` 两种形态：
  - `status="review"`：允许 `facts`（精确对象相等）、`citations`（精确列表相等）、`warnings`（精确列表相等）、`draft_contains`（字符串子串列表，全部存在才通过）；至少提供一个比较字段。
  - `status="needs_input"`：`error_contains`（非空字符串列表，错误消息全部包含才通过）；不得带 `facts/citations/warnings/draft_contains`。
- 校验拒绝：未知顶层/用例键、重复 ID、未知 scenario/kind、空输入、expect 字段形态非法、非法 JSON、非对象；错误消息不含敏感数据。
- 数据集摘要：`dataset_digest = SHA-256(canonical_json(dataset))`（UTF-8、键排序、无多余空格）；报告记录 `dataset_version`、`dataset_digest` 与相对路径 `datasets/v4-replay-v1.json`。

### 2.2 九类样例规划（Stage 3 填入精确期望）

| 场景 | normal 样例 | boundary 样例 |
|---|---|---|
| knowledge | 上海普通员工住宿限额 500 元，引用差旅制度 | 未知问题无依据，仍走 `review` 并出现“未找到依据”/无依据提示（按当前知识问答确定性输出断言） |
| qa | JUnit 失败定位与回归步骤 | 非法/空 JUnit XML → `needs_input` |
| sales | XM100 规格匹配（含待确认警告） | 无匹配需求关键词 → 仍 `review`，含“待确认”/警告 |
| support | 设备离线 SOP 回复 | 非离线现象 → 无匹配 SOP 警告（`review`） |
| meeting | 纪要待办解析 | 待办字段过多/空任务 → `needs_input` |
| analytics | B17 离线事件去重计数 | 无该批次离线记录 → `needs_input` |
| expense | 上海普通员工 600,400 → cap/approved/excess | 负数/格式非法 → `needs_input` |
| quality | B17 8D 草稿含计数与日志引用 | 日志批次不一致 → `needs_input` |
| personal | 行动项解析与排序 | 字段数不符/同编号冲突 → `needs_input` |

## 3. 回放引擎与报告契约

### 3.1 模块与接口（`lab/replay.py`，拟新增）

纯函数模块，不导入 Streamlit/SQLite/audit/permissions/router/模型客户端，不访问网络/Chroma/文件系统（除调用方提供数据集 dict/路径读取）；不接收 Actor/DB。

```python
REPORT_SCHEMA = "v4-replay-report-1"
DATASET_VERSION = "v4-replay-v1"

load_dataset(path_or_dict) -> dict        # 校验并返回规范化 dataset（失败抛 ValueError）
dataset_digest(dataset) -> str
run_replay(dataset, *, commit=None, now=None, platform_info=None) -> dict
compare_reports(baseline, current) -> dict
evaluate_gate(report, baseline_report=None) -> dict
write_report(path, report) -> Path
```

- `run_replay` 逐例调用 `lab.scenarios.execute(scenario, input)`；成功视为 `review`，捕获 `ValueError` 视为 `needs_input` 且 `error=str(exc)`；其他异常记录 `status="error"` 并计失败，不冒充通过。
- 期望比较只在 `run_replay` 内进行：`facts`/`citations`/`warnings` 精确相等；`draft_contains` 逐项子串；`needs_input` 的 `error_contains` 全部包含；缺字段或类型不符即失败。失败记录 `failure_reasons`（确定排序、无完整原文），不修改期望。
- `now` 可注入（UTC 字符串/clock）便于确定性测试；默认 `audit.utc_now` 不可用（纯模块自实现格式）→ 使用标准库 UTC Z 格式。
- 每例结果不保留完整模型内容（本流程无模型）；实际仅保留与追踪/诊断相关的有界字段：`actual_status`、`actual_facts`、`citations_sources`（或 citations 摘要）、`warnings`、`error`（≤300 字符）、`draft_sha256`、`draft_excerpt`（≤200 字符）。

### 3.2 报告 JSON（schema `v4-replay-report-1`）

```json
{
  "report_schema": "v4-replay-report-1",
  "header": {
    "commit": "git sha 或 null",
    "dataset_version": "v4-replay-v1",
    "dataset_digest": "64 hex",
    "config": {
      "mode": "fixed",
      "model_calls": 0,
      "python": "3.13.12",
      "platform": "macOS-..."
    },
    "started_at": "2026-12-30T00:00:00Z",
    "finished_at": "2026-12-30T00:00:01Z",
    "planned_cases": 18,
    "completed_cases": 18,
    "passed_cases": 17,
    "failed_cases": 1
  },
  "cases": [
    {
      "case_id": "expense_normal_1",
      "scenario": "expense",
      "kind": "normal",
      "pass": false,
      "failures": ["facts:approved"],
      "trace": {
        "dataset_version": "v4-replay-v1",
        "dataset_digest": "64 hex",
        "input_digest": "64 hex",
        "expected_digest": "64 hex",
        "actual_digest": "64 hex"
      },
      "actual": {"status": "review", "facts": {}, "citation_sources": [], "warnings": []}
    }
  ],
  "trend": null,
  "gate": {"evaluated": true, "passed": false, "reasons": ["1 failed case"]}
}
```

- 顶层恰好 `report_schema/header/cases/trend/gate`；`header`/每例字段固定；`cases` 按 dataset 顺序排序（稳定）。
- `trace` 使任意失败可追到数据集版本/摘要、输入摘要、期望摘要、实际摘要；`header.config.mode` 固定 `fixed`、`model_calls` 固定 `0`，禁止模型/网络字段。
- `header` 计数与 `cases` 算术一致；报告校验函数拒绝 schema/计数不一致。
- 报告可含 `trend`（未传 baseline 为 `null`）。`gate` 始终计算当前报告与该报告基线趋势的通过状态（CLI 决定是否用退出码阻断）。

### 3.3 趋势对比

`compare_reports(baseline, current) -> dict`：

- 先校验两份 report schema 与内部计数；基线非法抛 `ValueError`。
- 以 `case_id` 对齐，输出确定排序：
  - `fixed`：baseline pass=false → current pass=true；
  - `regressed`：baseline pass=true → current pass=false；
  - `unchanged_pass` / `unchanged_fail`；
  - `new`：仅 current 有；
  - `removed`：仅 baseline 有；
  - 另含 `baseline_dataset_version`、`current_dataset_version`、`baseline_commit`、`current_commit`。
- 不同 dataset_version 允许比较，新增/删除照常列出；不对生产指标做外推。

### 3.4 质量门禁

`evaluate_gate(report, baseline_report=None) -> {"evaluated": true, "passed": bool, "reasons": [...]}`：

1. 报告 schema/计数自洽；
2. `planned_cases == completed_cases` 且 `failed_cases == 0` 且所有 case `pass=true`；
3. `actual.status` 与期望一致、无 `error` 异常（正常回放中非 `needs_input` 的异常计失败）；
4. 若提供 baseline：`regressed` 必须为空；`baseline` 非法/损坏即失败；
5. 任一 `failure_reasons` 非空即失败。
- 失败时 `reasons` 为确定顺序的短字符串，不贴长原文；门禁只在 `--gate` 时返回非零退出码。
- 默认 `--gate` 的退出码：0 = 门禁通过；1 = 门禁失败（报告仍写出）；2 = CLI/参数/数据集/报告加载错误（argparse 约定）。

## 4. CLI 与 CI

### 4.1 `scripts/v4_replay.py`（拟新增）

```bash
python scripts/v4_replay.py \
  --dataset datasets/v4-replay-v1.json \
  --out temp/v4-reports/replay-2026-12-30.json \
  [--baseline temp/v4-reports/replay-prev.json] \
  [--gate] [--json]
```

| 参数 | 行为 |
|---|---|
| `--dataset` | 必填；默认 `datasets/v4-replay-v1.json`；读取并校验 |
| `--out` | 可选；缺省为 `temp/v4-reports/replay-<UTC时间戳>.json`；父目录自动创建 |
| `--baseline` | 可选；读取旧报告做 trend 并参与门禁 |
| `--gate` | 可选；门禁失败退出码 1（报告仍写出）；不指定则仅回放/生成报告，返回 0 |
| `--json` | stdout 输出简短机器可读摘要（不含完整 cases/原文）；否则输出人类摘要 |

- CLI 仅读写本地 JSON 文件；不访问网络、Ollama、Chroma、SQLite、Streamlit；不启动服务。
- 报告默认 ignored `temp/v4-reports/`；验证文档只记录聚合与路径，不提交原始报告。

### 4.2 CI 接入（根 `.github/workflows/ci.yml`）

在 `local-rag` job 既有 `check_v1_*.py` 之后、`python scripts/demo.py` 之前新增：

```yaml
- run: python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json --gate
```

- CI 只用 Python 标准库（requirements 已有 pytest/requests 等，无新增依赖）；不调用 Ollama/网络/浏览器；输出报告写 runner 的临时 ignored 目录。
- 回放门禁失败 → 该 step 失败 → 后续 `demo.py` 不执行，job 阻断。
- 本机模型基准继续由 `scripts/verify_tool_route.py`、`scripts/verify_v3_quality_review.py` 单独非 CI 运行，不进入 V4 离线门禁。

## 5. 文件改动清单与边界

| 文件 | 状态 | 说明 |
|---|---|---|
| `docs/v4-replay-quality-gates-scope.md` | 已完成 Stage 1 | 范围/已确认决策 |
| `docs/v4-replay-quality-gates-design.md` | 本文 Stage 2 | 设计 |
| `lab/replay.py` | 拟新增 Stage 3 | 数据集校验/回放/报告/趋势/门禁纯模块 |
| `datasets/v4-replay-v1.json` | 拟新增 Stage 3 | 九类正常+边界约 18 例虚构样例 |
| `scripts/v4_replay.py` | 拟新增 Stage 3 | CLI |
| `.github/workflows/ci.yml` | 拟修改 Stage 3 | local-rag job demo 前加 `v4_replay --gate` |
| `tests/test_replay.py` | 拟新增 Stage 3 | 离线单测/CLI/门禁/趋势/CI 约定测试 |
| `docs/v4-replay-verification.md` | 拟新增 Stage 4 | 验证记录（仅聚合） |

不改：`app.py`、`lab/store.py`、`lab/audit.py`、`lab/quality_review.py`、`rag/*`、V1/V2/V3 冻结文档/契约、既有 266 项测试语义、依赖。

## 6. Harness 设计（离线 pytest）

| 测试文件 | 覆盖点 |
|---|---|
| `tests/test_replay.py` | 数据集加载/摘要确定/重复 ID/未知 scenario/未知键/非法 expect/缺失字段/非法 JSON；九类正常+边界回放全部符合期望；每类业务事实/引用/提示/状态/`draft_contains`/`error_contains` 任一不匹配 → 失败；异常与 `ValueError` 区分；`needs_input` 不编造；报告 schema/计数自洽/字段/稳定排序/确定性（注入固定 clock/commit/platform）；无模型字段且不调用网络/Ollama/Chroma（monkeypatch 断言）；趋势 fixed/regressed/unchanged/new/removed/不同版本/非法基线；门禁通过/失败/基线回归/损坏报告/缺项；`write_report` 临时路径；CLI `--out` 默认与显式路径、`--gate` 退出码 0/1、参数错误 2、`--json` 不泄露完整原文；CI 配置文件包含 demo 前 v4_replay --gate 约定（纯文本读取，不执行 workflow） |
| 既有回归 | 全部现有 266 项测试不改且通过；`check_v1_*.py` 5 OK；`scripts/demo.py` 退出码 0 |

## 7. Stage 3 实施批次与命令

| 批次 | 文件 | 命令 |
|---|---|---|
| B1 核心 | `lab/replay.py`、`tests/test_replay.py` | 先失败测试 → `.venv/bin/python -m pytest tests/test_replay.py -q` |
| B2 数据集/CLI | `datasets/v4-replay-v1.json`、`scripts/v4_replay.py`、补测试 | `.venv/bin/python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json --gate --json`；定向 pytest |
| B3 CI | `.github/workflows/ci.yml` | 本地等价命令 + 文本校验；不改其他 workflow |

每批先提交失败测试再实现；只 `git add <明确路径>`；不新增依赖；不启动服务。

## 8. Stage 4 验证计划

- 离线全量：`pytest tests -q`（既有 266 + 新增）、`check_v1_*.py`、`scripts/demo.py`、`scripts/check_sensitive.py`。
- V4 回放：两次运行（固定 commit/clock 或归一化时间）比较除时间外完全一致；正常数据集门禁退出 0；临时注入失败样例/错误期望 → 门禁退出 1 且不阻断本机状态；临时基线与当前报告趋势显示 regressed/fixed；所有 raw 报告只写 ignored `temp/v4-reports/`。
- CI 等价命令：模拟 local-rag job 的 pytest/V1/回放门禁/demo 顺序，确认门禁失败时 demo 不执行（本地临时脚本/退出码验证）。
- 模型基准：本机独立脚本不纳入 CI；V4 不将模型输出混入离线回放；真实验证记录如需可复用 V2/V3 已有结果或明确未执行。
- 验证文档 `docs/v4-replay-verification.md` 仅写聚合统计、失败/未执行项与原值报告路径。

## 9. 风险、收缩与验收

| 风险 | 缓解/收缩 |
|---|---|
| 样例期望过度绑定草稿全文 | 只断言业务事实/引用/提示/状态 + 少量 `draft_contains`；不做全文相等 |
| 数据集边界行为与预期不一致 | Stage 3 先用固定流程实际输出核对，再写期望；边界以明确 `needs_input`/警告为准 |
| CI 环境路径/时间差异 | report 时间/commit 由 CLI 注入；CI 只断言门禁；测试用固定 now/commit |
| 报告膨胀/敏感内容 | 报告只保留有界摘要与 digest，不存模型原文；raw 报告 ignored temp |
| 趋势不同数据集误比较 | 报告记录 dataset_version；trend 标明版本并列出 new/removed，不将不同版本缺失当回归 |
| 门禁范围膨胀 | 收缩为先交付数据集+回放+门禁；趋势保留最小 fixed/regressed/new/removed 列表 |

验收 checklist：

- [x] 已确认的三项决策（18 例口径/schema+temp+baseline/CI 门禁位置）落入设计。
- [x] 数据集/报告/趋势/门禁/CLI/CI 接口与错误语义明确。
- [x] 文件边界清晰，不改 V1–V3 冻结语义与既有 266 测试。
- [x] Harness、批次、验证计划、风险收缩、未执行项明确。
- [ ] 人工确认后进入 Stage 3。
