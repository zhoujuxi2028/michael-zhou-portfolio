---
name: adas-verify
description: adas-log-toolchain-lab 本地验证技能。修改 adas 源码、测试、分析或前端后运行 lint、typecheck、单测、demo 与生成回归，并按 GitHub Actions job 映射排查 CI 失败。当需要验证 adas 改动、运行单测/类型检查或复现 adas CI 红灯时使用。
---

# adas-log-toolchain-lab — 本地验证与 CI 排障

## 触发场景

- 修改 `projects/data/adas-log-toolchain-lab/` 下 `src/`、`tests/`、`analysis/`、`dashboard/` 后需要验证
- 复现或排查 GitHub Actions `adas` / `adas-analysis` / `adas-analysis-spark` / `adas-dashboard` 失败
- 用户询问 adas 的测试 / 类型检查 / 覆盖率怎么跑

## 执行命令（进入 `projects/data/adas-log-toolchain-lab/` 后再执行）

| 目的 | 命令 | 说明 |
|------|------|------|
| 依赖安装 | `npm ci` | `node_modules` 缺失时 |
| Lint | `npm run lint` | ESLint（typescript-eslint recommended） |
| 类型检查 | `npm run typecheck` | `tsc --noEmit` |
| 全部单测 | `npm test` | vitest，约 40s |
| 单文件测试 | `npx vitest run tests/<path>.test.ts` | 精确定位失败 |
| 覆盖率 | `npm run test:coverage` | 行 >= 90%，`src/rules/` 100% |
| 端到端演示 | `npm run demo` | gen -> record -> parse -> cases -> replay，写 `out/` |
| 生成回归测试 | `npm run test:generated` | 需先生成 `out/cases` |
| 性能冒烟 | `npm run test:perf` | 100k 事件 < 5s（可选） |
| Python 分析 | `cd analysis && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python -m pytest -q` | macOS 禁止直接 `pip install`（PEP 668） |
| Dashboard | `cd dashboard && npm ci && npm test && npm run build` | 独立 `package.json` |

环境基线：Node >= 22.18（本机基线 Node 26，直接运行 `.ts`，无构建步骤）。

## CI 排障映射（`.github/workflows/ci.yml`）

| Job | 本地复现 | 常见根因 |
|-----|----------|----------|
| `adas` | `npm run lint && npm run typecheck && npm run test:coverage && npm run demo` | Node 版本过低导致直接运行 `.ts` 失败；lint / 类型错误 |
| `adas-analysis` | `cd analysis && python3 -m flake8 --max-line-length 100 . && python -m pytest` | flake8 行长 / 导入问题；依赖缺失（需在 venv 内） |
| `adas-analysis-spark` | 需 Java 17 + `requirements-spark.txt` | 本机无 Java 17 / PySpark 依赖 |
| `adas-dashboard` | `cd dashboard && npm ci && npm run lint && npm run typecheck && npm test && npm run build` | 前端类型或构建错误 |

- 只读取失败 job 的关键报错段，不把长日志整段贴进对话（遵循根 `CLAUDE.md` 上下文与成本纪律）。

## 边界

- 仅模拟数据实验项目，不引入真实车辆数据或外部服务依赖
- 活跃源码单文件 <= 200 行；测试目录豁免（见 `docs/dev-guide.md`「约定」）
- `out/`、`coverage/`、`analysis/.venv/` 等生成物不入库

## 禁止项

- 不得删除或弱化断言、修改 vitest/eslint/tsconfig 配置、加 `|| true` 让失败变绿
- 不得在 `main` 分支开发或验证（根 `CLAUDE.md` Branch Discipline）
- 不主动启动 dev server / dashboard preview，除非用户明确要求
- 非必要不新增第三方依赖；不改 `fixtures/golden/` 与规则阈值来迁就实现

## 参考

- `README.md` / `README.zh.md`（含「模块地图」）、`docs/dev-guide.md`（目录结构、约定、CI、评审清单）
