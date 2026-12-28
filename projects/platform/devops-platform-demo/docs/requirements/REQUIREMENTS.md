# devops-platform-demo — Requirements

> 历史细项沿用 `FR-CICD-*` / `NFR-CICD-*` 编号（不改写），归属 `REQ-DVP-001`/`002`。

## 功能需求（历史）

| ID | 描述 | 优先级 | 所属 REQ |
|----|------|--------|----------|
| FR-CICD-001 | Terraform IaC（S3, DynamoDB, 3 环境） | P0 | REQ-DVP-001 |
| FR-CICD-002 | Kubernetes 编排（k3d, 3 节点） | P0 | REQ-DVP-001 |
| FR-CICD-003 | ArgoCD GitOps（dev 自动/staging 手动同步） | P0 | REQ-DVP-001 |
| FR-CICD-004 | Helm Charts 版本化部署 | P0 | REQ-DVP-001 |
| FR-CICD-005 | Trivy 4 层安全扫描（fs/Docker/IaC/dep） | P0 | REQ-DVP-001 |
| FR-CICD-006 | Prometheus + Grafana 监控（14 面板） | P1 | REQ-DVP-001 |
| FR-CICD-007 | AlertManager + Slack 告警 | P1 | REQ-DVP-002 |
| FR-CICD-008 | npm audit 依赖检查 | P1 | REQ-DVP-001 |
| FR-CICD-009 | Cypress E2E 测试（16 测试） | P1 | REQ-DVP-001 |
| FR-CICD-010 | Newman API 测试（18 断言） | P1 | REQ-DVP-001 |
| FR-CICD-011 | GitHub Actions PR 门禁 + 部署流水线 | P0 | REQ-DVP-001 |
| FR-CICD-012 | Docker Compose 容器化测试执行 | P1 | REQ-DVP-001 |
| FR-CICD-013 | Pushgateway 构建/测试/部署指标 | P2 | REQ-DVP-002 |
| FR-CICD-014 | Loki + Promtail 日志聚合 | P2 | REQ-DVP-002 |
| FR-CICD-015 | Localstack 本地 AWS 模拟 | P2 | REQ-DVP-001 |

## 非功能需求（历史）

| ID | 类别 | 要求 | 所属 REQ |
|----|------|------|----------|
| NFR-CICD-001 | CI | PR gate + deploy pipeline + Terraform CI | REQ-DVP-001 |
| NFR-CICD-002 | 安全 | Trivy SARIF → GitHub Security | REQ-DVP-001 |
| NFR-CICD-003 | 恢复 | ArgoCD 自愈功能 | REQ-DVP-001 |

## REQ 级需求总览

> 可行性评估日期 2026-11-12。本机：Intel i5 4C / 16 GB；容器运行时 **OrbStack 2.2.5**（VM 上限 8 GB / 8 CPU，可调至 ~12 GB），k3d 集群 `portfolio-dev` 运行于其上；docker、k3d、kubectl、helm、terraform、az 已装；`az` 已登录 Azure Pass Sponsorship（Enabled）。

| REQ ID | 标题 | 类型 | 优先级 | 可行性 | 依赖 | 状态 |
|--------|------|------|--------|--------|------|------|
| `REQ-DVP-001` | 全栈 DevOps 演示（Phase 1） | DEMO | P1 | — | — | ✅ Done |
| `REQ-DVP-002` | Phase 2：告警、日志、指标、文档 | DEMO | P1 | 100% | 001 | ✅ Done（PR #45） |
| `REQ-DVP-003` | Phase 3：本地 DevSecOps 闭环（本地 registry + Trivy→Prometheus，替代 Azure） | FR | P1 | — | 002 | ✅ Done（PR #65） |
| `REQ-DVP-004` | README / CLAUDE.md 过期内容修正 | NFR | P1 | 100% | — | ✅ Done |
| `REQ-DVP-005` | Incident / RCA postmortem 模板 + 案例 | DEMO | P2 | 95% | — | ✅ Done |
| `REQ-DVP-006` | Secrets Manager（LocalStack）+ External Secrets + K8s RBAC（替代 Azure Key Vault） | FR | P2 | 100% | 003 | ✅ Done（PR #90） |
| `REQ-DVP-007` | Dependabot 依赖与补丁自动化 | NFR | P2 | 95% | — | ✅ Done（PR #56） |
| `REQ-DVP-008` | Elastic 集成 / Loki vs Elastic 对比 | DEMO | P3 | 100%（文档） | — | ✅ Done（PR #105） |
| `REQ-DVP-009` | 数据管道 / DB 备份自动化 | FR | P3 | 100% | 006 | ✅ Done（PR #106） |
| `REQ-DVP-010` | OPA/Kyverno 策略即代码 | FR | P3 | 100% | 013 | ✅ Done（PR #101） |
| `REQ-DVP-011` | Dev Container 标准化开发环境 | NFR | P1 | 95% | — | ✅ Done |
| `REQ-DVP-012` | Node 26 LTS 升级 + Cypress 16 修复 + PR 门禁 E2E | NFR | P1 | 100% | 011 | ✅ Done（PR #87） |
| `REQ-DVP-013` | `qa-newman` 镜像自维护（上游停更 + alpine 3.18 / Node 16 EOL） | NFR | P2 | 100% | — | ✅ Done（PR #99） |
| `REQ-DVP-014` | DevOps 能力矩阵 + README 同步 | DOC | P1 | 100% | 001–013 | ✅ Done（PR #110） |
| `REQ-DVP-015` | Alertmanager 按 `team` 路由（Bug #5，#112） | FR | P2 | 100% | 002, 006 | ✅ Done（PR #113 + 模拟投递） |
| `REQ-DVP-016` | Elastic 最小演示（ES + Filebeat，compose） | DEMO | P3 | 100% | 008 | ✅ Done |
| `REQ-DVP-017` | 网络安全 / 防火墙即代码（SG + NACL + Azure NSG） | FR | P2 | 100% | 001 | ✅ Done |

**整体风险：** k3d 同时运行 Prometheus 栈 + Loki + ArgoCD + Kyverno + Postgres（+ Elastic）约 8–12 GB，超出 OrbStack 8 GB 上限 → 按 REQ 分开演示、不用的组件缩到 0；必要时调高 `memory_mib`（宿主机仅剩 ~4 GB）或改用 Azure VM。

**建议实施顺序：** 011 → 004 → 005 / 007 → 003 → 006 → 010 / 009 → 008（011 先行，后续 REQ 均在统一环境中开发）。

---

### REQ-DVP-002 — Phase 2：告警、日志、指标、文档 ✅

已完成（PR #45，2026-11-11 合并）：AlertManager Slack receiver、deploy 失败通知、Pushgateway/Loki/Promtail、2 个新 Grafana 仪表盘、Helm chart README、ALERT-RUNBOOK / PIPELINE-GUIDE / HELM-CHART-GUIDE。详见 [PHASE-2-COMPLETION.md](../project-management/PHASE-2-COMPLETION.md)（位于 origin/main）。

### REQ-DVP-003 — Phase 3：本地 DevSecOps 闭环 ✅

已完成（PR #65，2026-11-18 合并）。原 Azure 方案（ACR + azurerm + Blob）因 Azure Pass Sponsorship 订阅到期改为本地等价方案，原设计保留于 [2026-11-11-devops-phase3-azure-design.md](../../../../../docs/superpowers/specs/2026-11-11-devops-phase3-azure-design.md)。指南：[LOCAL-DEVSECOPS.md](../guides/LOCAL-DEVSECOPS.md)。

**User Story:** As a DevOps engineer, I want images pushed to a registry, scanned by Trivy, and their vulnerability counts tracked in Prometheus/Grafana, so that supply-chain risk is visible and alertable.

| ID | 描述 |
|----|------|
| FR-DVP-003-01 | 本地 `registry:2`（`docker-compose.registry.yml`，替代 ACR） |
| FR-DVP-003-02 | `scripts/push-trivy-metrics.sh`：Trivy JSON → Pushgateway（`trivy_vulnerabilities_total` / `trivy_last_scan_timestamp`） |
| FR-DVP-003-03 | Helm `values-registry.yaml` + `imagePullSecrets`，从 registry 拉取镜像 |
| FR-DVP-003-04 | `security-overview` 仪表盘 + `security-alerts` 告警规则（CRITICAL / HIGH / 过期扫描） |
| FR-DVP-003-05 | `demo/local-devsecops-demo.sh` 端到端脚本 |

**验收标准：**
- [x] build → push 本地 registry → Trivy 扫描 → 指标进入 Pushgateway（2026-11-18 本地运行验证）
- [x] 仪表盘与告警规则引用的指标名与脚本输出一致
- [x] `helm lint` / `helm template` 通过（含 `values-registry.yaml`）
- [ ] Prometheus/Grafana 端到端可视化与 Helm 从 registry 部署（需 monitoring 栈，未做运行时验证）

### REQ-DVP-004 — README / CLAUDE.md 过期内容修正 ✅

已完成（PR #52，2026-11-15 合并）：CLAUDE.md workflow 名改为 `dvp-*.yml`；README 新增 Project Status（Phase 1/2/Dev Container ✅、Phase 3 🔲 Planned）并刷新 Follow-up Work；`cicd-demo` 路径全部替换为 `devops-platform-demo`（历史文档除外）；重写 3 个 workflow 指南。

**User Story:** As a reviewer, I want the docs to match the actual state of the project, so that I can trust what the portfolio claims.

| ID | 描述 |
|----|------|
| FR-DVP-004-01 | README：rebase 到 origin/main（#46 已重写）后复核，补 Phase 3 状态 |
| FR-DVP-004-02 | `projects/platform/devops-platform-demo/CLAUDE.md`：workflow 文件名改为 `dvp-pr.yml` / `dvp-deploy.yml` / `dvp-terraform.yml` |
| FR-DVP-004-03 | 文档中失效链接/路径（如 `cicd-demo/**`）检查与修正 |

**验收标准：**
- [x] README、CLAUDE.md 中所有 workflow 名与 `.github/workflows/` 一致
- [x] 无 `cicd-demo` 残留路径（历史文档除外）

**可行性 100%：** 纯文档改动。

### REQ-DVP-005 — Incident / RCA postmortem ✅

已完成（PR #54，2026-11-15 合并）：新增 `docs/incidents/POSTMORTEM-TEMPLATE.md` 与基于真实 bug（Cypress SIGKILL）的案例 `POSTMORTEM-2026-02-21-cypress-sigkill.md`，并将 ALERT-RUNBOOK 的 `TestJobFailed` 告警链接到案例。

**User Story:** As an on-call engineer, I want a standard postmortem template with a worked example, so that incidents are analysed consistently and lessons are shared.

| ID | 描述 |
|----|------|
| FR-DVP-005-01 | `docs/incidents/POSTMORTEM-TEMPLATE.md`（时间线、影响、5 Whys、行动项） |
| FR-DVP-005-02 | 基于 `BUG-FIX-LOG-2026-02-21.md` 真实问题编写 1 份 postmortem |
| FR-DVP-005-03 | ALERT-RUNBOOK 中告警链接到对应排查步骤与 postmortem |

**验收标准：**
- [x] 模板 + 1 个完整案例，行动项可追溯到 commit/PR

**可行性 95%：** 已有真实 bug 素材。风险仅在于案例的深度。

### REQ-DVP-006 — Secrets Manager + External Secrets + RBAC ✅

已完成（PR #90，2026-11-26 合并）：LocalStack Secrets Manager（Terraform）、ESO 2.15.0 同步 registry pull secret 与 Slack webhook、Helm 最小权限 SA/Role/RoleBinding、`install-eso.sh` / `verify-rbac.sh` / `verify-secret-rotation.sh`、PR 门禁渲染测试。指南：[SECRETS-RBAC.md](../guides/SECRETS-RBAC.md)。

原 Azure Key Vault 方案因订阅到期改为 LocalStack Secrets Manager（同 003）。设计：[2026-11-24-dvp-006-secrets-rbac-design.md](../../../../../docs/superpowers/specs/2026-11-24-dvp-006-secrets-rbac-design.md)。

**User Story:** As a security owner, I want secrets sourced from a secrets manager and cluster access scoped by RBAC, so that no credentials live in Git and access follows least privilege.

| ID | 描述 |
|----|------|
| FR-DVP-006-01 | Terraform 在 LocalStack Secrets Manager 创建 registry 凭据、Slack webhook（值来自 `sensitive` 变量） |
| FR-DVP-006-02 | k3d 安装 External Secrets Operator（自定义 endpoint），`ExternalSecret` 同步到 K8s Secret；registry 凭据接入 `imagePullSecrets` |
| FR-DVP-006-03 | Helm chart 增加 ServiceAccount + Role/RoleBinding（最小权限，无通配符） |
| ~~FR-DVP-006-04~~ | ~~CI 使用 OIDC 替代长期 secret~~ — 移出范围（需真实云账号），仅文档给出 GitHub → AWS IAM OIDC 示例 |

**验收标准：**
- [x] 仓库与 values 文件中无明文凭据（Trivy secret scan 0 findings）
- [x] 轮换 Secrets Manager secret 后 60s 内 K8s Secret 自动更新（实测 10s）
- [x] `scripts/verify-rbac.sh` 越权操作断言均为 `no`（9/9）

**可行性 90%：** ESO 官方支持 `AWS_SECRETSMANAGER_ENDPOINT`。本地 ESO 用静态凭据引导（演示折中，真实 AWS 用 IRSA）；风险：OrbStack 下 `host.k3d.internal` 解析。

### REQ-DVP-007 — Dependabot 补丁自动化

**User Story:** As a maintainer, I want dependency and base-image updates proposed automatically, so that known vulnerabilities are patched on a predictable cadence.

| ID | 描述 |
|----|------|
| FR-DVP-007-01 | `.github/dependabot.yml`：npm、Docker、GitHub Actions、Terraform 四类生态 |
| FR-DVP-007-02 | 按周分组更新，限制 open PR 数 |
| FR-DVP-007-03 | 文档：补丁策略（严重度 SLA：CRITICAL 7 天 / HIGH 30 天） |
| FR-DVP-007-04 | Node 运行时多文件联动升级：`DVP / Node Upgrade` workflow + `scripts/update-node-version.sh`（Dependabot Docker 忽略 `node`） |

**验收标准：**
- [x] Dependabot 生成 PR 并通过 `dvp-pr.yml` 门禁
- [x] 补丁策略文档与 Trivy 门禁阈值一致
- [x] Node 版本在 Dockerfile / `.nvmrc` / Dev Container / 文档中保持一致（`test-node-version-sync.sh`）

**可行性 95%：** GitHub 原生功能。风险：PR 噪音，可通过分组控制。

### REQ-DVP-008 — Elastic 集成 / Loki vs Elastic 对比

**User Story:** As a platform engineer, I want to understand the trade-offs between Loki and Elastic, so that I can pick a logging stack that fits an enterprise environment like SCOM/Elastic.

| ID | 描述 |
|----|------|
| FR-DVP-008-01 | 对比文档：架构、索引模型、资源占用、成本、查询语言（LogQL vs KQL） |
| FR-DVP-008-02 | 可选：`docker-compose.elastic.yml` 单节点 Elasticsearch + Filebeat + Kibana，按需启动（**不在本 REQ**；2026-11-28 用户决定，未执行） |

**验收标准：**
- [x] 对比文档完成（`docs/guides/LOGGING-LOKI-VS-ELASTIC.md`）
- 可选 Kibana 检索：**不在本 REQ**（2026-11-28 用户决定，未执行）

**可行性 100%（2026-11-28 完成）：** 文档 100%；Loki 实测（116Mi、5 个 LogQL 查询、retention 1w）；Elastic 未部署，引用官方来源。原“部署 50%”降为可选，不在本 REQ。

**设计：** [2026-11-26-dvp-008-loki-vs-elastic-design.md](../../../../../docs/superpowers/specs/2026-11-26-dvp-008-loki-vs-elastic-design.md)

### REQ-DVP-009 — 数据管道 / DB 备份自动化

**User Story:** As a DevOps engineer, I want automated DB backup and restore verification, so that data pipelines are recoverable and auditable.

| ID | 描述 |
|----|------|
| FR-DVP-009-01 | K8s CronJob 定时 `pg_dump` PostgreSQL 16 至 LocalStack S3；凭据经 ESO 同步（复用 REQ-DVP-006） |
| FR-DVP-009-02 | 备份保留策略（按天数清理）：由备份脚本执行（LocalStack 不执行 lifecycle 过期）；Terraform lifecycle rule 仅用于真实 AWS |
| FR-DVP-009-03 | 恢复演练 Job：restore 至临时实例 + 按 manifest（行数 + sha256）校验 |
| FR-DVP-009-04 | 备份成功/失败、耗时指标推送 Pushgateway；`BackupFailed` / `BackupStale` 告警 |

**验收标准：**
- [x] CronJob / 脚本生成备份与 manifest（k3d e2e 2026-11-28 通过：`20261128T072953Z`）
- [x] 恢复演练脚本：sha256 + 行数校验（k3d e2e：`PASS restore drill: 2 tables match manifest`）
- [x] `BackupFailed` / `BackupStale` 规则 Promtool 验证；Pushgateway 指标与故障注入实测通过；Grafana 面板已入库（完整监控栈 e2e 未执行）

**可行性 100%（2026-11-28 完成，含 e2e）：** 13 个 commit；retention 39、scripts 79、manifests 47 项测试通过；`terraform test` 3/3；k3d e2e 覆盖备份、恢复、保留、调度、指标、故障注入与明文扫描；Trivy config 0 发现。Step 9（完整监控栈）为可选，未执行。原 spike：`pg_dump -Fc` / `pg_restore` 10 万行验证通过；LocalStack 3.8 lifecycle 不执行过期删除。

**设计：** [2026-11-26-dvp-009-db-backup-design.md](../../../../../docs/superpowers/specs/2026-11-26-dvp-009-db-backup-design.md)

### REQ-DVP-010 — OPA/Kyverno 策略即代码

**User Story:** As a platform owner, I want cluster admission policies enforced as code, so that non-compliant workloads are blocked before deployment.

| ID | 描述 |
|----|------|
| FR-DVP-010-01 | k3d 集群安装 Kyverno 1.20（Helm chart 3.10.0；admission + reports controller 各 1 副本，内存上限合计 ≤ 600Mi；排除 kube-system / kyverno / monitoring / external-secrets） |
| FR-DVP-010-02 | ValidatingPolicy 策略集：Deny —— 禁止 `latest`/无 tag、必须 cpu+memory limits、禁止 privileged、镜像仓库白名单；Audit —— runAsNonRoot |
| FR-DVP-010-03 | PR CI `policy-check` job：`kyverno test`（good/bad fixture）+ `kyverno apply enforce/` 校验 4 份 values 渲染 + canary（注入违规必须失败），违规阻断 PR |
| FR-DVP-010-04 | `kyverno_validating_policy_results_total` 经 ServiceMonitor 接入 Prometheus，Grafana “Policy Compliance” 面板 |

**验收标准：**
- [x] 部署违规 manifest 被 admission 拒绝（`verify-kyverno.sh` 23/23）
- [x] PR 中违规 Helm 变更导致 CI 失败（`policy-check` canary 每轮注入 3 类违规）
- [x] `kyverno_validating_policy_results_total{result="fail"}` 已导出；ServiceMonitor / 面板静态断言通过（监控全栈实机截图待补）

**可行性 100%（2026-11-27 完成）：** 4 份 values 渲染 0 Enforce 违规；`kyverno test` 37/37、Helm 合规 24/24、集群验证 23/23；Kyverno 实测内存 ~154Mi（上限 576Mi）。Stage 2 发现 1.20 不再执行 ClusterPolicy → 改用 ValidatingPolicy（D9）；ValidatingPolicy 不支持 `autogen` 字段，控制器由 `matchConstraints` + `podSpec` 变量覆盖。

**设计：** [2026-11-26-dvp-010-kyverno-policy-design.md](../../../../../docs/superpowers/specs/2026-11-26-dvp-010-kyverno-policy-design.md)

### REQ-DVP-011 — Dev Container 标准化开发环境 ✅

已完成（PR #50，2026-11-14 合并）：`.devcontainer/` 全套定义 + 脚本 + 单元测试；新增 `dvp-devcontainer.yml` 与 PR 门禁 drift 检查；容器构建 `outcome: success`、8 工具版本校验、`host.docker.internal` + `tls-server-name: localhost` TLS 校验访问 k3d、drift 拦截均通过。Cypress 走 `npm run docker:test`。

**User Story:** As a developer joining the project, I want a one-click containerized toolchain, so that I can build, test and deploy without installing tools on my host.

| ID | 描述 |
|----|------|
| FR-DVP-011-01 | `.devcontainer/devcontainer.json`：Node LTS、terraform、kubectl、helm、k3d、az、trivy、kyverno（版本固定） |
| FR-DVP-011-02 | docker-outside-of-docker：复用宿主 OrbStack 与 k3d 集群；通过 `host.docker.internal` 和 `tls-server-name: localhost` 完整校验 TLS |
| FR-DVP-011-03 | `postCreateCommand`：`npm ci` + 工具版本自检脚本 |
| FR-DVP-011-04 | CI 中用 `devcontainers/ci` 构建并执行 drift 检查、lint、validate、test:newman；PR 门禁执行 `verify-tools.sh --drift` |
| FR-DVP-011-05 | README / QUICKSTART 增加 Dev Container 使用说明 |

**验收标准：**
- [ ] VS Code “Reopen in Container” 成功，`npm run lint` / `npm run validate` / `npm run test:newman` 通过；Cypress 使用 `npm run docker:test`
- [ ] 容器内 `kubectl get nodes` 可访问 `portfolio-dev` 集群
- [ ] CI 中 devcontainer job 绿灯

**可行性 95%：** Dev Container 是开放规范（containers.dev），作为容器运行在 OrbStack 现有 VM 内，无额外 VM 开销，并解决 Intel macOS Homebrew Tier 3 的工具链问题。风险：容器内访问 k3d API 需处理网络（`host.docker.internal` / kubeconfig 改写）。

### REQ-DVP-012 — Node 26 LTS 升级 + Cypress 16 修复 ✅

已完成（PR #87，2026-11-23 合并）：Node 26.13.1、`Cypress.expose()` + ESLint 防回退、`cypress/included` 16.3.0、PR 门禁 `e2e` job；另修复 lint glob 问题、加 npm 11 `allowScripts`。

**User Story:** As a maintainer, I want the toolchain on a supported Node LTS and E2E tests running in the PR gate, so that dependency bumps cannot silently break Cypress.

计划：[`docs/superpowers/plans/2026-11-18-dvp-012-node26-cypress.md`](../../../../../docs/superpowers/plans/2026-11-18-dvp-012-node26-cypress.md)

| ID | 描述 |
|----|------|
| FR-DVP-012-01 | Node 20.20.0（EOL）→ 26.13.1（`.nvmrc`、Dev Container、README） |
| FR-DVP-012-02 | `Cypress.env()` → `Cypress.expose()`；`cypress/included` 13.6.0 → 16.3.0（compose、k8s、helm） |
| FR-DVP-012-03 | `cypress run` 全部通过 |
| FR-DVP-012-04 | `dvp-pr.yml` 新增 `e2e` job（按路径触发），纳入 `pr-gate` |

**验收标准：**
- [x] `npm run lint` 0 errors；ESLint 禁用 `Cypress.env`
- [x] `npx cypress run` 全部通过（Node 26，17/17）；`docker compose run --rm cypress` 退出码 0
- [x] `verify-tools.sh --drift` 无 drift
- [x] CI：`dvp-pr.yml`（含 `e2e`）与 `dvp-devcontainer.yml` 全绿（PR #87）

### REQ-DVP-013 — `qa-newman` 镜像自维护

**User Story:** As a maintainer, I want the Newman image built on a supported base with a pinned dependency tree, so that Trivy reports no CRITICAL findings and the image no longer depends on an abandoned upstream.

**背景：** 上游 `postman/newman` 所有 tag 最后更新于 2024-06-10（停在 6.1.3，alpine 3.18.3 / Node 16）；仅换 base 仍剩 6 个 CRITICAL（`handlebars` 传递依赖）。

| ID | 描述 |
|----|------|
| FR-DVP-013-01 | base 改为 `node:26.13.1-alpine3.24`（与 `.nvmrc` 一致）；newman 6.2.3 / htmlextra 1.23.1 固定版本 + lockfile（`docker/newman/`） |
| FR-DVP-013-02 | `overrides` 修补传递依赖（handlebars、lodash、flatted、node-forge、underscore）；运行时删除 npm/npx |
| FR-DVP-013-03 | PR CI Build job：镜像断言脚本 + Trivy image CRITICAL 门禁（`ignore-unfixed`） |

**验收标准：**
- [x] 镜像构建成功，collection 运行 0 failed（compose / Helm job 均 18 断言 0 失败）
- [x] Trivy CRITICAL = 0（基线 10）
- [x] docker-compose 与 Helm job 可运行（Helm job 同时修复 collection 挂载）
- [x] 已知风险记录在案：`@faker-js/faker` 5.5.3（HIGH，修复版 10.x 跨大版本，不 override；`.trivyignore` 有期限抑制）

**可行性 100%：** spike 已验证（CRITICAL 10 → 0，HIGH 91 → 1，7 请求 / 18 断言 0 失败）；不在范围：非 root 运行。

**设计：** [2026-11-26-dvp-013-newman-image-design.md](../../../../../docs/superpowers/specs/2026-11-26-dvp-013-newman-image-design.md) · **计划：** [2026-11-26-dvp-013-newman-image.md](../../../../../docs/superpowers/plans/2026-11-26-dvp-013-newman-image.md)

### REQ-DVP-015 — Alertmanager 按 team 路由

**User Story:** As an on-call engineer, I want alerts delivered to the owning team's channel, so that infra / platform / security alerts are not buried in the QA channel.

**背景：** Bug #5（#112）——所有告警都落到 `slack-qa-team`。

| ID | 描述 |
|----|------|
| FR-DVP-015-01 | 4 条 `team="<x>"` 路由 → `slack-<x>` receiver（独立 channel） |
| FR-DVP-015-02 | 各 team 下 critical 子路由保留 `group_wait 10s` / `repeat_interval 1h` |
| FR-DVP-015-03 | 未知 / 缺失 team 回落到 `slack-default` |
| FR-DVP-015-04 | `tests/test-alertmanager-routes.sh`：`amtool check-config` + 路由断言 + 规则 team 标签漂移检查，进入 PR 门禁 |
| FR-DVP-015-05 | 文档：BUG-LIST Bug #5、ALERT-RUNBOOK 路由表 |
| FR-DVP-015-06 | `tests/test-alertmanager-delivery.sh`：真实 Alertmanager + 模拟 Slack 接收端，断言每个 team 的消息带正确 channel 到达，进入 PR 门禁 |

**验收标准：**
- [x] 修复前测试失败（23/26），修复后 26/26
- [x] 变异测试：删除一条 team 路由、引用不存在的 receiver 均被检出
- [x] CI `unit-tests` 全绿（#113）
- [x] 模拟投递 14/14；旧配置 10/14 失败

**决策：** 方案 A——共用一个全局 webhook，各 receiver 用不同 `channel`（Slack App webhook 会忽略 `channel`，生产需每个 team 一个 webhook，不在范围内）。真实 Slack 投递不在范围内（用模拟接收端验证投递）。

**计划：** [2026-11-29-dvp-015-team-routing.md](../../../../../docs/superpowers/plans/2026-11-29-dvp-015-team-routing.md)

### REQ-DVP-016 — Elastic 最小演示

**User Story:** As an engineer evaluating log platforms, I want a running Elastic stack with tested queries, so that the Loki vs Elastic comparison is backed by a working setup, not only documentation.

**背景：** 承接 REQ-DVP-008 的 FR-DVP-008-02（当时决定不做）。

| ID | 描述 |
|----|------|
| FR-DVP-016-01 | `docker-compose.elastic.yml`：ES 8.19.26 单节点（堆 512 MB / 上限 1 GB）+ Filebeat；Kibana 用 `--profile ui` 可选启动 |
| FR-DVP-016-02 | `elastic/filebeat.yml`：filestream + ndjson 解析，附加字段 `app` / `env`，显式数值映射 |
| FR-DVP-016-03 | `elastic/fixtures/newman-sample.ndjson`：固定样本 14 行（4 行错误） |
| FR-DVP-016-04 | `tests/test-elastic-stack.sh`：健康、入库数、range / term 查询、max / terms 聚合、ILM 绑定；CI job `DVP / Elastic Demo`（按路径触发） |
| FR-DVP-016-05 | 文档：`ELASTIC-DEMO.md`；`LOGGING-LOKI-VS-ELASTIC.md` 新增 §4b 实测（资源 / 存储仍未实测） |

**验收标准：**
- [x] 测试先失败（compose 文件不存在）
- [x] CI 7/7（第一次失败：自定义字段 `service` 与 ECS 对象字段冲突 → 改名 `app`）
- [x] 文档契约测试通过

**不在范围内：** ES 集群化、security / TLS、Elastic Agent / Fleet、进 k3d、资源与存储的可比实测。

**计划：** [2026-11-30-dvp-016-elastic-demo.md](../../../../../docs/superpowers/plans/2026-11-30-dvp-016-elastic-demo.md)
### REQ-DVP-017 — 网络安全 / 防火墙即代码

**User Story:** As a platform engineer, I want network segmentation defined and tested as code, so that each tier only accepts the traffic it needs and nothing is exposed to the internet by accident.

| ID | 描述 |
|----|------|
| FR-DVP-017-01 | `terraform/network.tf`：VPC + public / private 子网；web / app / db SG 按层引用，只放行 443 / 8080 / 5432；db 无出站 |
| FR-DVP-017-02 | private 子网 NACL：tcp 8080 + 临时端口，仅限 VPC CIDR；双向显式 deny-all；不使用 `protocol = "-1"` 的 allow |
| FR-DVP-017-03 | `allowed_ingress_cidrs` 变量校验拒绝 `0.0.0.0/0` |
| FR-DVP-017-04 | `terraform/tests/network.tftest.hcl`（mock provider，CI）；`tests/test-network-localstack.sh`（隔离 LocalStack apply + EC2 API 回读，CI job `DVP / Terraform LocalStack Network`） |
| FR-DVP-017-05 | `terraform/examples/azure-nsg/`：NSG + ASG 等价模块，CI `init` + `validate` |
| FR-DVP-017-06 | 文档 `docs/guides/NETWORK-SECURITY.md`（AWS ↔ Azure 对照） |

**验收标准：**
- [x] 测试先失败（资源不存在），实现后 `terraform test` 9/9
- [x] Trivy IaC 无 HIGH / CRITICAL（第一版 NACL 用 `protocol = "-1"`，被 `AWS-0102` 拦截后改为按端口放行）
- [x] Azure 示例 CI validate 通过
- [x] LocalStack apply + 回读 15/15（CI；db 层确认无出站规则 —— 默认 allow-all 已被移除）
- [x] Terraform CI 全绿

**不在范围内：** 真实 AWS / Azure apply、WAF、VPN、VPC Flow Logs。

**计划：** [2026-11-30-dvp-017-network-security.md](../../../../../docs/superpowers/plans/2026-11-30-dvp-017-network-security.md)
