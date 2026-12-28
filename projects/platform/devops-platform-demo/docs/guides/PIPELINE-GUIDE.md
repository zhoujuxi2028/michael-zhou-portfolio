# CI/CD Pipeline Guide

Complete reference for the DVP CI/CD pipeline architecture.

## Pipeline Overview

```
Developer Push → PR Gate (dvp-pr.yml) → Merge → Deploy Pipeline (dvp-deploy.yml)
```

## PR Gate Pipeline (`dvp-pr.yml`)

Triggered on: PR to `main` with changes in `projects/platform/devops-platform-demo/**`

| Job | What It Does | SLA |
|-----|-------------|-----|
| `lint` | ESLint on Cypress JS files | ~1 min |
| `unit-tests` | Helm lint × 3 envs, kubeconform K8s manifests, Newman collection validate | ~2 min |
| `build` | Docker Buildx (Newman image) | ~2 min |
| `security-scan` | npm audit + Trivy fs scan | ~2 min |
| `quality-gate` | Confirm Newman ≥15 assertions, Cypress ≥15 test cases | ~30 sec |
| `pr-gate` | Aggregator — only Required Check in branch protection | instant |

**Branch protection:** Only `DVP / PR Gate` is required. All others feed into it.

## Deploy Pipeline (`dvp-deploy.yml`)

Triggered on: push to `main` with changes in `projects/platform/devops-platform-demo/**`

| Stage | Job | Environment | Approval |
|-------|-----|-------------|----------|
| 1 | `build-and-package` | — | Auto |
| 2 | `deploy-staging` | `staging` | Auto |
| 3 | `smoke-test-staging` | — | Auto |
| 4 | `deploy-production` | `production` | Manual (reviewer required) |
| 5 | `deploy-summary` | — | Auto |
| ∗ | `notify-failure` | — | Auto (if `SLACK_NOTIFICATIONS_ENABLED=true`；审批人拒绝不告警) |

### 并发与审批（REQ-DVP-020）

| Job | concurrency group | cancel-in-progress | 效果 |
|-----|-------------------|--------------------|------|
| `deploy-staging` / `smoke-test-staging` | `dvp-deploy-staging` | `false` | staging 串行，不被打断 |
| `deploy-production` | `dvp-deploy-production` | `true` | 新提交到达 production 时取消旧的待审批（新提交已包含旧改动） |

`deploy-summary` 中 Deploy Production 的取值：

| 值 | 含义 |
|----|------|
| `success` / `skipped` | 已部署 / 未执行（如 `skip_production`） |
| `superseded` | 被更新的部署取代（或手动取消），不告警 |
| `rejected:<reviewer>` | 审批人拒绝（读取 run 的 approvals 记录），不告警 |
| `failure` | 真实失败，告警 |

> **⚠️ 限制：** `cancel-in-progress` 无法区分"等待审批"与"正在部署"。当前 production 为 dry-run（秒级），风险可忽略；接入真实 `helm upgrade --atomic` 时，应拆成"审批 job（可取消）+ 部署 job（不可取消）"，避免部署中途被取消使 release 停在 `pending-upgrade`。

## Enabling Slack Notifications

1. Create a Slack Incoming Webhook at `api.slack.com/apps`
2. Add repo secret: `Settings → Secrets → SLACK_WEBHOOK_URL`
3. Add repo variable: `Settings → Variables → SLACK_NOTIFICATIONS_ENABLED = true`

## Environment Promotion

```
feature/* → PR → main (squash merge)
                     ↓
              staging (auto deploy)
                     ↓ smoke tests pass
              production (manual approval)
```

## Terraform CI (`dvp-terraform.yml`)

Triggered on: PR with changes in `projects/platform/devops-platform-demo/terraform/**`

Jobs: `fmt-check` → `validate` → `security` (Trivy IaC CRITICAL gate)

## Adding a New Stage

1. Add a job to `dvp-pr.yml` with `needs: [...]`
2. Add the job to `pr-gate`'s `needs:` list
3. No branch protection update needed (pr-gate aggregates everything)
