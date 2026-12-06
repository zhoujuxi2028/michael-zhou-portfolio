#!/usr/bin/env bash
# 最小 C 编码门禁（正向）：严格编译 + 单元测试 + cppcheck + clang-tidy
# 依赖：cc、make、cppcheck、clang-tidy（CI 中由 apt 安装）
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
# shellcheck source=scripts/gate-lib.sh
source scripts/gate-lib.sh

mkdir -p build

echo "[1/4] 严格编译 + 单元测试"
"$CC" "${GATE_CPPFLAGS[@]}" "${GATE_CFLAGS[@]}" \
  src/ring_buffer.c tests/test_ring_buffer.c -o build/test_ring_buffer
./build/test_ring_buffer
"$CC" "${GATE_CPPFLAGS[@]}" "${GATE_CFLAGS[@]}" \
  src/ring_buffer.c src/main.c -o build/gate_demo
./build/gate_demo

echo "[2/4] cppcheck"
require_tool cppcheck "macOS: brew install cppcheck；Ubuntu: apt-get install cppcheck"
gate_cppcheck --std=c11 src tests

echo "[3/4] clang-tidy"
require_tool clang-tidy "Ubuntu: apt-get install clang-tidy；macOS: pip install clang-tidy"
gate_tidy src/ring_buffer.c src/main.c tests/test_ring_buffer.c

echo "[4/4] 门禁通过"
