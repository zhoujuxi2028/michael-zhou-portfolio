# DevOps Capability Matrix | 能力矩阵

> REQ-DVP-014 · 每项能力 → 实现 → 可点击的证据 → 自动化验证。路径相对于本文件；校验脚本 [`tests/test-capability-matrix.sh`](../tests/test-capability-matrix.sh)。

| 能力域 | 实现 | 证据 | 自动化验证 | REQ / PR |
|---|---|---|---|---|
| **CI/CD 多环境** | PR Gate → Helm package + SBOM → staging 自动 + smoke → production 手动审批（Environment required reviewer） | [dvp-pr.yml](../../../../.github/workflows/dvp-pr.yml) · [dvp-deploy.yml](../../../../.github/workflows/dvp-deploy.yml) · [PIPELINE-GUIDE](guides/PIPELINE-GUIDE.md) | PR 门禁 quality gate；`DVP / PR Gate` 为 Ruleset 必需 check（`test-pr-gate-decision.sh`、`test-dvp-pr-workflow.sh`） | 001 / #44；REPO-03 / #139 |
| **Infrastructure as Code** | Terraform + LocalStack；dev / staging / production 三套 tfvars；S3 backend；KMS CMK 仅在真实 AWS 创建 | [terraform/](../terraform/) · [environments/](../terraform/environments/) · [dvp-terraform.yml](../../../../.github/workflows/dvp-terraform.yml) | fmt-check + validate + Trivy IaC + `terraform test` | 001 / #47 |
| **容器与 Kubernetes 编排** | Docker、k3d、Helm chart（HPA、PDB、NetworkPolicy）、ArgoCD GitOps | [helm/qa-portfolio](../helm/qa-portfolio/) · [gitops/argocd](../gitops/argocd/) · [HELM-CHART-GUIDE](guides/HELM-CHART-GUIDE.md) | Helm lint + render + dry-run | 001, 003 / #65 |
| **自动化安装与配置** | Dev Container 固定版本工具链 + 版本漂移检测 | [.devcontainer/](../.devcontainer/) · [versions.env](../.devcontainer/versions.env) · [dvp-devcontainer.yml](../../../../.github/workflows/dvp-devcontainer.yml) | `verify-tools.sh --drift` | 011 / #50 |
| **监控与告警** | Prometheus、Grafana 8 个 dashboard、Alertmanager 按 team 路由 → Slack、Pushgateway | [monitoring/](../monitoring/) · [dashboards/](../monitoring/dashboards/) · [ALERT-RUNBOOK](guides/ALERT-RUNBOOK.md) | `test-monitoring-config.sh`、promtool 规则测试、amtool 路由测试、[模拟 Slack 投递](../tests/test-alertmanager-delivery.sh)（`test-alertmanager-delivery.sh`） | 002, 015 / #45 |
| **日志** | Loki + Grafana Alloy；Elasticsearch + Filebeat 最小演示（compose）；Loki vs Elastic（ELK / SCOM 类方案）选型对比 | [loki/](../monitoring/loki/) · [ELASTIC-DEMO](guides/ELASTIC-DEMO.md) · [LOGGING-LOKI-VS-ELASTIC](guides/LOGGING-LOKI-VS-ELASTIC.md) | [`test-elastic-stack.sh`](../tests/test-elastic-stack.sh)（CI） | 002, 008, 016 / #98, #105 |
| **自动化测试** | Cypress 16 E2E、Newman API 契约、staging smoke、Shell 单元测试 | [cypress/](../cypress/) · [postman/](../postman/) · [smoke-tests/](../smoke-tests/) · [tests/](../tests/) | PR 门禁 `e2e` + `unit-tests` job | 001, 012 / #87 |
| **SSDLC / 漏洞管理** | Trivy fs / image / IaC 多层扫描、npm audit、SBOM；自维护 Newman 镜像 CRITICAL 10 → 0 | [security/](../security/) · [SECURITY.md](../SECURITY.md) · [Dockerfile.newman](../Dockerfile.newman) · [LOCAL-DEVSECOPS](guides/LOCAL-DEVSECOPS.md) | Trivy CRITICAL 门禁、`test-newman-image.sh` | 003, 013 / #65, #99 |
| **补丁策略** | Dependabot 分组更新 + Node 运行时联动升级 + 有期限的风险接受（`.trivyignore` expires） | [dependabot.yml](../../../../.github/dependabot.yml) · [dvp-node-upgrade.yml](../../../../.github/workflows/dvp-node-upgrade.yml) · [PATCH-POLICY](guides/PATCH-POLICY.md) | Dependabot PR 走同一 PR 门禁；`test-node-version-sync.sh` | 007 / #56 |
| **Secrets 与访问控制** | LocalStack Secrets Manager + External Secrets Operator + K8s RBAC 最小权限 + 轮换验证 | [SECRETS-RBAC](guides/SECRETS-RBAC.md) · [secrets.tf](../terraform/secrets.tf) · [role.yaml](../helm/qa-portfolio/templates/role.yaml) · [verify-rbac.sh](../scripts/verify-rbac.sh) | `test-helm-secrets-rbac.sh`、`verify-secret-rotation.sh` | 006 / #90 |
| **策略即代码 / 合规** | Kyverno：4 条 Enforce（禁 latest、禁 privileged、资源上限、镜像白名单）+ 1 条 Audit（non-root） | [policies/kyverno](../policies/kyverno/) · [POLICY-AS-CODE](guides/POLICY-AS-CODE.md) · [policy-check.sh](../scripts/policy-check.sh) | CI `kyverno test` + `test-helm-policy-compliance.sh` | 010 / #101 |
| **数据库与数据管道** | Postgres `pg_dump` → S3（LocalStack），保留策略脚本、恢复演练 CronJob、BackupFailed / BackupStale 告警 | [data-pipeline/](../data-pipeline/) · [backup.tf](../terraform/backup.tf) · [DB-BACKUP](guides/DB-BACKUP.md) | `test-backup-*.sh`、`backup.tftest.hcl` | 009 / #106 |
| **网络安全 / 防火墙即代码** | 三层 VPC 分段：web / app / db Security Group 按层引用、只放行必要端口；private 子网 NACL 按端口放行 + 显式 deny；Azure NSG + ASG 等价模块 | [network.tf](../terraform/network.tf) · [azure-nsg](../terraform/examples/azure-nsg/main.tf) · [NETWORK-SECURITY](guides/NETWORK-SECURITY.md) | `network.tftest.hcl`、Trivy IaC、[LocalStack apply 回读](../tests/test-network-localstack.sh) | 017 |
| **故障排查 / RCA** | Postmortem 模板 + 真实案例、Bug 清单与回归记录、错误分类 | [incidents/](incidents/) · [POSTMORTEM 案例](incidents/POSTMORTEM-2026-02-21-cypress-sigkill.md) · [BUG-LIST](fixes/BUG-LIST.md) · [TROUBLESHOOTING](guides/TROUBLESHOOTING.md) | Bug 回归结果记录 | 005 / #54, #109 |

## 已知边界

| 边界 | 说明 |
|---|---|
| 云平台 | 无真实云账号：Azure 订阅到期 → 本地等价方案（LocalStack + 本地 registry），见 [LOCAL-DEVSECOPS](guides/LOCAL-DEVSECOPS.md)；[azure-pipelines.yml](../azure-pipelines.yml) 仅作对照 |
| 部署 | CI 只做 Helm render + dry-run，不连真实集群；k3d 演示需手动执行 |
| 网络安全 | SG / NACL 只在 LocalStack 上 apply，Azure NSG 只做 validate；无 WAF / VPN / VPC Flow Logs |
| Slack 投递 | 告警投递只用本地模拟接收端验证过（真实 Alertmanager → mock webhook）；未连接真实 Slack，webhook 为占位值 |
| 资源 | OrbStack 8 GB 上限，各组件按需求分开演示 |
