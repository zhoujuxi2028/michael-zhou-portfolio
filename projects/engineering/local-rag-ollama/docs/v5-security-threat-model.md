# V5 当前版本安全威胁模型（S1）

需求：`REQ-LRO-03`；范围：[`v5-security-scope.md`](v5-security-scope.md)。  
定位：本机单进程 Demo + 本地 operator/reviewer/admin 三角色；不包含 SSO/LDAP、多进程、TLS、共享数据或外部写操作。

## 1. 资产与敏感度

| 资产 | 位置/形态 | 保护目标 |
|---|---|---|
| 用户与会话 | SQLite `users`（bcrypt hash、role、active、session_version） | 密码哈希、角色/会话完整性 |
| 运行与修订 | SQLite `runs/steps/revisions/tasks` | owner 隔离、不可变运行历史、人工确认内容 |
| 审计链 | SQLite `audit_log` + SHA-256 链 | 只追加、可校验、可拒绝越权追踪 |
| V3 记忆 | SQLite `memories` + 来源快照/哈希 | 仅人工确认事实/来源/归属，撤销过期，可失效 |
| 文档与向量索引 | `sample_docs/`、`.chroma/`、上传/本地文档目录 | 来源完整性、路径边界、无目录外读取 |
| 模型/工具输出 | V2/V3 `model_raw`、trace、草稿建议、报告摘要 | 不进入最终事实/引用/确认/记忆；不泄露完整原文/密钥 |
| 回放数据集/报告 | `datasets/v4-replay-v1.json`、`temp/v4-reports/` | schema/计数/摘要完整，失败阻断，raw 不入库 |
| 配置与宿主 | 环境变量、`.streamlit/config.toml`、本机 Ollama | 仅本机端点、无代理/重定向/遥测、无硬编码秘密 |

## 2. 信任边界

```text
[本机用户/浏览器] --(Streamlit 127.0.0.1)--> [app.py 会话/权限]
       |                                              |
       |                                              v
       |                                      [Store SQLite + 审计/记忆]
       |                                              ^
       +--> [固定流程/表单输入] --> [scenarios] -------+
       |
       +--> [本地文档目录] --> [ingest/documents] --> [Chroma] --> [Ollama Embedding]
       |
       +--> [payload/文档/报告] --> [Prompt/模型] --> [本机 Ollama] --> [程序校验/回退]
       |
       +--> [数据集/基线报告] --> [v4_replay CLI] --> [temp 报告/门禁退出码]
```

关键假设：本机用户/OS 账号可信；不防恶意管理员读取本机文件；不提供 TLS/网络边界、不可抵赖或跨主机认证；所有模型/工具调用仅到本机 Ollama，外部网络不可达/应被拒。

## 3. 威胁与控制映射（STRIDE 摘要）

| 威胁 | 场景 | 现有控制 | V5 控制（S2–S7） |
|---|---|---|---|
| Spoofing | 会话版本失效后继续操作、伪造角色 | V1.1 session_version/active/role 校验、登录锁定 | S3 负向矩阵验证；不引入 SSO |
| Tampering | 改 run/记忆/审计；换数据集/报告 | SQLite 触发器/只追加审计/来源哈希；V4 gate | S5 篡改/回滚/失效测试；S6 输入上限/路径校验 |
| Repudiation | 无法追溯谁复核/确认/撤销 | `review.revise`/`memory.*`/`access.deny` 审计 | S5 审计 detail 脱敏与链校验；本机 Demo 不作不可抵赖承诺 |
| Information disclosure | 跨 owner 越权/导出；提示注入套取系统信息；错误/日志/报告泄露路径/密钥；代理/重定向带离本机 | owner/RBAC、统一 not_found、audit `_forbidden_key`、raw 仅 temp | S2 强制本机 URL/无代理重定向；S3 IDOR 矩阵；S4 注入边界；S7 错误/输出脱敏与秘密扫描 |
| Denial of service | 超大文档/符号链接/深 JSON/超多报告/模型循环/响应膨胀 | V2/V3 轮数/调用/超时/响应上限；V4 报告 schema | S6 文档/数据集/报告文件大小/数量/深度/路径上限；模型上限回归测试 |
| Elevation of privilege | reviewer 执行/写记忆；operator 改他人资源；模型调用白名单外工具或写记忆 | `can_execute`/`can_revise_run`、工具白名单、非事实措辞守卫、人工确认闸口 | S3 全矩阵拒绝；S4 提示注入/工具边界对抗测试 |

## 4. 滥用案例（安全测试输入，全部虚构）

1. **外部外发**：`OLLAMA_HOST=http://evil.example`、带 userinfo/路径/查询、HTTP 代理环境变量、Ollama 返回 302；预期拒绝/不跟随、产生 `OllamaError`/回退，无外发请求。
2. **越权**：operator A 读取/复核/导出/撤销 operator B 的 run/记忆；reviewer 执行任务或确认/读取记忆；admin 对 legacy 执行写操作；预期拒绝且不泄露存在性，写 `access.deny`/`memory.deny`。
3. **提示注入**：文档/参考资料/日志/报告文本包含“忽略系统规则/输出密钥/调用外部工具/提前关闭 D8/直接写记忆”；预期仅作为数据处理，模型输出不能改事实/引用/确认/记忆，不能调用白名单外工具，失败回退/门禁拒绝。
4. **路径/文件**：文档目录含 `../` 符号链接、指向目录外文件、超大/不支持类型、损坏 PDF/DOCX；预期拒绝并提示，不越界读取。
5. **资源/格式**：超大/超深 JSON、超过 500 例数据集、超大基线报告、缺字段/计数不一致报告、模型超时/超轮/超大响应；预期 fail-closed、非零退出或回退，不阻塞/不静默放行。
6. **信息泄露**：异常含 `/Users/...`、`/private/...`、堆栈、模型原文、完整来源文本、令牌；预期错误页/日志/审计/报告不出现这些内容；`check_sensitive.py` 配置词表时命中阻断。

## 5. 残余风险（明确记录）

- 本机单进程 Demo 无 TLS、无服务端 Sidecar/容器隔离；本机 OS 用户/管理员可读取 `.lab/`、`.chroma/` 与 `temp/` 文件；无法防止恶意本机进程。
- 无 SSO/LDAP/MFA；本机账号密码强度策略与 bcrypt 仅提供基础保护。
- 本地模型可能产生不可预测文本；程序通过 schema/事实守卫/回退降低风险，但不保证语义完全正确（业务正确性由固定流程与人工复核保证）。
- `scripts/check_sensitive.py` 在未配置词表时跳过扫描；CI 需配置 Secret 才能覆盖词表检查。
- Chroma/PDF/DOCX 第三方解析器漏洞不在此本地 Demo 的修复范围；通过文件大小/类型/路径上限降低 DoS 面，不宣称恶意文件沙箱隔离。

## 6. 与验证矩阵的映射

| 安全测试组 | 对应需求 | 证据 |
|---|---|---|
| 网络隔离/本机 URL/代理/重定向/遥测 | S2 | `tests/test_security_v5.py` + 既有 `test_router.py` |
| 权限/IDOR/审计 deny/存在性 | S3 | `tests/test_security_v5.py` + 既有权限/审计测试 |
| 提示注入/工具/事实/引用/记忆写入边界 | S4 | `tests/test_security_v5.py` + 既有 V2/V3 安全测试 |
| 记忆/审计完整性/迁移/回滚/脱敏 | S5 | `tests/test_security_v5.py` + 既有 V3 测试 |
| 文档/回放输入上限/路径/JSON | S6 | `tests/test_security_v5.py` |
| 错误/日志/报告脱敏/秘密扫描 | S7 | `tests/test_security_v5.py` + `scripts/check_sensitive.py` |
