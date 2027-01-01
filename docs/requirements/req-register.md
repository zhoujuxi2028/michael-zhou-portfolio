# Portfolio 需求台账（Requirements Register）

> **范围：** Portfolio 跨项目需求 + 仓库级（规范、文档体系）需求
> **维护规则：** 状态变化 24h 内同步；Closed 行保留历史，永不删除；新需求同步更新全局索引
> **编号规范：** [../REQUIREMENTS-NUMBERING.md](../REQUIREMENTS-NUMBERING.md)
> **全局索引：** [../REQUIREMENTS-INDEX.md](../REQUIREMENTS-INDEX.md)

---

## 1. 优先级速查

| 级别 | 说明 | 可 Defer? |
|------|------|-----------|
| P1 / Must Have | 核心功能，阻断项目交付 | 仅紧急情况 |
| P2 / Should Have | 重要功能，影响完整性 | ✅ |
| P3 / Could Have | 锦上添花，不阻塞交付 | ✅ |
| P4 / Won't Have | 本阶段不做，直接 Dropped | — |

---

## 2. 需求类型说明

| 类型 | 含义 |
|------|------|
| FR | Functional Requirement 功能需求 |
| NFR | Non-Functional Requirement 非功能需求 |
| CON | Constraint 约束 |
| DEMO | Portfolio Demo / 展示目标 |
| DOC | 文档 / 台账类需求 |
| BUG | 缺陷修复：已交付需求的实际行为与验收 / 文档不符 |

---

## 3. 活跃需求台账（Active Requirements）

| REQ ID | 标题摘要 | 项目 / 范围 | 类型 | 优先级 | 提出日期 | 状态 |
|--------|----------|-------------|------|--------|----------|------|
| _(暂无)_ | | | | | | |

---

## 4. 延期需求（Deferred Requirements）

| REQ ID | 标题摘要 | 优先级 | 延期原因 | 目标日期 |
|--------|----------|--------|----------|---------|
| _(暂无)_ | | | | |

---

## 5. 已关闭需求历史（Closed Requirements）

> Closed 行**永不删除**，供审计追溯。

| REQ ID | 标题摘要 | 项目 / 范围 | 类型 | 优先级 | 关闭日期 | 关联 PR / Commit |
|--------|----------|-------------|------|--------|----------|-----------------|
| REQ-CMP-001 | 电信平台设备信息查询接口 | 已移除项目（CMP 历史记录） | FR | P1 | — | — |
| REQ-EDI-01 | EDI 解析器重构为 parser + schema + validator 分层架构 + pytest 契约测试 | edi-reporting-demo | FR | P1 | 2026-11-03 | #22 |
| REQ-CC-M5-01 | M5 文档生成 — 学习成果 section | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M8-01 | M8 工作流集成 — 实战验证 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M9-01 | M9 调试与脚本 — 实战验证 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M0-02 | Phase 3 支持文档 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M10-01 | M10 API 测试集成 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M11-01 | M11 E2E 测试集成 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M12-01 | M12 性能测试集成 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M0-03 | Phase 4 支持文档 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M13-01 | M13 Copilot Workspace | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M14-01 | M14 团队标准 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M15-01 | M15 知识库总结 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M0-04 | Phase 5 支持文档 | copilot-cli-journey | DEMO | P2 | — | — |
| REQ-CC-M0-01 | 统一旧路径引用 | copilot-cli-journey | NFR | P2 | — | — |
| REQ-AND-001 | android-app 项目初始化：CLAUDE.md + 需求登记 + CI 接入 | android-app | FR | P1 | 2026-11-06 | #25 |
| REQ-DVP-001 | 全栈 DevOps 演示（Phase 1，cicd-demo 迁移） | devops-platform-demo | DEMO | P1 | — | #44 |
| REQ-DVP-002 | Phase 2：告警、日志、指标、文档 | devops-platform-demo | DEMO | P1 | 2026-11-11 | #45 |
| REQ-DVP-011 | Dev Container 标准化开发环境 | devops-platform-demo | NFR | P1 | 2026-11-14 | #50 |
| REQ-DVP-004 | README / CLAUDE.md 过期内容修正 | devops-platform-demo | NFR | P1 | 2026-11-15 | #52 |
| REQ-DVP-005 | Incident / RCA postmortem 模板 + 案例 | devops-platform-demo | DEMO | P2 | 2026-11-15 | #54 |
| REQ-DVP-007 | Dependabot 依赖与补丁自动化 | devops-platform-demo | NFR | P2 | 2026-11-16 | #56 |
| REQ-DVP-003 | Phase 3：本地 DevSecOps 闭环（本地 registry + Trivy→Prometheus，替代 Azure） | devops-platform-demo | FR | P1 | 2026-11-18 | #65 |
| REQ-DVP-012 | Node 26 LTS 升级 + Cypress 16 修复 + PR 门禁 E2E | devops-platform-demo | NFR | P1 | 2026-11-23 | #87 |
| REQ-DVP-006 | Secrets Manager（LocalStack）+ External Secrets + K8s RBAC（替代 Azure Key Vault） | devops-platform-demo | FR | P2 | 2026-11-26 | #90 |
| REQ-DVP-013 | `qa-newman` 镜像自维护（Node 26 + 锁定依赖，Trivy CRITICAL 10 → 0） | devops-platform-demo | NFR | P2 | 2026-11-27 | #99 |
| REQ-DVP-010 | OPA/Kyverno 策略即代码（4 Deny + 1 Audit，CI + 集群准入） | devops-platform-demo | FR | P3 | 2026-11-27 | #101 |
| REQ-DVP-008 | Elastic 集成 / Loki vs Elastic 对比（Loki 实测 + 官方来源） | devops-platform-demo | DEMO | P3 | 2026-11-28 | #105 |
| REQ-DVP-009 | 数据管道 / DB 备份自动化（Postgres → S3 + 恢复演练 + 告警） | devops-platform-demo | FR | P3 | 2026-11-28 | #106 |
| REQ-ANDT-001 | android-testing-demo-view：Login + Todo，XML View + Espresso（TC-001~006） | android-testing-demo-view | DEMO | — | 2026-11-07 | #30 |
| REQ-ANDT-002 | android-testing-demo-compose：Login + Todo，Compose UI Test + Room + SHA-256（TC-001~007、TC-009） | android-testing-demo-compose | DEMO | — | 2026-11-07 | #31、#34 |
| REQ-ADAS-01 | ADAS 日志工具链：TS 解析 + 用例生成 + 数据采集 + 场景回放 + 分析看板，0.2.0（#69） | adas-log-toolchain-lab | DEMO | P1 | 2026-11-21 | #75、#76、#79 |
| REQ-ADAS-02 | PySpark 聚合：byRule / byModule → Parquet + CI（Java 17），0.3.0 | adas-log-toolchain-lab | DEMO | P3 | 2026-11-23 | #80、#81、#85 |
| REQ-DVP-014 | DevOps 能力矩阵（能力 → 证据）+ README 同步 | devops-platform-demo | DOC | P1 | 2026-11-29 | #110、#111 |
| REQ-DVP-015 | Alertmanager 按 `team` 路由 + 模拟 Slack 投递验证（Bug #5） | devops-platform-demo | FR | P2 | 2026-11-29 | #113、#114 |
| REQ-DVP-017 | 网络安全 / 防火墙即代码：SG + NACL（LocalStack）+ Azure NSG 等价 | devops-platform-demo | FR | P2 | 2026-11-30 | #118 |
| REQ-DVP-016 | Elastic 最小演示：Elasticsearch + Filebeat（compose）+ 查询测试 | devops-platform-demo | DEMO | P3 | 2026-11-30 | #119 |
| REQ-REPO-01 | 仓库卫生：供应商匿名化 + 根 CLAUDE.md 同步 + 根 CI 路径过滤 / concurrency / timeout | 仓库级 | NFR | P2 | 2026-12-03 | #131、#132 |
| REQ-REPO-02 | 需求台账与全局索引一致性：补登已关闭需求 + 重算项目级入口 + 废弃 `DRV` 前缀 | 仓库级 | DOC | P3 | 2026-12-04 | #134、REPO-03 收尾 PR |
| REQ-REPO-03 | 缺陷修复（DVP Bug #6）：`dvp-pr.yml` 总是触发 + `changes` 判定，`DVP / PR Gate` 设为 Ruleset 必需 check；`production` Environment 配审批人 | 仓库级 | BUG | P2 | 2026-12-05 | #137、#138、#139、探针 #140–#142 |
| REQ-DVP-018 | 缺陷修复（DVP Bug #7、#8）：Helm NetworkPolicy 无 `from` 规则对任意来源放行 80；HPA 启用时 Deployment 仍固定 `replicas: 1`（均自 REQ-DVP-001 #44） | devops-platform-demo | BUG | P2 | 2026-12-07 | #155 |
| REQ-GJB-01 | GJB 软件开发标准学习：6 课笔记 + 每课开发侧产出（SRS/SDD 骨架、实践域速查、规则工具映射） | gjb-dev-standards-lab | DOC | P3 | 2026-12-06 | #144、#146、#147、#148 |
| REQ-GJB-02 | GJB 实践：仓库规范级自查（12 实践域）+ C 编码门禁示例（clang-tidy + cppcheck + CI） | gjb-dev-standards-lab | DOC | P3 | 2026-12-06 | #149 |
| REQ-GJB-03 | GJB 学习资料提升：准确性收口、门禁负向验证、自查落地、文档 CI、覆盖面扩展 | gjb-dev-standards-lab | DOC | P2 | 2026-12-07 | #150–#158 |
| REQ-REPO-04 | 公共仓库敏感标识治理：文档匿名化 + 代码残留清理 + 仓库级检查（`scripts/check_sensitive.py` + CI） | 仓库级 | DOC | P2 | 2026-12-07 | #159、#160 |
| REQ-DVP-019 | 缺陷修复（DVP Bug #9、#10）：关闭 Cypress 仍建 `cypress-cache` PVC 致 `helm --wait` 超时；HPA 多副本 + RWO 存储使副本钉在单节点（均自 REQ-DVP-001 #44） | devops-platform-demo | BUG | P2 | 2026-12-08 | #164 |
| REQ-DVP-020 | 缺陷修复（DVP Bug #11、#12，#166）：无人处理的 production 审批卡住部署队列；审批人拒绝与部署失败无法区分 | devops-platform-demo | BUG | P2 | 2026-12-08 | #167 |
| REQ-AIES-01 | 知识库助手安全评估与关联复测 | ai-security-evaluation-demo | DEMO | P2 | 2026-12-28 | [实测对比](../../projects/engineering/ai-security-evaluation-demo/comparison.md) |
| REQ-DAR-001 | Writer / Reviewer 双 Agent 开发-审查闭环演示：冻结 spec、预跑双报告、Qoder agent/skill 资产 | dual-agent-dev-review-demo | DEMO | P2 | 2026-12-16 | #171–#176、#184–#185 |
| REQ-REPO-05 | 项目进展看板：可筛选静态快照（需求台账 / 全局索引 / 模块地图 / 版本路线与学习进度）+ 生成脚本与 Qoder Sites 私有发布 | 仓库级 | DEMO | P2 | 2027-01-01 | #217 |

---

## 6. 已废弃需求（Dropped Requirements）

> Dropped 行**永不删除**，记录决策原因。

| REQ ID | 标题摘要 | 类型 | 优先级 | Dropped 日期 | 原因 |
|--------|----------|------|--------|-------------|------|
| _(暂无)_ | | | | | |

---

## 7. 项目级需求入口

| 项目前缀 | 项目路径 | 活跃数 | 最近关闭 |
|---------|---------|-------|---------|
| `EDI` | `projects/data/edi-reporting-demo/` | 0 | 2026-11-03 |
| `CC` | `docs/copilot-cli-journey/` | 0 | — |
| `CA` | `docs/claude-api-journey/` | 0 | — |
| `AND` | `projects/android/android-app/` | 0 | 2026-11-06 |
| `ANDT` | `android-testing-demo-*/` | 0 | 2026-11-07 |
| `DVP` | `projects/platform/devops-platform-demo/` | 0 | 2026-12-07 |
| `ADAS` | `projects/data/adas-log-toolchain-lab/` | 0 | 2026-11-23 |
| `GJB` | `projects/engineering/gjb-dev-standards-lab/` | 0 | 2026-12-07 |
| `AIES` | `projects/engineering/ai-security-evaluation-demo/` | 0 | 2026-12-28 |
| `DAR` | `projects/engineering/dual-agent-dev-review-demo/` | 0 | 2026-12-16 |
| `REPO` | 仓库根目录 | 0 | 2027-01-01 |

---

## 8. 变更日志（Changelog）

| 日期 | 操作 | 内容 | 操作人 |
|------|------|------|--------|
| 2027-01-01 | 新增并关闭 | 登记 REQ-REPO-05 Done：progress-dashboard 可筛选进展看板（静态快照 + 生成脚本 + Qoder Sites 私有发布，#217）；§7 REPO 最近关闭更新为 2027-01-01 | Michael Zhou |
| 2026-12-28 | 新增并关闭 | 登记 REQ-AIES-01，新增 AIES 前缀 | Codex |
| 2026-12-25 | 移除 / 归档 | 移除 `cloud-monitoring-platform` 项目；保留 `REQ-CMP-001` 历史记录并停用 CMP 前缀 | Copilot |
| 2026-12-18 | 新增并关闭 | 登记 REQ-DAR-001 Done：Writer / Reviewer 双 Agent 开发-审查闭环演示（冻结 spec、预跑双报告、Qoder agent/skill 资产）；新增项目前缀 `DAR`；根 `CLAUDE.md` 补端口 3035、`REQUIREMENTS-INDEX` 补 DAR 小节 | Michael Zhou |
| 2026-12-08 | 关闭 | REQ-DVP-020 Done：Bug #11 production 独立 job 级并发组 + `cancel-in-progress`（新提交取代旧待审批）、Bug #12 summary 读取 approvals 区分 `rejected` / `superseded` / `failure` 且拒绝不告警；production 部署分支限制为仅 `main`；GitHub 实测 run 6 次（#167，closes #166） | Michael Zhou |
| 2026-12-08 | 新增 | 登记 REQ-DVP-020（BUG，In Progress）：Bug #11 workflow 级串行使无人审批卡住部署队列（run 47803347275 等待 15.5h）、Bug #12 Reject 显示为 failure 且会误告警；附带 production 无部署分支限制（#166） | Michael Zhou |
| 2026-12-08 | 关闭 | REQ-DVP-019 Done：Bug #9 `cypress-cache` PVC / NOTES 跟随开关、Bug #10 生产 RWX + 多副本非 RWX 渲染守卫；`test-helm-production-safety.sh` 25/25（NOTES 改为无集群渲染并加非空守卫）；k3d 实测 `--wait` 13s `deployed`；TROUBLESHOOTING 改按 k3s 进程判断节点故障（#164） | Michael Zhou |
| 2026-12-08 | 新增 | 登记 REQ-DVP-019（BUG，In Progress）：学习模块 5 在 k3d 实测发现 Bug #9 未启用的 Cypress 留下 Pending PVC、Bug #10 HPA + RWO 副本钉在单节点；同时修正 TROUBLESHOOTING 节点恢复判断 | Michael Zhou |
| 2026-12-07 | 关闭 | REQ-REPO-04 Done：仓库级敏感标识检查（`scripts/check_sensitive.py` + CI）+ 代码残留清理（中性包名、供应商/平台文本替换）（#159、#160） | Michael Zhou |
| 2026-12-07 | 变更 | 新增仓库级敏感标识扫描与 workflow；代码包改为中性包名，清理注释/文档中的供应商缩写与平台名（#160） | Michael Zhou |
| 2026-12-07 | 变更 | 公共文档匿名化：3 个平台/供应商名称 → Vendor A/B/C 占位（cloud-monitoring 4 份文档，#159） | Michael Zhou |
| 2026-12-07 | 新增 | 登记 REQ-REPO-04（Deferred）：仓库级敏感词/平台名检查与代码残留清理；阶段 1 文档匿名化已完成 | Michael Zhou |
| 2026-12-07 | 关闭 | REQ-GJB-03 Done：T1–T5 全部完成（#150–#158）——准确性收口、门禁负向验证、度量基线、文档 CI、术语表与学习路径 | Michael Zhou |
| 2026-12-07 | 变更 | REQ-GJB-03 T5 完成：术语表 63 条 + 学习路径（三条路径 / 单课时长 / 复习节奏）+ 9 个标准专题评估（#158） | Michael Zhou |
| 2026-12-07 | 变更 | REQ-GJB-03 T4 完成：文档 CI `check_docs.py` + `gjb-docs.yml`（链接/锚点、表格、编号、敏感词、待核对统计；21 个单元测试） | Michael Zhou |
| 2026-12-07 | 关闭 | REQ-DVP-018 Done：Bug #7 NetworkPolicy 仅放行 ingress-nginx（空列表拒绝全部入站）、Bug #8 HPA 启用时不输出 replicas；`test-helm-production-safety.sh` RED 7/10 → GREEN 10/10，进入 PR 门禁（#155） | Michael Zhou |
| 2026-12-07 | 新增 | 登记 REQ-DVP-018（BUG，In Progress）：学习模块 4 渲染对比发现 Bug #7 NetworkPolicy 放行任意来源、Bug #8 HPA 与固定 replicas 冲突 | Michael Zhou |
| 2026-12-07 | 变更 | REQ-GJB-03 T3 完成：度量计划模板 + 2026-12 首月基线（PR 中位 0.24h、测试 475 例、CI 返工率 11%），自查报告更新（#154） | Michael Zhou |
| 2026-12-06 | 变更 | REQ-GJB-03 T2 补充：零除 / gets 样例 + C++ Counter 示例（17/17）；第 6 课更正浮点相等覆盖结论；核对表重号 V21 → V22 | Michael Zhou |
| 2026-12-06 | 变更 | REQ-GJB-03 T2 完成：门禁负向验证——10 个违规样例 + `test-gate.sh`（15/15，CI 接入），补 `-Wfloat-equal -Wswitch-default` 两项漏洞 | Michael Zhou |
| 2026-12-06 | 变更 | REQ-GJB-03 T1 完成：补齐第 2 课 §5（438C 差异）、新增结论核对表 V01–V20，笔记"待核对"改为核对表引用（#151） | Michael Zhou |
| 2026-12-06 | 新增 | 登记 REQ-GJB-03（In Progress）：GJB 学习资料提升计划——准确性收口、门禁负向验证、自查落地、文档 CI、覆盖面扩展；§7 GJB 活跃数 0 → 1 | Michael Zhou |
| 2026-12-06 | 新增并关闭 | REQ-GJB-02 Done：仓库规范级自查（12 实践域，结论 2 满足 / 9 部分 / 1 剪裁）+ C 编码门禁示例（严格编译 + 单测 + cppcheck + clang-tidy + CI，#149） | Michael Zhou |
| 2026-12-06 | 关闭 | REQ-GJB-01 Done：第 6 课编码规范（GJB 8114）+ 规则 ↔ 工具映射（#148）；6 课笔记 + 5 份模板全部交付（第 1、3 课产出在笔记内） | Michael Zhou |
| 2026-12-06 | 新增 | REQ-GJB-01 第 5 课：GJB 5000A/B 能力成熟度 + 实践域速查表（#147）；含 A→B 映射、评价证据链与规范级自查 | Michael Zhou |
| 2026-12-06 | 新增 | REQ-GJB-01 第 4 课：SRS/SDD 写法 + 两份骨架（#146）；补充需求六要素、D/T/A/I 判定、双向追溯与 438C 差异 | Michael Zhou |
| 2026-12-06 | 变更 | REQ-GJB-01 保持 In Progress：第 1–3 课 + 剪裁示例 + ADAS SRS 验证方法/追溯已随 PR #144 合并；当时剩余第 4–6 课，第 4 课随后完成（见上条） | Michael Zhou |
| 2026-12-05 | 新增 | 登记 REQ-GJB-01（In Progress）：新增项目前缀 `GJB`；§7 补 GJB 行 | Michael Zhou |
| 2026-12-05 | 关闭 | REQ-REPO-03 Done：Bug #6 修复——#139 workflow 改造 + Ruleset 必需 check `DVP / PR Gate` + `production` reviewer；探针 #141 `UNSTABLE` → `BLOCKED`，#140 / #142 `CLEAN`。REQ-REPO-02 Done（#134 已于 2026-12-04 合并） | Michael Zhou |
| 2026-12-05 | 变更 | REQ-REPO-03 类型 NFR → BUG：确认为 REQ-DVP-001（#44）配置遗漏，关联 DVP Bug #6；§2 新增 `BUG` 类型 | Michael Zhou |
| 2026-12-05 | 新增 | 登记 REQ-REPO-03（In Progress，Stage 1）：README 声称的必需 check / 审批与 Ruleset 实际不符 | Michael Zhou |
| 2026-12-03 | 新增 / 补登 | 登记 REQ-REPO-02（In Progress）；§5 补登 9 条已关闭需求（ANDT-001/002、ADAS-01/02、DVP-014~017、REPO-01）；§7 重算活跃数、加 `REPO`、删 `DRV`；§2 新增 `DOC` 类型 | Michael Zhou |
| 2026-12-03 | 关闭 | REQ-REPO-01 Done：供应商匿名化 + 根 CLAUDE.md 同步 + 根 CI 路径过滤 / concurrency / timeout（含 android-instrumentation 门控；#131） | Michael Zhou |
| 2026-11-28 | 关闭 | REQ-DVP-009 Done：Postgres → S3 备份 + 恢复演练 + 告警（测试 165 项通过，terraform test 3/3；#106） | Michael Zhou |
| 2026-11-28 | 关闭 | REQ-DVP-008 Done：Loki vs Elastic 对比文档（Loki 实测 116Mi / 5 查询；Elastic 未部署；#105） | Michael Zhou |
| 2026-11-27 | 关闭 | REQ-DVP-010 Done：Kyverno 策略即代码（4 Deny + 1 Audit，CI + k3d 准入，verify 23/23；#101） | Michael Zhou |
| 2026-11-27 | 关闭 | REQ-DVP-013 Done：newman 镜像自维护（Node 26 + 锁定依赖，CRITICAL 10 → 0；含 Helm collection 挂载修复，CI 全绿 #99） | Michael Zhou |
| 2026-11-26 | 变更 | REQ-DVP-013 改名「镜像自维护」→ In Progress；REQ-DVP-008/009/010 完成可行性复评并补设计 spec（已评审） | Michael Zhou |
| 2026-11-26 | 关闭 | REQ-DVP-006 Done：LocalStack Secrets Manager + ESO + K8s RBAC，本地 e2e 验收 4/4（#90） | Michael Zhou |
| 2026-11-24 | 新增 | 登记 REQ-REPO-01（In Progress）；新增项目前缀 `REPO`；编号规范补 `ANDT` | Michael Zhou |
| 2026-11-23 | 关闭 | REQ-DVP-012 Done：Node 26 LTS + Cypress 16 + PR 门禁 E2E（#87） | Michael Zhou |
| 2026-11-23 | 新增 | 补登 REQ-ADAS-02 Done：PySpark 聚合，0.3.0（#85） | Michael Zhou |
| 2026-11-23 | 新增 | 登记 REQ-DVP-012（In Progress）、REQ-DVP-013（Open，拆自 012） | Michael Zhou |
| 2026-11-20 | 新增 | 登记 REQ-ADAS-01（#69）；新增项目前缀 `ADAS`；§7 补 ADAS 行 | Michael Zhou |
| 2026-11-18 | 关闭 | REQ-DVP-003 Done：本地 DevSecOps 闭环（#65） | Michael Zhou |
| 2026-11-18 | 变更 | REQ-DVP-003 由 Azure 集成改为本地 DevSecOps 闭环（Azure 订阅到期） | Michael Zhou |
| 2026-11-16 | 关闭 | REQ-DVP-007 Done：Dependabot 依赖与补丁自动化（#56） | Michael Zhou |
| 2026-11-15 | 关闭 | REQ-DVP-005 Done：Incident / RCA postmortem 模板 + 案例（#54） | Michael Zhou |
| 2026-11-15 | 关闭 | REQ-DVP-004 Done：README / CLAUDE.md 过期内容修正（#52） | Michael Zhou |
| 2026-11-14 | 关闭 | REQ-DVP-011 Done：Dev Container 标准化开发环境（#50） | Michael Zhou |
| 2026-11-12 | 新增 | 登记 REQ-DVP-003~011（来源：技能差距分析）；补登已关闭的 REQ-DVP-001/002；§7 补 ANDT、DVP 行 | Michael Zhou |
| 2026-11-06 | 关闭 | REQ-AND-001 Verified：android-app 初始化完成，真机测试通过（Vivo Folder） | Michael Zhou |
| 2026-11-05 | 初始化 | 创建 Portfolio 需求台账，迁移历史需求（REQ-CMP-001、REQ-EDI-01、REQ-CC-* × 13）；登记 REQ-AND-001 | Michael Zhou |
