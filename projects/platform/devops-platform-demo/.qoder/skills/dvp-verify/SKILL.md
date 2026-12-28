---
name: dvp-verify
description: devops-platform-demo 本地验证与 PR Gate 排障技能。改动脚本、workflow、Helm、监控或文档契约后，按契约测试分类运行对应 tests/test-*.sh、lint 与能力矩阵同步检查。当需要验证 devops-platform-demo 改动或复现 DVP / PR Gate 失败时使用。
---

# devops-platform-demo — 本地验证与 PR Gate 排障

## 触发场景

- 修改 `projects/platform/devops-platform-demo/` 下脚本、`.github/workflows/dvp-*.yml`、`helm/`、`monitoring/`、`terraform/`、`policies/` 或需求 / 能力矩阵文档后
- 复现或排查 GitHub Actions `DVP / PR Gate`（`.github/workflows/dvp-pr.yml`）失败
- 用户询问某个 `tests/test-*.sh` 怎么跑

## 执行命令（进入 `projects/platform/devops-platform-demo/` 后再执行）

| 目的 | 命令 | 依赖 |
|------|------|------|
| 环境校验 | `npm run validate` | 无 |
| Lint | `npm run lint` | 无（ESLint cypress） |
| PR Gate 判定真值表 | `bash tests/test-pr-gate-decision.sh` | 无 |
| 能力矩阵 / README 同步 | `bash tests/test-capability-matrix.sh` | 无（改 README / 矩阵 / 需求登记后必跑） |
| Node 版本联动 | `bash tests/test-node-version-sync.sh` | 无（改 `Dockerfile.newman` / `.nvmrc` / devcontainer / Node 文档后必跑） |
| Newman 自定义镜像断言 | `bash tests/test-newman-image.sh` | docker（需先 `docker build -f Dockerfile.newman -t qa-newman-demo:test .`，校验 8 项） |
| Secret / RBAC 渲染 | `bash tests/test-helm-secrets-rbac.sh` | 无 |
| 工作流结构断言 | `bash tests/test-dvp-pr-workflow.sh` | docker（yq）+ actionlint |
| 部署工作流断言 | `bash tests/test-dvp-deploy-workflow.sh` | docker（yq）+ actionlint |
| Helm 安全语义 | `bash tests/test-helm-production-safety.sh` | docker（yq）+ jq |
| 策略合规 | `bash tests/test-helm-policy-compliance.sh` | 无集群 / CLI |
| 监控告警渲染 | `bash tests/test-alertmanager-values.sh`、`test-alertmanager-routes.sh` | 见 `CLAUDE.md` 各小节标注 |
| 备份 / 其他契约 | `bash tests/test-backup-retention.sh` 等 | 见 `CLAUDE.md` 各小节标注 |
| Dev Container 漂移 | `bash .devcontainer/verify-tools.sh --drift` | 无 |
| 全量测试 | `npm test`（= `test:cypress` + `test:newman`） | 需本地栈 / 浏览器依赖 |

按 `CLAUDE.md` 的分类选择最小必要集合：**无需集群**优先本地跑；**需 docker** 的测试先确认 docker 可用；**需 k3d + LocalStack** 的 e2e 单条运行，不要并行。

## CI 排障映射（根目录 `.github/workflows/`）

| Workflow | 用途 | 本地复现 |
|----------|------|----------|
| `dvp-pr.yml` | PR Gate：lint + unit/contract tests + Docker build + 快速安全扫描 + quality gate | `npm run lint` + 对应 `tests/test-*.sh` |
| `dvp-deploy.yml` | Helm package + SBOM -> staging 自动 + smoke -> production 手动审批 | `bash tests/test-dvp-deploy-workflow.sh` |
| `dvp-terraform.yml` | Terraform CI：fmt-check + validate + Trivy IaC | `terraform -chdir=terraform test`（需 Terraform >= 1.7，本机 1.5.7 -> Dev Container / CI） |
| `dvp-devcontainer.yml` | Dev Container 构建与脚本测试 | `bash .devcontainer/verify-tools.sh` |
| `dvp-node-upgrade.yml` | Node 运行时联动升级（每周 + 手动触发），同步多文件 pin 并创建 PR | `bash tests/test-node-version-sync.sh` + `bash .devcontainer/verify-tools.sh --drift` |

- 只读取失败 job 的关键报错行，不整段贴日志（根 `CLAUDE.md` 上下文与成本纪律）。

## 边界

- 模拟环境：LocalStack / 本地 k3d / docker compose，不连接真实云账号
- `test-logs/`、`node_modules/` 等生成物不入库（`.qoderignore` 已排除）
- 项目命令明细见 `projects/platform/devops-platform-demo/CLAUDE.md` 与 `docs/MODULE-MAP.md`

## 禁止项

- 禁止用 `|| true`、`continue-on-error` 或弱化测试断言让检查变绿
- 不跳过能力矩阵同步：改 README / `CAPABILITY-MATRIX.md` / 需求登记后必须运行对应契约测试
- 不删除测试或修改 `package.json` 的 `pretest` 逻辑来绕过失败
- 不主动启动长驻服务（docker compose up、k3d 集群）；确需启动时使用 `dvp-local-stack` 技能
- 不在 `main` 分支开发 / 验证（根 `CLAUDE.md` Branch Discipline）

## 参考

- `projects/platform/devops-platform-demo/CLAUDE.md`、`README.md`、`docs/MODULE-MAP.md`
