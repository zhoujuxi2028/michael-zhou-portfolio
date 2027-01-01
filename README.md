# Michael Zhou | Developer Portfolio

**面向 DevOps / SRE、全栈与 Android 的工程实践：关注交付、监控和质量。**

本仓库是学习与工程能力展示，不代表生产环境服务、真实客户交付或量产项目经验。优先从下面 3 个旗舰项目开始。

## 旗舰项目

### 1. DevOps Platform Demo — 本地可复现的交付与安全门禁

- **问题**：如何把代码质量、测试、制品、安全扫描和部署前检查串成一条可审计的交付链路？
- **关键实现**：GitHub Actions PR gate、Helm / SBOM、Docker、Kubernetes、Terraform / LocalStack、ArgoCD、Trivy、Kyverno、External Secrets / RBAC、Prometheus / Grafana。
- **可验证成果**：Cypress E2E、Newman API contract、Terraform / manifest / chart 校验，以及备份恢复、RCA 和能力矩阵等可追溯证据。
- **入口**：[项目说明](./projects/platform/devops-platform-demo/README.md) · [能力矩阵](./projects/platform/devops-platform-demo/docs/CAPABILITY-MATRIX.md) · [快速开始](./projects/platform/devops-platform-demo/docs/guides/QUICKSTART.md)
- **边界**：使用外部示例 API 和 LocalStack；工作流执行 Helm render 与 `kubectl --dry-run`，不连接真实云端生产集群。

### 2. Android — 应用与 UI 自动化实践

- **问题**：如何实现可维护的 Android 界面，并验证登录与待办操作？
- **关键实现**：Kotlin、MVVM 和 Room；分别使用 Jetpack Compose / StateFlow 与 XML View / LiveData 实现 Login + Todo，并配合 Compose UI Test / Espresso。
- **可验证成果**：两个演示均提供登录、添加、完成和删除待办的 UI 测试场景及运行命令，也包含 ViewModel 单元测试。
- **入口**：[Compose Demo](./projects/android/android-testing-demo-compose/) · [View Demo](./projects/android/android-testing-demo-view/) · [时钟应用](./projects/android/android-app/CLAUDE.md)
- **边界**：均为示例应用；UI 测试需要 Android 设备或模拟器，不代表线上应用或真实用户规模。

## 次级入口

| 方向 | 项目 | 入口与证据 |
|---|---|---|
| 数据 / 工具链 | [ADAS Log Toolchain Lab](./projects/data/adas-log-toolchain-lab/README.zh.md) · [在线看板](https://zhoujuxi2028.github.io/michael-zhou-portfolio/) | 合成数据驱动的异常检测与回放；不代表实车或量产经验 |
| 数据集成 / 报表 | [EDI & Reporting Demo](./projects/data/edi-reporting-demo/README.zh.md) | EDI 解析、schema 校验及 SQLite / Jasper 报表演示 |
| Copilot 学习 | [Copilot CLI 学习中心](./docs/copilot-cli-journey/) | 学习笔记、需求记录与实践示例 |
| Claude 学习 | [Claude API 学习](./docs/claude-api-journey/) | 学习计划与示例代码 |
| 软件工程标准 | [GJB Dev Standards Lab](./projects/engineering/gjb-dev-standards-lab/) | GJB 软件开发标准学习笔记与文档剪裁示例；个人学习，不转载标准原文 |
| AI 安全测试 | [知识库助手安全评估](./projects/engineering/ai-security-evaluation-demo/) | 对比文档隔离前后的模型回答，覆盖越权访问、提示注入与模拟令牌泄露 · [实测记录](./projects/engineering/ai-security-evaluation-demo/comparison.md) |
| 本地 AI / RAG | [Local RAG with Ollama](./projects/engineering/local-rag-ollama/) | Enterprise AI Agent Lab 九场景工作台 + 本地三角色权限/审计 + 离线知识库问答；示例文档为虚构数据 |
| 项目进展 | [项目进展看板](./progress-dashboard/) | 从需求台账 / 全局索引 / 模块地图生成的静态快照，可筛选需求明细、子项目边界、版本路线与学习进度；`python3 progress-dashboard/scripts/generate_data.py` 重新生成 |

更多需求索引、最佳实践和文档见 [`docs/`](./docs/)。QA / 测试类项目见 [michael-zhou-qa-portfolio](https://github.com/zhoujuxi2028/michael-zhou-qa-portfolio)。
