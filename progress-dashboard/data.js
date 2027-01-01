// 由 progress-dashboard/scripts/generate_data.py 从仓库文档生成；请勿手工编辑。
window.__PROGRESS_DATA__ = {
  "generatedAt": "2027-01-01",
  "sources": [
    {
      "id": "register",
      "name": "需求台账",
      "path": "docs/requirements/req-register.md",
      "asOf": "源文档未标注更新日期",
      "note": "已关闭需求 50 条；活跃 0、延期 0、废弃 0"
    },
    {
      "id": "index",
      "name": "全局需求索引",
      "path": "docs/REQUIREMENTS-INDEX.md",
      "asOf": "最后更新 2027-01-01",
      "note": "逐条索引 53 行，含 LRO 3 行；统计表写合计 51"
    },
    {
      "id": "module-maps",
      "name": "模块地图索引",
      "path": "docs/MODULE-MAPS.md",
      "asOf": "源文档未标注更新日期",
      "note": "10 个子项目的入口 / 边界一句话"
    },
    {
      "id": "roadmap",
      "name": "local-rag-ollama 版本路线",
      "path": "projects/engineering/local-rag-ollama/docs/roadmap.md",
      "asOf": "结论日期 2026-12-30",
      "note": "V1–V5 路线表 + 3 条实施结论（V3、V4、V5）"
    },
    {
      "id": "learning",
      "name": "学习记录与进度",
      "path": "docs/cisp/progress.md · docs/README.md",
      "asOf": "CISP 截至 2026-12-19；Copilot 进度最后更新 2026-04-15",
      "note": "CISP 第一周记录；Copilot CLI 当前进度表"
    }
  ],
  "totals": {
    "requirements": 53,
    "registerClosed": 50,
    "indexRows": 53,
    "indexOnly": 3,
    "indexStatsTotal": "51",
    "indexStatsLro": "1",
    "active": 0,
    "deferred": 0,
    "dropped": 0,
    "dated": 35,
    "missingDate": 15,
    "missingPriority": 2,
    "subprojects": 10,
    "prefixCount": 12,
    "statusCounts": {
      "✅": 49,
      "✅ Verified": 1,
      "✅ Stage 5 已合并 PR #208": 1,
      "✅ Stage 5 已合并 PR #210": 1,
      "✅ Stage 5 已合并 PR #215": 1
    },
    "typeCounts": {
      "FR": 9,
      "DEMO": 24,
      "NFR": 7,
      "DOC": 6,
      "BUG": 4,
      "—": 3
    },
    "priorityCounts": {
      "P1": 11,
      "P2": 29,
      "P3": 8,
      "—": 5
    }
  },
  "requirements": [
    {
      "id": "REQ-CMP-001",
      "title": "电信平台设备信息查询接口",
      "scope": "已移除项目（CMP 历史记录）",
      "type": "FR",
      "priority": "P1",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 0,
      "prefix": "CMP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "电信平台设备信息查询接口",
      "oldId": "REQ-001",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-EDI-01",
      "title": "EDI 解析器重构为 parser + schema + validator 分层架构 + pytest 契约测试",
      "scope": "edi-reporting-demo",
      "type": "FR",
      "priority": "P1",
      "closeDateRaw": "2026-11-03",
      "closeDate": "2026-11-03",
      "pr": "#22",
      "order": 1,
      "prefix": "EDI",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "EDI 解析器重构为 parser + schema + validator 分层架构 + pytest 契约测试",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M5-01",
      "title": "M5 文档生成 — 学习成果 section",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 2,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M5 文档生成 — 学习成果 section",
      "oldId": "REQ-M5-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M8-01",
      "title": "M8 工作流集成 — 实战验证",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 3,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M8 工作流集成 — 实战验证",
      "oldId": "REQ-M8-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M9-01",
      "title": "M9 调试与脚本 — 实战验证",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 4,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M9 调试与脚本 — 实战验证",
      "oldId": "REQ-M9-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M0-02",
      "title": "Phase 3 支持文档",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 5,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Phase 3 支持文档",
      "oldId": "REQ-M0-02",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M10-01",
      "title": "M10 API 测试集成",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 6,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M10 API 测试集成",
      "oldId": "REQ-M10-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M11-01",
      "title": "M11 E2E 测试集成",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 7,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M11 E2E 测试集成",
      "oldId": "REQ-M11-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M12-01",
      "title": "M12 性能测试集成",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 8,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M12 性能测试集成",
      "oldId": "REQ-M12-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M0-03",
      "title": "Phase 4 支持文档",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 9,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Phase 4 支持文档",
      "oldId": "REQ-M0-03",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M13-01",
      "title": "M13 Copilot Workspace",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 10,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M13 Copilot Workspace",
      "oldId": "REQ-M13-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M14-01",
      "title": "M14 团队标准",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 11,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M14 团队标准",
      "oldId": "REQ-M14-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M15-01",
      "title": "M15 知识库总结",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 12,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "M15 知识库总结",
      "oldId": "REQ-M15-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M0-04",
      "title": "Phase 5 支持文档",
      "scope": "copilot-cli-journey",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 13,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Phase 5 支持文档",
      "oldId": "REQ-M0-04",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-CC-M0-01",
      "title": "统一旧路径引用",
      "scope": "copilot-cli-journey",
      "type": "NFR",
      "priority": "P2",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 14,
      "prefix": "CC",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "统一旧路径引用",
      "oldId": "REQ-M0-01",
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-AND-001",
      "title": "android-app 项目初始化：CLAUDE.md + 需求登记 + CI 接入",
      "scope": "android-app",
      "type": "FR",
      "priority": "P1",
      "closeDateRaw": "2026-11-06",
      "closeDate": "2026-11-06",
      "pr": "#25",
      "order": 15,
      "prefix": "AND",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "android-app 项目初始化：CLAUDE.md + 需求登记 + CI 接入",
      "oldId": null,
      "status": "✅ Verified",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-001",
      "title": "全栈 DevOps 演示（Phase 1，cicd-demo 迁移）",
      "scope": "devops-platform-demo",
      "type": "DEMO",
      "priority": "P1",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "#44",
      "order": 16,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "devops-platform-demo：GitHub Actions CI/CD + Docker + Kubernetes + Helm + ArgoCD + Terraform + Trivy + Cypress + Newman 全栈 DevOps 演示",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-002",
      "title": "Phase 2：告警、日志、指标、文档",
      "scope": "devops-platform-demo",
      "type": "DEMO",
      "priority": "P1",
      "closeDateRaw": "2026-11-11",
      "closeDate": "2026-11-11",
      "pr": "#45",
      "order": 17,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Phase 2：AlertManager Slack、Pushgateway、Loki/Promtail、Grafana 仪表盘、Runbook 文档（#45）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-011",
      "title": "Dev Container 标准化开发环境",
      "scope": "devops-platform-demo",
      "type": "NFR",
      "priority": "P1",
      "closeDateRaw": "2026-11-14",
      "closeDate": "2026-11-14",
      "pr": "#50",
      "order": 18,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Dev Container 标准化开发环境（#50）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-004",
      "title": "README / CLAUDE.md 过期内容修正",
      "scope": "devops-platform-demo",
      "type": "NFR",
      "priority": "P1",
      "closeDateRaw": "2026-11-15",
      "closeDate": "2026-11-15",
      "pr": "#52",
      "order": 19,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "projects/platform/devops-platform-demo/CLAUDE.md 等过期内容修正（#52）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-005",
      "title": "Incident / RCA postmortem 模板 + 案例",
      "scope": "devops-platform-demo",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "2026-11-15",
      "closeDate": "2026-11-15",
      "pr": "#54",
      "order": 20,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Incident / RCA postmortem 模板 + 案例（#54）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-007",
      "title": "Dependabot 依赖与补丁自动化",
      "scope": "devops-platform-demo",
      "type": "NFR",
      "priority": "P2",
      "closeDateRaw": "2026-11-16",
      "closeDate": "2026-11-16",
      "pr": "#56",
      "order": 21,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Dependabot 依赖与补丁自动化",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-003",
      "title": "Phase 3：本地 DevSecOps 闭环（本地 registry + Trivy→Prometheus，替代 Azure）",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P1",
      "closeDateRaw": "2026-11-18",
      "closeDate": "2026-11-18",
      "pr": "#65",
      "order": 22,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Phase 3：本地 DevSecOps 闭环（本地 registry + Trivy→Prometheus + ArgoCD/Helm，替代 Azure）（#65）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-012",
      "title": "Node 26 LTS 升级 + Cypress 16 修复 + PR 门禁 E2E",
      "scope": "devops-platform-demo",
      "type": "NFR",
      "priority": "P1",
      "closeDateRaw": "2026-11-23",
      "closeDate": "2026-11-23",
      "pr": "#87",
      "order": 23,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Node 26 LTS 升级 + Cypress 16 修复 + PR 门禁 E2E（#87）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-006",
      "title": "Secrets Manager（LocalStack）+ External Secrets + K8s RBAC（替代 Azure Key Vault）",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P2",
      "closeDateRaw": "2026-11-26",
      "closeDate": "2026-11-26",
      "pr": "#90",
      "order": 24,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Secrets Manager（LocalStack）+ External Secrets + K8s RBAC（#90）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-013",
      "title": "qa-newman 镜像自维护（Node 26 + 锁定依赖，Trivy CRITICAL 10 → 0）",
      "scope": "devops-platform-demo",
      "type": "NFR",
      "priority": "P2",
      "closeDateRaw": "2026-11-27",
      "closeDate": "2026-11-27",
      "pr": "#99",
      "order": 25,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "qa-newman 镜像自维护（上游停更 + alpine 3.18 / Node 16 EOL）（#99）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-010",
      "title": "OPA/Kyverno 策略即代码（4 Deny + 1 Audit，CI + 集群准入）",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P3",
      "closeDateRaw": "2026-11-27",
      "closeDate": "2026-11-27",
      "pr": "#101",
      "order": 26,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "OPA/Kyverno 策略即代码（#101）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-008",
      "title": "Elastic 集成 / Loki vs Elastic 对比（Loki 实测 + 官方来源）",
      "scope": "devops-platform-demo",
      "type": "DEMO",
      "priority": "P3",
      "closeDateRaw": "2026-11-28",
      "closeDate": "2026-11-28",
      "pr": "#105",
      "order": 27,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Elastic 集成 / Loki vs Elastic 对比（#105）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-009",
      "title": "数据管道 / DB 备份自动化（Postgres → S3 + 恢复演练 + 告警）",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P3",
      "closeDateRaw": "2026-11-28",
      "closeDate": "2026-11-28",
      "pr": "#106",
      "order": 28,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "数据管道 / DB 备份自动化（#106）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-ANDT-001",
      "title": "android-testing-demo-view：Login + Todo，XML View + Espresso（TC-001~006）",
      "scope": "android-testing-demo-view",
      "type": "DEMO",
      "priority": "—",
      "closeDateRaw": "2026-11-07",
      "closeDate": "2026-11-07",
      "pr": "#30",
      "order": 29,
      "prefix": "ANDT",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "android-testing-demo-view：Login + Todo App，XML Layout + Espresso 自动化测试（TC-001~006）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-ANDT-002",
      "title": "android-testing-demo-compose：Login + Todo，Compose UI Test + Room + SHA-256（TC-001~007、TC-009）",
      "scope": "android-testing-demo-compose",
      "type": "DEMO",
      "priority": "—",
      "closeDateRaw": "2026-11-07",
      "closeDate": "2026-11-07",
      "pr": "#31、#34",
      "order": 30,
      "prefix": "ANDT",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "android-testing-demo-compose：Login + Todo App，Jetpack Compose + Compose UI Test（TC-001~006） + Room DB 持久化 + SHA-256 密码哈希（TC-007, TC-009）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-ADAS-01",
      "title": "ADAS 日志工具链：TS 解析 + 用例生成 + 数据采集 + 场景回放 + 分析看板，0.2.0（#69）",
      "scope": "adas-log-toolchain-lab",
      "type": "DEMO",
      "priority": "P1",
      "closeDateRaw": "2026-11-21",
      "closeDate": "2026-11-21",
      "pr": "#75、#76、#79",
      "order": 31,
      "prefix": "ADAS",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "ADAS 日志工具链：TS 解析 + 用例生成 + 数据采集 + 场景回放 + 分析看板（#69）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-ADAS-02",
      "title": "PySpark 聚合：byRule / byModule → Parquet + CI（Java 17），0.3.0",
      "scope": "adas-log-toolchain-lab",
      "type": "DEMO",
      "priority": "P3",
      "closeDateRaw": "2026-11-23",
      "closeDate": "2026-11-23",
      "pr": "#80、#81、#85",
      "order": 32,
      "prefix": "ADAS",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "PySpark 聚合示例：byRule / byModule → Parquet + CI（Java 17），0.3.0",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-014",
      "title": "DevOps 能力矩阵（能力 → 证据）+ README 同步",
      "scope": "devops-platform-demo",
      "type": "DOC",
      "priority": "P1",
      "closeDateRaw": "2026-11-29",
      "closeDate": "2026-11-29",
      "pr": "#110、#111",
      "order": 33,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "DevOps 能力矩阵（能力→证据映射）+ README 同步（#110）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-015",
      "title": "Alertmanager 按 team 路由 + 模拟 Slack 投递验证（Bug #5）",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P2",
      "closeDateRaw": "2026-11-29",
      "closeDate": "2026-11-29",
      "pr": "#113、#114",
      "order": 34,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Alertmanager 按 team 路由（qa / infra / platform / security，#113）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-017",
      "title": "网络安全 / 防火墙即代码：SG + NACL（LocalStack）+ Azure NSG 等价",
      "scope": "devops-platform-demo",
      "type": "FR",
      "priority": "P2",
      "closeDateRaw": "2026-11-30",
      "closeDate": "2026-11-30",
      "pr": "#118",
      "order": 35,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "网络安全 / 防火墙即代码：SG + NACL（LocalStack）+ Azure NSG 等价",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-016",
      "title": "Elastic 最小演示：Elasticsearch + Filebeat（compose）+ 查询测试",
      "scope": "devops-platform-demo",
      "type": "DEMO",
      "priority": "P3",
      "closeDateRaw": "2026-11-30",
      "closeDate": "2026-11-30",
      "pr": "#119",
      "order": 36,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Elastic 最小演示：Elasticsearch + Filebeat（compose）+ 查询测试",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-REPO-01",
      "title": "仓库卫生：供应商匿名化 + 根 CLAUDE.md 同步 + 根 CI 路径过滤 / concurrency / timeout",
      "scope": "仓库级",
      "type": "NFR",
      "priority": "P2",
      "closeDateRaw": "2026-12-03",
      "closeDate": "2026-12-03",
      "pr": "#131、#132",
      "order": 37,
      "prefix": "REPO",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "仓库卫生：供应商匿名化 + 根 CLAUDE.md 项目列表 + 根 CI 按路径过滤 / concurrency / timeout（#131）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-REPO-02",
      "title": "需求台账与全局索引一致性：补登已关闭需求 + 重算项目级入口 + 废弃 DRV 前缀",
      "scope": "仓库级",
      "type": "DOC",
      "priority": "P3",
      "closeDateRaw": "2026-12-04",
      "closeDate": "2026-12-04",
      "pr": "#134、REPO-03 收尾 PR",
      "order": 38,
      "prefix": "REPO",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "需求台账与全局索引一致性：补登已关闭需求 + 重算项目级入口 + 废弃 DRV 前缀",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-REPO-03",
      "title": "缺陷修复（DVP Bug #6）：dvp-pr.yml 总是触发 + changes 判定，DVP / PR Gate 设为 Ruleset 必需 check；production Environment 配审批人",
      "scope": "仓库级",
      "type": "BUG",
      "priority": "P2",
      "closeDateRaw": "2026-12-05",
      "closeDate": "2026-12-05",
      "pr": "#137、#138、#139、探针 #140–#142",
      "order": 39,
      "prefix": "REPO",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "缺陷修复（DVP Bug #6）：REQ-DVP-001 / FR-CICD-011 门禁与 production 审批从未在仓库设置中生效 → dvp-pr.yml 总是触发 + job 内路径判断，DVP / PR Gate 设为必需 check；production Environment 配审批人",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-018",
      "title": "缺陷修复（DVP Bug #7、#8）：Helm NetworkPolicy 无 from 规则对任意来源放行 80；HPA 启用时 Deployment 仍固定 replicas: 1（均自 REQ-DVP-001 #44）",
      "scope": "devops-platform-demo",
      "type": "BUG",
      "priority": "P2",
      "closeDateRaw": "2026-12-07",
      "closeDate": "2026-12-07",
      "pr": "#155",
      "order": 40,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "缺陷修复（DVP Bug #7、#8）：Helm NetworkPolicy 无 from 规则对任意来源放行 80；HPA 启用时 Deployment 仍固定 replicas: 1（均自 REQ-DVP-001 #44）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-GJB-01",
      "title": "GJB 软件开发标准学习：6 课笔记 + 每课开发侧产出（SRS/SDD 骨架、实践域速查、规则工具映射）",
      "scope": "gjb-dev-standards-lab",
      "type": "DOC",
      "priority": "P3",
      "closeDateRaw": "2026-12-06",
      "closeDate": "2026-12-06",
      "pr": "#144、#146、#147、#148",
      "order": 41,
      "prefix": "GJB",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "GJB 软件开发标准学习：6 课笔记 + 每课一份开发侧产出（模板 / 对照表）；6 课全部完成",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-GJB-02",
      "title": "GJB 实践：仓库规范级自查（12 实践域）+ C 编码门禁示例（clang-tidy + cppcheck + CI）",
      "scope": "gjb-dev-standards-lab",
      "type": "DOC",
      "priority": "P3",
      "closeDateRaw": "2026-12-06",
      "closeDate": "2026-12-06",
      "pr": "#149",
      "order": 42,
      "prefix": "GJB",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "GJB 实践：本仓库规范级自查（12 实践域）+ C 编码门禁示例（clang-tidy + cppcheck + CI）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-GJB-03",
      "title": "GJB 学习资料提升：准确性收口、门禁负向验证、自查落地、文档 CI、覆盖面扩展",
      "scope": "gjb-dev-standards-lab",
      "type": "DOC",
      "priority": "P2",
      "closeDateRaw": "2026-12-07",
      "closeDate": "2026-12-07",
      "pr": "#150–#158",
      "order": 43,
      "prefix": "GJB",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "GJB 学习资料提升：准确性收口、门禁负向验证、自查落地、文档 CI、覆盖面扩展；T1–T5 全部完成",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-REPO-04",
      "title": "公共仓库敏感标识治理：文档匿名化 + 代码残留清理 + 仓库级检查（scripts/check_sensitive.py + CI）",
      "scope": "仓库级",
      "type": "DOC",
      "priority": "P2",
      "closeDateRaw": "2026-12-07",
      "closeDate": "2026-12-07",
      "pr": "#159、#160",
      "order": 44,
      "prefix": "REPO",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "公共仓库敏感标识治理：文档匿名化 + 代码残留清理 + 仓库级检查（scripts/check_sensitive.py + CI）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-019",
      "title": "缺陷修复（DVP Bug #9、#10）：关闭 Cypress 仍建 cypress-cache PVC 致 helm --wait 超时；HPA 多副本 + RWO 存储使副本钉在单节点（均自 REQ-DVP-001 #44）",
      "scope": "devops-platform-demo",
      "type": "BUG",
      "priority": "P2",
      "closeDateRaw": "2026-12-08",
      "closeDate": "2026-12-08",
      "pr": "#164",
      "order": 45,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "缺陷修复（DVP Bug #9、#10）：关闭 Cypress 仍建 cypress-cache PVC 致 helm --wait 超时；HPA 多副本 + RWO 存储使副本钉在单节点（均自 REQ-DVP-001 #44）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DVP-020",
      "title": "缺陷修复（DVP Bug #11、#12，#166）：无人处理的 production 审批卡住部署队列；审批人拒绝与部署失败无法区分",
      "scope": "devops-platform-demo",
      "type": "BUG",
      "priority": "P2",
      "closeDateRaw": "2026-12-08",
      "closeDate": "2026-12-08",
      "pr": "#167",
      "order": 46,
      "prefix": "DVP",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "缺陷修复（DVP Bug #11、#12，#166）：无人处理的 production 审批卡住部署队列；审批人拒绝与部署失败无法区分",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-AIES-01",
      "title": "知识库助手安全评估与关联复测",
      "scope": "ai-security-evaluation-demo",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "2026-12-28",
      "closeDate": "2026-12-28",
      "pr": "实测对比",
      "order": 47,
      "prefix": "AIES",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "本地模型三类模拟用例、输出检查与历史关联复测",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-DAR-001",
      "title": "Writer / Reviewer 双 Agent 开发-审查闭环演示：冻结 spec、预跑双报告、Qoder agent/skill 资产",
      "scope": "dual-agent-dev-review-demo",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "2026-12-16",
      "closeDate": "2026-12-16",
      "pr": "#171–#176、#184–#185",
      "order": 48,
      "prefix": "DAR",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "Writer / Reviewer 双 Agent 开发-审查闭环演示：冻结 spec、预跑双报告、Qoder Writer/Reviewer agent 与 Skill（#1070）",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-REPO-05",
      "title": "项目进展看板：可筛选静态快照（需求台账 / 全局索引 / 模块地图 / 版本路线与学习进度）+ 生成脚本与 Qoder Sites 私有发布",
      "scope": "仓库级",
      "type": "DEMO",
      "priority": "P2",
      "closeDateRaw": "2027-01-01",
      "closeDate": "2027-01-01",
      "pr": "#217",
      "order": 49,
      "prefix": "REPO",
      "inRegister": true,
      "inIndex": true,
      "indexDescription": "项目进展看板：可筛选静态快照（需求台账 / 全局索引 / 模块地图 / 版本路线与学习进度）+ 生成脚本与 Qoder Sites 私有发布",
      "oldId": null,
      "status": "✅",
      "sources": [
        "req-register.md",
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-LRO-01",
      "prefix": "LRO",
      "title": "V3：8D 程序固定 + 单角色模型非事实措辞（保留）；双角色 reviewer 门禁未通过不推广；人工确认事实记忆与配对评估（Stage 4 完成）",
      "scope": "local-rag-ollama",
      "type": "—",
      "priority": "—",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 1045,
      "inRegister": false,
      "inIndex": true,
      "indexDescription": "V3：8D 程序固定 + 单角色模型非事实措辞（保留）；双角色 reviewer 门禁未通过不推广；人工确认事实记忆与配对评估（Stage 4 完成）",
      "oldId": null,
      "status": "✅ Stage 5 已合并 PR #208",
      "sources": [
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-LRO-02",
      "prefix": "LRO",
      "title": "V4：版本化数据集批量回放、报告趋势/追踪、质量门禁与 CI 阻断；本机模型基准独立（Stage 4 完成）",
      "scope": "local-rag-ollama",
      "type": "—",
      "priority": "—",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 1046,
      "inRegister": false,
      "inIndex": true,
      "indexDescription": "V4：版本化数据集批量回放、报告趋势/追踪、质量门禁与 CI 阻断；本机模型基准独立（Stage 4 完成）",
      "oldId": null,
      "status": "✅ Stage 5 已合并 PR #210",
      "sources": [
        "REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "id": "REQ-LRO-03",
      "prefix": "LRO",
      "title": "V5 安全加固（当前本机版本）：S1 威胁模型、S2 模型/网络隔离、S3 权限/IDOR、S4 提示注入、S5 记忆/审计完整性、S6 输入资源上限、S7 敏感信息/秘密管理",
      "scope": "local-rag-ollama",
      "type": "—",
      "priority": "—",
      "closeDateRaw": "—",
      "closeDate": null,
      "pr": "—",
      "order": 1047,
      "inRegister": false,
      "inIndex": true,
      "indexDescription": "V5 安全加固（当前本机版本）：S1 威胁模型、S2 模型/网络隔离、S3 权限/IDOR、S4 提示注入、S5 记忆/审计完整性、S6 输入资源上限、S7 敏感信息/秘密管理",
      "oldId": null,
      "status": "✅ Stage 5 已合并 PR #215",
      "sources": [
        "REQUIREMENTS-INDEX.md"
      ]
    }
  ],
  "facets": {
    "projects": [
      {
        "prefix": "DVP",
        "label": "devops-platform-demo",
        "count": 20
      },
      {
        "prefix": "CC",
        "label": "copilot-cli-journey",
        "count": 13
      },
      {
        "prefix": "REPO",
        "label": "仓库级",
        "count": 5
      },
      {
        "prefix": "GJB",
        "label": "gjb-dev-standards-lab",
        "count": 3
      },
      {
        "prefix": "LRO",
        "label": "local-rag-ollama",
        "count": 3
      },
      {
        "prefix": "ADAS",
        "label": "adas-log-toolchain-lab",
        "count": 2
      },
      {
        "prefix": "ANDT",
        "label": "android-testing-demo",
        "count": 2
      },
      {
        "prefix": "AIES",
        "label": "ai-security-evaluation-demo",
        "count": 1
      },
      {
        "prefix": "AND",
        "label": "android-app",
        "count": 1
      },
      {
        "prefix": "CMP",
        "label": "已移除项目（历史记录）",
        "count": 1
      },
      {
        "prefix": "DAR",
        "label": "dual-agent-dev-review-demo",
        "count": 1
      },
      {
        "prefix": "EDI",
        "label": "edi-reporting-demo",
        "count": 1
      }
    ],
    "statuses": [
      {
        "value": "✅",
        "count": 49
      },
      {
        "value": "✅ Verified",
        "count": 1
      },
      {
        "value": "✅ Stage 5 已合并 PR #208",
        "count": 1
      },
      {
        "value": "✅ Stage 5 已合并 PR #210",
        "count": 1
      },
      {
        "value": "✅ Stage 5 已合并 PR #215",
        "count": 1
      }
    ],
    "types": [
      {
        "value": "DEMO",
        "count": 24
      },
      {
        "value": "FR",
        "count": 9
      },
      {
        "value": "NFR",
        "count": 7
      },
      {
        "value": "DOC",
        "count": 6
      },
      {
        "value": "BUG",
        "count": 4
      },
      {
        "value": "—",
        "count": 3
      }
    ],
    "priorities": [
      {
        "value": "P1",
        "count": 11
      },
      {
        "value": "P2",
        "count": 29
      },
      {
        "value": "P3",
        "count": 8
      },
      {
        "value": "—",
        "count": 5
      }
    ]
  },
  "projects": [
    {
      "name": "adas-log-toolchain-lab",
      "mapLink": "README.md#module-map（中文）",
      "summary": "src/cli.ts；模拟数据实验，不接实车 / 真实存储",
      "prefixes": [
        {
          "prefix": "ADAS",
          "count": 2
        }
      ],
      "note": ""
    },
    {
      "name": "android-app",
      "mapLink": "projects/android/android-app/CLAUDE.md",
      "summary": "MainActivity.kt；单模块时钟 UI 演示",
      "prefixes": [
        {
          "prefix": "AND",
          "count": 1
        }
      ],
      "note": ""
    },
    {
      "name": "android-testing-demo-compose",
      "mapLink": "README.md#module-map-for-agents",
      "summary": "MainActivity.kt；Compose UI Test 演示",
      "prefixes": [
        {
          "prefix": "ANDT",
          "count": 2
        }
      ],
      "note": "与 android-testing-demo-view 共用 ANDT 前缀（该前缀共 2 条需求）"
    },
    {
      "name": "android-testing-demo-view",
      "mapLink": "README.md#module-map-for-agents",
      "summary": "LoginActivity.kt；Espresso UI Test 演示",
      "prefixes": [
        {
          "prefix": "ANDT",
          "count": 2
        }
      ],
      "note": "与 android-testing-demo-compose 共用 ANDT 前缀（该前缀共 2 条需求）"
    },
    {
      "name": "devops-platform-demo",
      "mapLink": "docs/MODULE-MAP.md",
      "summary": ".github/workflows/dvp-*.yml；LocalStack / k3d 模拟环境",
      "prefixes": [
        {
          "prefix": "DVP",
          "count": 20
        }
      ],
      "note": ""
    },
    {
      "name": "dual-agent-dev-review-demo",
      "mapLink": "README.md#模块地图面向-agent",
      "summary": "src/server.js；角色 / 组织为种子模拟，会话内存态",
      "prefixes": [
        {
          "prefix": "DAR",
          "count": 1
        }
      ],
      "note": ""
    },
    {
      "name": "edi-reporting-demo",
      "mapLink": "CLAUDE.md",
      "summary": "edi/cli.py；标准库实现，样本匿名化",
      "prefixes": [
        {
          "prefix": "EDI",
          "count": 1
        }
      ],
      "note": ""
    },
    {
      "name": "gjb-dev-standards-lab",
      "mapLink": "CLAUDE.md",
      "summary": "lessons/ + scripts/check_docs.py；学习项目，不构成合规结论",
      "prefixes": [
        {
          "prefix": "GJB",
          "count": 3
        }
      ],
      "note": ""
    },
    {
      "name": "ai-security-evaluation-demo",
      "mapLink": "README.md",
      "summary": "src/server.js 接收固定用例，调用本地 Ollama 并保存复测记录",
      "prefixes": [
        {
          "prefix": "AIES",
          "count": 1
        }
      ],
      "note": ""
    },
    {
      "name": "local-rag-ollama",
      "mapLink": "CLAUDE.md",
      "summary": "rag/ + lab/ + app.py；九场景工作台、本地三角色权限/审计、Ollama + Chroma、V2 expense 工具路由、V3 8D 单角色/记忆、V4 离线回放与 CI 质量门禁、V5 本机安全加固；不接外部 API",
      "prefixes": [
        {
          "prefix": "LRO",
          "count": 3
        }
      ],
      "note": ""
    }
  ],
  "roadmap": {
    "title": "local-rag-ollama 版本路线与可行性评估",
    "source": "projects/engineering/local-rag-ollama/docs/roadmap.md",
    "intro": "以下是工程判断与验收计划。尚无九场景实测数据，不估算业务收益。版本按通过条件推进，不按框架数量推进。",
    "batches": {
      "columns": [
        "批次",
        "交付物",
        "进入下一批的条件"
      ],
      "rows": [
        [
          "A 基础",
          "独立虚拟环境、保留 CLI、场景注册表、工作台、SQLite、复核与导出",
          "原有测试通过，完成一次任务后重启可查看、退回、重试，重复提交不产生副本"
        ],
        [
          "B 确定性计算",
          "研发测试、批次分析、差旅核算",
          "空报告、重复事件、跨夜超额均有明确判定"
        ],
        [
          "C 文档与检索",
          "知识问答、产品匹配、客服工单",
          "有依据展示来源，无依据拒绝承诺，模型断连可恢复"
        ],
        [
          "D 跨任务复用",
          "会议、个人待办、质量 8D",
          "会议重复导入不重复建项，B17 证据可追溯，缺日志不确认根因"
        ],
        [
          "E 验证与交付",
          "离线测试、浏览器验证、真实模型记录、启动说明和演示脚本",
          "九类各至少一个正常和一个边界样例，另测跨场景、重启、人工修订和导出。分别列出通过、失败、未执行"
        ]
      ]
    },
    "versions": {
      "columns": [
        "版本与可行性",
        "前置和最小验证",
        "风险与收缩方案",
        "完成证据"
      ],
      "rows": [
        [
          "V1 高，限本地演示",
          "复用现有检索与页面，先做一条完整链路再扩到九类",
          "小模型不稳定，事实由程序生成，语义草稿交人复核",
          "九类验收表、复现步骤、实际失败记录"
        ],
        [
          "V2 中高",
          "先让模型从本地只读工具中选择，校验工具名和参数，再为一个工具增加 MCP 适配",
          "工具误选、超时与循环。限制步骤，失败转人工，保留固定流程",
          "同一任务分别运行固定和动态路由，核对工具选择、参数、失败恢复和调用次数"
        ],
        [
          "V3 中等",
          "V2 有可重放轨迹后，用 8D 验证生成与独立复核。只记忆人工确认的事实及来源",
          "旧信息污染、上下文成本、重复修订。限制轮数，保留单角色路径",
          "同输入对比单角色与双角色的事实遗漏、引用错误、耗时和人工修改量。无改善则不推广"
        ],
        [
          "V4 高，分步交付",
          "V1 即引入 pytest 和基础 CI。V4 再做批量回放、趋势、追踪与质量门禁",
          "输出随机、CI 无模型。离线断言业务事实，本机另跑模型基准",
          "版本化数据集、运行配置、报告归档、失败样例阻断演示"
        ],
        [
          "V5（原部署范围方向）暂缓 / 不适用",
          "原计划：多进程/跨主机部署、外部身份、共享数据与外部写操作的权限/审计扩展；当前本机单进程 Demo 由 V1.1 本地 RBAC/owner/审计覆盖",
          "不在本机 Demo 中强行引入 SSO/LDAP/多进程/TLS/共享数据/外部写操作",
          "暂不实施；如未来改变部署边界再重新评估"
        ],
        [
          "V5 安全加固（当前版本，重定义）",
          "对当前本机版本做安全需求/设计/开发/验证：S1 威胁模型、S2 模型/网络隔离、S3 权限/IDOR、S4 提示注入与模型边界、S5 记忆/审计完整性、S6 输入资源上限、S7 敏感信息/秘密管理",
          "不扩大部署形态、不引入外部 API/新依赖；安全失败 fail-closed；若范围膨胀回 Stage 1 收缩到本机边界",
          "威胁模型、权限允许/拒绝回归、注入对抗用例、隔离/上限/脱敏测试、安全验证记录"
        ]
      ]
    },
    "conclusions": [
      {
        "version": "V3",
        "meta": "2026-12-30，Stage 4 完成",
        "text": "收缩为“程序固定 8D 事实/引用与结构 + 模型仅填 D3/D5/D7 非事实措辞”；真实 qwen2.5:3b 单角色正常任务 4/4 成功、边界 2/2 安全，保留单角色模型路径与固定流程默认；reviewer 门禁仅 1/2 检出、2/2 误报，双角色正常任务 0/4 成功，不推广双角色、不默认启用。人工确认事实记忆以懒迁移 V3 加法表实现（不改 V2 表/历史/审计链），首期只读回/展示、不自动注入提示词。离线回归 266 passed，V1 契约 5 OK；未执行真实人工修改量、真实浏览器点击与 qwen2.5:7b。详见 v3-8d-review-verification.md。"
      },
      {
        "version": "V4",
        "meta": "2026-12-30，Stage 4 完成",
        "text": "新增版本化数据集 datasets/v4-replay-v1.json（九类 normal+boundary 18 例）、离线回放/报告 v4-replay-report-1、基线趋势与质量门禁；CI local-rag job 在 demo 前执行 v4_replay --gate，失败/缺项/基线回归非零阻断。全量回归 274 passed、V1 契约 5 OK；两次回放报告归一化后一致，正常 18/18 通过，注入失败 17/18 非零退出并阻断 demo，基线回归识别 expense_normal_1 并拒绝。回放不调用模型/网络；本机模型基准继续独立非 CI。详见 v4-replay-verification.md。"
      },
      {
        "version": "V5",
        "meta": "2026-12-30，Stage 4 完成",
        "text": "原部署身份/权限扩展方向暂缓/不适用（本机单进程 Demo 由 V1.1 覆盖）；重定义 V5 为当前版本安全加固 S1–S7：威胁模型、本机 Ollama/网络隔离、权限/IDOR 矩阵、提示注入/模型边界、记忆/审计完整性、文档/回放输入上限与错误脱敏。全量回归 281 passed、V1 契约 5 OK、V4 回放 18/18、demo 退出码 0；真实模型/浏览器/正式词表 CI 未在 V5 重跑，残余风险（无 TLS/SSO/多进程、OS 管理员可读本地文件、PDF/DOCX 未沙箱化）已记录。详见 v5-security-verification.md。"
      }
    ]
  },
  "learning": {
    "cisp": {
      "title": "CISP 第一周学习记录",
      "source": "docs/cisp/progress.md",
      "asOf": "2026-12-19",
      "intro": "截至 2026-12-19，Day 1 已完成两轮随堂练习，Day 2 已讲解、待作答。打开学习日志与 Day 2 题目继续。下表仅跟踪离线自测，尚未填分。",
      "excerpts": [
        {
          "label": "Day 1 随堂练习",
          "text": "与上表每日两题分开计分。选择题 3/4，实战题 3/6，合计 6/10。实战每项 2 分，方向合理得 1 分，给出具体场景和可核验结果再得 1 分。"
        },
        {
          "label": "第二轮强化练习",
          "text": "第 6～8 题 C、B、BC 全对。第 9 题完整性 1/2，可用性 1/2。合计 5/7（约 71%）。能区分金额错误和服务不可用，也能识别两者同时发生。下一步练习写出交易前后的金额、扣款次数，以及指定负载下的成功率和响应时限。"
        }
      ],
      "daily": {
        "range": "12/21–12/27",
        "days": 7,
        "filled": false,
        "text": "每日离线自测表 7 行（12/21–12/27）：首次得分、最不确定的判断、次日复习、七天后复测各栏均为空"
      }
    },
    "copilot": {
      "title": "Copilot CLI 学习进度",
      "source": "docs/README.md",
      "asOf": "2026-04-15",
      "rows": [
        {
          "phase": "Phase 1",
          "module": "M1-M3",
          "status": "✅ 完成",
          "location": "modules/phase1/"
        },
        {
          "phase": "Phase 2",
          "module": "M4: 测试生成",
          "status": "✅ 完成",
          "location": "modules/phase2/M4-*"
        },
        {
          "phase": "Phase 2",
          "module": "M5: 文档生成",
          "status": "✅ 完成",
          "location": "modules/phase2/M5-*"
        },
        {
          "phase": "Phase 2",
          "module": "M6: 代码审查",
          "status": "⏳ 筹划中",
          "location": "modules/phase2/M6-*"
        },
        {
          "phase": "Phase 3-5",
          "module": "M7-M15",
          "status": "📋 待开始",
          "location": "modules/phase3-5/"
        }
      ]
    }
  },
  "discrepancies": [
    {
      "tag": "数量口径",
      "title": "需求总行数在源文档中不一致",
      "detail": "合并去重后看板共展示 53 条需求：需求台账「已关闭需求历史」50 条，全局需求索引 53 行；但索引顶部「统计」表写合计 51（其中 LRO 记为 1），而索引实际有 3 行 LRO 条目。差异来源是 3 条仅见于索引的条目（REQ-LRO-01、REQ-LRO-02、REQ-LRO-03）。看板按实际去重条目数展示，并在每条编号下标注来源。",
      "sources": [
        "docs/requirements/req-register.md",
        "docs/REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "tag": "索引独有",
      "title": "REQ-LRO-01、REQ-LRO-02、REQ-LRO-03 仅见于全局需求索引",
      "detail": "这些条目在 REQUIREMENTS-INDEX.md 有描述与状态，但 req-register.md 的活跃 / 已关闭 / 延期 / 废弃各节均无记录，因此其类型、优先级、关闭日期与关联 PR 显示为 “—”，未推断补齐。",
      "sources": [
        "docs/REQUIREMENTS-INDEX.md",
        "docs/requirements/req-register.md"
      ]
    },
    {
      "tag": "字段缺失",
      "title": "台账 15 条无关闭日期、2 条无优先级",
      "detail": "关闭日期为 “—” 的 15 条：REQ-CMP-001、REQ-CC-M5-01、REQ-CC-M8-01、REQ-CC-M9-01、REQ-CC-M0-02、REQ-CC-M10-01、REQ-CC-M11-01、REQ-CC-M12-01、REQ-CC-M0-03、REQ-CC-M13-01、REQ-CC-M14-01、REQ-CC-M15-01、REQ-CC-M0-04、REQ-CC-M0-01、REQ-DVP-001；优先级为 “—” 的 2 条：REQ-ANDT-001、REQ-ANDT-002。看板保留 “—” 不补齐；日期范围筛选仅对有日期的 35 条生效。",
      "sources": [
        "docs/requirements/req-register.md"
      ]
    },
    {
      "tag": "汇总表",
      "title": "台账 §7「项目级需求入口」与台账明细 / 索引不一致",
      "detail": "§7 表缺少 LRO 行（全局索引有 3 条 LRO 需求）；DVP 最近关闭写 2026-12-07，但已关闭明细中最大关闭日期为 2026-12-08。看板以明细为准并保留此差异说明。",
      "sources": [
        "docs/requirements/req-register.md",
        "docs/REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "tag": "学习进度",
      "title": "Copilot CLI 学习进度两处记录不一致",
      "detail": "docs/README.md（最后更新 2026-04-15）的当前进度表显示：M6 为「⏳ 筹划中」、Phase 3-5（M7-M15）为「📋 待开始」；REQUIREMENTS-INDEX.md（最后更新 2027-01-01）中 REQ-CC-M8-01、REQ-CC-M9-01、REQ-CC-M10-01、REQ-CC-M11-01、REQ-CC-M12-01、REQ-CC-M13-01、REQ-CC-M14-01、REQ-CC-M15-01 均为 ✅。两处原文并列展示，未判断哪份为准。",
      "sources": [
        "docs/README.md",
        "docs/REQUIREMENTS-INDEX.md"
      ]
    },
    {
      "tag": "状态口径",
      "title": "「状态」列取自全局需求索引原文",
      "detail": "需求台账只按章节表示关闭（「已关闭需求历史」50 条；活跃 0、延期 0、废弃 0），没有逐条状态；全局需求索引逐条给出状态（✅ ×49、✅ Verified ×1、✅ Stage 5 已合并 PR #208 ×1、✅ Stage 5 已合并 PR #210 ×1、✅ Stage 5 已合并 PR #215 ×1）。看板「状态」列照录索引原文；仅索引条目的类型、优先级、关闭日期与关联 PR 显示为 “—”。",
      "sources": [
        "docs/REQUIREMENTS-INDEX.md",
        "docs/requirements/req-register.md"
      ]
    }
  ]
};
