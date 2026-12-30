---
name: stage-verify
description: 仓库级 Stage 4 验证与证据记录流程技能。按已确认的 Stage 1–3 设计与实现，执行离线回归、契约/门禁/安全/真实模型或临时环境验证，记录实际命令输出、通过/失败/未执行项与残余风险，产出验证文档并停下等待确认。当用户确认进入 Stage 4、要求验证/回归/安全验证/验收记录时使用。
---

# 5 阶段流程 · Stage 4 验证与证据

适用于本仓库所有子项目的验证阶段；不替代 Stage 1/2 设计、Stage 3 修复或 Stage 5 PR 收尾。项目内已有专属验证 skill（如 `adas-verify`、`dvp-verify`）优先遵循。

## 触发场景

- 用户确认 Stage 3 完成，要求进入 Stage 4、验证、回归、验收或安全验证
- 需要复跑项目测试、契约检查、demo、质量门禁、敏感检查或临时隔离环境 smoke
- 需要产出 `<version>-<topic>-verification.md` 并如实记录通过/失败/未执行项

## 前置检查（不改产品代码）

| 检查 | 命令/动作 | 说明 |
|---|---|---|
| 工作区/分支 | `git status --short`、`git branch --show-current`、`git log --oneline -3` | 验证必须在 `feature/*` 分支；登记无关 WIP 全程不动；记录被验证 commit |
| 范围/设计/实现 | 读 Stage 1 范围、Stage 2 设计、Stage 3 提交与测试文件 | 验证目标以设计/范围为真源，不临时加需求 |
| 环境 | 版本/依赖/临时目录/隔离变量 | 使用临时 `LAB_HOME`/`RAG_DB_DIR`/随机端口等；不触碰本机持久数据 |
| 路径引用 | `git ls-files --error-unmatch <path>` | 文档只引用 tracked 路径；raw 报告/日志只写 ignored `temp/`，不作为正式链接 |
| 基线测试 | 先跑项目既有全量测试 | 记录实际通过数/失败数；环境不满足要标注，不伪造通过 |

## 验证矩阵（按项目/范围裁剪，但必须覆盖）

### 1. 离线全量回归

- 项目全量测试命令（如 `.venv/bin/python -m pytest tests -q`）
- 契约/策略检查（如 `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'`）
- 离线 demo（如 `.venv/bin/python scripts/demo.py`，重定向大输出只取摘要/退出码）
- 质量门禁（如 `scripts/v4_replay.py --gate`）
- 定向安全/新功能测试
- 敏感检查：`python3 scripts/check_sensitive.py`；如无词表记录“跳过扫描”，并在需要时用临时词表/临时目录验证命中/干净行为（不提交敏感词表）

### 2. 真实模型 / 外部依赖验证（适用时，非 CI）

- 仅本机 Ollama/允许的本地依赖，不访问外部 API/远程模型；使用临时隔离目录。
- 固定样例版本、commit、模型+digest、参数、环境、planned/completed/incomplete。
- 原始响应/大报告只写 ignored `temp/`；验证文档只写聚合、失败类别与路径。
- 故障/超时/回退不计成功；未执行项如实标注，不用合成数据冒充真实验证。

### 3. UI / 工作台 / 临时环境验证（适用时）

- 离线 AppTest/工作台测试按项目命令执行。
- 临时端口仅绑定 `127.0.0.1`，隔离数据目录，验证 health/首页；验证结束立即停止进程，不留后台服务；不自动启动持久 dev server。
- 真实浏览器点击如未执行必须标明；不得用 HTTP smoke 冒充完整浏览器交互。

### 4. 安全/迁移/回滚验证（适用时）

- 权限/IDOR/审计篡改/回滚/输入上限/隔离/脱敏负向用例与正向用例。
- 现有冻结兼容：V1/V2 旧库/旧契约、既有测试语义不回归。
- 残余风险与未验证边界写入验证文档，不宣称超出范围的保证。

## 判定与报告

- 成功/失败/未执行三分；失败用例与故障不折算为成功；样本少时列原值，不推算生产指标。
- 验证文档放项目 `docs/`（如 `<version>-<topic>-verification.md`），包含：范围、被验证 commit、环境、实际命令与结果、逐项原值/聚合、失败样例、未执行项、残余风险与结论。
- 更新需求索引/状态文件（如适用）；提交文档前运行敏感检查，只 `git add <明确路径>`。
- **Stage 4 完成后立即停下等待确认**；不得自行进入 Stage 5、创建 PR、合并或推送（除非用户明确要求）。

## 边界

- Stage 4 默认**不修改生产代码/测试/依赖**；发现实现缺陷或测试失败时，报告失败并回 Stage 3 修复（先写回归测试），不得在验证阶段弱化断言/放宽门禁/改冻结契约。
- 不新增依赖、框架、服务；不启动持久 dev server；不访问外部 API/远程模型；不提交密钥/敏感词表/原始大报告。
- 报告与命令必须真实复跑；未执行项明确列出；不得用旧结果/推测/合成数据替代本轮验证。

## 禁止项

- 不得在 `main` 上验证/提交；不得 `git add -A` / `git add .` / 破坏无关 WIP。
- 不得通过删除/弱化测试、跳过失败、放宽阈值、伪造输出让验证通过。
- 不得把失败/回退/超时计为成功；不得隐瞒未执行项或残余风险。
- 不得自行进入 Stage 5 / 合并 PR / 强推 / 绕过 CI。
- 不得引用未跟踪路径作为正式文档链接；不得把 ignored `temp/` 原始产物提交入库。
- 不得为了通过验证临时改 scope/契约；发现范围问题回 Stage 1/2 确认。

## 报告格式

| 项 | 内容 |
|---|---|
| 阶段 | Stage 4 |
| 分支/被验证 commit | 分支 + commit |
| 环境 | OS/Python/模型/隔离目录摘要 |
| 命令与结果 | 实际命令 + 通过/失败数/退出码 |
| 逐项验证 | 正常/边界/安全/回归/真实模型/UI 结果 |
| 未执行项 | 明确列出及原因 |
| 残余风险 | 边界/限制 |
| 验证文档 | 文档路径与提交 |
| 待确认 | 是否通过 Stage 4、是否进入 Stage 5 |

## CI 排障映射

- 本地验证失败先复跑定向测试并读关键错误段；项目专属验证用 `adas-verify`/`dvp-verify` 等。
- 文档/路径/敏感检查失败：核对 tracked 路径与敏感词表配置；不顺手改无关项目。
- CI 红灯未清前不合并；PR/合并收尾用 `repo-issue-triage` 或项目约定。

## 参考

- 根 `CLAUDE.md`（5 阶段流程、Branch Discipline、Context & Cost Discipline、WIP 工作区提交协议、Qoder Skills 清单）
- 根 `AGENTS.md`、`docs/MODULE-MAPS.md`
- `.qoder/skills/stage-design-review/SKILL.md`、`.qoder/skills/stage-tdd-implement/SKILL.md`、`.qoder/skills/repo-issue-triage/SKILL.md`
- `docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md`
- `scripts/check_sensitive.py`
- 项目验证技能：`projects/data/adas-log-toolchain-lab/.qoder/skills/adas-verify/SKILL.md`、`projects/platform/devops-platform-demo/.qoder/skills/dvp-verify/SKILL.md`
