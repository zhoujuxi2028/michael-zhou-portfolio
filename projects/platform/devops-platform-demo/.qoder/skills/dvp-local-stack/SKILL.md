---
name: dvp-local-stack
description: devops-platform-demo 本地演示栈启动技能。按需启动 LocalStack、Elastic、Registry 或 k3d + Helm + ArgoCD 本地演示环境，并给出验证与清理命令。当用户要求本地启动 devops 演示环境、部署 chart 或运行依赖 docker / k3d 的 e2e 时使用。
---

# devops-platform-demo — 本地演示栈启动

## 触发场景

- 用户要求启动 devops-platform-demo 的本地演示栈（LocalStack / Elastic / k3d）
- 需要部署 Helm chart 到本地 k3d 集群，或安装 ESO / Kyverno
- 需要运行依赖 docker 或 k3d 的 e2e 测试

## 执行命令（进入 `projects/platform/devops-platform-demo/` 后再执行）

| 目的 | 命令 | 说明 |
|------|------|------|
| LocalStack 启停 | `npm run localstack:up` / `npm run localstack:down` / `npm run localstack:status` | `docker-compose.localstack.yml`；健康检查 `:4566/_localstack/health` |
| 容器化 API 测试 | `npm run docker:test` | compose 启 cypress + newman 后自动清理（`docker:cleanup`） |
| Elastic 演示栈 | `bash tests/test-elastic-stack.sh` 或 `docker compose -f docker-compose.elastic.yml --profile ui up -d` | 约 1-2 分钟；勿与 k3d 监控栈同时跑 |
| Helm 渲染自查 | `helm template qa-portfolio helm/qa-portfolio` | 无集群 |
| 安装 ESO | `./scripts/install-eso.sh operator` | 需 k3d + LocalStack；验证 `./scripts/verify-rbac.sh`、`./scripts/verify-secret-rotation.sh` |
| 安装 Kyverno | `./scripts/install-kyverno.sh operator && ./scripts/install-kyverno.sh policies` | 需 k3d；验证 `./scripts/verify-kyverno.sh`；勿与其他 REQ 的 e2e 并行 |
| 策略检查 | `bash scripts/policy-check.sh all` | 需 kyverno CLI（Dev Container / CI） |
| ArgoCD / DB 备份 | 见 `gitops/README.md` 与 `docs/guides/DB-BACKUP.md` | 需 k3d + LocalStack + ESO |

## 推荐顺序

1. 确认用户明确要求启动（长驻服务会占用本机资源）
2. `npm run validate` -> `npm run localstack:up` -> `npm run localstack:status`
3. 按需 `helm template`（渲染）-> `./scripts/install-eso.sh` / `install-kyverno.sh`（集群）
4. 结束后 `npm run localstack:down` 或 `docker compose down`，清理遗留进程

## 本地环境排障（macOS + OrbStack）

- OrbStack 未运行：`orb start` 报 `vmrpc: EOF` 时改用 `open -a OrbStack` 图形化启动，约 15 秒后 `orb status` 变为 Running
- Docker 全局代理注入：`~/.docker/config.json` 的 `proxies.default` 会被注入新建容器（noProxy 不含 compose 服务名），导致容器互访 502 / `docker compose exec` 挂起；不改全局配置，建临时 `DOCKER_CONFIG` 目录（复制 config.json 并删 `proxies` 字段，symlink `cli-plugins` 与 `contexts` 进去），以该目录运行测试脚本
- 后台执行依赖 docker 的测试脚本时重定向 `</dev/null>`，避免进程因 SIGTTIN 停在 T 状态

## 边界

- 全部为本地模拟环境：LocalStack 代替 AWS，k3d 代替真实集群；不连接真实云账号或生产环境
- Elastic、k3d 监控栈、Kyverno e2e 资源占用高，不要同时启动
- 环境前置：Docker 运行中；k3d / kubectl / helm / yq / jq / actionlint 就绪（Dev Container 已预装，用 `bash .devcontainer/verify-tools.sh --drift` 检查漂移）

## 禁止项

- 不主动启动 dev server / 长驻集群服务，除非用户明确要求
- 不使用真实云凭据；不向任何外部地址部署
- 不跳过清理（`localstack:down` / `docker compose down`）遗留端口占用
- 不在 `main` 分支提交本地调试改动（根 `CLAUDE.md` Branch Discipline）
- 不将 `test-logs/`、报告 HTML 等生成物提交入库

## 参考

- `projects/platform/devops-platform-demo/CLAUDE.md`、`README.md`、`docs/MODULE-MAP.md`
