#!/usr/bin/env bash
# 最小 C 编码门禁：严格编译 + 单元测试 + cppcheck + clang-tidy
# 依赖：cc、make、cppcheck、clang-tidy（CI 中由 apt 安装）
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

CC=${CC:-cc}
CFLAGS=(
  -std=c11 -Wall -Wextra -Wconversion -Wshadow -Wundef
  -Wformat=2 -Wcast-align -Wstrict-prototypes -Wpointer-arith
  -Werror -pedantic
)
CPPFLAGS=(-Iinclude)

mkdir -p build

echo "[1/4] 严格编译 + 单元测试"
"$CC" "${CPPFLAGS[@]}" "${CFLAGS[@]}" \
  src/ring_buffer.c tests/test_ring_buffer.c -o build/test_ring_buffer
./build/test_ring_buffer
"$CC" "${CPPFLAGS[@]}" "${CFLAGS[@]}" \
  src/ring_buffer.c src/main.c -o build/gate_demo
./build/gate_demo

echo "[2/4] cppcheck"
if ! command -v cppcheck >/dev/null 2>&1; then
  echo "ERROR: cppcheck 未安装（macOS: brew install cppcheck；Ubuntu: apt-get install cppcheck）"
  exit 127
fi
cppcheck \
  --std=c11 \
  --enable=warning,style,performance,portability \
  --error-exitcode=1 \
  --inline-suppr \
  --suppress=missingIncludeSystem \
  -Iinclude \
  src tests

echo "[3/4] clang-tidy"
if ! command -v clang-tidy >/dev/null 2>&1; then
  echo "ERROR: clang-tidy 未安装（Ubuntu: apt-get install clang-tidy）"
  exit 127
fi

TIDY_ARGS=("${CPPFLAGS[@]}" -std=c11)
# macOS 上 pip/Homebrew 的 clang-tidy 需要显式指定 SDK，才能找到 assert.h 等系统头文件
if command -v xcrun >/dev/null 2>&1; then
  SDK_PATH=$(xcrun --show-sdk-path 2>/dev/null || true)
  if [ -n "$SDK_PATH" ]; then
    TIDY_ARGS+=(-isysroot "$SDK_PATH")
  fi
fi

clang-tidy \
  src/ring_buffer.c src/main.c tests/test_ring_buffer.c \
  --warnings-as-errors='*' \
  -- "${TIDY_ARGS[@]}"

echo "[4/4] 门禁通过"
