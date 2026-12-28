# CLAUDE.md - devops-platform-demo

## 项目定位
- DevOps / CI/CD 演示项目
- 包含 GitHub Actions、Docker、Terraform、Kubernetes、ArgoCD、Trivy

## 常用命令
```bash
npm install
npm run validate
npm run lint
npm test
npm run docker:test
```

## Secrets & RBAC（REQ-DVP-006）
```bash
bash tests/test-helm-secrets-rbac.sh     # 无需集群
bash tests/test-helm-production-safety.sh  # 需 docker（yq）+ jq；NetworkPolicy / HPA / PVC 渲染语义（REQ-DVP-018、019）
bash tests/test-alertmanager-values.sh   # 无需集群
bash tests/test-alertmanager-routes.sh   # 需 docker（amtool + yq）；team 路由（REQ-DVP-015）
bash tests/test-alertmanager-delivery.sh # 需 docker；真实 Alertmanager → 模拟 Slack 接收端，约 20s
./scripts/install-eso.sh operator        # 需 k3d + LocalStack
./scripts/verify-rbac.sh                 # 需已部署 chart
./scripts/verify-secret-rotation.sh      # 需 ExternalSecret Ready
```

## 网络安全（REQ-DVP-017）
```bash
terraform -chdir=terraform test               # 需 Terraform >= 1.7（本机 1.5.7 → Dev Container / CI）
bash tests/test-network-localstack.sh         # 需 docker；隔离 LocalStack apply + EC2 API 回读（CI 中也运行）
```

## Elastic 演示（REQ-DVP-016）
```bash
bash tests/test-elastic-stack.sh                                   # 需 docker；约 1–2 分钟（CI 中也运行）
docker compose -f docker-compose.elastic.yml --profile ui up -d    # 可选 Kibana；勿与 k3d 监控栈同时跑
```

## DB 备份（REQ-DVP-009）
```bash
bash tests/test-backup-retention.sh       # 无需集群
bash tests/test-backup-scripts.sh         # 无需集群
bash tests/test-db-backup-manifests.sh    # 需 kubectl + jq
bash tests/test-backup-alerts.sh          # 需 docker（promtool）
kubectl --context k3d-portfolio-dev apply -k data-pipeline   # 需 k3d + LocalStack + ESO，见 docs/guides/DB-BACKUP.md
```

## Policy as Code（REQ-DVP-010）
```bash
bash tests/test-helm-policy-compliance.sh   # 无需集群 / CLI
bash tests/test-kyverno-config.sh           # 需网络（helm --repo）
bash scripts/policy-check.sh all            # 需 kyverno CLI（Dev Container / CI）
./scripts/install-kyverno.sh operator       # 需 k3d；勿与其他 REQ 的 e2e 并行
./scripts/install-kyverno.sh policies
./scripts/verify-kyverno.sh                 # 需已安装 Kyverno + 策略
```

## 能力矩阵（REQ-DVP-014）
```bash
bash tests/test-capability-matrix.sh      # 无需集群；改 README / 矩阵 / 需求登记后运行
```

## PR 门禁（REQ-REPO-03）
```bash
bash tests/test-pr-gate-decision.sh     # 无依赖；Gate 判定真值表
bash tests/test-dvp-pr-workflow.sh      # 需 docker（yq）+ actionlint；workflow 结构断言
bash tests/test-deploy-production-status.sh  # 需 jq；production 结果分类（拒绝 / 被取代 / 失败，REQ-DVP-020）
bash tests/test-dvp-deploy-workflow.sh   # 需 docker（yq）+ actionlint；部署并发 / 审批结构断言
```

## Dev Container
```bash
npx -y @devcontainers/cli@0.90.0 up --workspace-folder .
npx -y @devcontainers/cli@0.90.0 exec --workspace-folder . .devcontainer/verify-tools.sh
bash .devcontainer/verify-tools.sh --drift
bash .devcontainer/tests/test-verify-tools.sh
```

## Node 版本联动升级（REQ-DVP-007）
```bash
bash scripts/update-node-version.sh 26.15.0   # 同步 Dockerfile/.nvmrc/devcontainer/文档
bash tests/test-node-version-sync.sh          # 无依赖；校验同步脚本与当前仓库版本一致
```
- 由 `DVP / Node Upgrade` workflow 手动或每周触发；Dependabot Docker 生态已忽略 `node`

## 提交前检查
```bash
npm run validate
npm run lint
npm test
```

## 注意事项
- 变更工作流前，先本地验证对应脚本
- 禁止用 `|| true`、`continue-on-error` 隐藏失败
- Docker / K8S 相关变更优先保持脚本和 README 一致

## GitHub Actions（根目录 `.github/workflows/`）
- `dvp-pr.yml` — PR Gate（lint + unit/contract tests + Docker build + 快速安全扫描 + quality gate）
- `dvp-deploy.yml` — Deploy Pipeline（Helm package + SBOM → staging auto + smoke test → production 手动审批）
- `dvp-terraform.yml` — Terraform CI（fmt-check + validate + Trivy IaC + tf-gate）
- `dvp-devcontainer.yml` — Dev Container（脚本测试 + 构建 + 容器内验证）
- `ci.yml` — 其他项目（android / edi）的单元测试

> 深度安全扫描已并入 `dvp-pr.yml` 的 `security-scan` job（npm audit + Trivy fs HIGH/CRITICAL）；`docker:test` 全量回归脚本保留于 package.json，无独立 nightly workflow。

Branch protection 与 GitHub Environments 配置详见 `projects/platform/devops-platform-demo/README.md`。
