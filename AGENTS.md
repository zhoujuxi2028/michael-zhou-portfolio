# AGENTS.md

多 Agent 工具（Claude Code / GitHub Copilot / Qoder 等）的统一入口索引。**本文件只做索引，不维护规则正文**；规则真源在 `CLAUDE.md`。

## 规则真源

| 范围 | 文件 | 内容 |
|------|------|------|
| 全局 | [`CLAUDE.md`](./CLAUDE.md) | 5 阶段开发流程、分支纪律、上下文与成本纪律、敏感标识检查、项目列表 |
| 全局（Copilot 语言偏好） | [`.github/copilot-instructions.md`](./.github/copilot-instructions.md) | 中文回复与注释规范，其余规则引用本表 |
| 模块地图索引 | [`docs/MODULE-MAPS.md`](./docs/MODULE-MAPS.md) | 9 个子项目的入口 / 目录职责 / 数据流 / 运行与测试命令 |
| 需求编号 | [`docs/REQUIREMENTS-NUMBERING.md`](./docs/REQUIREMENTS-NUMBERING.md) | `REQ-{PROJECT}-{SEQ}` 约定与登记册 |

## 项目级规则（进入子项目前阅读）

| 项目 | 项目级规则 | 备注 |
|------|-----------|------|
| `adas-log-toolchain-lab` | [`adas-log-toolchain-lab/README.md`](./adas-log-toolchain-lab/README.md) + [`docs/dev-guide.md`](./adas-log-toolchain-lab/docs/dev-guide.md) | 暂无独立 CLAUDE.md |
| `android-app` | [`android-app/CLAUDE.md`](./android-app/CLAUDE.md) | |
| `android-testing-demo-compose` | [`android-testing-demo-compose/README.md`](./android-testing-demo-compose/README.md) | 暂无独立 CLAUDE.md |
| `android-testing-demo-view` | [`android-testing-demo-view/README.md`](./android-testing-demo-view/README.md) | 暂无独立 CLAUDE.md |
| `cloud-monitoring-platform` | [`cloud-monitoring-platform/CLAUDE.md`](./cloud-monitoring-platform/CLAUDE.md) | 历史原型边界见 README |
| `devops-platform-demo` | [`devops-platform-demo/CLAUDE.md`](./devops-platform-demo/CLAUDE.md) | |
| `dual-agent-dev-review-demo` | [`dual-agent-dev-review-demo/CLAUDE.md`](./dual-agent-dev-review-demo/CLAUDE.md) | 含 `.qoder/skills/` |
| `edi-reporting-demo` | [`edi-reporting-demo/CLAUDE.md`](./edi-reporting-demo/CLAUDE.md) | |
| `gjb-dev-standards-lab` | [`gjb-dev-standards-lab/CLAUDE.md`](./gjb-dev-standards-lab/CLAUDE.md) | |

## 维护规则

- 新增或修改规则只改真源（根 `CLAUDE.md` / 项目级 `CLAUDE.md`），其他入口只引用不复制
- 新增子项目时同步更新本索引、根 `CLAUDE.md` 的 Projects 列表与 [`docs/MODULE-MAPS.md`](./docs/MODULE-MAPS.md)
