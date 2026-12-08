# Bug 列表与回归测试

## 🐛 Bug #1: Newman HTMLExtra 报告缺失

### 问题
```bash
# 运行时显示警告
newman: could not find 'htmlextra' reporter
# 结果：没有生成 newman/api-report.html
```

### 原因
官方镜像 `postman/newman:6-alpine` 没有安装 htmlextra reporter

### 修复
创建 `Dockerfile.newman`:
```dockerfile
FROM postman/newman:6-alpine
RUN npm install -g newman-reporter-htmlextra
```

修改 `docker-compose.yml`:
```yaml
newman:
  build:
    context: .
    dockerfile: Dockerfile.newman
```

### 回归测试
```bash
cd test-project

# 1. 构建镜像
docker compose build newman

# 2. 清理旧报告
rm -f newman/api-report.html

# 3. 运行测试
docker compose up newman

# 4. 验证
ls -lh newman/api-report.html
# ✅ 应该存在，大小 > 200KB
```

**验证点**:
- [ ] 没有 "could not find" 警告
- [ ] 文件存在: `newman/api-report.html`
- [ ] 文件大小 > 200KB
- [ ] 可以在浏览器打开

---

## 🐛 Bug #2: Cypress 测试被中断

### 问题
```bash
# 使用旧命令
docker compose up --abort-on-container-exit

# 结果：
# - 只跑了 01-api-tests.cy.js (7个测试)
# - 02-ui-tests.cy.js 没运行 (9个测试)
# - Cypress exit code: 137 (被杀)
# - 只有1个视频文件
```

### 原因
- Newman 6.2秒完成退出
- `--abort-on-container-exit` 杀掉还在运行的 Cypress（需要14秒）
- Cypress 被 SIGKILL 中断

### 修复
使用后台运行 + 等待所有容器完成：
```bash
# 旧命令（有问题 - 会提前中断）
docker compose up --abort-on-container-exit

# 方法1：后台运行 + 等待完成（推荐）
docker compose up -d
docker compose wait cypress newman

# 方法2：使用npm脚本
npm run docker:test:detached
```

更新 `package.json`:
```json
"docker:test:detached": "docker compose up -d && docker compose wait cypress newman"
```

**为什么这样解决**:
- `-d` 后台运行，不会在任何容器退出时自动停止
- `wait` 命令等待指定的容器全部完成
- Newman (6秒) 和 Cypress (15秒) 都能完整执行

### 回归测试

#### 方法1: 使用带日志的测试脚本（推荐）
```bash
cd test-project

# 运行完整回归测试（生成详细日志）
./run-regression-test-with-logs.sh

# 查看测试总结
cat test-logs/test-summary-*.txt

# 查看详细日志
ls -lh test-logs/
```

#### 方法2: 手动测试
```bash
cd test-project

# 1. 清理旧数据
rm -rf cypress/videos/*

# 2. 后台运行测试
docker compose up -d

# 3. 等待完成
docker compose wait cypress newman

# 4. 检查视频数量
ls cypress/videos/*.mp4 | wc -l
# ✅ 应该是 2

# 5. 检查测试数量
docker compose logs cypress | grep "All specs"
# ✅ 应该显示 16 passing

# 6. 清理
docker compose down
```

#### 方法3: 使用npm脚本
```bash
npm run docker:test        # 运行测试
npm run docker:test:logs   # 运行测试并生成日志
```

**验证点**:
- [ ] Newman 完成后 Cypress 继续运行（不被杀）
- [ ] Cypress exit code = 0（不是137）
- [ ] 生成2个视频文件
- [ ] 执行16个测试（不是7个）

---

## 🐛 Bug #3: 回归测试脚本日志解析错误

### 问题
```bash
# 运行测试脚本时显示错误的统计数据
[2026-02-21 14:15:25] ⚠️  Cypress: 39/16 测试执行（预期 16）
./run-regression-test-with-logs.sh: line 183: [: assertions: integer expression expected
[2026-02-21 14:15:25] ⚠️  Newman: assertions 断言（预期 18）
```

### 原因
- **Cypress**: 正则表达式 `grep -o "[0-9]*$"` 提取了错误的数字
- **Newman**: `awk '{print $2}'` 提取了字段名 "assertions" 而不是数值 "18"
- **Shell 错误**: 在整数比较中使用了非整数字符串

### 修复
修改 `run-regression-test-with-logs.sh` (line 172-189):

```bash
# 提取 Cypress 测试数量（使用 awk 精确匹配）
CYPRESS_TESTS=$(docker compose logs cypress 2>/dev/null | \
    grep "All specs passed" | \
    awk '{for(i=1;i<=NF;i++) if($i~/^[0-9]+$/ && $(i+1)~/^[0-9]+$/) {print $(i+1); exit}}' | \
    head -1)

# 提取 Newman 断言数量（使用 Perl regex lookbehind）
NEWMAN_ASSERTIONS=$(docker compose logs newman 2>/dev/null | \
    grep "assertions" | \
    grep -oP 'assertions\s*│\s*\K\d+' | \
    head -1)

# 验证并设置默认值
CYPRESS_TESTS=${CYPRESS_TESTS:-0}
NEWMAN_ASSERTIONS=${NEWMAN_ASSERTIONS:-0}

# 确保是整数
if ! [[ "$CYPRESS_TESTS" =~ ^[0-9]+$ ]]; then
    CYPRESS_TESTS=0
fi

if ! [[ "$NEWMAN_ASSERTIONS" =~ ^[0-9]+$ ]]; then
    NEWMAN_ASSERTIONS=0
fi
```

### 回归测试
```bash
cd test-project

# 运行修复后的脚本
./run-regression-test-with-logs.sh

# 验证结果
cat test-logs/test-summary-*.txt | grep -E "Cypress:|Newman:"
# ✅ 应该显示: Cypress: 16/16
# ✅ 应该显示: Newman 断言: 18
```

**验证点**:
- [ ] 无 "39/16" 错误
- [ ] 无 "assertions" 字符串错误
- [ ] 无 "integer expression expected" 错误
- [ ] 正确显示 "Cypress: 16/16 测试通过"
- [ ] 正确显示 "Newman: 18 断言通过"

---

## 🐛 Bug #4: Deploy Pipeline 冒烟测试 `newman: command not found`

### 问题
```text
DVP / Staging Smoke Test → Run Newman smoke test
line 3: newman: command not found
##[error]Process completed with exit code 127.
```
main 上每次 `DVP / Deploy Pipeline` 都失败在此步（2026-11-19 起最近 8 次全部失败），staging 冒烟测试从未真正执行。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001 迁移，#44） |
| 根因 | `Install Newman` 步骤为 `npm ci`，newman 只装到 `node_modules/.bin`（不在 `PATH`）；下一步直接调用 `newman` |
| 为何未被发现 | `dvp-deploy.yml` 仅在 push 到 main / 手动触发时运行，PR 门禁不跑；本机有全局 newman，直接调用可用 |

### 修复
`.github/workflows/dvp-deploy.yml`：
```diff
-          newman run postman/api-collection.json \
+          npx --no-install newman run postman/api-collection.json \
```

### 回归测试
```bash
# 1. 本地复现（去掉全局 newman，仅保留 node/npm/npx）
cd devops-platform-demo
env -i HOME="$HOME" PATH="<node-only-dir>:/usr/bin:/bin" bash -c 'newman --version'   # 期望 exit 127
env -i HOME="$HOME" PATH="<node-only-dir>:/usr/bin:/bin" bash -c \
  'npx --no-install newman run postman/api-collection.json -e postman/environment.json -r cli'  # 期望 0 failures

# 2. 合并前：修复分支手动触发（staging/production 均为 dry-run，不部署）
gh workflow run dvp-deploy.yml --ref fix/dvp-deploy-newman-smoke -f skip_production=true
gh run watch   # 期望 DVP / Staging Smoke Test ✅

# 3. 合并后：main 上 push 触发的 DVP / Deploy Pipeline 全绿
gh run list --workflow dvp-deploy.yml --branch main --limit 1
```

> **⚠️ 为何不能用文档 PR（如 #91）回归**：PR 的 CI 不运行 `dvp-deploy.yml`，PR 绿灯不能证明此 bug 已修复。

---

## 🐛 Bug #5: Alertmanager 所有 team 告警都发往 QA 频道（#112）

### 问题
告警规则带 `team` 标签（`qa`×3、`infra`×2、`platform`×2、`security`×3），但 Alertmanager 只有一个 receiver `slack-qa-team`，默认路由和 severity 子路由都指向它：
```bash
$ amtool config routes test --config.file=am.yml team=security severity=critical
slack-qa-team
```
infra / platform / security 告警全部进入 `#qa-alerts`，没有按责任方分流。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `73d417f`（REQ-DVP-002，#45）在同一文件新增第二个顶层 `alertmanager:` key（Slack 配置，只有 `slack-qa-team`）；YAML 重复 key 以后者为准，原有按 `team` 路由的块（`qa-team` / `infra-team`）从此失效 |
| 固化 | `48bc285`（REQ-DVP-006）删除前一个死块后，路由意图只留在待办里；待办只记 qa/infra，漏了 platform（009）/ security |
| 为何未被发现 | 没有路由测试，`test-alertmanager-values.sh` 只校验 secret 挂载；本地未跑完整监控栈 |

### 修复
`monitoring/prometheus-values.yaml`：4 条 `team="<x>"` 路由各接 `slack-<x>` receiver（独立 channel），critical 子路由保留 `10s` / `1h`；未知 / 缺失 team 回落到 `slack-default`。

### 回归测试
```bash
cd devops-platform-demo
bash tests/test-alertmanager-routes.sh   # 需 docker；26 断言，含规则 team 标签漂移检查
bash tests/test-alertmanager-delivery.sh # 需 docker；真实 Alertmanager → 模拟 Slack 接收端，14 断言
```

---

## 🐛 Bug #6: PR 门禁不阻断合并，production 不等待审批（REQ-REPO-03）

### 问题
CI 全红的 PR 仍可合并进 `main`；合并后 `DVP / Deploy Production` 不停下等待审批：
```bash
$ gh api repos/zhoujuxi2028/michael-zhou-portfolio/rules/branches/main -q '.[].type'
deletion
non_fast_forward
pull_request          # 无 required_status_checks
$ gh api repos/zhoujuxi2028/michael-zhou-portfolio/environments -q '.environments[] | select(.name=="production") | .protection_rules'
[]                    # 无 required_reviewers
```

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001，#44，2026-11-10）README 声明 `DVP / PR Gate` 为唯一必需 check、production 手动审批（`FR-CICD-011`），但仓库设置从未配置 |
| 技术阻碍 | `dvp-pr.yml` 使用 workflow 级 `paths`；直接设为必需会让非 DVP 的 PR 永远停在 "Expected — Waiting" |
| 为何未被发现 | 文档描述"应配置"而非核对"已配置"；没有校验仓库设置的检查；所有 PR 恰好 CI 绿，从未触发"红灯仍可合并" |
| 发现 | 2026-12-05 学习 PR 门禁时用 `gh api` 核对（PR #137 先将 README 改为如实描述） |

### 修复
REQ-REPO-03（计划：`docs/superpowers/plans/2026-12-05-repo-03-required-checks.md`）：`dvp-pr.yml` 每个 PR 都触发 + `changes` job 判定；`pr-gate` 判定脚本化；Ruleset 加必需 check `DVP / PR Gate`（绑定 GitHub Actions app `15368`）；`production` 配审批人。

### 回归测试
```bash
cd devops-platform-demo
bash tests/test-pr-gate-decision.sh     # Gate 判定真值表
bash tests/test-dvp-pr-workflow.sh      # workflow 结构断言 + actionlint
```
实测（REQ-REPO-03，#139 合并后）：故意改坏 RBAC 的探针 #141 在 Ruleset 生效前 `UNSTABLE`（红灯仍可合并）→ 生效后 `BLOCKED`；只改非 DVP 路径的探针 #140 / #142 均 `CLEAN`（Gate 约 3 秒）。

---

## 🐛 Bug #7: NetworkPolicy 对任意来源放行 80 端口（REQ-DVP-018）

### 问题
`values-production.yaml` 意图只允许 `ingress-nginx` 命名空间访问 results-server，渲染结果却有一条**不带 `from`** 的 ingress 规则：
```yaml
ingress:
  - ports: [{port: 80}]          # 无 from = 任意来源
  - from: [{namespaceSelector: ingress-nginx}]
    ports: [{port: 80}]          # 规则之间为 OR → 此条形同虚设
```
`allowFromNamespaces` 为空时同样对所有来源开放 80，而非拒绝全部入站。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001，#44，2026-11-10）`templates/networkpolicy.yaml` 第一条规则注释为"允许来自 Ingress 控制器"，但没写 `from` |
| 为何未被发现 | 渲染测试只覆盖 RBAC / ESO；`helm lint`、kubeconform 只校验结构，不校验 NetworkPolicy 语义 |
| 发现 | 2026-12-06 学习模块 4 渲染三套环境对比时 |

### 修复
删除无 `from` 的规则，只保留 `namespaceSelector` 规则；`allowFromNamespaces` 为空时渲染 `ingress: []`（拒绝全部入站）。

---

## 🐛 Bug #8: HPA 启用时 Deployment 仍固定 `replicas: 1`（REQ-DVP-018）

### 问题
production 渲染同时包含 `Deployment.spec.replicas: 1` 和 `HPA.minReplicas: 2`。每次 `helm upgrade` 或 ArgoCD 同步都把副本数重置为 1，HPA 再扩回 2 → Pod 反复重建，重置瞬间低于 HPA 下限。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001，#44）`templates/deployment.yaml` 无条件 `replicas: {{ .Values.replicaCount }}` |
| 缓解不完整 | ArgoCD production 应用对 `/spec/replicas` 有 `ignoreDifferences`，但未开 `RespectIgnoreDifferences` → 只隐藏差异，同步仍写回 1；`helm upgrade` 路径不受其影响 |
| 发现 | 同 Bug #7 |

### 修复
`{{- if not .Values.autoscaling.enabled }} replicas: ... {{- end }}`：HPA 启用时由 HPA 管理副本数（Helm 官方脚手架写法）。

### 回归测试（Bug #7、#8）
```bash
cd devops-platform-demo
bash tests/test-helm-production-safety.sh   # 需 docker（yq）+ jq；10 断言，进入 PR 门禁
```

---

## 🐛 Bug #9: 关闭 Cypress 仍创建 `cypress-cache` PVC，`helm --wait` 超时（REQ-DVP-019）

### 问题
`--set cypress.enabled=false` 时 Cypress Job 不渲染，但 `cypress-cache` PVC 照常创建。local-path 为 `WaitForFirstConsumer`，无 Pod 挂载 → PVC 永久 `Pending` → `helm install/upgrade --wait` 超时，release 标记为 `failed`（带 `--atomic` 时会回滚正常运行的服务）。`NOTES.txt` 同样无条件输出 Cypress / Newman 说明。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001，#44）`templates/pvc.yaml` 无条件渲染 `cypress-cache`；Job 模板有 `if .Values.cypress.enabled`，PVC 没有 |
| 为何未被发现 | 渲染测试只看对象是否存在 / 字段是否正确，不覆盖"开关关闭时附属资源也应消失"；CI 部署为 dry-run，不执行 `--wait` |
| 发现 | 2026-12-07 学习模块 5：生产 values + `cypress.enabled=false` 在 k3d 执行 `helm --wait` 超时 |

### 修复
`cypress-cache` PVC 包在 `{{- if .Values.cypress.enabled }}` 中；`NOTES.txt` 的 Cypress / Newman 段落按各自开关输出。

---

## 🐛 Bug #10: HPA 多副本 + RWO 存储，所有副本钉在同一节点（REQ-DVP-019）

### 问题
production 启用 HPA（min 2）+ PDB，但 `test-results` PVC 为 `ReadWriteOnce`。local-path PV 带 `nodeAffinity`，所有副本只能调度到 PV 所在节点：
```
0/3 nodes are available: 1 node(s) didn't match PersistentVolume's node affinity,
2 node(s) had untolerated taint {node.kubernetes.io/unreachable}
```
该节点故障时服务完全中断，HPA / PDB 提供的高可用名不副实。云盘（EBS、Azure Disk）的 RWO 同样只能挂一个节点。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | `42938b6`（REQ-DVP-001，#44）`storage.testResults.accessMode: ReadWriteOnce` 与 production `autoscaling.enabled: true` 同时引入 |
| 为何未被发现 | 渲染结果每个对象单独看都合法；问题只在"多副本 × 卷访问模式 × 节点拓扑"组合下出现 |
| 发现 | 2026-12-07 学习模块 5：k3d agent 节点故障期间，results-server 新 Pod 全部 `Pending`，READY `0/2` |

### 修复
| 项 | 变更 |
|----|------|
| `values.yaml` | 新增 `storage.*.storageClassName`（空 = 集群默认） |
| `values-production.yaml` | `storage.testResults.accessMode: ReadWriteMany` |
| `templates/pvc.yaml` | 渲染守卫：`autoscaling.enabled` 或 `replicaCount > 1` 且 accessMode ≠ `ReadWriteMany` → `fail` |

> **⚠️ 破坏性变更（有意）：** 多副本 + RWO 的 values 升级本 chart 后渲染失败。本机 k3d（local-path 仅 RWO）部署生产 values 需加 `--set autoscaling.enabled=false --set podDisruptionBudget.enabled=false --set storage.testResults.accessMode=ReadWriteOnce`。真实 RWX 挂载本机未验证。
（单副本时同时关闭 PDB：`minAvailable: 1` + 1 副本 → 允许中断数 0，节点 drain 会卡住。）

> **⚠️ 存量迁移：** PVC `spec` 创建后不可变（`spec is immutable after creation`）。已有 RWO release 不能直接 `helm upgrade` 到 RWX，需先备份 `test-results` → 删除 PVC → 升级重建。`helm upgrade --dry-run=server` 发现不了此问题，`kubectl apply --dry-run=server` 可以。

### 回归测试（Bug #9、#10）
```bash
cd devops-platform-demo
bash tests/test-helm-production-safety.sh   # 25 断言（Bug #7–#10），进入 PR 门禁
```

---

## 🐛 Bug #11: 无人处理的 production 审批卡住后续所有部署（REQ-DVP-020，#166）

### 问题
`dvp-deploy.yml` 为 workflow 级串行（`cancel-in-progress: false`），等待审批的时间也占着队列。2026-12-07 run 47803347275 等待 15.5 小时；#164 合并后的 run 47956061909 一直 `pending`，最终被后续 run 顶替为 `cancelled`。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | REQ-DVP-001（#44）workflow 级 `concurrency`；REQ-REPO-03（#139）为 production 配审批人后才实际出现长时间等待 |
| 为何未被发现 | 此前每次合并后都及时审批；只有"合并后无人处理"时暴露 |
| 发现 | 2026-12-08 处理 REQ-DVP-019 部署审批时 |

### 修复
去掉 workflow 级 `concurrency`；staging 两个 job 用 `dvp-deploy-staging`（不取消）；`deploy-production` 用 `dvp-deploy-production` + `cancel-in-progress: true`，新提交到达时取消旧的待审批。

> **附带（Environment 设置）：** production 部署分支限制为仅 `main`（此前 `deployment_branch_policy: null`，任意分支 dispatch 经审批即可部署）。回滚：`PUT environments/production` 时 `deployment_branch_policy: null`。

> **⚠️ 取舍：** `cancel-in-progress` 也会取消正在执行的 production 部署。当前为 dry-run，风险可忽略；接入真实部署时需拆分"审批 job + 部署 job"（见 PIPELINE-GUIDE）。

---

## 🐛 Bug #12: 审批人拒绝与部署失败无法区分（REQ-DVP-020，#166）

### 问题
Reject 后 `deploy-production` 的 `conclusion=failure`、`steps=0`，Deploy Summary 显示 `failure`；开启 Slack 通知时 `notify-failure` 会把主动拒绝当成故障告警。

### 原因
| 项 | 说明 |
|----|------|
| 引入 | REQ-DVP-001（#44）`deploy-summary` 只读 `needs.deploy-production.result` |
| 关键事实 | GitHub 对拒绝没有单独的 job 结论；只有 `GET /actions/runs/{id}/approvals` 记录 `state: rejected` |
| 发现 | 同 Bug #11 |

### 修复
`scripts/deploy-production-status.sh` 把结果分为 `success` / `skipped` / `superseded` / `rejected:<reviewer>` / `failure`；`deploy-summary` 加 `actions: read` 读取审批记录并输出 `rejected`；`notify-failure` 依赖 summary，拒绝时跳过。审批记录读取失败按真实失败处理（宁可多报警）。

### 回归测试（Bug #11、#12）
```bash
cd devops-platform-demo
bash tests/test-deploy-production-status.sh   # 需 jq；10 条真值表
bash tests/test-dvp-deploy-workflow.sh        # 需 docker（yq）+ actionlint；14 条结构断言
```

---

## ✅ 完整回归测试（一键执行）

```bash
#!/bin/bash
cd test-project

echo "=== 清理环境 ==="
rm -rf newman/api-report.html cypress/videos/*
docker compose down -v

echo ""
echo "=== Bug #1: 构建镜像 ==="
docker compose build newman

echo ""
echo "=== 运行所有测试 ==="
docker compose up --exit-code-from cypress

echo ""
echo "=== 验证结果 ==="
echo "Newman报告: $(ls -lh newman/api-report.html 2>/dev/null || echo '❌ 不存在')"
echo "视频数量: $(ls cypress/videos/*.mp4 2>/dev/null | wc -l)"
echo "退出码: $?"

# 快速检查
if [ -f newman/api-report.html ] && [ $(ls cypress/videos/*.mp4 2>/dev/null | wc -l) -eq 2 ]; then
  echo ""
  echo "✅ 所有Bug已修复！"
else
  echo ""
  echo "❌ 仍有问题，请检查上面的输出"
fi
```

**保存为**: `test-project/run-regression-test.sh`

**使用**:
```bash
chmod +x run-regression-test.sh
./run-regression-test.sh
```

---

## 📊 测试结果记录

| Bug | 描述 | 状态 | 备注 |
|-----|------|------|------|
| #1 | Newman HTMLExtra 缺失 | ✅ 通过 | 报告生成 235 KB（`newman/api-report.html`）；镜像断言 htmlextra 1.23.1 |
| #2 | Cypress 测试中断 | ✅ 通过 | 2 个 spec 均执行；CI E2E（Cypress 16.3.0）通过 |
| #3 | 回归脚本日志解析错误 | ✅ 通过 | 无 `39/16` 错误；当前套件 Cypress 17/17、Newman 18 断言 |
| #4 | Deploy 冒烟测试 newman 未找到 | ✅ 通过 | 本地 ✅；分支手动触发 run 45739365526 ✅（7 请求 / 18 断言 / 0 失败）；main push run 45749279264 ✅（#92 合并后全部 stage 通过；#91 先合并的 run 45749250835 仍失败，符合预期） |
| #5 | 所有 team 告警发往 QA 频道 | ✅ 通过 | 修复前 23/26 失败（全部落到 `slack-qa-team`）；修复后 `test-alertmanager-routes.sh` 26/26；删除一条 team 路由的变异测试可被检出；`test-alertmanager-delivery.sh` 14/14（旧配置 10/14 失败：消息全部到 `#qa-alerts`） |
| #6 | PR 门禁不阻断合并、production 不等审批 | ✅ 通过 | 修复前 #141（RBAC 改坏）`UNSTABLE` 可合并 → 修复后 `BLOCKED`；非 DVP 探针 #140 / #142 `CLEAN`；`test-pr-gate-decision.sh` 10/10（变异"放开 skipped"可检出）；`test-dvp-pr-workflow.sh` 27/27；Ruleset 必需 check + `production` reviewer 经 `gh api` 核对（#139） |
| #7 | NetworkPolicy 对任意来源放行 80 | ✅ 通过 | 修复前 `test-helm-production-safety.sh` 3 条 FAIL（无 from 规则、空列表未拒绝、HPA replicas）；修复后 10/10；`helm lint` 4 套 values 通过 |
| #8 | HPA 启用时固定 replicas=1 | ✅ 通过 | 修复后 production 渲染无 `spec.replicas`，默认渲染保留 `replicas: 1` |
| #9 | 关闭 Cypress 仍建 PVC，`--wait` 超时 | ✅ 通过 | 修复前 `test-helm-production-safety.sh` 新增 12 条中 8 条 FAIL；修复 #9 后剩 4 条；k3d 实测：修复前 `--wait` 4 分钟超时、release `failed` → 修复后 13s `deployed`，无 `cypress-cache` PVC |
| #10 | HPA + RWO 副本钉在单节点 | ✅ 通过 | 修复后 25/25（含 NOTES 渲染非空守卫；NOTES 回退的变异可检出）；`autoscaling.enabled=true` / `replicaCount=2` + RWO 渲染失败并提示 `ReadWriteMany`；`helm lint` 4 套 values 通过；k3d 实测：生产 values + RWO `helm upgrade` 被守卫拒绝、release 停在原 revision；RWO→RWX 存量 PVC 被 API 拒绝（已写入迁移说明） |
| #11 | 无人审批卡住部署队列 | ✅ 通过 | 分支实测：Run 1 等审批时 Run 2 到达 production → Run 1 `cancelled`、Run 2 staging 不受阻（48013390468 / 48013586152）；`test-dvp-deploy-workflow.sh` 14/14，换回 main 版 workflow 13 条 FAIL |
| #12 | 拒绝与失败无法区分 | ✅ 通过 | `test-deploy-production-status.sh` 10/10；GitHub 实测三条路径：批准 `success`（48014678084）、被取代 `superseded`（48014515296）、拒绝 `rejected:zhoujuxi2028`（48018824501，`notify-failure` 跳过） |
| 附带 | production 无部署分支限制 | ✅ 通过 | Environment 设为仅 `main`（2026-12-08，经用户确认）；feature 分支 dispatch 的 production 被拒：`Branch ... is not allowed to deploy to production`（48022771342），summary 记为 `failure` 并告警（越权尝试应告警） |

**测试日期**: 2026-12-08
**测试人**: Michael Zhou

---

## 🎯 5分钟快速验证

```bash
cd test-project
docker compose build newman
rm -rf newman/api-report.html cypress/videos/*
docker compose up --exit-code-from cypress
ls -lh newman/api-report.html
ls cypress/videos/
```

**期望**:
- ✅ `newman/api-report.html` 存在
- ✅ `cypress/videos/` 有2个 .mp4 文件
- ✅ 退出码 = 0
