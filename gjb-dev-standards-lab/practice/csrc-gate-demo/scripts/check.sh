#!/usr/bin/env bash
# 最小 C/C++ 编码门禁（正向）：严格编译 + 单元测试 + cppcheck + clang-tidy
# 依赖：cc、c++、make、cppcheck、clang-tidy（CI 中由 apt 安装）
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
# shellcheck source=scripts/gate-lib.sh
source scripts/gate-lib.sh

mkdir -p build

echo "[1/5] C：严格编译 + 单元测试"
"$CC" "${GATE_CPPFLAGS[@]}" "${GATE_CFLAGS[@]}" \
  src/ring_buffer.c tests/test_ring_buffer.c -o build/test_ring_buffer
./build/test_ring_buffer
"$CC" "${GATE_CPPFLAGS[@]}" "${GATE_CFLAGS[@]}" \
  src/ring_buffer.c src/main.c -o build/gate_demo
./build/gate_demo

echo "[2/5] C++：严格编译 + 单元测试"
"$CXX" "${GATE_CPPFLAGS[@]}" "${GATE_CXXFLAGS[@]}" \
  src/counter.cpp tests/test_counter.cpp -o build/test_counter
./build/test_counter
"$CXX" "${GATE_CPPFLAGS[@]}" "${GATE_CXXFLAGS[@]}" \
  src/counter.cpp src/main.cpp -o build/gate_demo_cpp
./build/gate_demo_cpp

echo "[3/5] cppcheck"
require_tool cppcheck "macOS: brew install cppcheck；Ubuntu: apt-get install cppcheck"
gate_cppcheck --std=c11 src/ring_buffer.c src/main.c tests/test_ring_buffer.c
gate_cppcheck --std=c++17 src/counter.cpp src/main.cpp tests/test_counter.cpp

echo "[4/5] clang-tidy"
require_tool clang-tidy "Ubuntu: apt-get install clang-tidy；macOS: pip install clang-tidy"
gate_tidy src/ring_buffer.c src/main.c tests/test_ring_buffer.c
gate_tidy src/counter.cpp src/main.cpp tests/test_counter.cpp

echo "[5/5] 门禁通过"
