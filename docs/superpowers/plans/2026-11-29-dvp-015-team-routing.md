# REQ-DVP-015 — Alertmanager 按 team 路由 实施计划

**Issue:** #112 · **Branch:** `fix/dvp-015-team-routing` · **决策:** 方案 A（单一全局 webhook，各 receiver 用不同 `channel:`）

## 1. 路由树设计（`monitoring/prometheus-values.yaml` → `alertmanager.config`）

```yaml
route:
  receiver: slack-default            # FR-03 回落
  group_by: ['alertname', 'severity', 'project']
  group_wait: 30s / group_interval: 5m / repeat_interval: 4h
  routes:
    - matchers: [team="qa"]        receiver: slack-qa        routes: *critical
    - matchers: [team="infra"]     receiver: slack-infra     routes: *critical
    - matchers: [team="platform"]  receiver: slack-platform  routes: *critical
    - matchers: [team="security"]  receiver: slack-security  routes: *critical
    - matchers: [severity="critical"]  group_wait: 10s, repeat_interval: 1h   # 未知 team 的 critical
# *critical = [{ matchers: [severity="critical"], group_wait: 10s, repeat_interval: 1h }]（子路由继承父 receiver）
```

| Receiver | Channel |
|---|---|
| `slack-default` | `#alerts` |
| `slack-qa` | `#qa-alerts` |
| `slack-infra` | `#infra-alerts` |
| `slack-platform` | `#platform-alerts` |
| `slack-security` | `#security-alerts` |

- `slack_configs` 公共的 title / text 用 YAML anchor 复用，避免复制 5 份
- 去掉原 `severity="warning"` 子路由（与默认行为相同，属于冗余）
- `inhibit_rules` 不变
- 注释写明限制：Slack App webhook 绑定单一频道、会忽略 `channel:`，真实多频道需每个 team 一个 webhook（方案 B）

## 2. 测试（TDD：先写测试、确认失败）

新增 `tests/test-alertmanager-routes.sh`（需要 docker，与 `test-backup-alerts.sh` 同模式）：

| # | 断言 | 工具 |
|---|---|---|
| 1 | 抽出的 config 通过 `amtool check-config` | `prom/alertmanager`（固定 tag） |
| 2 | `team ∈ {qa,infra,platform,security}` × `severity ∈ {critical,warning}` → `slack-<team>` | `amtool config routes test` |
| 3 | 未知 team / 无 team 标签 → `slack-default` | 同上 |
| 4 | **漂移保护**：`monitoring/alertrules/*.yaml` 中出现的每个 `team:` 值都有对应路由（不会落到 default） | grep + amtool |
| 5 | 每个 team 路由下 critical 子路由 `group_wait=10s`、`repeat_interval=1h` | `yq` |
| 6 | 每个 receiver 的 channel 互不相同 | `yq` |

- config 用 `yq '.alertmanager.config'` 抽取；本机没有 yq 时用 `mikefarah/yq` 镜像（固定 tag）
- 变异验证：临时删掉一条 team 路由，测试 2 和 4 应失败

现有 `test-alertmanager-values.sh` 保持不变，它测的是 secret 挂载。

## 3. CI

`dvp-pr.yml` 的 `unit-tests` 加一步 `bash tests/test-alertmanager-routes.sh`。

## 4. 文档

| 文件 | 改动 |
|---|---|
| `docs/fixes/BUG-LIST.md` | Bug #5：现象 / 根因（#45 起只有一个 receiver，006 清理后未恢复）/ 修复 / 回归；测试结果表加一行 |
| `docs/guides/ALERT-RUNBOOK.md` | 新增「告警路由」小节：team → channel 表 + 本地验证命令 |
| `docs/guides/SECRETS-RBAC.md` | 删除 §后续待办 中的路由项 |
| `docs/requirements/REQUIREMENTS.md` | 015 详细节（FR / 验收）；状态改为 🔄 |
| `docs/CAPABILITY-MATRIX.md` | 「已知边界」删除告警路由行；监控行补充路由测试 |
| `README.md`（DVP） | Follow-up 删除 015 行 |
| `tests/test-capability-matrix.sh` | 随之调整：Follow-up 断言改为“不再包含 015” |
| `CLAUDE.md`（DVP） | 增加测试命令 |

## 5. 任务

| # | 任务 | 验证 |
|---|---|---|
| 1 | 写 `test-alertmanager-routes.sh` → RED | 现有配置下 team 路由断言失败 |
| 2 | 改路由树 → GREEN | 新测试全绿；`test-alertmanager-values.sh` 仍绿 |
| 3 | 变异验证 | 删一条路由后测试失败 |
| 4 | CI 接入 + CLAUDE.md | — |
| 5 | 文档 + 调整矩阵测试 | `test-capability-matrix.sh` 绿 |
| 6 | lint / shellcheck / CI | 全绿 |

**前置条件:** 本机启动 OrbStack（docker）。**不在范围内:** 真实 Slack 投递、每个 team 一个 webhook（方案 B）。
