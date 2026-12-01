# Michael Zhou | Developer Portfolio

**面向数据工具链、DevOps / SRE 的工程演示：把问题拆成可运行、可测试、可复现的交付链路。**

本仓库是学习与工程能力展示，不代表生产环境服务、真实客户交付或量产项目经验。优先从下面 3 个旗舰项目开始。

## 旗舰项目

### 1. ADAS Log Toolchain Lab — 从日志到可回放测试

- **问题**：面对持续产生的 ADAS 风格日志，如何定位异常、保留上下文，并把发现的问题变成可重复验证的测试？
- **关键实现**：TypeScript CLI 串联合成日志、流式规则检测、环形缓冲片段、边界/回归用例生成、回放和 Pandas/ECharts 分析。
- **可验证成果**：8 条 ACC / APA / HMI / LKA 规则；合成真值数据 precision / recall 100%；demo 回放通过率 100%；CI 覆盖 lint、typecheck、coverage、回归测试和 dashboard build。
- **入口**：[项目说明与运行命令](./adas-log-toolchain-lab/README.zh.md) · [在线看板](https://zhoujuxi2028.github.io/michael-zhou-portfolio/)
- **边界**：全部数据为合成 simulation；阈值仅用于演示，不代表实车、测试车或量产项目经验。

### 2. DevOps Platform Demo — 本地可复现的交付与安全门禁

- **问题**：如何把代码质量、测试、制品、安全扫描和部署前检查串成一条可审计的交付链路？
- **关键实现**：GitHub Actions PR gate、Helm / SBOM、Docker、Kubernetes、Terraform / LocalStack、ArgoCD、Trivy、Kyverno、External Secrets / RBAC、Prometheus / Grafana。
- **可验证成果**：Cypress E2E、Newman API contract、Terraform / manifest / chart 校验，以及备份恢复、RCA 和能力矩阵等可追溯证据。
- **入口**：[项目说明](./devops-platform-demo/README.md) · [能力矩阵](./devops-platform-demo/docs/CAPABILITY-MATRIX.md) · [快速开始](./devops-platform-demo/docs/guides/QUICKSTART.md)
- **边界**：使用外部示例 API 和 LocalStack；工作流执行 Helm render 与 `kubectl --dry-run`，不连接真实云端生产集群。

### 3. EDI & Reporting Demo — 配置驱动的数据校验与报表

- **问题**：如何在不重复编写解析逻辑的前提下支持多种 EDI 报文，并把坏数据以清晰等级反馈？
- **关键实现**：Python 标准库分层解析器、schema 驱动的 ORDERS / DESADV / INVOIC 校验、错误分级、黄金/坏数据样本，以及 SQLite + Jasper Reports 聚合报表。
- **可验证成果**：pytest 单元与 contract tests 覆盖 parser、validator 和报文类型；新增报文类型通过配置与测试扩展。
- **入口**：[中文项目说明](./edi-reporting-demo/README.zh.md) · [English README](./edi-reporting-demo/README.en.md)
- **边界**：这是可运行的技能演示与样例数据，不声称生产 EDI 平台或真实业务规模。

## 次级入口

| 方向 | 项目 | 入口与证据 |
|---|---|---|
| 全栈 / Web | [Cloud Monitoring Platform](./cloud-monitoring-platform/) | Spring Boot、MyBatis、Vue、ECharts、uni-app；IoT 监控平台原型 |
| Android | [Compose Demo](./android-testing-demo-compose/) · [View Demo](./android-testing-demo-view/) | Kotlin、MVVM、Room、Compose UI / Espresso 测试 |
| Copilot 学习 | [Copilot CLI 学习中心](./docs/copilot-cli-journey/) | 学习笔记、需求记录与实践示例 |
| Claude 学习 | [Claude API 学习](./docs/claude-api-journey/) | 学习计划与示例代码 |

更多需求索引、最佳实践和文档见 [`docs/`](./docs/)。QA / 测试类项目见 [michael-zhou-qa-portfolio](https://github.com/zhoujuxi2028/michael-zhou-qa-portfolio)。
