# GJB Dev Standards Lab — 军用软件开发标准学习

从**软件开发**视角学习 GJB 软件工程标准：每课一份笔记，并尽量产出一份可复用的文档模板或检查单。

> 边界：本项目是个人学习笔记，只记录自己的理解、对照表和模板骨架，不转载标准原文；条款号和版本以正式发布文本为准。

## 怎么开始

| 目的 | 入口 |
|------|------|
| 看全貌、安排学习顺序 | [学习路径](LEARNING-PATH.md)（含三条路径与单课时间） |
| 查缩写、术语 | [术语表](GLOSSARY.md)（63 条） |
| 直接看文档怎么写 | [第 4 课](lessons/04-srs-sdd-writing.md) + [SRS](templates/srs-skeleton.md) / [SDD](templates/sdd-skeleton.md) 骨架 |
| 直接配编码门禁 | [C/C++ 门禁示例](practice/csrc-gate-demo/) |
| 对照组织能力 | [实践域速查表](templates/practice-area-cheatsheet.md) + [规范级自查](practice/repo-self-check.md) |

## 课程进度

| 课 | 主题 | 笔记 | 产出 | 状态 |
|----|------|------|------|------|
| 1 | GJB 软件标准体系总览（补记） | [01](lessons/01-gjb-overview.md) | 标准地图 | ✅ |
| 2 | GJB 438 文档体系 | [02](lessons/02-gjb438-doc-system.md) | [剪裁示例](templates/doc-tailoring-example.md) | ✅ |
| 3 | GJB 2786A 软件开发过程 | [03](lessons/03-gjb2786a-dev-process.md) | 活动 ↔ 文档 ↔ 证据对照（§2） | ✅ |
| 4 | SRS / SDD 写法（GJB 438） | [04](lessons/04-srs-sdd-writing.md) | [SRS 骨架](templates/srs-skeleton.md)、[SDD 骨架](templates/sdd-skeleton.md) | ✅ |
| 5 | GJB 5000A/B 能力成熟度 | [05](lessons/05-gjb5000-maturity.md) | [实践域速查表](templates/practice-area-cheatsheet.md) | ✅ |
| 6 | 编码规范（GJB 8114 等） | [06](lessons/06-coding-standards-gjb8114.md) | [规则 ↔ 工具映射表](templates/coding-rules-tool-mapping.md) | ✅ |

> 第 1–6 课已完成：笔记 6 篇、模板 5 份（第 1、3 课的对照表在笔记内），另完成 adas SRS 的验证方法与追溯改进。

## 实践

| 实践 | 说明 | 入口 |
|------|------|------|
| 仓库规范级自查 | 用第 5 课速查表对本仓库 12 个规范级实践域逐项找证据 | [repo-self-check.md](practice/repo-self-check.md) |
| 结论核对表 | 标准结论的出处、置信度与未决项（REQ-GJB-03 T1） | [verification.md](practice/verification.md) |
| 月度度量 | 2026-12 首月基线：PR 周期、测试规模、CI 返工率 | [metrics/2026-12.md](practice/metrics/2026-12.md) |
| C 编码门禁示例 | 第 6 课落地：严格编译 + 单元测试 + cppcheck + clang-tidy；C/C++ 双语言；负向验证 12 个违规样例（11 条 8114 规则） | [csrc-gate-demo](practice/csrc-gate-demo/) |
| 文档检查 | 断链 / 锚点、表格列数、核对表编号唯一、敏感词（清单不公开）；统计"待核对"；PR 自动运行 | [scripts/check_docs.py](scripts/check_docs.py) |
| 提升计划 | REQ-GJB-03：五项任务的优先级、验收标准与执行顺序 | [improvement-plan.md](practice/improvement-plan.md) |

## 目录

```
projects/engineering/gjb-dev-standards-lab/
├── GLOSSARY.md    # 术语表（63 条）
├── LEARNING-PATH.md # 学习路径与专题评估
├── lessons/     # 每课笔记
├── templates/   # 文档模板骨架（示例项目填充）
├── practice/    # 实践：仓库自查 + 编码门禁示例 + 度量
└── scripts/     # 文档检查 check_docs.py + 单元测试
```

本地检查文档：

```bash
python3 projects/engineering/gjb-dev-standards-lab/scripts/check_docs.py          # 检查全部 Markdown
python3 -m unittest discover -s projects/engineering/gjb-dev-standards-lab/scripts/tests   # 脚本自身的测试
```

敏感词清单不进仓库：本地写在 `projects/engineering/gjb-dev-standards-lab/.sensitive-words.txt`（已忽略，一行一个），CI 读仓库 Secret `DOCS_SENSITIVE_WORDS`。都没有时只跳过这一项并给出警告。
