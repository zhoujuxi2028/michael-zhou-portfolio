---
name: adas-demo-run
description: adas-log-toolchain-lab 本地演示与流水线启动技能。生成合成日志并依次运行 gen、record、parse、cases、replay，按需生成 Python 统计与 dashboard 数据。当用户要求运行本地 demo、生成演示产物或刷新 dashboard 数据时使用。
---

# adas-log-toolchain-lab — 本地演示启动

## 触发场景

- 用户要求运行 adas 的本地 demo 或完整流水线
- 需要重新生成 `out/events.jsonl`、`out/clips/`、`out/anomalies.json`、`out/cases/`、`out/replay-report.json`
- 需要刷新 dashboard 的 `summary.json`

## 执行命令（进入 `projects/data/adas-log-toolchain-lab/` 后再执行）

| 目的 | 命令 |
|------|------|
| 一键 demo | `npm run demo` |
| 指定种子 / 场景数 | `node src/cli.ts gen --seed 42 --scenarios 20 --out out` |
| 分步 gen | `node src/cli.ts gen --out out` |
| 分步 record | `node src/cli.ts record --source file --input out/events.jsonl --out out/clips` |
| 分步 parse | `node src/cli.ts parse out/events.jsonl --out out/anomalies.json` |
| 分步 cases | `node src/cli.ts cases boundary --out out/cases` 与 `node src/cli.ts cases regression --anomalies out/anomalies.json --log out/events.jsonl --out out/cases` |
| 分步 replay | `node src/cli.ts replay --manifest out/cases/manifest.json --out out/replay-report.json` |
| Python 统计 | `cd analysis && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python -m adas_analysis --anomalies ../out/anomalies.json --replay ../out/replay-report.json --out ../dashboard/public/summary.json` |
| Dashboard 预览 | `cd dashboard && npm ci && npm run dev`（仅在用户明确要求时） |

## 预期产物

- `out/events.jsonl`、`out/labels.json`（合成事件与真值标签）
- `out/clips/`、`out/clips/index.json`、`out/clips/quality.json`
- `out/anomalies.json`、`out/cases/`（含 `manifest.json` 与生成的回归测试）、`out/replay-report.json`
- `dashboard/public/summary.json`（Python 分析输出）

## 边界

- 仅合成数据；输出写 `out/`（不入库，已在 `.qoderignore` 排除）
- 退出码：`0` 正常、`1` 门禁触发（如 `--fail-on`）、`2` 用法错误

## 禁止项

- 不提交 `out/`、`dashboard/public/summary.json` 等生成物，除非流程明确要求
- 不修改 `fixtures/golden/`、`src/rules/` 阈值来让 demo 通过
- 不主动启动 dashboard dev server 或后台进程，除非用户明确要求
- 不在 `main` 分支执行开发 / 验证类改动（根 `CLAUDE.md` Branch Discipline）
- 不把 CLI 长输出整段贴进对话；结论用表格 + 产物路径

## 参考

- `README.md`（Commands / Quick start）、`docs/user-guide.md`
