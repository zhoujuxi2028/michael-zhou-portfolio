#!/usr/bin/env bash
# 门禁负向验证：证明门禁"能抓"，而不只是"能过"。
#   1) fixtures/clean/ 下的样例必须通过全部工具
#   2) fixtures/violations/ 下每个样例按头部 `expect: <tool> <pattern>` 断言：
#      该工具必须失败，且输出包含 pattern（证明是因为预期的规则失败）
# tool 取值：compiler | cppcheck | clang-tidy
set -uo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT" || exit 1
# shellcheck source=scripts/gate-lib.sh
source scripts/gate-lib.sh
require_tool cppcheck "macOS: brew install cppcheck；Ubuntu: apt-get install cppcheck"
require_tool clang-tidy "Ubuntu: apt-get install clang-tidy；macOS: pip install clang-tidy"

pass=0
fail=0
ok()  { echo "  PASS  $*"; pass=$((pass + 1)); }
bad() { echo "  FAIL  $*"; fail=$((fail + 1)); }

run_tool() {  # run_tool <tool> <file> → 输出写到 stdout，返回工具退出码
  local tool=$1 file=$2 std=--std=c11
  case "$file" in *.cpp) std=--std=c++17 ;; esac
  case "$tool" in
    compiler)   gate_compile "$file" 2>&1 ;;
    cppcheck)   gate_cppcheck "$std" "$file" 2>&1 ;;
    clang-tidy) gate_tidy "$file" 2>&1 ;;
    *) echo "unknown tool: $tool"; return 2 ;;
  esac
}

echo "== 正向：干净样例必须通过 =="
for f in fixtures/clean/*; do
  for tool in compiler cppcheck clang-tidy; do
    if out=$(run_tool "$tool" "$f"); then
      ok "$f [$tool]"
    else
      bad "$f [$tool] 干净样例被拦截"
      echo "$out" | sed 's/^/        /' | head -10
    fi
  done
done

echo "== 负向：违规样例必须被拦截 =="
for f in fixtures/violations/*; do
  expects=$(grep -E '^(/\*|//) expect: ' "$f" | sed -E 's#^(/\*|//) expect: ##; s# \*/$##')
  if [ -z "$expects" ]; then
    bad "$f 缺少 expect 头"
    continue
  fi
  while read -r tool pattern; do
    if out=$(run_tool "$tool" "$f"); then
      bad "$f [$tool] 未拦截（期望：${pattern}）"
    elif echo "$out" | grep -q -- "$pattern"; then
      ok "$f [$tool] 拦截：${pattern}"
    else
      bad "$f [$tool] 失败了，但原因不是 ${pattern}"
      echo "$out" | sed 's/^/        /' | head -6
    fi
  done <<< "$expects"
done

echo "== 结果：${pass} 通过，${fail} 失败 =="
[ "$fail" -eq 0 ]
