# 模块地图索引（面向 Agent）

按项目汇总模块地图：每份地图包含入口、核心目录职责、数据流、运行与测试命令与边界。新会话读取本页 + 目标项目的 `CLAUDE.md` 即可定位常见改动的文件，无需全库搜索。

规则真源见 [`AGENTS.md`](../AGENTS.md) 与 [`CLAUDE.md`](../CLAUDE.md)。

| 项目 | 模块地图位置 | 入口 / 边界一句话 |
|------|--------------|------------------|
| adas-log-toolchain-lab | [README.md#module-map](../projects/data/adas-log-toolchain-lab/README.md#module-map)（[中文](../projects/data/adas-log-toolchain-lab/README.zh.md#模块地图)） | `src/cli.ts`；模拟数据实验，不接实车 / 真实存储 |
| android-app | [projects/android/android-app/CLAUDE.md](../projects/android/android-app/CLAUDE.md) | `MainActivity.kt`；单模块时钟 UI 演示 |
| android-testing-demo-compose | [README.md#module-map-for-agents](../projects/android/android-testing-demo-compose/README.md#module-map-for-agents) | `MainActivity.kt`；Compose UI Test 演示 |
| android-testing-demo-view | [README.md#module-map-for-agents](../projects/android/android-testing-demo-view/README.md#module-map-for-agents) | `LoginActivity.kt`；Espresso UI Test 演示 |
| devops-platform-demo | [docs/MODULE-MAP.md](../projects/platform/devops-platform-demo/docs/MODULE-MAP.md) | `.github/workflows/dvp-*.yml`；LocalStack / k3d 模拟环境 |
| dual-agent-dev-review-demo | [README.md#模块地图面向-agent](../projects/engineering/dual-agent-dev-review-demo/README.md#模块地图面向-agent) | `src/server.js`；角色 / 组织为种子模拟，会话内存态 |
| edi-reporting-demo | [CLAUDE.md](../projects/data/edi-reporting-demo/CLAUDE.md) | `edi/cli.py`；标准库实现，样本匿名化 |
| gjb-dev-standards-lab | [CLAUDE.md](../projects/engineering/gjb-dev-standards-lab/CLAUDE.md) | `lessons/` + `scripts/check_docs.py`；学习项目，不构成合规结论 |
| ai-security-evaluation-demo | [README.md](../projects/engineering/ai-security-evaluation-demo/README.md#模块地图) | `src/server.js` 接收固定用例，调用本地 Ollama 并保存复测记录 |
| local-rag-ollama | [CLAUDE.md](../projects/engineering/local-rag-ollama/CLAUDE.md) | `rag/` + `lab/` + `app.py`；九场景工作台、本地三角色权限/审计、Ollama + Chroma、V2 `expense` 工具路由、V3 8D 单角色/记忆、V4 离线回放与 CI 质量门禁、V5 本机安全加固；不接外部 API |

> 根级静态看板 `progress-dashboard/` 不属于上述 10 个子项目：入口、生成与发布步骤见 [progress-dashboard/README.md](../progress-dashboard/README.md)。

## 更新约定

- 项目结构变化时只更新该项目自己的模块地图（上表链接位置），不在本页复制内容
- 新增子项目时同步更新本页、[`AGENTS.md`](../AGENTS.md) 与 [`CLAUDE.md`](../CLAUDE.md) 的 Projects 列表
