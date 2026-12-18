# REQ-DAR-001 实施计划：Dual Agent Dev Review Demo（第 3–5 阶段）

> 日期：2026-12-16 | 状态：已完成（2026-12-16 设计评审通过；D6–D8 挂起后续处理） | 关联：REQ-DAR-001（#1070）
> 设计依据：[工作流规范 v3](../architecture/agent-dev-review-workflow.md)、[架构设计](../architecture/architecture.md)、[测试计划](../qa/test-plan.md)

## 背景

需求阶段已完成（两份冻结任务 spec：[task-spec.md](task-spec.md)、[task-user-spec.md](task-user-spec.md)）。本计划安排第 3–5 阶段实施：落地双任务实现、工作流规范实例化、决策器与确定性 CI、预跑产物与收尾注册。

## 范围

| 阶段 | 交付物 |
|------|--------|
| 3 开发 | 基线文件（`package.json`、`.gitignore`）；任务 1 + 任务 2 实现与单测；`scripts/decide.mjs` + 单测；schema / 双报告一致性校验脚本 + 单测；前端可测纯函数；预跑产物（commit 链 + 成对双报告 + `docs/runs/` 运行记录） |
| 4 测试 | 本地自测全绿；人工验收清单记录；CI workflow（确定性校验、不调 AI、禁止 `continue-on-error` / `|| true`）；报红验证 |
| 5 收尾 | README 可复现路径与演示账号标注；根 `CLAUDE.md` 项目与端口 3035 登记；`docs/REQUIREMENTS-INDEX.md` 注册 REQ-DAR-001；文档同步；PR |

## 任务拆分

### 第 3 阶段 开发

- [ ] 3.1 基线 commit：`package.json`（`type: module`，`scripts.start/test`）、`.gitignore`（`data/`、`node_modules/`、`.DS_Store`）；与冻结 spec 组成基线
- [ ] 3.2 任务 1（`task-spec.md`，Todo 模块）：按 Writer 模板 A 执行 Writer 轮 → 越权校验 → Reviewer 轮（脱敏 diff）→ 决策器 → 修复轮（≤3）→ 报告入 `docs/runs/`
- [ ] 3.3 任务 2（`task-user-spec.md`，用户管理应用）：按 [architecture.md](../architecture/architecture.md) 与 Writer 模板 B 执行同一闭环（R1–R9）
- [ ] 3.4 决策器 `scripts/decide.mjs` + 单测：输入 `review-report.json` + spec 需求清单 + 本轮 diff 文件列表；实现 DAR-09 五条规则与人类可读理由；覆盖正反用例与自相矛盾报告（DAR-10）
- [ ] 3.5 报告校验：`review-report.schema.json` 校验实现 + md/json 结论一致性校验脚本 + 单测（DAR-08）
- [ ] 3.6 前端纯函数抽离与单测（权限渲染、筛选触发、校验、二次确认状态）
- [ ] 3.7 预跑产物入库：基线 → spec → 实现（→ 修复）commit 链可对照；成对 `review-report.md`/`.json`；每轮记录入 `docs/runs/`（DAR-12）

### 第 4 阶段 测试

- [ ] 4.1 `npm test` 全绿（任务 1 + 任务 2 + 决策器 + 校验脚本）
- [ ] 4.2 人工验收清单（[test-plan.md](../qa/test-plan.md) §6）执行并留记录
- [ ] 4.3 新增 CI workflow：运行全部确定性校验（测试、schema、一致性、决策器单测）；不调用模型；禁止 `continue-on-error` / `|| true`（DAR-13）
- [ ] 4.4 报红验证：注入测试失败 / schema 违规 / 双报告不一致，确认 CI 拦截并记录证据
- [ ] 4.5 语法检查（`node --check`）与仓库既有 lint 适用项

### 第 5 阶段 收尾

- [ ] 5.1 README：3 条命令内可复现路径、演示账号标注（RSK-DAR-007）、Phase 表状态更新
- [x] 5.2 根 `CLAUDE.md`：项目列表登记、端口 3035 登记；`docs/REQUIREMENTS-INDEX.md` 注册 REQ-DAR-001（按 `docs/REQUIREMENTS-NUMBERING.md`）（2026-12-18 补齐）
- [ ] 5.3 文档同步：limitations / risks 状态、演示脚本与预跑产物对齐、可复用工作流规范核对
- [ ] 5.4 PR 创建、CI 绿灯、合并与 Wiki 同步（如适用）

## 关键设计决策

详见 [architecture.md](../architecture/architecture.md) §6：

- 已确认：D1 单页路径 `src/public/index.html`（方案 B，Writer 写权限保持 `src/ tests/`）；D2 冲突以冻结 spec 为准；D3 重复 `complete` 幂等；D4 JSON 文件持久化 `data/db.json`；D5 HttpOnly cookie + 服务端内存会话
- 挂起/后续处理：**D6 / D7 / D8 = LIM-DAR-008 / 007 / 002**（记录于 [limitations.md](limitations.md)）
- D6–D8 拍板前，相关需求内容（R7 重置密码策略；R2/R3 岗位字段；R9 权限码）不得进入 Writer/Reviewer 轮次

## 验证

- [ ] 两个任务 spec 的验收标准（任务 1 R1–R8、任务 2 R1–R9）逐条有测试或人工验收对应
- [ ] 决策器五条规则与自相矛盾报告用例全绿
- [ ] schema 校验、双报告一致性校验、CI 报红验证有证据
- [ ] 预跑 commit 链 + 成对双报告 + `docs/runs/` 记录可相互对照
