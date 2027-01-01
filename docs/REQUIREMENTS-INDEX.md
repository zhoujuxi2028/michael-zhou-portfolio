# 全局需求索引 (Global Requirements Index)

> 本仓库所有需求的**单一登记入口**，按项目分组。编号规范见 [REQUIREMENTS-NUMBERING.md](./REQUIREMENTS-NUMBERING.md)。
>
> 完整台账（优先级 / 类型 / 状态）见 [requirements/req-register.md](./requirements/req-register.md)。
>
> 状态：🟡 进行中 | 最后更新：2027-01-01

---

## 统计

| 项目前缀 | 项目 | 需求数 |
|---------|------|-------|
| `CMP` | 已移除项目（历史记录） | 1 |
| `EDI` | edi-reporting-demo | 1 |
| `CC` | copilot-cli-journey | 13 |
| `CA` | claude-api-journey | 0 |
| `AND` | android-app | 1 |
| `ANDT` | android-testing-demo | 2 |
| `DVP` | devops-platform-demo | 20 |
| `ADAS` | adas-log-toolchain-lab | 2 |
| `GJB` | gjb-dev-standards-lab | 3 |
| `AIES` | ai-security-evaluation-demo | 1 |
| `DAR` | dual-agent-dev-review-demo | 1 |
| `LRO` | local-rag-ollama | 1 |
| `REPO` | 仓库级 | 5 |
| **合计** | | **51** |

---

## CMP — 已移除项目（历史记录）

| 新编号 | 旧编号 | 描述 | 状态 |
|--------|--------|------|------|
| `REQ-CMP-001` | `REQ-001` | 电信平台设备信息查询接口 | ✅ |

> 项目已从仓库移除；`REQ-CMP-001` 仅作历史记录，CMP 前缀停用且不可复用。

---

## EDI — edi-reporting-demo

| 新编号 | 旧编号 | 描述 | 状态 |
|--------|--------|------|------|
| `REQ-EDI-01` | — | EDI 解析器重构为 parser + schema + validator 分层架构 + pytest 契约测试 | ✅ |

---

## CC — copilot-cli-journey

> 详细清单见 `docs/copilot-cli-journey/REQUIREMENTS.md`（与 GitHub Issues 双向链接）

| 新编号 | 旧编号 | 描述 | 状态 |
|--------|--------|------|------|
| `REQ-CC-M5-01` | `REQ-M5-01` | M5 文档生成 — 学习成果 section | ✅ |
| `REQ-CC-M8-01` | `REQ-M8-01` | M8 工作流集成 — 实战验证 | ✅ |
| `REQ-CC-M9-01` | `REQ-M9-01` | M9 调试与脚本 — 实战验证 | ✅ |
| `REQ-CC-M0-02` | `REQ-M0-02` | Phase 3 支持文档 | ✅ |
| `REQ-CC-M10-01` | `REQ-M10-01` | M10 API 测试集成 | ✅ |
| `REQ-CC-M11-01` | `REQ-M11-01` | M11 E2E 测试集成 | ✅ |
| `REQ-CC-M12-01` | `REQ-M12-01` | M12 性能测试集成 | ✅ |
| `REQ-CC-M0-03` | `REQ-M0-03` | Phase 4 支持文档 | ✅ |
| `REQ-CC-M13-01` | `REQ-M13-01` | M13 Copilot Workspace | ✅ |
| `REQ-CC-M14-01` | `REQ-M14-01` | M14 团队标准 | ✅ |
| `REQ-CC-M15-01` | `REQ-M15-01` | M15 知识库总结 | ✅ |
| `REQ-CC-M0-04` | `REQ-M0-04` | Phase 5 支持文档 | ✅ |
| `REQ-CC-M0-01` | `REQ-M0-01` | 统一旧路径引用 | ✅ |

---

## CA — claude-api-journey

暂无正式编号需求。

---

## ANDT — android-testing-demo

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-ANDT-001` | android-testing-demo-view：Login + Todo App，XML Layout + Espresso 自动化测试（TC-001~006） | ✅ |
| `REQ-ANDT-002` | android-testing-demo-compose：Login + Todo App，Jetpack Compose + Compose UI Test（TC-001~006） + Room DB 持久化 + SHA-256 密码哈希（TC-007, TC-009） | ✅ |

---

## AND — android-app

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-AND-001` | android-app 项目初始化：CLAUDE.md + 需求登记 + CI 接入 | ✅ Verified |

---

## DVP — devops-platform-demo

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-DVP-001` | devops-platform-demo：GitHub Actions CI/CD + Docker + Kubernetes + Helm + ArgoCD + Terraform + Trivy + Cypress + Newman 全栈 DevOps 演示 | ✅ |
| `REQ-DVP-002` | Phase 2：AlertManager Slack、Pushgateway、Loki/Promtail、Grafana 仪表盘、Runbook 文档（#45） | ✅ |
| `REQ-DVP-003` | Phase 3：本地 DevSecOps 闭环（本地 registry + Trivy→Prometheus + ArgoCD/Helm，替代 Azure）（#65） | ✅ |
| `REQ-DVP-004` | projects/platform/devops-platform-demo/CLAUDE.md 等过期内容修正（#52） | ✅ |
| `REQ-DVP-005` | Incident / RCA postmortem 模板 + 案例（#54） | ✅ |
| `REQ-DVP-006` | Secrets Manager（LocalStack）+ External Secrets + K8s RBAC（#90） | ✅ |
| `REQ-DVP-007` | Dependabot 依赖与补丁自动化 | ✅ |
| `REQ-DVP-008` | Elastic 集成 / Loki vs Elastic 对比（#105） | ✅ |
| `REQ-DVP-009` | 数据管道 / DB 备份自动化（#106） | ✅ |
| `REQ-DVP-010` | OPA/Kyverno 策略即代码（#101） | ✅ |
| `REQ-DVP-011` | Dev Container 标准化开发环境（#50） | ✅ |
| `REQ-DVP-012` | Node 26 LTS 升级 + Cypress 16 修复 + PR 门禁 E2E（#87） | ✅ |
| `REQ-DVP-013` | `qa-newman` 镜像自维护（上游停更 + alpine 3.18 / Node 16 EOL）（#99） | ✅ |
| `REQ-DVP-014` | DevOps 能力矩阵（能力→证据映射）+ README 同步（#110） | ✅ |
| `REQ-DVP-015` | Alertmanager 按 `team` 路由（qa / infra / platform / security，#113） | ✅ |
| `REQ-DVP-016` | Elastic 最小演示：Elasticsearch + Filebeat（compose）+ 查询测试 | ✅ |
| `REQ-DVP-017` | 网络安全 / 防火墙即代码：SG + NACL（LocalStack）+ Azure NSG 等价 | ✅ |
| `REQ-DVP-018` | 缺陷修复（DVP Bug #7、#8）：Helm NetworkPolicy 无 `from` 规则对任意来源放行 80；HPA 启用时 Deployment 仍固定 `replicas: 1`（均自 REQ-DVP-001 #44） |✅ |
| `REQ-DVP-019` | 缺陷修复（DVP Bug #9、#10）：关闭 Cypress 仍建 `cypress-cache` PVC 致 `helm --wait` 超时；HPA 多副本 + RWO 存储使副本钉在单节点（均自 REQ-DVP-001 #44） |✅ |
| `REQ-DVP-020` | 缺陷修复（DVP Bug #11、#12，#166）：无人处理的 production 审批卡住部署队列；审批人拒绝与部署失败无法区分 |✅ |

---

## ADAS — adas-log-toolchain-lab

> 详细需求见 `projects/data/adas-log-toolchain-lab/docs/requirements/REQUIREMENTS.md`

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-ADAS-01` | ADAS 日志工具链：TS 解析 + 用例生成 + 数据采集 + 场景回放 + 分析看板（#69） | ✅ |
| `REQ-ADAS-02` | PySpark 聚合示例：byRule / byModule → Parquet + CI（Java 17），0.3.0 | ✅ |

## GJB — gjb-dev-standards-lab

> 进度见 `projects/engineering/gjb-dev-standards-lab/README.md`

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-GJB-01` | GJB 软件开发标准学习：6 课笔记 + 每课一份开发侧产出（模板 / 对照表）；6 课全部完成 | ✅ |
| `REQ-GJB-02` | GJB 实践：本仓库规范级自查（12 实践域）+ C 编码门禁示例（clang-tidy + cppcheck + CI） | ✅ |
| `REQ-GJB-03` | GJB 学习资料提升：准确性收口、门禁负向验证、自查落地、文档 CI、覆盖面扩展；T1–T5 全部完成 | ✅ |

---

## AIES — ai-security-evaluation-demo

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-AIES-01` | [本地模型三类模拟用例、输出检查与历史关联复测](../projects/engineering/ai-security-evaluation-demo/README.md) | ✅ |

---

## DAR — dual-agent-dev-review-demo

> 详见 `projects/engineering/dual-agent-dev-review-demo/docs/project-management/requirements.md`

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-DAR-001` | Writer / Reviewer 双 Agent 开发-审查闭环演示：冻结 spec、预跑双报告、Qoder Writer/Reviewer agent 与 Skill（#1070） | ✅ |

---

## LRO — local-rag-ollama

> 详见 `projects/engineering/local-rag-ollama/docs/v3-8d-review-scope.md`、`projects/engineering/local-rag-ollama/docs/v3-8d-review-design.md`、`projects/engineering/local-rag-ollama/docs/v3-8d-review-verification.md`、`projects/engineering/local-rag-ollama/docs/v4-replay-quality-gates-scope.md`、`projects/engineering/local-rag-ollama/docs/v4-replay-quality-gates-design.md`、`projects/engineering/local-rag-ollama/docs/v4-replay-verification.md`、`projects/engineering/local-rag-ollama/docs/v5-security-scope.md`、`projects/engineering/local-rag-ollama/docs/v5-security-threat-model.md`、`projects/engineering/local-rag-ollama/docs/v5-security-design.md`、`projects/engineering/local-rag-ollama/docs/v5-security-verification.md`

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-LRO-01` | V3：8D 程序固定 + 单角色模型非事实措辞（保留）；双角色 reviewer 门禁未通过不推广；人工确认事实记忆与配对评估（Stage 4 完成） | ✅ Stage 5 已合并 PR #208 |
| `REQ-LRO-02` | V4：版本化数据集批量回放、报告趋势/追踪、质量门禁与 CI 阻断；本机模型基准独立（Stage 4 完成） | ✅ Stage 5 已合并 PR #210 |
| `REQ-LRO-03` | V5 安全加固（当前本机版本）：S1 威胁模型、S2 模型/网络隔离、S3 权限/IDOR、S4 提示注入、S5 记忆/审计完整性、S6 输入资源上限、S7 敏感信息/秘密管理 | ✅ Stage 5 已合并 PR #215 |

---

## REPO — 仓库级

| 编号 | 描述 | 状态 |
|------|------|------|
| `REQ-REPO-01` | 仓库卫生：供应商匿名化 + 根 CLAUDE.md 项目列表 + 根 CI 按路径过滤 / concurrency / timeout（#131） | ✅ |
| `REQ-REPO-02` | 需求台账与全局索引一致性：补登已关闭需求 + 重算项目级入口 + 废弃 `DRV` 前缀 | ✅ |
| `REQ-REPO-03` | 缺陷修复（DVP Bug #6）：REQ-DVP-001 / `FR-CICD-011` 门禁与 production 审批从未在仓库设置中生效 → `dvp-pr.yml` 总是触发 + job 内路径判断，`DVP / PR Gate` 设为必需 check；`production` Environment 配审批人 | ✅ |
| `REQ-REPO-04` | 公共仓库敏感标识治理：文档匿名化 + 代码残留清理 + 仓库级检查（`scripts/check_sensitive.py` + CI） | ✅ |
| `REQ-REPO-05` | 项目进展看板：可筛选静态快照（需求台账 / 全局索引 / 模块地图 / 版本路线与学习进度）+ 生成脚本与 Qoder Sites 私有发布 | ✅ |

---

## 新增需求登记流程

1. 确定所属项目前缀（见编号规范 §3）
2. 分配下一个可用序号
3. 在对应项目小节追加一行
4. 更新「统计」表合计
