# 编码规则 ↔ 工具映射表（GJB 8114 实践版）

> 第 6 课产出。用途：把 GJB 8114-2013 的规则分类映射到可执行的检查工具，作为 CI 门禁与评审依据。
> 规则编号与分类以正式文本为准（**待核对**，见[核对表 V16、V17](../practice/verification.md)）；本表是工程实践整理，不是标准原文。

## 1. 规则集速查

| 项 | 内容 |
|----|------|
| 标准 | GJB 8114-2013 C/C++ 语言编程安全子集 |
| 规则总数 | 204 |
| 构成 | C/C++ 共用强制 124 + C++ 专用强制 28 + 共用建议 41 + C++ 专用建议 11 |
| 编号 | `R-章-类-序`（强制）/ `A-章-类-序`（建议） |
| 适用 | 军用安全关键软件；其他军用软件参照 |

## 2. 分类 → 检查项 → 工具

> "开源"列给出能直接跑的工具；"商用"列只列常见能力，具体支持度以工具规则库为准。

| # | 规则分类 | 重点检查项 | 开源工具 | 商用工具 | 门禁建议 |
|---|---------|-----------|---------|---------|---------|
| 1 | 声明定义 | 宏改关键字、宏参数括号、重复宏、匿名结构、位域符号性、函数声明一致 | 编译器、clang-tidy、cppcheck | Coverity、Klocwork、CoBOT、TestGrid | 强制项阻断 |
| 2 | 版面书写 | 大括号、逻辑表达式括号、嵌套注释、头文件位置 | clang-format（部分）、clang-tidy | 各 SAST 工具 | 新增代码阻断 |
| 3 | 指针使用 | 多级指针、返回局部地址、释放后使用、未判空、文件未关闭 | clang-tidy、cppcheck、GCC 警告 | Coverity、Klocwork、Polyspace | 强制项阻断 |
| 4 | 分支控制 | if/else 完整性、空分支注释、switch default | clang-tidy、cppcheck | 各 SAST 工具 | 强制项阻断 |
| 5 | 初始化 | 变量/数组/指针未初始化 | GCC `-Wuninitialized`、clang-tidy、cppcheck | Coverity、Polyspace | 阻断 |
| 6 | 变量使用 | 命名区分度、遮蔽、volatile、符号性 | GCC `-Wshadow`、clang-tidy | 各 SAST 工具 | 强制项阻断 |
| 7 | 循环控制 | 循环变量边界、死循环、循环体大括号 | clang-tidy、cppcheck | 各 SAST 工具 | 建议项告警 |
| 8 | 比较判断 | 浮点相等、有符号/无符号、短路求值 | 编译器 `-Wfloat-equal`（浮点相等）、clang-tidy、cppcheck | Polyspace、CoBOT | 强制项阻断 |
| 9 | 类型转换 | 隐式转换、精度丢失、符号扩展 | GCC `-Wconversion`、clang-tidy | Coverity、Polyspace | 阻断 |
| 10 | 语句使用 | switch 穿透、空语句、return 一致性 | clang-tidy、cppcheck | 各 SAST 工具 | 建议项告警 |
| 11 | 跳转控制 | goto 使用、递归深度、break/continue | cppcheck、clang-tidy | 各 SAST 工具 | 建议项评审 |
| 12 | 运算处理 | 除零、溢出、数组越界、缓冲区、`gets` | GCC/Clang 警告、clang-tidy、cppcheck | Coverity、Klocwork、Polyspace | 强制项阻断 |
| 13 | 函数调用 | 实参形参匹配、标准库覆盖、可变参数 | 编译器、clang-tidy | 各 SAST 工具 | 强制项阻断 |
| 14 | 类与对象（C++） | 构造/析构、继承、虚函数、异常安全 | clang-tidy、cppcheck | Coverity、Klocwork、Polyspace | 强制项阻断 |

## 3. 最小门禁配置

### 3.1 编译器

```bash
gcc -std=c11 \
    -Wall -Wextra -Wconversion -Wshadow -Wundef \
    -Wformat=2 -Wcast-align -Wstrict-prototypes -Wpointer-arith \
    -Wfloat-equal -Wswitch-default \
    -Werror -c src/*.c
```

### 3.2 clang-tidy

```yaml
# .clang-tidy
Checks: >
  -*,bugprone-*,cert-*,clang-analyzer-*,readability-braces-around-statements,
  readability-implicit-bool-conversion,performance-*
WarningsAsErrors: '*'
HeaderFilterRegex: 'src/.*'
```

```bash
clang-tidy src/*.c -p build --warnings-as-errors='*'
```

> 如使用社区的 GJB-8114 clang-tidy 插件，按其文档启用规则；插件不是官方认证工具，结论仅供参考。

### 3.3 cppcheck

```bash
cppcheck --enable=warning,style,performance,portability \
         --error-exitcode=1 --inline-suppr \
         --suppressions-list=.cppcheck-suppressions \
         src/
```

### 3.4 门禁负向自测

门禁上线前，先证明它"能抓"：每条要守的规则配一个违规样例，断言工具失败且原因是该规则；再配一个干净样例作对照。样例清单、断言脚本与红/绿记录见 [csrc-gate-demo](../practice/csrc-gate-demo/README.md#负向验证门禁能抓什么)。

### 3.5 存量项目三阶段

| 阶段 | 配置 | 判定 |
|------|------|------|
| 可见 | 全量扫描，不阻断 | 输出违规密度、Top 规则 |
| 守门 | 只检查变更文件/新增行 | 新增违规 = 0 |
| 收敛 | 按类别清理 + 定期复审豁免 | 密度逐季度下降 |

## 4. 豁免登记表

| 字段 | 示例 |
|------|------|
| 编号 | `DEV-2026-001` |
| 规则 | `R-1-6-9`（数组下标为负，示例） |
| 位置 | `src/legacy/parser.c:120` |
| 类型 | 技术限制 / 第三方代码 / 误报 / 成本过高 |
| 理由 | 遗留解析器用 `int` 索引做哨兵，外层已限制范围，计划下个版本重构 |
| 风险与替代 | 外层增加长度校验，测试覆盖边界 |
| 批准人 | `<姓名/角色>` |
| 有效期 | `2026-12-31` |
| 复审结果 | 关闭 / 续期 / 改为修复 |

> 原则：豁免必须有记录、有批准、有期限；不允许用注释直接静默规则。

## 5. 度量与证据

| 指标 | 定义 | 用途 |
|------|------|------|
| 违规密度 | 违规条数 / 千行代码 | 趋势对比 |
| 新增违规 | 本次变更引入的违规数 | PR 门禁 |
| 豁免率 | 豁免条数 / 总违规数 | 判断规则合理性 |
| 误报率 | 确认误报 / 工具报告 | 调整规则配置 |
| 规则覆盖率 | 已启用规则 / 适用规则 | 评估检查完整性 |
| 清理进度 | 已修复 / 基线违规 | 收敛计划 |

对应 5000B 证据：`QA`（检查记录）、`MPM`（度量数据）、`CM`（基线）、`PR`（评审记录）。

## 6. PR 检查单（编码规范部分）

- [ ] CI 静态检查通过，无新增违规
- [ ] 新增豁免已登记并批准
- [ ] 资源分配/释放成对，错误路径已检查
- [ ] 数组/缓冲区长度计算含终止符与单位
- [ ] 外部输入做了范围与类型校验
- [ ] 有符号/无符号、浮点比较已确认
- [ ] 并发共享数据有保护，锁顺序一致
- [ ] 第三方/生成代码豁免范围已说明

## 7. 非 C/C++ 项目的等价检查

| 语言 | 类型/空值 | 边界 | 资源 | 静态检查 |
|------|----------|------|------|---------|
| TypeScript | `strict`、禁 `any` | `noUncheckedIndexedAccess` | `try/finally` | ESLint + `tsc --noEmit` |
| Python | 类型注解 | 索引/切片测试 | `with` | ruff + mypy |
| Java | 泛型、注解 | 集合边界 | try-with-resources | SpotBugs / Error Prone |

> 迁移的是"安全子集"思路：先定规则，再自动化，最后度量和豁免。
