# GJB 术语表

> 收录本课程用到的标准、文档、过程与编码术语，共 63 条。
> 定义用自己的话概括；标准编号与版本以正式发布文本为准（[核对表](practice/verification.md)）。
> 返回：[课程首页](README.md) ｜ [学习路径](LEARNING-PATH.md)

## 1. 标准与体系

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 国家军用标准 | GJB | 面向军用产品和过程的国标，编号形如 GJB XXXX | [01](lessons/01-gjb-overview.md) |
| 军用软件开发通用要求 | GJB 2786A | 规定软件生命周期中**做哪些活动** | [03](lessons/03-gjb2786a-dev-process.md) |
| 军用软件开发文档通用要求 | GJB 438B/C | 规定活动**产出哪些文档、文档写什么** | [02](lessons/02-gjb438-doc-system.md) |
| 军用软件能力成熟度模型 | GJB 5000A/B | 评价组织软件过程能力的参考模型 | [05](lessons/05-gjb5000-maturity.md) |
| 军用软件研制能力等级要求 | GJB 8000 | 按软件重要性和规模规定应达到的能力等级 | [05](lessons/05-gjb5000-maturity.md) |
| 质量管理体系要求 | GJB 9001C | 通用质量管理体系；通过认证的组织软件能力按一级计 | [05](lessons/05-gjb5000-maturity.md) |
| C/C++ 语言编程安全子集 | GJB 8114 | 把语法允许但易出错的 C/C++ 写法排除掉的规则集 | [06](lessons/06-coding-standards-gjb8114.md) |
| 军用软件安全性设计指南 | GJB/Z 102A | 安全关键软件的安全性设计指导 | [01](lessons/01-gjb-overview.md) |
| 军用软件测试指南 | GJB/Z 141 | 测试级别、类型与方法的指导 | [01](lessons/01-gjb-overview.md) |
| 军用软件验收要求 | GJB 1268A | 交付验收的流程与要求 | [01](lessons/01-gjb-overview.md) |
| 航天型号 C 语言安全子集 | GJB 5369 | 更早、面向航天的 C 编码子集，8114 未完全替代 | [06](lessons/06-coding-standards-gjb8114.md) |

## 2. 配置项与基线

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 计算机软件配置项 | CSCI | 配置管理、开发、验收的独立软件单位 | [02](lessons/02-gjb438-doc-system.md) |
| 计算机软件部件 | CSC | CSCI 内部的设计/实现单元，可继续分解 | [02](lessons/02-gjb438-doc-system.md) |
| 硬件配置项 | HWCI | 作为独立配置项管理的硬件单元 | [02](lessons/02-gjb438-doc-system.md) |
| 配置项 | CI | 纳入配置管理、按版本控制的实体 | [05](lessons/05-gjb5000-maturity.md) |
| 功能基线 | Functional baseline | 经批准的系统级需求（如 SSS） | [03](lessons/03-gjb2786a-dev-process.md) |
| 分配基线 | Allocated baseline | 经批准的软件需求（如 SRS） | [03](lessons/03-gjb2786a-dev-process.md) |
| 产品基线 | Product baseline | 经批准的可交付产品（如 SPS/源码/版本） | [03](lessons/03-gjb2786a-dev-process.md) |
| 配置管理 | CM | 标识、控制、记录状态、审计配置项的活动 | [05](lessons/05-gjb5000-maturity.md) |
| 配置审计 | Configuration audit | 核对配置项与基线、文档、版本是否一致 | [05](lessons/05-gjb5000-maturity.md) |

## 3. 文档

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 软件开发计划 | SDP | 怎么做、谁做、何时做、用什么资源 | [02](lessons/02-gjb438-doc-system.md) |
| 软件需求规格说明 | SRS | 软件做什么、做到什么程度算合格 | [04](lessons/04-srs-sdd-writing.md) |
| 软件设计说明 | SDD | 软件怎么实现、为什么这样实现 | [04](lessons/04-srs-sdd-writing.md) |
| 系统/子系统规格说明 | SSS | 系统级需求与合格性方法 | [02](lessons/02-gjb438-doc-system.md) |
| 接口需求规格说明 | IRS | 实体之间的接口需求 | [02](lessons/02-gjb438-doc-system.md) |
| 接口设计说明 | IDD | 接口的详细设计特性 | [02](lessons/02-gjb438-doc-system.md) |
| 数据库设计说明 | DBDD | 数据库设计与访问软件单元 | [02](lessons/02-gjb438-doc-system.md) |
| 软件测试计划 | STP | 怎么测、测什么、何时测、判定标准 | [02](lessons/02-gjb438-doc-system.md) |
| 软件测试说明 | STD | 测试准备、用例与过程 | [02](lessons/02-gjb438-doc-system.md) |
| 软件测试报告 | STR | 测试执行记录与结论 | [02](lessons/02-gjb438-doc-system.md) |
| 软件产品规格说明 | SPS | 可执行软件、源文件与保障信息 | [02](lessons/02-gjb438-doc-system.md) |
| 软件版本说明 | SVD | 版本内容、变更与兼容性 | [02](lessons/02-gjb438-doc-system.md) |
| 软件用户手册 | SUM | 安装、使用与操作说明 | [02](lessons/02-gjb438-doc-system.md) |
| 运行方案说明 | OCD | 用户需要、使用方式与运行环境 | [02](lessons/02-gjb438-doc-system.md) |
| 系统/子系统设计说明 | SSDD | 系统级设计决策与体系结构 | [02](lessons/02-gjb438-doc-system.md) |
| 软件研制总结报告 | SDSR | 研制过程、结果、问题与经验总结 | [02](lessons/02-gjb438-doc-system.md) |

## 4. 需求、设计与验证

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 合格性规定 | Qualification provisions | 为每条需求指定验证方法（D/T/A/I） | [04](lessons/04-srs-sdd-writing.md) |
| 验证 | Verification | 产品是否**正确地**被构造（符合需求/设计） | [04](lessons/04-srs-sdd-writing.md) |
| 确认 | Validation | 产品是否是**正确的**（满足用户真实需要） | [04](lessons/04-srs-sdd-writing.md) |
| 需求可追溯性 | Requirements traceability | 需求与上级需求、设计、测试之间的双向关联 | [04](lessons/04-srs-sdd-writing.md) |
| 正向追踪 | Forward traceability | 上级需求被哪些下级需求覆盖（防漏） | [04](lessons/04-srs-sdd-writing.md) |
| 逆向追踪 | Backward traceability | 每条需求来自哪条上级需求（防凭空发明） | [04](lessons/04-srs-sdd-writing.md) |
| 剪裁 | Tailoring | 有记录、经批准的取舍，不是直接删除 | [02](lessons/02-gjb438-doc-system.md) |
| 演示 / 测试 / 分析 / 审查 | D / T / A / I | 四种基本合格性方法 | [04](lessons/04-srs-sdd-writing.md) |
| 单元测试 | Unit test | 依据详细设计验证单个软件单元 | [04](lessons/04-srs-sdd-writing.md) |
| 合格性测试 | Qualification test | 依据 SRS 验证整个 CSCI 是否满足需求 | [03](lessons/03-gjb2786a-dev-process.md) |

## 5. 过程与能力

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 过程域 | Process Area (PA) | 5000A 中一组相关实践的集合 | [05](lessons/05-gjb5000-maturity.md) |
| 实践域 | Practice Area | 5000B 中一组相关实践的集合 | [05](lessons/05-gjb5000-maturity.md) |
| 成熟度等级 | Maturity level | 组织过程能力的整体档位（1–5 级） | [05](lessons/05-gjb5000-maturity.md) |
| 能力等级 | Capability level | 单个实践域内部的等级 | [05](lessons/05-gjb5000-maturity.md) |
| 阶段式 / 连续式 | Staged / Continuous | 整体升级 / 按实践域分别升级的模型结构 | [05](lessons/05-gjb5000-maturity.md) |
| 过程绩效基线 | Process performance baseline | 历史过程数据的统计基准，用于量化管理 | [05](lessons/05-gjb5000-maturity.md) |
| 测量项 | Measurement item | 为度量目标采集的具体数据项 | [05](lessons/05-gjb5000-maturity.md) |
| 同行评审 | Peer review | 由同专业人员进行的工作产品检查 | [05](lessons/05-gjb5000-maturity.md) |
| 质量保证 | QA | 客观检查过程与产品是否符合要求 | [05](lessons/05-gjb5000-maturity.md) |
| 原因分析 | CAR | 分析问题根因、采取措施并验证效果 | [05](lessons/05-gjb5000-maturity.md) |

## 6. 编码与静态分析

| 术语 | 英文 / 缩写 | 一句话定义 | 相关课程 |
|------|-------------|-----------|----------|
| 安全子集 | Safe subset | 去掉危险写法的语言子集 | [06](lessons/06-coding-standards-gjb8114.md) |
| 强制准则 | Required rule | 必须遵守的编码规则，前缀 R | [06](lessons/06-coding-standards-gjb8114.md) |
| 建议准则 | Advisory rule | 推荐执行的编码规则，前缀 A | [06](lessons/06-coding-standards-gjb8114.md) |
| 静态分析 | Static analysis | 不运行代码，检查语法、语义与规则 | [06](lessons/06-coding-standards-gjb8114.md) |
| 误报 / 漏报 | False positive / negative | 工具误判为问题 / 漏掉真实问题 | [06](lessons/06-coding-standards-gjb8114.md) |
| 抑制 / 豁免 | Suppression / Deviation | 有记录地关闭某条规则告警 | [06](lessons/06-coding-standards-gjb8114.md) |
| 负向验证 | Negative testing | 用故意违规的样例证明门禁能抓到问题 | [06](lessons/06-coding-standards-gjb8114.md) |

## 7. 使用建议

| 场景 | 怎么用 |
|------|--------|
| 读文档时遇到缩写 | 先查本表，再看对应课程的上下文 |
| 写模板/评审时 | 用本表确认术语含义，避免"验证/确认"混用 |
| 复习 | 遮住定义，看术语说含义；说不出的回到对应课程 |
| 发现遗漏 | 在课程 PR 中补充，保持 60 条以上 |

> 术语版本与条款以正式文本为准；本表只帮助理解，不作为标准定义引用。
