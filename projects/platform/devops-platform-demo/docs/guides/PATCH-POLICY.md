# 补丁策略（Patch Policy）

本策略定义 `devops-platform-demo` 依赖与基础镜像的补丁节奏，与 CI 安全门禁阈值保持一致。

## 严重度 SLA

| 严重度 | 补丁时限 | 依据 |
|--------|---------|------|
| CRITICAL | **7 天** | Trivy fs 门禁 `CRITICAL,HIGH`；需优先处理 |
| HIGH | **30 天** | Trivy fs 门禁 `HIGH`；纳入本/下个迭代 |
| MEDIUM / MODERATE | 随每周 Dependabot 节奏合并 | npm audit 门禁 `--audit-level=moderate` |
| LOW | 顺带处理，不单独开 PR | — |

> SLA 与 `dvp-pr.yml` 的 `security-scan` job 一致：Trivy filesystem scan 在 `CRITICAL,HIGH` 时使 PR 失败；`npm audit --omit=dev --audit-level=moderate` 在 moderate 及以上使 PR 失败。因此任何违反 SLA 的依赖都会在 PR 门禁被阻断。

## 自动化（Dependabot）

配置见 `.github/dependabot.yml`，覆盖四类生态：

| 生态 | 目录 | 节奏 | 分组 |
|------|------|------|------|
| npm | `/devops-platform-demo` | 每周一 | `npm-dependencies` |
| Docker | `/devops-platform-demo`、`/projects/platform/devops-platform-demo/.devcontainer` | 每周一 | —（忽略 `node`，见下） |
| GitHub Actions | `/` | 每周一 | `github-actions` |
| Terraform | `/projects/platform/devops-platform-demo/terraform` | 每周一 | — |

- 按周分组更新，限制并发 open PR 数，降低 PR 噪音
- Dependabot 生成的 PR 同样受 `dvp-pr.yml` 门禁约束（lint + 安全扫描 + quality gate）

### Node 运行时联动升级

`.nvmrc`、`Dockerfile.newman`、`.devcontainer/versions.env`、`.devcontainer/devcontainer.json` 以及 README / 安全文档中的 Node 版本必须同步。Dependabot 的 Docker 生态只解析 `FROM` 行，会生成只改镜像标签的单文件 PR，触发 `test-newman-image.sh` 的 `.nvmrc` 断言失败，因此在 Docker 生态中忽略 `node`。

Node 升级改由 `DVP / Node Upgrade` workflow（`.github/workflows/dvp-node-upgrade.yml`，每周一 + 手动触发）调用 `scripts/update-node-version.sh <x.y.z>` 一次性更新全部文件，运行 `tests/test-node-version-sync.sh` 与 `verify-tools.sh --drift` 后创建 PR。手动升级示例：

```bash
bash projects/platform/devops-platform-demo/scripts/update-node-version.sh 26.15.0
bash projects/platform/devops-platform-demo/tests/test-node-version-sync.sh
```

> 自动创建的 PR 若使用默认 `GITHUB_TOKEN` 不会触发 `pull_request` 工作流；配置 `AUTOMATION_TOKEN` secret（PAT）后可正常触发门禁。

## 处理流程

1. Dependabot 周一生成更新 PR
2. CI 自动运行 `dvp-pr.yml` 门禁（含 Trivy fs + npm audit）
3. 维护者按 SLA 优先级评审并合并
4. 若门禁失败，说明新版本仍含漏洞，等待下一版本或打补丁

## 与扫描的关系

| 层 | 工具 | 门禁 | 触发 |
|----|------|------|------|
| 依赖 | npm audit | `--audit-level=moderate` | `dvp-pr.yml` security-scan job |
| 文件系统 | Trivy fs | `CRITICAL,HIGH` | `dvp-pr.yml` security-scan job |
| IaC | Trivy IaC | HIGH/CRITICAL | `dvp-terraform.yml` |
