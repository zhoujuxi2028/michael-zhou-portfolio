# scripts/ — 仓库级检查

## check_sensitive.py

扫描全仓库文本文件，命中公司名 / 平台名 / 团队标识时退出 1。

```bash
# 本地：清单放在仓库根目录 .sensitive-words.txt（已忽略提交）
python3 scripts/check_sensitive.py .

# 或指定清单
python3 scripts/check_sensitive.py . --words-file /tmp/words.txt

# 单元测试
python3 -m unittest discover -s scripts/tests -v
```

| 规则 | 说明 |
|------|------|
| 清单来源 | `DOCS_SENSITIVE_WORDS` 环境变量（CI Secret）或 `.sensitive-words.txt` |
| 匹配 | ASCII 词条按词边界；中文/混合词条按子串 |
| 跳过 | lockfile、`node_modules`/`build`/`target` 等生成目录、二进制 |
| 输出 | 只显示文件、行号、命中数量，不回显具体词 |

CI：`.github/workflows/sensitive-check.yml` 在 PR 和 `main` push 时运行；未配置 Secret 时跳过并告警。
