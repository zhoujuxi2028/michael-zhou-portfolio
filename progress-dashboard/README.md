# Progress Dashboard · 项目进展看板

从仓库现有文档生成的静态快照看板：需求台账、子项目边界、版本路线与学习进度可筛选查看。状态、日期与结论逐条照录原文；未登记字段保留 “—”；源文档口径差异单独标注，不推断或补写项目状态。

## 数据来源

| 源文档 | 用途 |
|--------|------|
| `docs/requirements/req-register.md` | 已关闭需求、类型、优先级、关闭日期、关联 PR |
| `docs/REQUIREMENTS-INDEX.md` | 逐条状态、描述、旧编号、项目名称 |
| `docs/MODULE-MAPS.md` | 子项目清单与边界摘要 |
| `projects/engineering/local-rag-ollama/docs/roadmap.md` | 版本路线与实施结论 |
| `docs/cisp/progress.md` · `docs/README.md` | CISP 第一周记录、Copilot CLI 当前进度 |

## 文件

| 路径 | 说明 |
|------|------|
| `index.html` / `styles.css` / `app.js` | 静态页面与交互（无框架、无构建步骤） |
| `data.js` | 生成快照，不手工编辑 |
| `scripts/generate_data.py` | 解析源文档并生成 `data.js`；`--check` 仅校验一致性，不写入 |
| `scripts/sync_dist.py` | 复制页面与数据到 `dist/`（发布用，gitignored） |

## 本地预览

```bash
python3 -m http.server 4173 --bind 127.0.0.1 --directory progress-dashboard
```

打开 `http://127.0.0.1:4173/`。

## 更新与发布

```bash
python3 progress-dashboard/scripts/generate_data.py   # 1. 重新生成 data.js
python3 progress-dashboard/scripts/sync_dist.py       # 2. 同步到 dist/
```

3. 通过 Qoder Sites 发布（复用私有站点绑定）：`prepare_site(webDirectory: "dist")` → `get_publish_status` → `publish_site` → 确认 `published: true`。`.progress-dashboard.qoder.site` 含本地绑定，不入库；站点保持 `private`。
4. CI 运行 `python3 progress-dashboard/scripts/generate_data.py --check` 校验 `data.js` 与源文档一致，并运行生成器单元测试。

## 测试

```bash
python -m unittest scripts.tests.test_progress_dashboard -v
```

## 边界

仅做解析、合并与呈现，不推断或补写项目状态；未登记字段保持 “—”；口径差异见页面「数据口径」。
