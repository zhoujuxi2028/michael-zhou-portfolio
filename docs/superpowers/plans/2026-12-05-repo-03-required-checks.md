# REQ-REPO-03 Required CI Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CI 失败的 PR 不能合并进 `main`；`production` 部署需人工审批。

**类型：** 缺陷修复 —— DVP **Bug #6**：REQ-DVP-001 / `FR-CICD-011` 承诺的门禁与 production 审批从未在仓库设置中生效（引入 `42938b6`，#44）。分类与 Bug 记录见 #138。

**Architecture:** `dvp-pr.yml` 去掉 workflow 级 `paths`，改为每个 PR 都触发；新增 `changes` job（`dorny/paths-filter@v4`）输出 `dvp`，其余 job 按 `dvp` 条件执行。`pr-gate` 的判定逻辑抽成可单测的脚本：`dvp=false` 时 skipped 视为通过，`dvp=true` 时必须全部 success。最后在 Ruleset 中把 `DVP / PR Gate`（绑定 GitHub Actions app）设为必需 check，并给 `production` Environment 配审批人。

**Tech Stack:** GitHub Actions、`dorny/paths-filter@v4`、Bash、`mikefarah/yq:4.54.3`（docker）、actionlint 1.7.12、`gh api`（Rulesets / Environments）

**范围决定（Stage 1 评审，2026-12-05）：**

| 项 | 决定 |
|----|------|
| 必需 check | 仅 `DVP / PR Gate` |
| `production` 审批人 | 纳入，`zhoujuxi2028`（id `242555991`），允许自审 |
| PR 审批人数 | 保持 0 |
| `ci.yml` 汇总 gate | 不在范围 |

---

## 文件结构

| 文件 | 操作 | 职责 |
|------|------|------|
| `devops-platform-demo/scripts/pr-gate-decision.sh` | 新建 | PR Gate 判定：输入 `changes` 结果、`dvp`、各 job 结果 → 退出码 |
| `devops-platform-demo/tests/test-pr-gate-decision.sh` | 新建 | 判定脚本真值表单测（无依赖） |
| `devops-platform-demo/tests/test-dvp-pr-workflow.sh` | 新建 | workflow 结构断言（yq via docker）+ actionlint |
| `.github/workflows/dvp-pr.yml` | 修改 | 去 `paths`；加 `changes`；8 个 job 加条件；`pr-gate` 调脚本；`push-metrics` 条件；`unit-tests` 跑新测试 |
| `devops-platform-demo/CLAUDE.md` | 修改 | 新增测试命令 |
| `devops-platform-demo/README.md`、`docs/CAPABILITY-MATRIX.md` | 修改（Task 8） | "现状"更新为已强制 |
| `docs/REQUIREMENTS-INDEX.md`、`docs/requirements/req-register.md` | 修改（Task 8） | REQ-REPO-03 关闭 |
| Ruleset `15632087`、Environment `production` | GitHub 设置（Task 6、7） | 执行前需用户确认 |

## PR Gate 判定真值表

| `changes` 结果 | `dvp` | 子 job 结果 | Gate |
|---------------|-------|------------|------|
| 非 `success` | 任意 | 任意 | ❌ |
| `success` | `true` | 全部 `success` | ✅ |
| `success` | `true` | 任一 `failure` / `cancelled` / `skipped` | ❌ |
| `success` | `false` | 全部 `skipped` 或 `success` | ✅ |
| `success` | `false` | 任一 `failure` / `cancelled` | ❌ |
| `success` | 其他值 | 任意 | ❌ |

## 上线顺序与回滚

| 顺序 | 动作 | 回滚 |
|------|------|------|
| 1 | Task 1–4 合并（workflow 改造，此时尚未强制） | revert PR |
| 2 | Task 5 验证非 DVP PR 上 Gate 快速通过 | — |
| 3 | Task 6 Ruleset 加必需 check | `gh api -X PUT .../rulesets/15632087 --input /tmp/ruleset-15632087.backup.json` |
| 4 | Task 7 `production` 加审批人 | `gh api -X PUT .../environments/production --input - <<<'{"reviewers":[]}'` |
| 5 | Task 8 验收 + 文档关闭 | — |

> **⚠️ 顺序约束：** Task 6 必须在 Task 1–4 合并且 Task 5 验证通过之后执行，否则非 DVP PR 会被永久卡在 "Expected — Waiting"。

---

### Task 1: PR Gate 判定脚本（TDD）

**Files:**
- Create: `devops-platform-demo/tests/test-pr-gate-decision.sh`
- Create: `devops-platform-demo/scripts/pr-gate-decision.sh`

- [ ] **Step 1: 写失败的测试**

```bash
#!/usr/bin/env bash
# PR Gate decision truth table for REQ-REPO-03.
# Run: bash tests/test-pr-gate-decision.sh
set -euo pipefail

SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/scripts/pr-gate-decision.sh"
passed=0
failed=0

# expect <description> <want-exit> <args...>
expect() {
  local desc=$1 want=$2 got=0
  shift 2
  bash "$SCRIPT" "$@" >/dev/null 2>&1 || got=$?
  if [ "$got" = "$want" ]; then
    echo "PASS $desc"; passed=$((passed + 1))
  else
    echo "FAIL $desc (exit $got, want $want)"; failed=$((failed + 1))
  fi
}

expect "dvp=true, all success -> pass"        0 success true  lint=success build=success
expect "dvp=true, one failure -> fail"        1 success true  lint=success build=failure
expect "dvp=true, one skipped -> fail"        1 success true  lint=success build=skipped
expect "dvp=true, one cancelled -> fail"      1 success true  lint=success build=cancelled
expect "dvp=false, all skipped -> pass"       0 success false lint=skipped build=skipped
expect "dvp=false, one failure -> fail"       1 success false lint=skipped build=failure
expect "changes failed -> fail"               1 failure true  lint=success
expect "changes skipped -> fail"              1 skipped ''    lint=skipped
expect "invalid dvp value -> fail"            1 success maybe lint=success
expect "missing job results -> usage error"   2 success true

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]
```

- [ ] **Step 2: 运行，确认失败**

Run: `cd devops-platform-demo && bash tests/test-pr-gate-decision.sh`
Expected: 全部 `FAIL ... (exit 127, want N)`（脚本不存在），`exit=1`

- [ ] **Step 3: 最小实现**

```bash
#!/usr/bin/env bash
# PR Gate decision (REQ-REPO-03).
# Usage: pr-gate-decision.sh <changes_result> <dvp_changed> <job>=<result> [...]
#   dvp_changed=true  -> every job must be success
#   dvp_changed=false -> jobs may be skipped (or success), never failure/cancelled
set -euo pipefail

if [ $# -lt 3 ]; then
  echo "usage: $0 <changes_result> <dvp_changed> <job>=<result> [...]" >&2
  exit 2
fi

changes_result=$1
dvp=$2
shift 2

echo "changes:     $changes_result"
echo "dvp_changed: ${dvp:-<empty>}"

if [ "$changes_result" != "success" ]; then
  echo "::error::change detection did not succeed ($changes_result)"
  exit 1
fi

case "$dvp" in
  true)  allowed='^success$' ;;
  false) allowed='^(success|skipped)$' ;;
  *)     echo "::error::invalid dvp_changed '$dvp'"; exit 1 ;;
esac

rc=0
for kv in "$@"; do
  job=${kv%%=*}
  result=${kv#*=}
  printf '%-15s %s\n' "$job" "$result"
  if ! [[ $result =~ $allowed ]]; then
    echo "::error::$job is '$result' (dvp_changed=$dvp)"
    rc=1
  fi
done

if [ "$rc" -eq 0 ]; then
  echo "✅ PR gate passed (dvp_changed=$dvp)"
fi
exit "$rc"
```

- [ ] **Step 4: 运行，确认通过**

Run: `cd devops-platform-demo && bash tests/test-pr-gate-decision.sh`
Expected: `passed=10 failed=0`，`exit=0`

- [ ] **Step 5: 提交**

```bash
git add devops-platform-demo/scripts/pr-gate-decision.sh devops-platform-demo/tests/test-pr-gate-decision.sh
git commit -m "test(ci): add pr-gate decision script with truth table tests"
```

---

### Task 2: workflow 结构测试（先写，确认对现状失败）

**Files:**
- Create: `devops-platform-demo/tests/test-dvp-pr-workflow.sh`

- [ ] **Step 1: 写测试**

```bash
#!/usr/bin/env bash
# Structural assertions on .github/workflows/dvp-pr.yml for REQ-REPO-03.
# Needs docker (yq) ; actionlint local binary or docker image.
# Run: bash tests/test-dvp-pr-workflow.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WF="$ROOT/.github/workflows/dvp-pr.yml"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
ACTIONLINT_IMAGE="${ACTIONLINT_IMAGE:-rhysd/actionlint:1.7.12}"
GATED_IF="needs.changes.outputs.dvp == 'true'"
passed=0
failed=0

yq() { docker run --rm -i "$YQ_IMAGE" "$1" <"$WF"; }

check() {  # check <description> <got> <want>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (got '$2', want '$3')"; failed=$((failed + 1))
  fi
}

check "no workflow-level paths filter" "$(yq '.on.pull_request.paths')" "null"
check "changes job exposes dvp output" "$(yq '.jobs.changes.outputs.dvp | . != null')" "true"

filters=$(yq '.jobs.changes.steps[] | select(.id == "filter") | .with.filters')
for p in "devops-platform-demo/**" ".github/workflows/dvp-*.yml" "README.md" "docs/REQUIREMENTS-INDEX.md"; do
  check "dvp filter includes $p" "$(grep -cF "'$p'" <<<"$filters")" "1"
done

all_jobs=$(yq '.jobs | keys | .[]')
gated_jobs=$(grep -vxE 'changes|pr-gate|push-metrics' <<<"$all_jobs")
for j in $gated_jobs; do
  check "$j needs changes" "$(yq "[.jobs[\"$j\"].needs] | flatten | contains([\"changes\"])")" "true"
  check "$j gated on dvp" "$(yq ".jobs[\"$j\"].if")" "$GATED_IF"
done

want_needs=$(grep -vxE 'pr-gate|push-metrics' <<<"$all_jobs" | sort | tr '\n' ' ')
got_needs=$(yq '[.jobs["pr-gate"].needs] | flatten | .[]' | sort | tr '\n' ' ')
check "pr-gate aggregates every job" "$got_needs" "$want_needs"
check "pr-gate always runs" "$(yq '.jobs["pr-gate"].if')" "always()"
check "pr-gate uses decision script" \
  "$(yq '.jobs["pr-gate"].steps[].run' | grep -c 'scripts/pr-gate-decision.sh')" "1"
check "push-metrics skipped when dvp=false" \
  "$(yq '.jobs["push-metrics"].if')" "always() && $GATED_IF"

if command -v actionlint >/dev/null 2>&1; then
  lint_out=$(actionlint "$WF" 2>&1) && lint_rc=0 || lint_rc=$?
else
  lint_out=$(docker run --rm -v "$ROOT:/repo" -w /repo "$ACTIONLINT_IMAGE" -color=false \
    .github/workflows/dvp-pr.yml 2>&1) && lint_rc=0 || lint_rc=$?
fi
[ "$lint_rc" -eq 0 ] || echo "$lint_out"
check "actionlint clean" "$lint_rc" "0"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]
```

- [ ] **Step 2: 对现状运行，确认失败**

Run: `cd devops-platform-demo && bash tests/test-dvp-pr-workflow.sh`
Expected: `passed=3 failed=24`，`exit=1`。PASS 的 3 条为 `pr-gate aggregates every job`、`pr-gate always runs`、`actionlint clean`；FAIL 含 paths filter、`changes` 输出、4 条 filter 路径、8 个 job × 2、`pr-gate uses decision script`、`push-metrics` 条件（2026-12-05 spike 实测）

- [ ] **Step 3: 提交测试**

```bash
git add devops-platform-demo/tests/test-dvp-pr-workflow.sh
git commit -m "test(ci): add dvp-pr workflow structure assertions"
```

---

### Task 3: 改造 `dvp-pr.yml`

**Files:**
- Modify: `.github/workflows/dvp-pr.yml`

- [ ] **Step 1: 删除 workflow 级 `paths`（第 12–16 行）**

```yaml
on:
  pull_request:
    branches: [main]
  workflow_dispatch:
```

并在文件头注释追加一行：`# REQ-REPO-03：每个 PR 都触发，由 changes job 判定是否涉及 DVP；DVP / PR Gate 为 main Ruleset 必需 check。`

- [ ] **Step 2: 在 `jobs:` 下最前面新增 `changes` job**

```yaml
  # ---------------------------------------------------------------------------
  # Job 0: Detect Changes —— 判定 PR 是否涉及 DVP（REQ-REPO-03）
  # workflow_dispatch 一律视为 dvp=true
  # ---------------------------------------------------------------------------
  changes:
    name: DVP / Detect Changes
    runs-on: ubuntu-latest
    timeout-minutes: 2
    defaults:
      run:
        working-directory: .
    outputs:
      dvp: ${{ github.event_name != 'pull_request' || steps.filter.outputs.dvp == 'true' }}
    steps:
      - uses: dorny/paths-filter@v4
        id: filter
        if: github.event_name == 'pull_request'
        with:
          filters: |
            dvp:
              - 'devops-platform-demo/**'
              - '.github/workflows/dvp-*.yml'
              - 'README.md'
              - 'docs/REQUIREMENTS-INDEX.md'
```

- [ ] **Step 3: 8 个 job（`lint`、`unit-tests`、`build`、`security-scan`、`policy-check`、`quality-gate`、`elastic-demo`、`e2e`）各在 `runs-on:` 前加两行**

```yaml
    needs: changes
    if: needs.changes.outputs.dvp == 'true'
```

`e2e` / `elastic-demo` 内部已有的 "Detect ... changes" 步骤保持不变（步骤级跳过，job 仍为 success）。

- [ ] **Step 4: 替换 `pr-gate` 的 `needs` 与 steps**

```yaml
    needs: [changes, lint, unit-tests, build, security-scan, policy-check, quality-gate, e2e, elastic-demo]
    if: always()
    ...
    steps:
      - name: Checkout decision script
        uses: actions/checkout@v7
        with:
          sparse-checkout: devops-platform-demo/scripts

      - name: Aggregate PR check results
        shell: bash
        run: |
          bash devops-platform-demo/scripts/pr-gate-decision.sh \
            "${{ needs.changes.result }}" "${{ needs.changes.outputs.dvp }}" \
            lint=${{ needs.lint.result }} \
            unit-tests=${{ needs.unit-tests.result }} \
            build=${{ needs.build.result }} \
            security-scan=${{ needs.security-scan.result }} \
            policy-check=${{ needs.policy-check.result }} \
            quality-gate=${{ needs.quality-gate.result }} \
            e2e=${{ needs.e2e.result }} \
            elastic-demo=${{ needs.elastic-demo.result }}
```

保留 `defaults.run.working-directory: .` 及其 PDEF-002 注释。

- [ ] **Step 5: `push-metrics` 只在 DVP 变更时运行**

```yaml
    needs: [changes, lint, unit-tests, build, security-scan, policy-check, quality-gate, e2e, pr-gate]
    if: always() && needs.changes.outputs.dvp == 'true'
```

- [ ] **Step 6: `unit-tests` job 在 "Capability matrix doc contract tests" 步骤后新增**

```yaml
      - name: PR gate decision tests (REQ-REPO-03)
        run: bash tests/test-pr-gate-decision.sh

      - name: PR workflow structure tests (REQ-REPO-03)
        run: bash tests/test-dvp-pr-workflow.sh
```

- [ ] **Step 7: 运行两个测试，确认通过**

Run: `cd devops-platform-demo && bash tests/test-pr-gate-decision.sh && bash tests/test-dvp-pr-workflow.sh`
Expected: `passed=10 failed=0`；workflow 测试 `passed=27 failed=0`（含 `actionlint clean`），`exit=0`

- [ ] **Step 8: 提交**

```bash
git add .github/workflows/dvp-pr.yml
git commit -m "ci(dvp): run PR pipeline on every PR and gate jobs on DVP changes"
```

---

### Task 4: 文档命令 + PR

**Files:**
- Modify: `devops-platform-demo/CLAUDE.md`（"能力矩阵（REQ-DVP-014）"节后）

- [ ] **Step 1: 新增一节**

````markdown
## PR 门禁（REQ-REPO-03）
```bash
bash tests/test-pr-gate-decision.sh     # 无依赖；Gate 判定真值表
bash tests/test-dvp-pr-workflow.sh      # 需 docker（yq）+ actionlint；workflow 结构断言
```
````

- [ ] **Step 2: 回归**

Run: `cd devops-platform-demo && export PATH="$HOME/.nvm/versions/node/v26.13.1/bin:$PATH" && npm run lint && bash tests/test-capability-matrix.sh && bash tests/test-helm-secrets-rbac.sh`
Expected: 全部 `exit=0`

- [ ] **Step 3: 提交、推送、开 PR**

```bash
git add devops-platform-demo/CLAUDE.md
git commit -m "docs(dvp): document PR gate tests"
git push -u origin feature/repo-03-required-checks
gh pr create --base main --title "ci(dvp): make PR gate always report for required checks (REQ-REPO-03)" --body-file <prepared>
```

- [ ] **Step 4: 本 PR 的 CI 验证（DVP 路径已变更）**

Run: `gh pr checks <PR> --watch`
Expected: `DVP / Detect Changes` success；8 个子 job 正常运行；`DVP / PR Gate` success，日志含 `dvp_changed: true`

> **Stage 3 结束，暂停等待评审合并。**

---

### Task 5: 验证非 DVP PR（Ruleset 尚未强制）

- [ ] **Step 1: 开临时 draft PR，只改非 DVP 路径**

```bash
git switch -c test/repo-03-non-dvp origin/main
printf '\n' >> edi-reporting-demo/README.md
git add edi-reporting-demo/README.md
git commit -m "test: non-DVP change for REQ-REPO-03 (do not merge)"
git push -u origin test/repo-03-non-dvp
gh pr create --draft --base main --title "test: REQ-REPO-03 non-DVP probe (do not merge)" --body "Probe only; will be closed."
```

- [ ] **Step 2: 观察**

Run: `gh pr checks <PR> --watch`
Expected: `DVP / Detect Changes` success；8 个子 job **skipped**；`DVP / PR Gate` **success**（日志 `dvp_changed: false`），总耗时 < 1 分钟

- [ ] **Step 3: 关闭并删除非 DVP 探针**

```bash
gh pr close <PR> --delete-branch
git switch main && git branch -D test/repo-03-non-dvp
```

- [ ] **Step 4: 采集 Bug #6 "修复前"证据（RBAC 探针，保留到 Task 8）**

```bash
git switch -c test/repo-03-blocked origin/main
sed -i '' 's/verbs: \["get", "list"\]/verbs: ["*"]/' devops-platform-demo/helm/qa-portfolio/templates/role.yaml
git add devops-platform-demo/helm/qa-portfolio/templates/role.yaml
git commit -m "test: break RBAC to prove gate blocks merge (do not merge)"
git push -u origin test/repo-03-blocked
gh pr create --draft --base main --title "test: REQ-REPO-03 blocked probe (do not merge)" --body "Probe only; will be closed."
gh pr checks <BLOCKED_PR> --watch; gh pr ready <BLOCKED_PR>
gh pr view <BLOCKED_PR> --json mergeStateStatus -q .mergeStateStatus
git switch main
```

Expected: `DVP / Unit Tests` failure（`FAIL Role has no wildcard`）→ `DVP / PR Gate` failure；`mergeStateStatus` = `UNSTABLE`（红灯但**仍可合并** = Bug #6 复现）。

> **⚠️ 不要合并该 PR。** Task 8 Step 1 复查同一 PR，结束后关闭并删分支。

---

### Task 6: Ruleset 加必需 check（⚠️ 执行前需用户确认）

- [ ] **Step 1: 备份当前 Ruleset**

```bash
gh api repos/zhoujuxi2028/michael-zhou-portfolio/rulesets/15632087 \
  | jq '{name, target, enforcement, conditions, rules, bypass_actors}' > /tmp/ruleset-15632087.backup.json
jq '.rules | map(.type)' /tmp/ruleset-15632087.backup.json
```

Expected: `["deletion","non_fast_forward","pull_request"]`

- [ ] **Step 2: 生成新配置并应用**

```bash
jq '.rules += [{
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "do_not_enforce_on_create": false,
        "required_status_checks": [{"context": "DVP / PR Gate", "integration_id": 15368}]
      }}]' /tmp/ruleset-15632087.backup.json > /tmp/ruleset-15632087.new.json
gh api -X PUT repos/zhoujuxi2028/michael-zhou-portfolio/rulesets/15632087 --input /tmp/ruleset-15632087.new.json \
  -q '.rules | map(.type)'
```

Expected: `["deletion","non_fast_forward","pull_request","required_status_checks"]`

- [ ] **Step 3: 核对生效**

Run: `gh api repos/zhoujuxi2028/michael-zhou-portfolio/rules/branches/main -q '.[] | select(.type=="required_status_checks") | .parameters.required_status_checks'`
Expected: `[{"context":"DVP / PR Gate","integration_id":15368}]`

回滚：`gh api -X PUT repos/zhoujuxi2028/michael-zhou-portfolio/rulesets/15632087 --input /tmp/ruleset-15632087.backup.json`

---

### Task 7: `production` Environment 审批人（⚠️ 执行前需用户确认）

- [ ] **Step 1: 应用**

```bash
gh api -X PUT repos/zhoujuxi2028/michael-zhou-portfolio/environments/production --input - <<'EOF'
{"reviewers":[{"type":"User","id":242555991}],"prevent_self_review":false}
EOF
```

- [ ] **Step 2: 核对**

Run: `gh api repos/zhoujuxi2028/michael-zhou-portfolio/environments/production -q '.protection_rules[] | select(.type=="required_reviewers") | .reviewers[].reviewer.login'`
Expected: `zhoujuxi2028`

回滚：`gh api -X PUT repos/zhoujuxi2028/michael-zhou-portfolio/environments/production --input - <<<'{"reviewers":[]}'`

---

### Task 8: 验收 + 文档关闭（Stage 4–5）

- [ ] **Step 1: 失败 PR 被阻断（修复后）** — 复用 Task 5 Step 4 保留的 RBAC 探针 PR

Run: `gh pr view <BLOCKED_PR> --json mergeStateStatus -q .mergeStateStatus`
Expected: `BLOCKED`（Task 5 时为 `UNSTABLE`，同一 PR 前后对照即 Bug #6 回归证据）

- [ ] **Step 2: 非 DVP PR 不被卡住** — 重复 Task 5 Step 1–2，额外确认 `mergeStateStatus` = `CLEAN`，然后关闭两个探针 PR 并删分支

- [ ] **Step 3: production 审批** — 下一次合并到 `main` 且触发 `dvp-deploy.yml` 时，`DVP / Deploy Production` 显示 "Waiting for review"；用户在 Actions 页面 Approve 后继续

- [ ] **Step 4: 文档关闭**（docs 分支）

| 文件 | 修改 |
|------|------|
| `devops-platform-demo/README.md` | 分支保护"现状"表：`required_status_checks` ✅ `DVP / PR Gate`；删"差距原因"块；ASCII / Mermaid 去掉"待配置 / planned"；Environments 表 `production` 现状改为已配置审批人 |
| `devops-platform-demo/docs/CAPABILITY-MATRIX.md` | CI/CD 行恢复"production 手动审批"；删"门禁强制"边界行 |
| `docs/REQUIREMENTS-INDEX.md` | REQ-REPO-03 → ✅ |
| `docs/requirements/req-register.md` | 移至已关闭（附 PR 号，类型 `BUG`，关联 Bug #6）；§7 REPO 活跃数 −1；变更日志 |
| `devops-platform-demo/docs/fixes/BUG-LIST.md` | Bug #6 回归测试块删除"（REQ-REPO-03 交付后可用）/（同上）"；结果表 #6 改为 ✅ 通过，备注：修复前探针 PR `UNSTABLE`（红灯可合并）→ 修复后 `BLOCKED`；非 DVP 探针 `CLEAN`；`test-pr-gate-decision.sh` 10/10；`test-dvp-pr-workflow.sh` 全 PASS；production 出现 "Waiting for review" |

> **前置：** #138（Bug #6 登记）已合并。

Run: `cd devops-platform-demo && bash tests/test-capability-matrix.sh`
Expected: `failed=0`
