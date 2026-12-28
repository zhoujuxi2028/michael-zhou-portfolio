# C 编码门禁示例（clang-tidy + cppcheck）

> 第 6 课实践：把 [规则 ↔ 工具映射表](../../templates/coding-rules-tool-mapping.md) 落成一个可运行的最小门禁。
> 这是一个**练习用 C 项目**，不是军用项目，也不构成 GJB 8114 合规结论。

## 项目内容

| 路径 | 说明 |
|------|------|
| `include/gate_demo/ring_buffer.h` | 环形缓冲区接口 |
| `src/ring_buffer.c` | 实现（无动态内存，参数做空指针检查） |
| `src/main.c` | 最小可执行示例 |
| `tests/test_ring_buffer.c` | 断言式单元测试（含回绕与边界） |
| `include/gate_demo/counter.hpp`、`src/counter.cpp` | C++ 示例：容量受限计数器（无动态内存） |
| `src/main.cpp`、`tests/test_counter.cpp` | C++ 可执行示例与单元测试 |
| `scripts/check.sh` | 正向门禁：编译 + 测试 + cppcheck + clang-tidy |
| `scripts/test-gate.sh` | 负向验证：违规样例必须被拦截，干净样例必须通过 |
| `scripts/gate-lib.sh` | 两个脚本共用的编译参数与工具调用 |
| `fixtures/violations/` | 违规样例（11 C + 1 C++），只在负向验证中使用 |
| `fixtures/clean/` | C++ 干净样例（负向验证的对照组） |
| `.cppcheck-suppressions` | cppcheck 抑制清单（每条写理由） |
| `.clang-tidy` | 启用的检查集 |
| `Makefile` | `make` / `make test` / `make check` |

## 运行

```bash
# 依赖：cc、make、cppcheck、clang-tidy
make test     # 只跑单元测试（C + C++）
make check    # 正向门禁（会因静态检查失败而退出非 0）
make test-gate  # 负向验证：证明门禁能拦截违规
```

macOS 安装工具：

```bash
brew install cppcheck
# clang-tidy 可来自 Homebrew LLVM 或 pip 包 clang-tidy
```

## 门禁做了什么

| 步骤 | 工具 | 检查内容 |
|------|------|----------|
| 1 | `cc` + 严格警告 | `-Wall -Wextra -Wconversion -Wshadow -Wformat=2 -Wfloat-equal -Wswitch-default -Werror` 等 |
| 2 | 单元测试 | 队列空/满、回绕、空指针参数 |
| 3 | `cppcheck` | warning/style/performance/portability |
| 4 | `clang-tidy` | `bugprone-*`、`cert-*`、`clang-analyzer-*`、大括号、隐式 bool 转换、性能 |

对应到 GJB 8114 的规则类别：声明定义、指针使用、分支控制、初始化、循环控制、比较判断、类型转换、运算处理、函数调用等（见映射表）。

## 负向验证（门禁能抓什么）

每个违规样例头部写明规则和期望：`expect: <工具> <输出中必须出现的规则 ID>`。`test-gate.sh` 断言该工具**失败**且失败原因正是这条规则。

| 样例 | GJB 8114 规则（[V22](../verification.md)） | 拦截工具 | 工具规则 |
|------|-----------------------------|----------|----------|
| `loop_missing_braces.c` | R-1-2-1 禁止循环体省略大括号 | clang-tidy | `readability-braces-around-statements` |
| `missing_braces.c` | R-1-2-2 禁止 if/else 省略大括号 | clang-tidy | `readability-braces-around-statements` |
| `use_after_free.c` | R-1-3-5 禁止使用已释放的指针 | clang-tidy + cppcheck | `clang-analyzer-unix.Malloc`、`deallocret` |
| `switch_no_default.c` | R-1-4-6 禁止 switch 省略 default | 编译器 | `-Wswitch-default` |
| `assign_in_condition.c` | R-1-6-3 禁止赋值语句作为逻辑表达式 | 编译器 | `-Wparentheses` |
| `array_out_of_bounds.c` | R-1-6-8 禁止数组越界使用 | cppcheck | `arrayIndexOutOfBounds` |
| `zero_division.c` | R-1-6-12 禁止零除 | cppcheck | `zerodiv` |
| `gets_call.c` | R-1-6-18 禁止使用 gets 函数 | cppcheck | `getsCalled` |
| `float_to_int.c` | R-1-10-1 禁止浮点数赋给整型 | 编译器 | `-Wconversion` |
| `uninitialized.c` | R-1-11-1 禁止使用未初始化变量 | 编译器 + cppcheck | `-Wuninitialized`、`uninitvar` |
| `float_equality.c` / `cpp_float_equality.cpp` | R-1-12-3 禁止浮点数相等比较 | 编译器 | `-Wfloat-equal` |

### 红 / 绿记录（2026-12-06）

| 轮次 | 结果 | 原因 | 处理 |
|------|------|------|------|
| 红 1 | 9 通过 / 6 失败 | 3 条 cppcheck 未拦截：抑制清单误写 `*:fixtures/*`，把样例全屏蔽了（测试自身缺陷）；3 条编译器未拦截：门禁**没有**浮点相等和 switch default 检查 | 删除错误抑制 |
| 红 2 | 11 通过 / 4 失败 | 真实缺口 3 条（R-1-12-3 ×2、R-1-4-6）；`use_after_free` 被 cppcheck 拦截但 ID 是 `deallocret`，期望写错 | 修正期望 ID |
| 绿 | 15 通过 / 0 失败 | C/C++ 编译参数加 `-Wfloat-equal -Wswitch-default` | 正向门禁仍通过 |
| 补充 | 17 通过 / 0 失败 | 新增零除、gets 两个样例，现有门禁直接拦截（扩大覆盖，非修漏洞） | — |

**结论**：负向验证发现了门禁原来漏掉的 2 类规则（浮点相等、switch default）——只跑正向门禁时看不出来。

### 验证环境

| 环境 | 编译器 | clang-tidy | cppcheck | 结果 |
|------|--------|-----------|----------|------|
| macOS（本地） | Apple clang | 23.1.6（pip） | 2.22.0 | 17/17 |
| Ubuntu 24.04（容器，同 CI） | gcc 13.3 | 18.1.3 | 2.13.0 | 17/17 |

## 有意保留的边界

| 项 | 说明 |
|----|------|
| 规则范围 | 只启用通用检查集；负向验证覆盖 11 条 8114 规则，不是全部 204 条 |
| 工具性质 | 开源工具不是官方认证工具，检查结果仅供参考 |
| 项目规模 | 单个小项目，未覆盖并发、动态内存、复杂宏等场景 |
| 真项目迁移 | 把 `scripts/check.sh` 与 `.clang-tidy` 复制到目标项目，按规则类别逐步加严 |

## CI

`.github/workflows/gjb-cpp-gate.yml` 在本目录文件变更时依次运行 `check.sh`（正向）和 `test-gate.sh`（负向）；Ubuntu 安装 `g++`、`clang-tidy`、`cppcheck`。
