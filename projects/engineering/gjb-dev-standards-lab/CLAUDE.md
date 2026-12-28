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

## 模块地图（面向 Agent）

- 学习内容：`lessons/01-06`（GJB 基础、438 文档体系、2786A 流程、SRS/SDD 写作、5000 成熟度、8114 编码规范）；进度只维护在 `README.md`
- 模板：`templates/`（SRS / SDD 骨架、文档裁剪示例、规则 <-> 工具映射、实践区速查、度量计划）
- 实践：`practice/{verification,improvement-plan,repo-self-check}.md`；`practice/csrc-gate-demo/`（C/C++ 编码门禁示例：`src/`、`tests/`、`scripts/{check,test-gate,gate-lib}.sh`、`fixtures/violations/`、`Makefile`）
- 文档检查：`scripts/check_docs.py`（入口）+ `scripts/doccheck/`（`markdown.py` 链接/锚点、`tables.py` 表格/Vxx、`sensitive.py` 敏感词、`report.py` 数据结构）；测试在 `scripts/tests/`
- 数据流：改文档 -> `python3 scripts/check_docs.py` 阻断断链/表格/Vxx/敏感词；CI 在 PR 上复跑
- 命令：`python3 scripts/check_docs.py`；`python3 -m unittest discover -s projects/engineering/gjb-dev-standards-lab/scripts/tests -v`（仓库根）；`csrc-gate-demo` 用 `make test` / `make check`
- 边界：学习项目，不冒充真实项目或合规结论
