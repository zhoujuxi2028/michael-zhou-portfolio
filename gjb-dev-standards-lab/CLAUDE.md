# CLAUDE.md — gjb-dev-standards-lab

GJB 软件开发标准学习项目（以文档为主；`practice/csrc-gate-demo/` 有可运行的编码门禁示例，命令见该目录 README）。

## 规则

- **公开仓库**：不写任何目标公司名、岗位、JD 内容、客户或单位名称
- **不抄原文**：只写自己的理解、对照表、模板骨架；不确定的条款/版本标注"待核对"
- **开发视角**：每课尽量落到开发产物（文档模板、检查单、工具对照、实践示例）
- 提交前运行 `python3 scripts/check_docs.py`（断链、表格、编号、敏感词）；CI 会在 PR 上再跑一次
- 笔记命名：`lessons/NN-<kebab-topic>.md`；进度只在 `README.md` 维护
- 教学方式：新概念用讲解模式，复习用检验模式
- `practice/` 下的示例代码只用于演示门禁，不冒充真实项目或合规结论
