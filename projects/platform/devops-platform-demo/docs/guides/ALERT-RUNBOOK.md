# Alert Runbook — QA Portfolio

Triage guide for alerts fired by Prometheus AlertManager.

## Alert Index

| Alert | Severity | Runbook |
|-------|----------|---------|
| `TestJobFailed` | warning | [→](#testjobfailed) |
| `NoTestJobsCompleted` | warning | [→](#notestjobscompleted) |
| `TestJobRunningTooLong` | warning | [→](#testjobrunningtoolong) |
| `PodCrashLooping` | critical | [→](#podcrashloooping) |
| `HighMemoryPressure` | warning | [→](#highmemorypressure) |
| `HighCPUUsage` | warning | [→](#highcpuusage) |
| `PVCUsageHigh` | warning | [→](#pvcusagehigh) |
| `BackupFailed` | critical | [→](#backupfailed) |
| `BackupStale` | warning | [→](#backupstale) |

## Alert Routing

Alertmanager 按 `team` 标签路由（REQ-DVP-015，[`prometheus-values.yaml`](../../monitoring/prometheus-values.yaml)）：

| `team` | Receiver | Slack channel |
|--------|----------|---------------|
| `qa` | `slack-qa` | `#qa-alerts` |
| `infra` | `slack-infra` | `#infra-alerts` |
| `platform` | `slack-platform` | `#platform-alerts` |
| `security` | `slack-security` | `#security-alerts` |
| 其他 / 缺失 | `slack-default` | `#alerts` |

- `critical`：`group_wait 10s`、`repeat_interval 1h`；其余 `30s` / `4h`
- 新增 `team` 值时必须同时加路由，否则 `bash tests/test-alertmanager-routes.sh` 漂移检查失败
- 限制：所有 receiver 共用一个 webhook，靠 `channel` 区分；Slack App webhook 会忽略 `channel`，生产中需每个 team 一个 webhook

本地验证（需 docker，不需要集群或 Slack 账号）：

```bash
bash tests/test-alertmanager-routes.sh     # amtool 离线路由断言
bash tests/test-alertmanager-delivery.sh   # 真实 Alertmanager + 模拟 Slack 接收端，断言每个 team 的消息带正确 channel 到达
```

---

## TestJobFailed

**Meaning:** A Kubernetes Job in `qa-portfolio` namespace failed.

**Triage steps:**
```bash
# Find the failed job
kubectl get jobs -n qa-portfolio

# Get pod logs
kubectl logs -n qa-portfolio -l job-name=<job-name> --previous

# Describe job for events
kubectl describe job <job-name> -n qa-portfolio
```

**Resolution:** Fix the test failure or rerun the CI/CD pipeline.

**Related postmortem:** [Cypress 测试被 SIGKILL 中断（INC-2026-02-21-001）](../incidents/POSTMORTEM-2026-02-21-cypress-sigkill.md) — 容器退出策略导致测试被强制终止的复盘。

---

## NoTestJobsCompleted

**Meaning:** No test Jobs have succeeded in the last 2 hours.

**Triage steps:**
```bash
kubectl get jobs -n qa-portfolio
kubectl get pods -n qa-portfolio
kubectl get applications -n argocd
```

**Resolution:** Trigger a manual pipeline run or check cluster health.

---

## TestJobRunningTooLong

**Meaning:** A test Job has been running for over 1 hour (possible hang).

**Triage steps:**
```bash
kubectl logs -n qa-portfolio -l job-name=<job-name> -f
kubectl exec -n qa-portfolio <pod-name> -- ps aux
```

**Resolution:** Delete the stuck job: `kubectl delete job <job-name> -n qa-portfolio`

---

## PodCrashLooping

**Meaning:** A Pod is restarting repeatedly (CrashLoopBackOff).

**Triage steps:**
```bash
kubectl describe pod <pod-name> -n qa-portfolio
kubectl logs <pod-name> -n qa-portfolio --previous
```

**Resolution:** Fix application error or resource limit causing OOM.

---

## HighMemoryPressure

**Meaning:** Node memory usage > 85%.

**Triage steps:**
```bash
kubectl top nodes
kubectl top pods --all-namespaces | sort -k4 -rn | head -20
```

**Resolution:** Delete unused pods, reduce resource limits, or add node capacity.

---

## HighCPUUsage

**Meaning:** Node CPU usage > 80%.

**Triage steps:**
```bash
kubectl top nodes
kubectl top pods --all-namespaces | sort -k3 -rn | head -20
```

**Resolution:** Stagger test Jobs or reduce concurrent workloads.

---

## PVCUsageHigh

**Meaning:** Test results PVC is > 80% full.

**Triage steps:**
```bash
kubectl exec -n qa-portfolio <pod-name> -- df -h
```

**Resolution:** Clean old test reports from the PVC or expand storage.

---

## BackupFailed

**Meaning:** The latest `db-backup` run in `data-pipeline` failed (`backup_last_status == 0`).

**Triage steps:**
```bash
kubectl --context k3d-portfolio-dev -n data-pipeline get jobs -l app.kubernetes.io/name=db-backup
kubectl --context k3d-portfolio-dev -n data-pipeline logs job/<job-name> -c dump
kubectl --context k3d-portfolio-dev -n data-pipeline logs job/<job-name> -c upload
```

**Common causes:** wrong DB password in Secrets Manager, LocalStack restarted (bucket lost), `host.k3d.internal` missing. See [DB-BACKUP.md](DB-BACKUP.md#排障).

---

## BackupStale

**Meaning:** No successful backup for more than 26 hours.

**Triage steps:**
```bash
kubectl --context k3d-portfolio-dev -n data-pipeline get cronjob db-backup   # SUSPEND / LAST SCHEDULE
kubectl --context k3d-portfolio-dev -n monitoring get pods -l app.kubernetes.io/name=prometheus-pushgateway
```

**Common causes:** CronJob suspended or never scheduled, Pushgateway unreachable, repeated `BackupFailed`.

---

## Silence an Alert

```bash
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-alertmanager 9093:9093
# Open http://localhost:9093 → Silences → New Silence
```

## Escalation

If alert persists after first responder triage: check the owning team's Slack channel history (see [Alert Routing](#alert-routing)) and open a GitHub issue in this repo.
