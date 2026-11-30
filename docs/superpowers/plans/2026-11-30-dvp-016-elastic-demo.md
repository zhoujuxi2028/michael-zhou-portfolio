# REQ-DVP-016 — Elastic 最小演示 实施计划

**Branch:** `feature/dvp-016-elastic-demo` · 承接 REQ-DVP-008 的 FR-DVP-008-02（当时决定不做）

## 背景

008 只做了 Loki vs Elastic 的文档对比，`LOGGING-LOKI-VS-ELASTIC.md` §4 查询对比里 Elastic 一列是"未实测"。JD 写的是 "SCOM/Elastic"，需要有实际运行的 Elastic。

## 1. 设计（docker compose，不进 k3d）

```
newman run（qa-newman-demo 镜像）──JSON / CLI 日志──▶ ./elastic/logs/
                                                         │
                                                   Filebeat（filestream + ndjson 解析）
                                                         ▼
                                                Elasticsearch（单节点）◀── Kibana（profile: ui，可选）
```

| 组件 | 配置 |
|---|---|
| `docker-compose.elastic.yml` | `elasticsearch:8.x`（固定 tag）：`discovery.type=single-node`、`ES_JAVA_OPTS=-Xms512m -Xmx512m`、`mem_limit: 1g`；本地演示关闭 security（文档写明生产必须开） |
| Filebeat | `elastic/filebeat:8.x`；`filestream` 读 `elastic/logs/*.ndjson`；加字段 `service`、`env`；输出到 data stream `logs-qa-portfolio-default` |
| Kibana | `profiles: [ui]`，默认不启动（省约 1 GB 内存）；`docker compose --profile ui up` 才起 |
| ILM | 复用 data stream 默认的 ILM 策略，脚本断言策略已绑定 |
| 日志来源 | `elastic/generate-logs.sh`：用 newman 的 JSON reporter 跑一次 collection，转成每个请求一行的 ndjson（method、url、status、responseTime、assertion 结果） |

资源：ES 约 1 GB + Filebeat 约 100 MB；Kibana 是可选的约 1 GB。和 k3d 监控栈**不要同时跑**（OrbStack 上限 8 GB）。

## 2. 测试（TDD）

`tests/test-elastic-stack.sh`（需要 docker）：

| # | 断言 |
|---|---|
| 1 | ES 集群健康状态为 `green` 或 `yellow`（单节点没有副本，yellow 正常） |
| 2 | Filebeat 投递后 data stream 文档数等于生成的请求数 |
| 3 | 结构化查询：`status >= 400` 的文档数等于 fixture 里的预期数 |
| 4 | 字段 `service: newman` 存在，可以用 `term` 查询 |
| 5 | data stream 绑定了 ILM 策略 |
| 6 | 收尾 `compose down -v` 清理干净（`trap`） |

- 日志来源用**固定 fixture**（`elastic/fixtures/newman-sample.ndjson`），测试结果可预期；`generate-logs.sh` 用于现场演示生成真实日志
- RED：先写测试，compose 文件不存在 → 失败

## 3. CI

`dvp-pr.yml` 新增 job `elastic-demo`：job 内检测改动路径（沿用 e2e job 的写法），只有 `elastic/**`、`docker-compose.elastic.yml`、测试脚本变化时才跑；`timeout-minutes: 10`。加进 PR Gate 的 `needs`，没触发时状态为 skipped，按通过处理（与 e2e 一致）。

## 4. 文档

- `docs/guides/ELASTIC-DEMO.md`：启动、查询示例（curl + Kibana KQL）、资源、安全说明
- `LOGGING-LOKI-VS-ELASTIC.md` §4：Elastic 一列填上**实测**结果（基于 fixture 数据集）
- 能力矩阵「日志」行加 Elastic 证据；README / CLAUDE.md / REQUIREMENTS / INDEX 登记 016

## 5. 验证

```bash
bash tests/test-elastic-stack.sh                         # 预计 1–2 分钟（ES 启动）
docker compose -f docker-compose.elastic.yml --profile ui up -d   # 可选：Kibana http://localhost:5601
```

**前置:** OrbStack 启动，预拉 ES / Filebeat 镜像（约 1 GB，Docker Hub 慢时需要提前拉）。**不在范围内:** ES 集群化、security / TLS、Elastic Agent / Fleet、进 k3d。
