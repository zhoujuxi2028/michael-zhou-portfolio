# Elastic Demo — Elasticsearch + Filebeat 最小演示（REQ-DVP-016）

单节点 Elasticsearch + Filebeat，用 docker compose 运行，不进 k3d。Filebeat 把 newman 的请求日志（ndjson，每个请求一行）写入 ES，再用 Query DSL 做检索和聚合。Kibana 可选。

| 文件 | 内容 |
|---|---|
| [`docker-compose.elastic.yml`](../../docker-compose.elastic.yml) | ES 8.19.26（堆 512 MB，容器上限 1 GB）、Filebeat、Kibana（`--profile ui`） |
| [`elastic/filebeat.yml`](../../elastic/filebeat.yml) | `filestream` + ndjson 解析，附加字段 `app` / `env`，显式数值映射 |
| [`elastic/fixtures/newman-sample.ndjson`](../../elastic/fixtures/newman-sample.ndjson) | 固定样本：collection 的 7 个请求跑两轮，共 14 行，其中 4 行错误（2×404、500、503） |
| [`tests/test-elastic-stack.sh`](../../tests/test-elastic-stack.sh) | 起栈 → 投递 → 断言（CI job `DVP / Elastic Demo`） |

## 架构

```
newman ndjson（elastic/logs/ 或 fixture）
   │  filestream + ndjson parser（fields: app=newman, env=demo）
   ▼
Filebeat ──▶ Elasticsearch（data stream filebeat-8.19.26，内置 ILM 策略 filebeat）◀── Kibana（可选）
```

## 使用

```bash
cd devops-platform-demo
# 1. 放日志：把 ndjson 放到 elastic/logs/（或直接用 fixture）
cp elastic/fixtures/newman-sample.ndjson elastic/logs/

# 2. 起栈（Kibana 可选：加 --profile ui，http://localhost:5601）
docker compose -f docker-compose.elastic.yml up -d

# 3. 查询（见下节）
curl -s 'localhost:9200/filebeat-*/_count'

# 4. 清理
docker compose -f docker-compose.elastic.yml down -v
```

## 查询示例

| 需求 | Query DSL | Kibana KQL |
|---|---|---|
| 全部 newman 日志 | `{"query":{"term":{"app":"newman"}}}` | `app: "newman"` |
| 错误请求 | `{"query":{"range":{"response.status":{"gte":400}}}}` | `response.status >= 400` |
| 最慢请求 | `{"aggs":{"slowest":{"max":{"field":"response.time_ms"}}}}` | Lens：Max of `response.time_ms` |
| 按状态码分布 | `{"aggs":{"by_status":{"terms":{"field":"response.status"}}}}` | Lens：Top values of `response.status` |
| 某次运行的失败断言 | `{"query":{"bool":{"filter":[{"term":{"run_id":"run-2"}},{"range":{"assertions.failed":{"gt":0}}}]}}}` | `run_id: "run-2" and assertions.failed > 0` |

```bash
curl -s 'localhost:9200/filebeat-*/_search?size=0' -H 'Content-Type: application/json' \
  -d '{"query":{"range":{"response.status":{"gte":400}}}}'
```

## 测试

```bash
bash tests/test-elastic-stack.sh   # 需 docker；约 1–2 分钟（ES 启动）
```

| # | 断言 |
|---|---|
| 1 | 集群健康状态为 green 或 yellow（单节点没有副本，yellow 正常） |
| 2 | fixture 的 14 行全部入库 |
| 3 | range 查询 `response.status >= 400` 等于 fixture 中的错误数（4） |
| 4 | term 查询 `app: newman` 命中全部文档 |
| 5 | max 聚合 `response.time_ms` 等于 fixture 最大值（2980） |
| 6 | terms 聚合里有 404 这个桶 |
| 7 | data stream 由 ILM 策略 `filebeat` 管理 |

测试用独立的 compose project、随机宿主机端口和临时日志目录，结束时执行 `down -v`，不会影响本机已有的 9200 端口或 ES 数据。

## 设计说明

| 点 | 说明 |
|---|---|
| 自定义字段叫 `app`，不叫 `service` | `service` 是 ECS 的对象字段（`service.name` 等）；把它定义成 keyword 会导致 Filebeat 加载 template 失败：`fields contain key <service>`（第一版踩过） |
| 显式数值映射 | `setup.template.append_fields` 把 `response.status` / `response.time_ms` 设为数值类型，range 查询和聚合才能正确工作 |
| 写入时解析 | ndjson 在 Filebeat 侧解析成字段（schema-on-write），对比 Loki 的查询时解析，见 [LOGGING-LOKI-VS-ELASTIC](LOGGING-LOKI-VS-ELASTIC.md) |
| 关闭 security | 只为本地单节点演示；生产环境必须开启 TLS 和认证 |

## 资源

ES 约 1 GB，Filebeat 约 100 MB，Kibana 可选约 1 GB。OrbStack 上限 8 GB，**不要和 k3d 监控栈同时运行**。

## 不在范围内

ES 集群化、security / TLS、Elastic Agent / Fleet、部署进 k3d、Filebeat 采集 Kubernetes 容器日志。
