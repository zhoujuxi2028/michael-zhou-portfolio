# qa-portfolio Helm Chart

Helm chart for deploying the qa-portfolio test infrastructure to Kubernetes.

## Quick Reference

| Parameter | Default | Description |
|-----------|---------|-------------|
| `image.repository` | `nginx` | Container image |
| `image.tag` | `1.25-alpine` | Image tag |
| `replicaCount` | `1` | Number of replicas |
| `cypress.enabled` | `true` | Run Cypress E2E test Job |
| `newman.enabled` | `true` | Run Newman API test Job |

## Install

```bash
# Dev (defaults)
helm upgrade --install qa-portfolio helm/qa-portfolio --namespace qa-portfolio --create-namespace

# Staging
helm upgrade --install qa-portfolio helm/qa-portfolio \
  -f helm/qa-portfolio/values-staging.yaml \
  --namespace qa-portfolio --create-namespace

# Production (with manual approval)
helm upgrade --install qa-portfolio helm/qa-portfolio \
  -f helm/qa-portfolio/values-production.yaml \
  --namespace qa-portfolio --create-namespace

# Production on local k3d（local-path 仅 RWO；生产 values 需 RWX，见 Bug #10）
helm upgrade --install qa-portfolio helm/qa-portfolio \
  -f helm/qa-portfolio/values-production.yaml \
  --set autoscaling.enabled=false --set podDisruptionBudget.enabled=false --set storage.testResults.accessMode=ReadWriteOnce \
  --set cypress.enabled=false \
  --namespace qa-portfolio --create-namespace --wait
```

> **⚠️ 存储：** `test-results` 由 Job 写入、results-server 读取。HPA 或 `replicaCount > 1` 时必须 `ReadWriteMany`（配 `storage.testResults.storageClassName`，如 NFS / EFS），否则渲染直接失败。

## Rollback

```bash
helm history qa-portfolio -n qa-portfolio
helm rollback qa-portfolio <REVISION> -n qa-portfolio
```

## Lint

```bash
helm lint helm/qa-portfolio
helm lint helm/qa-portfolio -f helm/qa-portfolio/values-staging.yaml
helm lint helm/qa-portfolio -f helm/qa-portfolio/values-production.yaml
```
