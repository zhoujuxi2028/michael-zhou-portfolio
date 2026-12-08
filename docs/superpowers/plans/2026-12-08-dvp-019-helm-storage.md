# REQ-DVP-019 Helm 存储缺陷修复 Implementation Plan

**Goal:** 修复 k3d 实测发现的两个 chart 缺陷（Bug #9 / #10），并修正 TROUBLESHOOTING 的节点恢复判断。

**Architecture:** 只改 Helm 模板与 values；用 `tests/test-helm-production-safety.sh` 的渲染断言做 TDD（先红后绿）；守卫用 Helm `fail` 在渲染期拦截不安全组合。

**Tech Stack:** Helm 3.14（CI）/ 4.1（本机）、jq、yq（docker）、k3d。

> 第 2、3 阶段经用户同意合并（2026-12-08）。

---

## 缺陷与决策

| # | 缺陷 | 决策 |
|---|------|------|
| Bug #9 | `cypress.enabled=false` 仍渲染 `cypress-cache` PVC → `WaitForFirstConsumer` 永久 Pending → `helm --wait` 失败；`NOTES.txt` 不随开关 | PVC 与 NOTES 段落随 `cypress.enabled` / `newman.enabled` |
| Bug #10 | 生产 HPA（min 2）+ RWO `test-results` → 副本全部钉在 PV 所在节点，单节点故障即全停 | 用户选定「RWX + 渲染守卫」：新增 `storageClassName`；生产改 `ReadWriteMany`；多副本且非 RWX 时 `fail` |
| 文档 | TROUBLESHOOTING 仅以 `failed to find interface` 判定 | 增加「k3s 退出 → uncordon 循环」症状；NotReady 即重启节点 |

## Tasks

### Task 1: 失败测试（红）

**Files:** Modify `devops-platform-demo/tests/test-helm-production-safety.sh`

新增断言：

| 断言 | 期望 |
|------|------|
| 默认渲染 `cypress-cache` PVC | 1 |
| `cypress.enabled=false` 时 `cypress-cache` PVC | 0 |
| `cypress.enabled=false` 时 NOTES 不含 Cypress | true |
| `newman.enabled=false` 时 NOTES 不含 Newman | true |
| 生产 `test-results` accessMode | `ReadWriteMany` |
| 默认 `test-results` accessMode | `ReadWriteOnce` |
| `autoscaling.enabled=true` + RWO 渲染 | 失败且提示 `ReadWriteMany` |
| `replicaCount=2` + RWO 渲染 | 失败 |
| 本机实验覆盖（生产 + HPA 关 + RWO）渲染 | 成功 |
| `storageClassName` 设置时渲染、默认不渲染 | `nfs` / 无字段 |

Run: `bash tests/test-helm-production-safety.sh` → 新断言 FAIL。Commit。

### Task 2: Bug #9（绿）

**Files:** Modify `helm/qa-portfolio/templates/pvc.yaml`, `templates/NOTES.txt`

`cypress-cache` PVC 包 `{{- if .Values.cypress.enabled }}`；NOTES 的 Cypress / Newman 行按开关输出。Run 测试 → Bug #9 断言 PASS。Commit。

### Task 3: Bug #10（绿）

**Files:** Modify `templates/pvc.yaml`, `values.yaml`, `values-production.yaml`

- `values.yaml`：`storage.testResults.storageClassName: ""`、`storage.cypressCache.storageClassName: ""`
- `pvc.yaml`：`{{- with .storageClassName }}` 渲染；`test-results` 前加守卫：
  `(autoscaling.enabled 或 replicaCount > 1) 且 accessMode != ReadWriteMany` → `fail`
- `values-production.yaml`：`storage.testResults.accessMode: ReadWriteMany`

Run 测试 → 全部 PASS。Commit。

### Task 4: 文档与登记

**Files:** `docs/guides/TROUBLESHOOTING.md`、`docs/fixes/BUG-LIST.md`、`helm/qa-portfolio/README.md`（本机覆盖参数）、`CLAUDE.md`、`docs/requirements/req-register.md`、`docs/REQUIREMENTS-INDEX.md`

回归：`npm run validate`、`npm run lint`、`tests/test-helm-*.sh`、`tests/test-capability-matrix.sh`、`python3 scripts/check_sensitive.py`。Commit。

### Task 5: k3d 实测（第 4 阶段）

`helm install --wait`（生产 values + 本机覆盖 + `cypress.enabled=false`）成功，release `deployed`；守卫组合 `helm template` 失败。
