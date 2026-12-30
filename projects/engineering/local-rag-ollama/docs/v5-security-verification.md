# V5 当前版本安全加固（S1–S7） · Stage 4 验证记录 · 2026-12-30

需求：`REQ-LRO-03`；范围：[`v5-security-scope.md`](v5-security-scope.md)；威胁模型：[`v5-security-threat-model.md`](v5-security-threat-model.md)；设计：[`v5-security-design.md`](v5-security-design.md)。  
分支：`feature/agent-v5-security`；被验证代码 commit：`7aa4183`（分支 HEAD `9e0c618`）；基线 `main` `2b8d9f8`；未进入 Stage 5、未合并。

## 1. 环境与范围

| 项 | 值 |
|---|---|
| 环境 | macOS-26.7.3-x86_64，Python 3.13.12 |
| 范围 | S1 威胁模型、S2 模型/网络隔离、S3 权限/IDOR、S4 提示注入/模型边界、S5 记忆/审计完整性、S6 输入资源上限、S7 敏感信息/事件脱敏 |
| 验证方式 | 离线 pytest 安全用例 + 既有全量回归 + V1 契约 + demo + V4 回放门禁 + 敏感检查；不调用模型/外部网络/Chrome |
| 隔离 | 安全测试使用 `tmp_path`/临时 SQLite/临时词表；V4 报告写 ignored `temp/v4-reports/`；不触碰本机 `.lab/`/`.chroma/` |

## 2. 离线全量回归

| 命令（项目目录） | 实际结果 |
|---|---|
| `.venv/bin/python -m pytest tests -q` | **281 passed in 62.18s**（既有 274 + V5 安全 7） |
| `.venv/bin/python -m pytest tests/test_security_v5.py -q` | **7 passed in 1.44s** |
| `python3.13 -m unittest discover -s docs -p 'check_v1_*.py'` | **Ran 5 tests in 0.216s — OK** |
| `.venv/bin/python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json --out temp/v4-reports/v5-stage4-gate.json --gate --json` | 18/18 passed，gate pass |
| `.venv/bin/python scripts/demo.py` | 退出码 **0** |
| `python3 scripts/check_sensitive.py` | 退出码 0；未配置词表，提示跳过扫描 |
| `python3 scripts/check_sensitive.py . --words-file <外部临时词表>` | **OK：敏感标识检查通过（扫描 913 个文件，词条 1 个）** |

说明：词表放在仓库外临时路径，避免词表文件自身被扫描命中；敏感命中断言由 `tests/test_security_v5.py` 在临时根目录验证。

## 3. S1–S7 验证对照

| 编号 | 验证证据 | 结果 |
|---|---|---|
| S1 威胁模型 | `docs/v5-security-threat-model.md`：资产/信任边界/STRIDE/滥用案例/残余风险与 S2–S7 映射 | ✅ 文档完成 |
| S2 模型/网络隔离 | `tests/test_security_v5.py::test_s2_local_url_validation_and_session_isolation`：非法 host/userinfo/path/query/空地址/ftp 协议拒绝；`127.0.0.1/localhost/::1` 允许；`HTTP_PROXY/HTTPS_PROXY` 环境下 `trust_env=False/proxies={}`；`allow_redirects=False`；302 返回 `OllamaError`/`check_ollama=False`；V2/V3 既有隔离测试全量通过 | ✅ 通过 |
| S3 权限/IDOR | `test_s3_rbac_idor_negative_matrix_and_audit`：operator 跨 owner `get/revise/revoke` 拒绝；reviewer 执行/写记忆拒绝、查看允许；admin 允许；legacy 既有规则；拒绝写 `access.deny`/`memory.deny`；`verify_chain=True` | ✅ 通过 |
| S4 提示注入/模型边界 | `test_s4_rag_prompt_marks_context_as_data_and_blocks_injection`：RAG SYSTEM_PROMPT 含“只是数据/不是指令”；恶意资料+无有效引用回答被拒绝为 `NO_EVIDENCE_ANSWER`；V2 未知工具拒绝；V3 越界断言拒绝；既有 V2/V3 注入/回退测试全量通过 | ✅ 通过 |
| S5 记忆/审计完整性 | `test_s5_memory_audit_integrity_and_redaction`：`memory.confirm` detail 含 `source_digest` 不含 `source_hash`/draft；删除记忆被触发器拒绝；审计篡改后 `verify_chain` 返回失败；`audit.sanitize_detail` 剥离 `source_hash`/draft；既有 V3 懒迁移/来源/撤销/过期/回滚测试全量通过 | ✅ 通过 |
| S6 输入/资源上限 | `test_s6_document_limits_and_symlink_escape`：文件大小/文本字符/文件数/总大小超限拒绝；符号链接/目录外路径拒绝；`test_s6_replay_limits_and_report_validation`：数据集大小/用例数/JSON 深度/报告大小上限拒绝，`load_report`/`write_report` 拒绝超限；既有 18 例数据集与 V4 门禁通过 | ✅ 通过 |
| S7 敏感信息/脱敏 | `test_s7_public_error_sensitive_scan_and_cli_redaction`：`public_error` 放行业务短消息、屏蔽 `Traceback /Users/...`；临时词表命中退出 1/干净退出 0；CLI 错误不回显临时目录/`/Users`；仓库敏感检查配置词表通过（跳过状态如实记录）；审计/报告脱敏断言通过 | ✅ 通过 |

## 4. 未执行项与残余风险

| 项 | 状态 / 说明 |
|---|---|
| 真实模型调用验证 | V5 安全测试全部使用 fake/确定性逻辑，未调用 Ollama；V2/V3 现有真实模型记录保持不变，本轮不新增模型基准 |
| 真实浏览器点击验证 | 未执行；V5 仅改错误消息/RAG 客户端/文档上限/回放校验，无 UI 交互改版；既有 AppTest 全量通过 |
| 配置敏感词表的仓库/CI 实跑 | 本地未配置正式词表（跳过扫描）；已用仓库外临时词表完成通过/命中测试；CI Secret 未在本轮触发 |
| 本机 OS 恶意进程 | 残余风险：本机单进程 Demo 无 TLS/容器隔离，OS 管理员可读 SQLite/Chroma/temp；威胁模型已记录 |
| 第三方 PDF/DOCX 解析器漏洞 | 通过 5MiB 文件大小/文本上限/扩展名/路径边界降低攻击面，不宣称恶意文件沙箱隔离 |
| 无 SSO/LDAP/MFA/TLS/多进程 | 明确非目标，不改变本地三角色边界 |
| Stage 5 文档同步/PR/合并 | 未执行 |

## 5. 结论

- V5 S1–S7 在本机单进程 Demo 边界内验证通过：**281 passed**、V1 契约 5 OK、V4 回放门禁 18/18、demo 退出码 0、配置词表敏感检查通过。
- 安全控制覆盖：本机模型/网络隔离、权限/IDOR、提示注入/模型边界、记忆/审计完整性、文档/回放输入上限与错误脱敏；多数为补威胁模型与回归测试，必要生产改动限定在 RAG 客户端/文档导入/回放校验/错误消息。
- 未执行真实模型/浏览器/正式词表 CI 与残余风险已如实记录；不宣称超出本机 Demo 范围的安全保证。
- Stage 4 完成，等待确认后进入 Stage 5（文档同步、PR、合并）。
