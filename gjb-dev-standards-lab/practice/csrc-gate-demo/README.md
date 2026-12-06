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
| `scripts/check.sh` | 门禁脚本：编译 + 测试 + cppcheck + clang-tidy |
| `.clang-tidy` | 启用的检查集 |
| `Makefile` | `make` / `make test` / `make check` |

## 运行

```bash
# 依赖：cc、make、cppcheck、clang-tidy
make test     # 只跑单元测试
make check    # 完整门禁（会因静态检查失败而退出非 0）
```

macOS 安装工具：

```bash
brew install cppcheck
# clang-tidy 可来自 Homebrew LLVM 或 pip 包 clang-tidy
```

## 门禁做了什么

| 步骤 | 工具 | 检查内容 |
|------|------|----------|
| 1 | `cc` + 严格警告 | `-Wall -Wextra -Wconversion -Wshadow -Wformat=2 -Werror` 等 |
| 2 | 单元测试 | 队列空/满、回绕、空指针参数 |
| 3 | `cppcheck` | warning/style/performance/portability |
| 4 | `clang-tidy` | `bugprone-*`、`cert-*`、`clang-analyzer-*`、大括号、隐式 bool 转换、性能 |

对应到 GJB 8114 的规则类别：声明定义、指针使用、分支控制、初始化、循环控制、比较判断、类型转换、运算处理、函数调用等（见映射表）。

## 有意保留的边界

| 项 | 说明 |
|----|------|
| 规则范围 | 只启用通用检查集，没有逐条对应 8114 的 204 条规则 |
| 工具性质 | 开源工具不是官方认证工具，检查结果仅供参考 |
| 项目规模 | 单个小项目，未覆盖并发、动态内存、复杂宏等场景 |
| 真项目迁移 | 把 `scripts/check.sh` 与 `.clang-tidy` 复制到目标项目，按规则类别逐步加严 |

## CI

`.github/workflows/gjb-cpp-gate.yml` 在本目录文件变更时运行同一脚本（Ubuntu 安装 `clang-tidy`、`cppcheck`）。
