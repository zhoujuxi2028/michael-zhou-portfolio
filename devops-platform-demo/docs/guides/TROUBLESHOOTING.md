# Troubleshooting: npm Installation Issues

## Issue: MODULE_NOT_FOUND 'string-width' (Resolved 2026-02-18)

### Symptoms
- `npm install` fails with MODULE_NOT_FOUND for string-width
- Cypress postinstall script cannot complete
- string-width directory exists but is empty
- Hundreds of packages marked as "extraneous"

### Root Causes
1. **Missing package-lock.json** (was excluded via .gitignore)
2. **Non-deterministic dependency resolution** across npm versions
3. **Failed npm deduplication** left empty string-width placeholder
4. **cypress.config.js referenced non-existent cypress-multi-reporters**
5. **Dependency version conflicts** (string-width@^4.1.0 vs ^4.2.0)
6. **Bleeding-edge Node.js v25.2.1** may have triggered npm edge cases

### Resolution
1. Removed corrupted node_modules and cleared npm cache
2. Switched to Node.js LTS 20.20.0 for stability (recommended for CI/CD)
3. Fixed cypress.config.js to use built-in 'spec' reporter
4. Updated .gitignore to track package-lock.json
5. Reinstalled dependencies with clean state
6. Generated and committed package-lock.json for reproducible builds

### Prevention
- ✅ package-lock.json now tracked in git
- ✅ Using stable Node.js LTS version (v20.20.0) (superseded by 26.13.1 in REQ-DVP-012)
- ✅ Simplified Cypress reporter configuration
- ✅ Documented for future reference

---

## Interview Discussion Points

### "Tell me about a challenging technical issue you resolved"

**Situation**: While preparing a CI/CD demo project, npm install consistently failed with MODULE_NOT_FOUND for string-width during Cypress installation.

**Task**: Diagnose and fix the issue while ensuring the solution would be stable across different environments - critical for CI/CD pipelines.

**Action**: Used systematic debugging approach:
- Examined dependency tree and discovered 325/326 packages marked as "extraneous"
- Found string-width directory was completely empty (failed npm deduplication)
- Key insight: package-lock.json was excluded via .gitignore, causing non-deterministic installations
- Identified Node.js v25.x as potential contributing factor
- Applied comprehensive fix: cleanup, LTS downgrade, config fix, lock file generation

**Result**:
- Installation now works reliably
- Deterministic builds across environments
- Gained deep understanding of npm deduplication algorithms
- Created documentation for future troubleshooting
- **Turned a blocker into a learning opportunity demonstrating DevOps problem-solving**

---

## Key Technical Points for Interview

### Why lock files are critical for CI/CD

**The Problem:**
Without package-lock.json, each `npm install` can produce different dependency trees:
- Different minor/patch versions installed
- Different deduplication decisions by npm
- "Works on my machine" issues between developers and CI/CD
- Security audit discrepancies

**The Solution:**
- `package-lock.json` records exact dependency tree
- Use `npm ci` (not `npm install`) in CI/CD pipelines
- `npm ci` deletes node_modules and installs from lock file exactly
- Enforces reproducible builds

**Real-World Impact:**
```
Developer machine: string-width@4.2.3 ✓
CI/CD pipeline:    string-width@4.1.0 ✗ (causes subtle bugs)
Production:        string-width@4.2.2 ✗ (different behavior)
```

With lock file: All environments use exact same versions.

---

### Dependency Management: Understanding Transitive Dependencies

**What happened with string-width:**
```
newman-reporter-htmlextra
  └─ cli-progress
      └─ string-width@^4.2.0

log-update (in Cypress)
  └─ wrap-ansi
      └─ string-width@^4.1.0
```

Both packages need string-width but specify different semver ranges. npm's deduplication algorithm tries to install one version that satisfies both, but when it fails mid-process, you get an empty placeholder.

**Key Concepts:**
- **Hoisting**: npm tries to flatten dependency trees
- **Deduplication**: Sharing one version of a package across multiple dependents
- **Peer dependencies**: Packages that require compatible versions
- **Resolution**: How npm picks which version to install

---

### Debugging Methodology: Systematic Root Cause Analysis

**My Approach:**
1. **Observe**: npm install fails, MODULE_NOT_FOUND for string-width
2. **Investigate**: Check string-width directory → completely empty
3. **Analyze**: Run `npm ls` → 325/326 packages extraneous
4. **Hypothesis**: Missing package-lock.json causing non-deterministic resolution
5. **Test**: Clean install with lock file → Success!
6. **Document**: Create troubleshooting guide for future reference

**Not just quick fixes:**
- Could have manually installed string-width (wrong approach)
- Could have used `--legacy-peer-deps` (masks the problem)
- Instead: Fixed root cause for long-term stability

---

### Risk Assessment: Stability vs Latest Versions

**The Decision:**
Keep existing package versions vs upgrade all to latest.

**Analysis:**
| Factor | Keep Current | Update All |
|--------|--------------|------------|
| Time investment | 20 minutes | 2+ hours |
| Stability risk | Low | High |
| Breaking changes | None | Many |
| Interview focus | CI/CD concepts | Package management |
| Production alignment | LTS versions | Bleeding edge |

**Conclusion:** For a demo/practice project, stability aligns better with interview goals. The deprecated packages (glob, rimraf, eslint@8) are devDependencies with acceptable risk.

**In production:** Different calculus - security patches take priority.

---

### Team Collaboration: How Missing Lock Files Affect Teams

**Scenario without lock file:**
```
Developer A (Mac):     npm install → works ✓
Developer B (Linux):   npm install → MODULE_NOT_FOUND ✗
CI/CD (Docker):        npm install → different versions ⚠️
QA Environment:        npm install → flaky tests ⚠️
```

**Prevention strategies:**
1. **Repository**: Require package-lock.json in version control
2. **Pre-commit hooks**: Use Husky to reject commits without lock file sync
3. **CI enforcement**: Pipeline fails if `package-lock.json` doesn't match `package.json`
4. **Documentation**: Team guidelines on Node.js version standards (.nvmrc file)
5. **Code review**: Lock file changes must be explicitly reviewed
6. **Automated updates**: Dependabot/Renovate for dependency updates with testing

---

## Additional Context

### Deprecated Packages (Acceptable Risk for Demo)
- `glob@7.2.3` - security vulnerabilities (transitive dependency)
- `rimraf@3.0.2` - no longer supported (transitive dependency)
- `inflight@1.0.6` - memory leak (transitive dependency)
- `eslint@8.57.1` - no longer supported (direct devDependency)

**Decision:** These are devDependencies in a practice project, not production code. Discuss this tradeoff during interview as example of risk assessment.

### npm Audit Results
```
16 vulnerabilities (11 moderate, 5 high)
```

**Interview talking point:** In production, I would:
1. Run `npm audit fix` for non-breaking fixes
2. Evaluate `npm audit fix --force` for breaking changes
3. Review each vulnerability for actual impact
4. Create tickets for manual updates if needed
5. Document accepted risks for known issues

---

## Commands Reference

### Verify Installation
```bash
# Check Cypress installation
npm run ci:verify

# Check string-width
npm ls string-width

# Check for extraneous packages
npm ls --depth=0

# Test Cypress
npm run test:cypress

# Test Newman
npm run test:newman
```

### Troubleshooting
```bash
# Clean slate
rm -rf node_modules package-lock.json
npm cache clean --force

# Reinstall
npm install

# Use exact versions from lock file (CI/CD)
npm ci
```

### Node.js Version Management
```bash
# Check available versions
nvm list

# Install LTS
nvm install 20

# Switch to LTS
nvm use 20

# Set as default
nvm alias default 20
```

---

## Related Issues

### Cypress Test Code Issues (Separate from npm install)
The Cypress tests fail with "Cannot call `cy.log()` outside a running test" because test files have Cypress commands outside `it()` blocks. This is a code quality issue unrelated to the dependency installation.

### Missing ESLint Configuration
ESLint cannot find configuration file. Create `.eslintrc.js` or use `npm init @eslint/config` to set up ESLint properly.

---

## Success Metrics

After applying the fix:
- ✅ npm install completes without errors (374 packages added)
- ✅ string-width directory contains files (package.json, index.js, etc.)
- ✅ package-lock.json generated (162KB)
- ✅ All packages properly recognized (no "extraneous" warnings)
- ✅ Cypress installs and verifies successfully
- ✅ Newman runs all tests successfully (18 assertions passed)
- ✅ No MODULE_NOT_FOUND errors

---

## Further Reading

**Official Documentation:**
- [npm ci documentation](https://docs.npmjs.com/cli/v10/commands/npm-ci)
- [package-lock.json specification](https://docs.npmjs.com/cli/v10/configuring-npm/package-lock-json)
- [Cypress installation guide](https://docs.cypress.io/guides/getting-started/installing-cypress)

**Best Practices:**
- [npm lock file best practices](https://docs.npmjs.com/cli/v10/configuring-npm/package-lock-json#lock-file-best-practices)
- [Dependency management in CI/CD](https://docs.github.com/en/actions/automating-builds-and-tests/building-and-testing-nodejs)
- [Node.js LTS schedule](https://github.com/nodejs/release#release-schedule)

---

## Issue: Permission Denied After Docker Tests (Resolved 2026-02-27)

### Symptoms
- Local Cypress tests fail with `EACCES: permission denied` when writing screenshots
- Error occurs in "after each" hook, causing remaining tests to be skipped
- Tests pass in Docker but fail when run locally with `npm test`
- Screenshots/videos directories contain files owned by `root`

### Root Cause
Docker containers run as `root` by default. When running Docker Compose tests (`docker compose up`), the Cypress container creates screenshot and video files owned by `root:root`. When you later run local tests with `npm test`, the current user (e.g., `michael`) cannot write to these directories.

**File ownership after Docker tests:**
```bash
$ ls -la cypress/screenshots/
drwxr-xr-x. 2 root    root    76 Feb 27 15:00 02-ui-tests.cy.js
```

### Resolution
Clean up root-owned files and restore proper ownership:

```bash
# Remove root-owned files (requires sudo)
sudo rm -rf cypress/screenshots/* cypress/videos/*

# Fix directory ownership
sudo chown -R $USER:$USER cypress/screenshots cypress/videos

# Verify ownership
ls -la cypress/screenshots cypress/videos
# Should show: drwxr-xr-x. 2 michael michael ...
```

### Prevention Strategies

**Option 1: Clean after Docker tests (Recommended for development)**
Add cleanup to package.json scripts:
```json
{
  "scripts": {
    "docker:test": "docker compose up --abort-on-container-exit && npm run docker:cleanup",
    "docker:cleanup": "sudo rm -rf cypress/screenshots/* cypress/videos/*"
  }
}
```

**Option 2: Run containers with current user (Better for CI/CD)**
Modify docker-compose.yml to run as current user:
```yaml
services:
  cypress:
    user: "${UID}:${GID}"  # Set via .env file or export before running
```

**Option 3: Post-test ownership fix (Automated)**
Create a cleanup script:
```bash
#!/bin/bash
# scripts/fix-docker-permissions.sh
sudo chown -R $(whoami):$(whoami) cypress/screenshots cypress/videos
```

### Interview Discussion Points

**Situation**: After running Docker-based integration tests, local test execution began failing with permission errors when attempting to write test artifacts.

**Task**: Diagnose why tests pass in Docker but fail locally, and implement a solution that works for both environments.

**Action**:
- Investigated error logs showing `EACCES: permission denied` for screenshot writing
- Examined directory permissions: `ls -la cypress/screenshots/` revealed files owned by `root`
- Identified root cause: Docker containers run as root by default
- Evaluated three solutions (cleanup scripts, user mapping, automated fixes)
- Implemented immediate fix (sudo cleanup) and documented prevention strategies

**Result**:
- Tests now pass 100% both locally and in Docker (16 Cypress + 18 Newman)
- Added troubleshooting documentation for team members
- Demonstrated understanding of Docker security and Linux file permissions
- **Key insight**: This is a common issue when mixing containerized and local testing

### Technical Deep Dive

**Why Docker runs as root:**
- Default behavior for historical compatibility
- Simplified permissions inside containers
- Security trade-off: convenience vs least-privilege principle

**Modern best practices (Rootless Docker):**
```dockerfile
# In Dockerfile
USER node:node  # Run as non-root user

# Or in docker-compose.yml
user: "1000:1000"  # Use host UID/GID
```

**CI/CD environments:**
- GitHub Actions: Runs as `runner` user (UID 1001)
- GitLab CI: Runs as `gitlab-runner` user
- Jenkins: Runs as `jenkins` user
- **Best practice**: Match container user to CI/CD user

### Commands Reference

```bash
# Check file ownership
ls -la cypress/screenshots cypress/videos

# Fix ownership (requires sudo)
sudo chown -R $USER:$USER cypress/screenshots cypress/videos

# Remove all test artifacts
sudo rm -rf cypress/screenshots/* cypress/videos/* newman/*

# Run tests after Docker cleanup
npm test  # Should now work without permission errors
```

### Related Issues
- Docker volume permissions
- CI/CD artifact collection
- Cross-platform compatibility (Windows vs Linux file permissions)
- Rootless Docker configuration

---

## Issue: k3d Node NotReady After OrbStack / Cluster Restart (Resolved 2026-12-04, Updated 2026-12-08)

### Symptoms

| 现象 | 检查命令 |
|------|---------|
| `docker info` 报 `Cannot connect to the Docker daemon` | `docker info` |
| 节点 `NotReady`，但容器状态仍为 `Up` | `kubectl --context k3d-portfolio-dev get nodes` |
| 调度到该节点的 Pod 卡在 `Pending` / `ContainerCreating` | `kubectl --context k3d-portfolio-dev get pods -A` |
| 节点日志出现 `failed to find interface with specified node ip`（触发原因之一，不一定出现） | `docker logs k3d-portfolio-dev-agent-0 2>&1 \| grep "failed to find interface"` |
| 节点日志每 3s 一条 `localhost:8080 was refused`（k3s 已退出，入口脚本卡在 uncordon 循环）——**所有情况的共同特征** | `docker logs --since 1m k3d-portfolio-dev-agent-0 2>&1 \| grep -c 'localhost:8080 was refused'` |
| 使用 local-path PVC 的 Pod `Pending`：`didn't match PersistentVolume's node affinity` + `untolerated taint {node.kubernetes.io/unreachable}` | `kubectl --context k3d-portfolio-dev describe pod <pod>` |

### Root Cause

- k3s agent 进程退出。已观察到两种情况：
  - 启动约 1s 内，网络策略控制器按 `node-ip` 查找网卡失败（日志含 `failed to find interface`）；间歇出现，可同时影响多个 agent
  - 集群运行数小时后（期间 Mac 休眠 / OrbStack 重启），两个 agent 同时 NotReady，近 30 分钟日志**没有** `failed to find interface`，只有 uncordon 循环（2026-12-07 实测）
- 节点 IP 前后不变（日志 `node-ip=` 一致），排除"IP 变化"；推测为容器网卡就绪前 k3s 已启动的竞态（未证实）
- 容器 PID 1 是 `k3d-entrypoint.sh` 而非 k3s，k3s 退出后容器仍为 `Up`，`k3d cluster list` 显示正常，易被忽略
- 不会自动恢复的原因：入口脚本先 `until kubectl uncordon "$HOSTNAME"; do sleep 3; done`，再 `wait $k3s_pid`。agent 无 kubeconfig，`kubectl` 连 `localhost:8080` 永远失败 → 脚本卡在循环、到不了 `wait` → k3s 退出时 PID 1 不退出，`unless-stopped` 重启策略不触发（server 有 kubeconfig，不受影响）

| 证据 | agent-0 | server-0 |
|------|---------|----------|
| `/etc/rancher/k3s/k3s.yaml` | 不存在 | 存在 |
| 日志 `localhost:8080 was refused` 每分钟次数 | ~19（每 3s 一次） | 0 |
| 容器内 `sleep 3` 进程 | 有 | 无 |

```bash
docker exec k3d-portfolio-dev-agent-0 cat /bin/k3d-entrypoint.sh   # 查看入口脚本
docker logs --since 1m k3d-portfolio-dev-agent-0 2>&1 | grep -c 'localhost:8080 was refused'
```
- 节点状态更新有约 40s 延迟，刚启动时 `get nodes` 显示的 `Ready` 可能是旧状态
- CoreDNS 可能缺失 `host.k3d.internal` 记录
- local-path PV 绑定节点（`nodeAffinity`）：该节点 NotReady 时，挂载此 PVC 的 Pod 无法调度到其他健康节点，服务中断直到节点恢复（chart 侧见 BUG-LIST Bug #10）

### Resolution

```bash
# 1. 启动容器运行时（OrbStack 不一定自启）
open -a OrbStack
until docker info >/dev/null 2>&1; do sleep 2; done

# 2. 重启整个集群（同时重新注入 host.k3d.internal）
k3d cluster stop portfolio-dev && k3d cluster start portfolio-dev
sleep 60   # 节点状态有延迟，刚启动时的 Ready 可能是旧状态
kubectl --context k3d-portfolio-dev get nodes

# 3. 对每个仍 NotReady 的节点单独重启（可能不止一个）
#    不以 "failed to find interface" 为前提：触发原因不止一种，共同特征是 k3s 已退出
for n in $(kubectl --context k3d-portfolio-dev get nodes --no-headers | awk '$2=="NotReady"{print $1}'); do
  echo "$n: $(docker logs --since 1m "$n" 2>&1 | grep -c 'localhost:8080 was refused') uncordon retries/min"
  k3d node stop "$n" && k3d node start "$n"
done

# 4. 验证：先等节点全部 Ready，再等所有 Pod 通过就绪检查（Running 不等于 Ready）
until ! kubectl --context k3d-portfolio-dev get nodes --no-headers | grep -q NotReady; do sleep 5; done
kubectl --context k3d-portfolio-dev wait pod -A --all --for=condition=Ready \
  --field-selector=status.phase!=Succeeded --timeout=300s
kubectl --context k3d-portfolio-dev get nodes
```

> **⚠️ 注意：** 整集群重启后该问题可能复现在任意 agent 上，第 3 步需按实际 NotReady 节点处理，不要写死节点名。集群长时间运行后也可能再次 NotReady（无需整集群重启），直接执行第 3、4 步即可。

### Prevention

- 所有 `kubectl` / `helm` 命令显式指定 `--context k3d-portfolio-dev` / `--kube-context k3d-portfolio-dev`，避免被其他工具切换 context
- 集群名统一为 `portfolio-dev`（与 `.devcontainer/setup-kubeconfig.sh` 默认值一致）
- 不用集群时 `k3d cluster stop portfolio-dev`，减少 OrbStack 8 GB VM 内存压力
