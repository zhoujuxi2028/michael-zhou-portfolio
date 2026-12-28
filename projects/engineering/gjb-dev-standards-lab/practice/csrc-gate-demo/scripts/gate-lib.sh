#!/usr/bin/env bash
# 门禁公共函数：check.sh（正向）与 test-gate.sh（负向）共用同一套参数，避免两处漂移。
# 用法：source scripts/gate-lib.sh；需在 csrc-gate-demo 根目录执行。

CC=${CC:-cc}
CXX=${CXX:-c++}
GATE_CFLAGS=(
  -std=c11 -Wall -Wextra -Wconversion -Wshadow -Wundef
  -Wformat=2 -Wcast-align -Wstrict-prototypes -Wpointer-arith
  -Wfloat-equal -Wswitch-default
  -Werror -pedantic
)
GATE_CXXFLAGS=(
  -std=c++17 -Wall -Wextra -Wconversion -Wshadow -Wundef
  -Wformat=2 -Wcast-align -Wpointer-arith
  -Wfloat-equal -Wswitch-default
  -Werror -pedantic
)
GATE_CPPFLAGS=(-Iinclude)

require_tool() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "ERROR: $1 未安装（$2）" >&2
    exit 127
  fi
}

# 严格编译（只编译不链接）：gate_compile <file>...
gate_compile() {
  local f
  for f in "$@"; do
    case "$f" in
      *.cpp) "$CXX" "${GATE_CPPFLAGS[@]}" "${GATE_CXXFLAGS[@]}" -c "$f" -o /dev/null || return 1 ;;
      *)     "$CC"  "${GATE_CPPFLAGS[@]}" "${GATE_CFLAGS[@]}"   -c "$f" -o /dev/null || return 1 ;;
    esac
  done
}

# cppcheck：gate_cppcheck <file-or-dir>...
gate_cppcheck() {
  cppcheck \
    --enable=warning,style,performance,portability \
    --error-exitcode=1 \
    --inline-suppr \
    --suppressions-list=.cppcheck-suppressions \
    --quiet \
    -Iinclude \
    "$@"
}

# clang-tidy：gate_tidy <file>...（C 与 C++ 分开调用，语言标准不同）
gate_tidy() {
  local std=-std=c11
  case "$1" in *.cpp) std=-std=c++17 ;; esac
  local args=("${GATE_CPPFLAGS[@]}" "$std")
  # macOS 上 pip/Homebrew 的 clang-tidy 需要显式指定 SDK，才能找到系统头文件
  if command -v xcrun >/dev/null 2>&1; then
    local sdk
    sdk=$(xcrun --show-sdk-path 2>/dev/null || true)
    [ -n "$sdk" ] && args+=(-isysroot "$sdk")
  fi
  clang-tidy --quiet "$@" --warnings-as-errors='*' -- "${args[@]}"
}
