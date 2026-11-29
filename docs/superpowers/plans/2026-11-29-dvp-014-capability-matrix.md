# REQ-DVP-014 — DevOps 能力矩阵 + README 同步 实施计划

**Goal:** 用一张不含公司名的能力矩阵，把 REQ-DVP-001~013 的成果映射到可验证证据，并修正过时的 README。

**Branch:** `docs/dvp-014-capability-matrix` · **Scope:** 仅文档

## 1. 能力矩阵设计（`devops-platform-demo/docs/CAPABILITY-MATRIX.md`）

列：`能力域 | 实现 | 证据（文件） | 自动化验证 | REQ / PR`

| 能力域 | 实现要点 | 主要证据 |
|---|---|---|
| CI/CD 多环境 | PR Gate → staging → production 审批 | `.github/workflows/dvp-pr.yml`、`dvp-deploy.yml` |
| IaC | Terraform + LocalStack，3 套 tfvars，fmt/validate/Trivy IaC | `terraform/`、`dvp-terraform.yml` |
| 容器与编排 | Docker、k3d、Helm（NetworkPolicy）、ArgoCD | `helm/qa-portfolio`、`gitops/`、`k8s/` |
| 自动化安装与配置 | Dev Container 固定版本工具链 + drift 检测 | `.devcontainer/`、`dvp-devcontainer.yml` |
| 监控 / 告警 | Prometheus、Grafana、Alertmanager→Slack、Pushgateway | `monitoring/`、`ALERT-RUNBOOK.md` |
| 日志 | Loki/Alloy；Loki vs Elastic 对比 | `LOGGING-LOKI-VS-ELASTIC.md` |
| 自动化测试 | Cypress、Newman、smoke、shell 单测 | `cypress/`、`postman/`、`tests/` |
| SSDLC / 漏洞管理 | Trivy 多层、npm audit、SBOM、自维护 Newman 镜像 | `security/`、`Dockerfile.newman` |
| 补丁策略 | Dependabot + 补丁策略文档 | `.github/dependabot.yml`、`PATCH-POLICY.md` |
| Secrets 与访问控制 | LocalStack Secrets Manager + ESO + K8s RBAC + 轮换验证 | `SECRETS-RBAC.md`、`verify-rbac.sh` |
| 策略即代码 / 合规 | Kyverno（Enforce/Audit）+ CI 策略检查 | `policies/kyverno/`、`POLICY-AS-CODE.md` |
| 数据库 / 数据管道 | pg_dump 备份→S3、保留策略、告警、恢复演练 | `data-pipeline/`、`DB-BACKUP.md` |
| 故障排查 / RCA | Postmortem 模板 + 案例、Bug 回归记录 | `docs/incidents/`、`TROUBLESHOOTING.md` |

末尾 **已知边界** 一节（如实说明）：无真实云账号（Azure 订阅到期 → 本地等价方案）、CI 只做 dry-run 不部署真实集群、网络安全仅 NetworkPolicy、按 team 的告警路由待 REQ-DVP-015。

## 2. README 修改

| 文件 | 节 | 改动 |
|---|---|---|
| `devops-platform-demo/README.md` | Implemented Capabilities | 补 Secrets/RBAC、Kyverno、DB 备份、Dependabot、Dev Container、RCA 行 |
| 同上 | Project Status | 增加 REQ-DVP-006~013 行（或合并为“增强需求”一行 + 链接 REQUIREMENTS） |
| 同上 | Follow-up Work | 删 Secret management / Kyverno；保留 cloud registry、real cluster delivery；加 team 路由（REQ-DVP-015） |
| 同上 | Documentation | 链接 CAPABILITY-MATRIX.md |
| `README.md`（根） | 招聘方速查 DevOps 行 + DevOps 小节表 | 补关键证据并链接能力矩阵 |

## 3. 需求登记

- `docs/REQUIREMENTS-INDEX.md`：新增 REQ-DVP-014（🔄）、REQ-DVP-015（🔲 Alertmanager 按 team 路由），DVP 计数 13→15
- `devops-platform-demo/docs/requirements/REQUIREMENTS.md`：同步两行 + 014 简述

## 4. 私有评估（仓库外，不提交到本仓库）

私有求职仓库中的岗位差距评估：更新日期、逐条匹配、TODO 状态 → ✅，新匹配度预估 **~85%**；剩余缺口：真实 Azure、SCOM、网络/防火墙、协作/指导类软技能（用面试叙述补）。只改该文件，不触碰该仓库其他未提交改动。

## 5. 任务与验证

| # | 任务 | 验证 |
|---|---|---|
| 1 | 写 CAPABILITY-MATRIX.md | 矩阵中每个文件路径 `test -e` 存在 |
| 2 | 改 DVP README | 链接检查（相对路径存在） |
| 3 | 改根 README | 同上 |
| 4 | 需求登记 | 计数一致 |
| 5 | 私有评估更新 | — |
| 6 | 公开文件无雇主相关引用（测试脚本断言）；`npm run lint` | 0 命中 / 通过 |

单个 commit 系列 → 一个 PR，CI 绿灯后合并，014 标 ✅。
