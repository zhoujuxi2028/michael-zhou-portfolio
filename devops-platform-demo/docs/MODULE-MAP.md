# 模块地图（面向 Agent）— devops-platform-demo

| 路径 | 职责 |
|------|------|
| `.github/workflows/{dvp-pr,dvp-deploy,dvp-terraform,dvp-devcontainer,dvp-node-upgrade}.yml` | CI/CD 流水线：PR Gate、部署（staging 自动 + production 手动审批）、Terraform CI、Dev Container、Node 运行时联动升级 |
| `helm/qa-portfolio/` | Helm chart：Deployment / Service / NetworkPolicy / HPA / PVC / ExternalSecret / ServiceMonitor / 告警规则 + values |
| `k8s/`、`policies/` | 命名空间与基础资源清单、Kyverno 策略 |
| `terraform/` | AWS（LocalStack 兼容）Terraform 配置 + `terraform test` |
| `docker/`、`docker-compose*.yml`、`Dockerfile.newman` | 本地栈（LocalStack / Elastic / Registry）与 API 测试镜像 |
| `postman/`、`newman/` | Postman collection / environment 与 Newman 运行封装 |
| `cypress/`、`smoke-tests/` | E2E 与部署后冒烟测试 |
| `monitoring/` | Prometheus / Alertmanager / Grafana / Loki 配置与告警路由 |
| `security/` | Trivy 配置与忽略清单 |
| `scripts/` | `policy-check.sh`、`install-eso.sh`、`install-kyverno.sh`、`verify-rbac.sh`、`verify-secret-rotation.sh`、`verify-kyverno.sh`、`update-node-version.sh` 等 |
| `tests/test-*.sh` | 按 REQ 分组的契约测试：无依赖 / 需 docker / 需 k3d+LocalStack 三类（具体命令见 `CLAUDE.md`） |
| `gitops/`、`elastic/`、`data-pipeline/` | ArgoCD 应用、Elastic 演示栈、DB 备份与数据流水线 |
| `docs/` | `CAPABILITY-MATRIX.md`（能力矩阵，测试强制同步）、指南、需求 |

- 数据流：PR `lint + unit/contract tests -> Docker build -> security scan -> quality gate`；Deploy `Helm package + SBOM -> staging 自动 + smoke -> production 手动审批`。
- 命令：`npm run validate`、`npm run lint`、`npm test`；单模块测试 `bash tests/test-<topic>.sh`。
- 边界：模拟环境（LocalStack / 本地 k3d），不连真实云账号；禁止用 `|| true` / `continue-on-error` 隐藏失败。
