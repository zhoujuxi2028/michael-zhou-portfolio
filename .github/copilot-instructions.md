# GitHub Copilot Instructions for Michael Zhou Portfolio

> 本文件只保留 Copilot 专属的**语言偏好**；开发流程、分支纪律、上下文与成本纪律、敏感标识检查、各项目约定等规则一律以真源为准，不在此复制。

## 规则真源

- 全局规则：[`CLAUDE.md`](../CLAUDE.md)（进入任何目录前先读）
- 多 Agent 入口索引：[`AGENTS.md`](../AGENTS.md)
- 项目级规则：进入对应子项目前阅读该目录的 `CLAUDE.md`

## 语言偏好 (Language Preference)

**请优先使用中文回复所有问题、代码注释和文档。**

1. **代码注释和文档** — 使用中文
   - 类、函数、变量的注释用中文
   - 测试用例的描述用中文
   - README、CLAUDE.md 等文档用中文

2. **技术术语保持英文** — 保持专业性
   - 库名称：`pytest`, `jest`, `k6`, `Grafana`
   - 技术概念：`AAA pattern`, `DRY`, `TDD`, `coverage`
   - API 名称：保持原样（如 `getByRole`, `fireEvent`）

3. **双语并存**
   - 新增注释统一中文
   - 代码变量名保持一致性（不混用）
   - 必要时英中并注，例：
     ```python
     # 计算折扣 (calculate discount)
     def calc_discount():
         pass
     ```

## Copilot 补充约定

- Commit 建议附带 trailer：`Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`
- 提交前检查、lint、测试与分支要求见 [`CLAUDE.md`](../CLAUDE.md)
